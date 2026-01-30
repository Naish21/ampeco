from PySide6.QtCore import QThread, Signal
from datetime import datetime
from src.application.service import AmpecoService
from src.infrastructure.repository import DuckRepository
from src.infrastructure.api_client import AmpecoClient


class Worker(QThread):
    progress = Signal(int, int, str) # current, total, message
    finished = Signal(object) # result
    error = Signal(str)

    def __init__(self, task_name: str, **kwargs):
        super().__init__()
        self.task_name = task_name
        self.kwargs = kwargs
        self.service = None 
        self._is_cancelled = False

    def stop(self):
        self._is_cancelled = True

    def run(self):
        try:
            # Init service just in time to ensure thread safety if needed 
            # (though typically service is stateless except for repo connection)
            self.service = AmpecoService()
            
            result = None
            callback = self.emit_progress
            stop_lambda = lambda: self._is_cancelled
            
            if self.task_name == "sync_invoices":
                result = self.service.sync_invoices(
                    self.kwargs['date_from'], 
                    self.kwargs['date_to'], 
                    progress=callback,
                    stop_check=stop_lambda
                )
            elif self.task_name == "sync_sessions":
                result = self.service.sync_sessions(
                    self.kwargs['date_from'], 
                    self.kwargs['date_to'], 
                    progress=callback,
                    stop_check=stop_lambda
                )
            elif self.task_name == "sync_transactions":
                result = self.service.sync_transactions(
                    self.kwargs['date_from'], 
                    self.kwargs['date_to'], 
                    progress=callback,
                    stop_check=stop_lambda
                )
            elif self.task_name == "sync_receipts":
                result = self.service.sync_receipts(
                    start_id=self.kwargs.get('receipt_start_id'),
                    progress=callback,
                    stop_check=stop_lambda
                )
                
            elif self.task_name == "download_pdfs":
                result = self.service.download_all_pdfs(
                    self.kwargs['entity_type'], 
                    progress=callback,
                    stop_check=stop_lambda
                )
                
            elif self.task_name == "generate_xml":
                result = self.service.generate_xml_for_month(
                    self.kwargs['month'], 
                    self.kwargs['year']
                )
                
            elif self.task_name == "sync_all":
                # Composite task
                d_from = self.kwargs['date_from']
                d_to = self.kwargs['date_to']
                
                if not self._is_cancelled:
                    self.emit_progress(0, 0, "Syncing Receipts...")
                    self.service.sync_receipts(progress=callback, stop_check=stop_lambda)
                
                if not self._is_cancelled:
                    self.emit_progress(0, 0, "Syncing Invoices...")
                    self.service.sync_invoices(d_from, d_to, progress=callback, stop_check=stop_lambda)
                
                if not self._is_cancelled:
                    self.emit_progress(0, 0, "Syncing Transactions...")
                    self.service.sync_transactions(d_from, d_to, progress=callback, stop_check=stop_lambda)
                
                if not self._is_cancelled:
                    self.emit_progress(0, 0, "Syncing Sessions...")
                    self.service.sync_sessions(d_from, d_to, progress=callback, stop_check=stop_lambda)
                
                if not self._is_cancelled:
                    self.emit_progress(0, 0, "Downloading PDFs (Invoices)...")
                    self.service.download_all_pdfs('invoices', progress=callback, stop_check=stop_lambda)
                
                if not self._is_cancelled:
                    self.emit_progress(0, 0, "Downloading PDFs (Receipts)...")
                    self.service.download_all_pdfs('receipts', progress=callback, stop_check=stop_lambda)
                
                result = "Full sync complete" if not self._is_cancelled else "Cancelled"

            self.finished.emit(result)
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.error.emit(str(e))

    def emit_progress(self, current, total, message):
        self.progress.emit(current, total, message)
