from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QDialogButtonBox, QWidget, QFileDialog, QCheckBox, QPushButton
from PySide6.QtCore import Signal, QThread
from pathlib import Path
from src.config import settings, save_settings_to_env


class ConfigDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configuración")
        self.setFixedWidth(400)
        
        layout = QVBoxLayout()
        
        # API Key
        layout.addWidget(QLabel("Ampeco API Key:"))
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setText(settings.AMPECO_API_KEY.get_secret_value())
        layout.addWidget(self.api_key_edit)
        
        # DB Path
        layout.addWidget(QLabel("DuckDB Database Path:"))
        db_layout = QVBoxLayout()
        self.db_path_edit = QLineEdit()
        self.db_path_edit.setText(settings.DUCKDB_PATH)
        self.file_btn = QDialogButtonBox()
        self.file_btn.addButton("Examinar...", QDialogButtonBox.ActionRole)
        self.file_btn.clicked.connect(self.browse_file)
        
        layout.addWidget(self.db_path_edit)
        layout.addWidget(self.file_btn)
        
        
        # Download Paths
        layout.addWidget(QLabel("Carpeta Facturas (PDF):"))
        path_layout_1 = QHBoxLayout()
        self.invoices_path_edit = QLineEdit(settings.INVOICES_PATH)
        btn_inv_path = QPushButton("Examinar")
        btn_inv_path.clicked.connect(lambda: self.browse_folder(self.invoices_path_edit))
        path_layout_1.addWidget(self.invoices_path_edit)
        path_layout_1.addWidget(btn_inv_path)
        layout.addLayout(path_layout_1)
        
        layout.addWidget(QLabel("Carpeta Tickets (PDF):"))
        path_layout_2 = QHBoxLayout()
        self.receipts_path_edit = QLineEdit(settings.RECEIPTS_PATH)
        btn_rec_path = QPushButton("Examinar")
        btn_rec_path.clicked.connect(lambda: self.browse_folder(self.receipts_path_edit))
        path_layout_2.addWidget(self.receipts_path_edit)
        path_layout_2.addWidget(btn_rec_path)
        layout.addLayout(path_layout_2)

        layout.addWidget(QLabel("Carpeta Salida XML:"))
        path_layout_3 = QHBoxLayout()
        self.xml_path_edit = QLineEdit(settings.XML_OUTPUT_PATH)
        btn_xml_path = QPushButton("Examinar")
        btn_xml_path.clicked.connect(lambda: self.browse_folder(self.xml_path_edit))
        path_layout_3.addWidget(self.xml_path_edit)
        path_layout_3.addWidget(btn_xml_path)
        layout.addLayout(path_layout_3)

        # Proxy
        self.proxy_check = QCheckBox("Usar Proxy")
        self.proxy_check.setChecked(settings.USE_PROXY)
        layout.addWidget(self.proxy_check)
        
        layout.addWidget(QLabel("HTTP Proxy:"))
        self.http_proxy = QLineEdit(settings.HTTP_PROXY)
        layout.addWidget(self.http_proxy)
        
        layout.addWidget(QLabel("HTTPS Proxy:"))
        self.https_proxy = QLineEdit(settings.HTTPS_PROXY)
        layout.addWidget(self.https_proxy)

        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.setLayout(layout)
        
    def browse_file(self):
        f, _ = QFileDialog.getSaveFileName(self, "Seleccionar base de datos", self.db_path_edit.text(), "DuckDB Files (*.duckdb);;All Files (*)")
        if f:
            self.db_path_edit.setText(f)
            
    def browse_folder(self, line_edit):
        d = QFileDialog.getExistingDirectory(self, "Seleccionar Carpeta", line_edit.text())
        if d:
            line_edit.setText(d)
            
    def get_settings(self) -> dict:
        return {
            "AMPECO_API_KEY": self.api_key_edit.text(),
            "DUCKDB_PATH": self.db_path_edit.text(),
            "INVOICES_PATH": self.invoices_path_edit.text(),
            "RECEIPTS_PATH": self.receipts_path_edit.text(),
            "XML_OUTPUT_PATH": self.xml_path_edit.text(),
            "USE_PROXY": str(self.proxy_check.isChecked()), 
            # pydantic BaseSettings reads bool from string like 'True'/'False'
            "HTTP_PROXY": self.http_proxy.text(),
            "HTTPS_PROXY": self.https_proxy.text(),
        }

    def accept(self):
        # Save settings
        data = self.get_settings()
        # Verify basic validity?
        save_settings_to_env(data)
        super().accept()
