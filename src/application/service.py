import logging
import datetime
from pathlib import Path
from typing import Callable, Optional

from src.infrastructure.api_client import AmpecoClient
from src.infrastructure.repository import DuckRepository
from src.infrastructure.xml_utils import generate_aggregated_xml
from src.infrastructure.pdf_utils import get_invoice_receipt_number_from_pdf
from src.config import settings

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, str], None]

from src.infrastructure.nif_utils import clean_invoice_nif

class AmpecoService:
    def __init__(self, api_client: AmpecoClient = None, repository: DuckRepository = None):
        self.api = api_client or AmpecoClient()
        self.repo = repository or DuckRepository()

    
    def sync_invoices(self, date_from: datetime.datetime, date_to: datetime.datetime, progress: ProgressCallback = None, stop_check: Callable[[], bool] = None):
        if progress: progress(0, 0, "Fetching invoices from API...")
        invoices = self.api.get_invoices(date_from, date_to)
        
        if stop_check and stop_check(): return 0
        
        # Apply NIF cleaning
        for inv in invoices:
            # We assume Pydantic model has mutable fields or we trust model_copy logic if needed.
            # Direct attribute set is fine for Pydantic v2 usually if validated.
            # But let's check field access.
            cid = getattr(inv, 'client_id', None)
            ctax = getattr(inv, 'client_tax_id', None)
            
            # Legacy logic: update 'client.nif' based on validity of id/taxId
            calculated_nif = clean_invoice_nif(cid, ctax)
            if calculated_nif:
                inv.client_nif = calculated_nif

        if progress: progress(50, 100, f"Saving {len(invoices)} invoices to database...")
        self.repo.save_invoices(invoices)
        
        if progress: progress(100, 100, "Invoices sync complete.")
        return len(invoices)

    def sync_sessions(self, date_from: datetime.datetime, date_to: datetime.datetime, progress: ProgressCallback = None, stop_check: Callable[[], bool] = None):
        if progress: progress(0, 0, "Fetching sessions from API...")
        sessions = self.api.get_sessions(date_from, date_to)
        
        if stop_check and stop_check(): return 0
        
        if progress: progress(50, 100, f"Saving {len(sessions)} sessions to database...")
        self.repo.save_sessions(sessions)
        
        if progress: progress(100, 100, "Sessions sync complete.")
        return len(sessions)

    def sync_transactions(self, date_from: datetime.datetime, date_to: datetime.datetime, progress: ProgressCallback = None, stop_check: Callable[[], bool] = None):
        if progress: progress(0, 0, "Fetching transactions from API...")
        transactions = self.api.get_transactions(date_from, date_to)
        
        if stop_check and stop_check(): return 0
        
        if progress: progress(50, 100, f"Saving {len(transactions)} transactions to database...")
        self.repo.save_transactions(transactions)
        
        if progress: progress(100, 100, "Transactions sync complete.")
        return len(transactions)

    def sync_receipts(self, start_id: int = None, progress: ProgressCallback = None, stop_check: Callable[[], bool] = None):
        """
        Sync receipts sequentially.
        If start_id is provided, starts from there.
        Else starts from the last known ID in DB + 1.
        Tolerates gaps in IDs up to a limit.
        """
        if start_id is None:
            start_id = self.repo.get_max_id("tickets", "receiptNo") 
            if start_id == 0:
                start_id = 0 
            start_id += 1 # Auto-increment from DB max implies next one.
            # But if user passed start_id, they likely mean "Start exactly here".
            # The logic below sets current_id = start_id.
            
        current_id = start_id
        
        if current_id == 123625:
            current_id = 123692
            
        count = 0
        batch = []
        consecutive_failures = 0
        MAX_FAILURES = 100 # Stop after 100 consecutive missing receipts
        
        if progress: progress(0, 0, f"Starting from ID {current_id}...")
        
        while True:
            if stop_check and stop_check():
                logger.info("Sync cancelled by user.")
                break

            try:
                receipt = self.api.get_receipt(current_id)
                if receipt:
                    batch.append(receipt)
                    count += 1
                    consecutive_failures = 0 # Reset failure count
                    
                    if count % 10 == 0:
                        if progress: progress(0, 0, f"Fetched {count} receipts (Last ID: {current_id})...")
                        self.repo.save_receipts(batch)
                        batch = []
                else:
                    # Not found
                    consecutive_failures += 1
                    if consecutive_failures >= MAX_FAILURES:
                        logger.info(f"Stopping sync after {MAX_FAILURES} consecutive failures. Last checked ID: {current_id}")
                        break
                    
                    # Notify progress occasionally even on failures to show life
                    if current_id % 10 == 0 and progress:
                        progress(0, 0, f"Scanning... ID {current_id} (Misses: {consecutive_failures})")

                current_id += 1
                
                if current_id == 123625: current_id = 123692

            except Exception as e:
                logger.error(f"Error syncing receipt {current_id}: {e}")
                # We typically stop on unexpected errors (network down), but for a robust app maybe retry?
                # For now, treat exception same as failure? Or distinct break?
                # User complaint was about GAPS (404s). Real errors should probably still stop or retry logic inside Client.
                # Assuming Client handles retries, this exception is blocking.
                break
                
        if batch:
            self.repo.save_receipts(batch)
            
        if progress: progress(100, 100, f"Receipts sync complete. Total: {count}")
        return count

    def generate_xml_for_month(self, month: int, year: int) -> str:
        """Generates XML for invoices in a given month/year."""
        start_date = datetime.datetime(year, month, 1)
        if month == 12:
            end_date = datetime.datetime(year + 1, 1, 1)
        else:
            end_date = datetime.datetime(year, month + 1, 1)
            
        invoices = self.repo.get_invoices_in_range(start_date, end_date)
        if not invoices:
            return None
            
        xml_content = generate_aggregated_xml(invoices)
        
        # Save to file? Or return content?
        # User requested "button to generate XML". Usually implies saving.
        # We'll save to configured XML_OUTPUT_PATH
        filename = f"AMB_{year}_{month:02d}.xml"
        path = Path(settings.XML_OUTPUT_PATH) / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, "w", encoding="utf-8") as f:
            f.write(xml_content)
            
        return str(path)

    def download_all_pdfs(self, entity_type: str, progress: ProgressCallback = None, stop_check: Callable[[], bool] = None):
        """
        Downloads PDFs for 'invoices' or 'tickets' (receipts).
        """
        table_map = {'invoices': 'facturas', 'receipts': 'tickets'}
        table = table_map.get(entity_type)
        if not table: return
        
        # Query all items with downloadUrl
        col_number = "receiptNo" if table == "tickets" else "number"
        with self.repo._get_connection() as con:
            rows = con.execute(f"SELECT id, downloadUrl, {col_number} FROM {table} WHERE downloadUrl IS NOT NULL").fetchall()
            
        total = len(rows)
        
        if entity_type == 'invoices':
            download_dir = Path(settings.INVOICES_PATH)
        elif entity_type == 'receipts':
            download_dir = Path(settings.RECEIPTS_PATH)
        else:
            download_dir = Path(settings.DOWNLOAD_DIR)
            
        download_dir.mkdir(parents=True, exist_ok=True)
        
        success_count = 0
        for i, row in enumerate(rows):
            if stop_check and stop_check():
                logger.info("PDF download cancelled by user.")
                break

            item_id, url, number = row
            if progress and i % 5 == 0:
                progress(i, total, f"Downloading {entity_type} {i}/{total}...")
                
            if not url: continue
            
            # Filename logic?
            # Legacy: downloads/filename.pdf -> rename -> download_ok/
            # We'll download directly to target with temp name then rename.
            
            filename = url.split('/')[-1].split('?')[0] # Basic name
            # Or use number if available?
            # Legacy code used `get_invoice_receipt_number_from_pdf` to RENAME based on content.
            # This implies the URL name or DB data isn't trusted or they want the number INSIDE the PDF.
            
            temp_path = download_dir / f"temp_{filename}"
            if self.api.download_pdf(url, temp_path):
                # Rename
                final_name = get_invoice_receipt_number_from_pdf(temp_path)
                final_path = download_dir / final_name
                
                # Move
                if temp_path.exists():
                    temp_path.replace(final_path)
                success_count += 1
            
        if progress: progress(total, total, f"Downloaded {success_count} PDFs.")

