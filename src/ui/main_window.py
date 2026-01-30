from datetime import datetime, timedelta
import logging
from pathlib import Path
import subprocess

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, 
    QDateEdit, QComboBox, QMessageBox, QProgressBar, QGroupBox, QSpacerItem, QSizePolicy, QCalendarWidget, QSpinBox
)
from PySide6.QtCore import QDate, Qt, QSize
from PySide6.QtGui import QAction, QIcon

from src.config import settings
from src.ui.config_dialog import ConfigDialog
from src.ui.worker import Worker

logger = logging.getLogger(__name__)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{settings.APP_NAME} v{settings.APP_VERSION}")
        self.resize(800, 600)
        
        # Central Widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        self.main_layout = QVBoxLayout(central_widget)
        
        self._setup_menu()
        self._setup_ui()
        
        self.worker = None

    def _setup_menu(self):
        menu = self.menuBar()
        file_menu = menu.addMenu("Archivo")
        
        config_action = QAction("Configuración", self)
        config_action.triggered.connect(self.open_config)
        file_menu.addAction(config_action)
        
        logs_action = QAction("Abrir Logs", self)
        logs_action.triggered.connect(self.open_logs)
        file_menu.addAction(logs_action)
        
        exit_action = QAction("Salir", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

    def _setup_ui(self):
        # Date Selection
        date_group = QGroupBox("Selección de Fechas")
        date_layout = QHBoxLayout()
        
        # Ranges: Yesterday by default to allow data collection
        yesterday = QDate.currentDate().addDays(-1)
        
        date_layout.addWidget(QLabel("Fecha Desde:"))
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDate(yesterday)
        self.date_from.setMaximumDate(yesterday)
        date_layout.addWidget(self.date_from)
        
        date_layout.addWidget(QLabel("Fecha Hasta:"))
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDate(yesterday)
        self.date_to.setMaximumDate(yesterday)
        date_layout.addWidget(self.date_to)
        
        date_group.setLayout(date_layout)
        self.main_layout.addWidget(date_group)
        
        # Receipt Settings
        receipt_group = QGroupBox("Configuración Receipts")
        receipt_layout = QHBoxLayout()
        receipt_layout.addWidget(QLabel("ID Inicio Receipts (Tickets):"))
        
        self.spin_receipt_id = QSpinBox()
        self.spin_receipt_id.setRange(0, 999999999) # Large range
        
        # Init from DB
        try:
            from src.infrastructure.repository import DuckRepository
            repo = DuckRepository()
            max_id = repo.get_max_id("tickets", "receiptNo")
            # Default to next
            self.spin_receipt_id.setValue(max_id + 1 if max_id else 1)
        except Exception as e:
            logger.error(f"Failed to init receipt ID: {e}")
            self.spin_receipt_id.setValue(1)
            
        receipt_layout.addWidget(self.spin_receipt_id)
        receipt_group.setLayout(receipt_layout)
        self.main_layout.addWidget(receipt_group)
        
        # Action Buttons
        actions_group = QGroupBox("Acciones de Descarga")
        grid_layout = QVBoxLayout()
        
        btn_receipts = QPushButton("Descargar Receipts (Tickets)")
        btn_receipts.clicked.connect(lambda: self.start_task("sync_receipts"))
        grid_layout.addWidget(btn_receipts)
        
        btn_invoices = QPushButton("Descargar Invoices (Facturas)")
        btn_invoices.clicked.connect(lambda: self.start_task("sync_invoices"))
        grid_layout.addWidget(btn_invoices)
        
        btn_transactions = QPushButton("Descargar Transactions")
        btn_transactions.clicked.connect(lambda: self.start_task("sync_transactions"))
        grid_layout.addWidget(btn_transactions)
        
        btn_sessions = QPushButton("Descargar Sessions")
        btn_sessions.clicked.connect(lambda: self.start_task("sync_sessions"))
        grid_layout.addWidget(btn_sessions)
        
        # Downloads
        pdf_layout = QHBoxLayout()
        btn_pdf_tickets = QPushButton("Descargar PDF Tickets")
        btn_pdf_tickets.clicked.connect(lambda: self.start_task("download_pdfs", entity_type="receipts"))
        pdf_layout.addWidget(btn_pdf_tickets)
        
        btn_pdf_invoices = QPushButton("Descargar PDF Facturas")
        btn_pdf_invoices.clicked.connect(lambda: self.start_task("download_pdfs", entity_type="invoices"))
        pdf_layout.addWidget(btn_pdf_invoices)
        grid_layout.addLayout(pdf_layout)
        
        # XML Generation
        xml_layout = QHBoxLayout()
        btn_xml = QPushButton("Generar XML Facturas del Mes")
        btn_xml.clicked.connect(self.generate_xml)
        xml_layout.addWidget(btn_xml)
        grid_layout.addLayout(xml_layout)
        
        # Download All
        btn_all = QPushButton("DESCARGAR TODO")
        btn_all.setStyleSheet("font-weight: bold; padding: 10px; background-color: #4CAF50; color: white;")
        btn_all.clicked.connect(lambda: self.start_task("sync_all"))
        grid_layout.addWidget(btn_all)
        
        actions_group.setLayout(grid_layout)
        self.main_layout.addWidget(actions_group)
        
        self.main_layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
        
        # Progress Area
        progress_layout = QHBoxLayout()
        self.lbl_status = QLabel("Listo")
        progress_layout.addWidget(self.lbl_status)
        
        self.btn_cancel = QPushButton("Cancelar")
        self.btn_cancel.setStyleSheet("background-color: #f44336; color: white;")
        self.btn_cancel.clicked.connect(self.cancel_task)
        self.btn_cancel.setEnabled(False) 
        progress_layout.addWidget(self.btn_cancel)
        
        self.main_layout.addLayout(progress_layout)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.main_layout.addWidget(self.progress_bar)

    def cancel_task(self):
        if self.worker and self.worker.isRunning():
            self.lbl_status.setText("Cancelando...")
            self.worker.stop()
            self.btn_cancel.setEnabled(False)

    def open_config(self):
        dlg = ConfigDialog(self)
        if dlg.exec():
            QMessageBox.information(self, "Configuración", "Configuración guardada. Reinicie si cambió la base de datos.")

    def open_logs(self):
        # Open log file with default editor
        log_file = Path("app.log")
        if not log_file.exists():
            log_file.touch()
        
        try:
            # Linux specific
            subprocess.Popen(["xdg-open", str(log_file.absolute())])
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo abrir el log: {e}")

    def generate_xml(self):
        # Calendar picker widget implies just picking a month? 
        # Specs: "botón para generar un XML con las facturas (invoices) del mes"
        # Usually implies the MONTH selected in the date pickers or current month?
        # Let's use the month from "Fecha Desde".
        
        d = self.date_from.date()
        self.start_task("generate_xml", month=d.month(), year=d.year())

    def start_task(self, task_name, **kwargs):
        if self.worker is not None and self.worker.isRunning():
            QMessageBox.warning(self, "Proceso en curso", "Espere a que termine el proceso actual.")
            return

        # Prepare dates
        d_from = self.date_from.date().toPython()
        d_to = self.date_to.date().toPython()
        
        # Convert to datetime (start of day, end of day)
        dt_from = datetime.combine(d_from, datetime.min.time())
        dt_to = datetime.combine(d_to, datetime.max.time())
        
        kwargs['date_from'] = dt_from
        kwargs['date_to'] = dt_to
        
        # Receipt start ID
        kwargs['receipt_start_id'] = self.spin_receipt_id.value()
        
        self.worker = Worker(task_name, **kwargs)
        self.worker.progress.connect(self.update_progress)
        self.worker.finished.connect(self.task_finished)
        self.worker.error.connect(self.task_error)
        
        self.lbl_status.setText(f"Ejecutando: {task_name}...")
        self.progress_bar.setValue(0)
        self.enable_controls(False)
        self.worker.start()

    def update_progress(self, current, total, message):
        self.lbl_status.setText(message)
        if total > 0:
            self.progress_bar.setMaximum(total)
            self.progress_bar.setValue(current)
        else:
             self.progress_bar.setRange(0, 0) # Indeterminate

    def task_finished(self, result):
        self.enable_controls(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.lbl_status.setText("Proceso finalizado.")
        
        msg = f"Operación completada."
        if result:
            msg += f"\nResultado: {result}"
        QMessageBox.information(self, "Éxito", msg)
        self.worker = None

    def task_error(self, error_msg):
        self.enable_controls(True)
        self.progress_bar.setRange(0, 100)
        self.lbl_status.setText("Error.")
        QMessageBox.critical(self, "Error", f"Ocurrió un error:\n{error_msg}")
        self.worker = None

    def enable_controls(self, enable):
        # Disable main buttons to prevent re-entry
        for child in self.findChildren(QPushButton):
            if child != self.btn_cancel:
                child.setEnabled(enable)
        
        # Cancel button is enabled when others are disabled (task running)
        self.btn_cancel.setEnabled(not enable)
        
        # Re-enable Date edits? Maybe better to lock them too
        self.date_from.setEnabled(enable)
        self.date_to.setEnabled(enable)
