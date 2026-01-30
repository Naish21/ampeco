import logging
import urllib.parse
from datetime import datetime, timedelta
from typing import List, Optional, Any, Tuple

import httpx
from pydantic import ValidationError

from src.config import settings
from src.domain.models import Invoice, Session, Receipt, Transaction

logger = logging.getLogger(__name__)

class AmpecoClient:
    def __init__(self, api_key: str = None):
        self.api_key = api_key or settings.AMPECO_API_KEY.get_secret_value()
        self.base_url = settings.AMPECO_BASE_URL
        self.proxies = settings.get_proxies()
        
    def _get_headers(self) -> dict:
        return {
            "Content-type": "application/json",
            "accept": "application/json",
            "authorization": f"Bearer {self.api_key}",
        }

    def _create_client(self) -> httpx.Client:
        return httpx.Client(
            headers=self._get_headers(),
            proxy=self.proxies,
            verify=False, # Legacy behavior
            timeout=30.0
        )

    def _fetch_all_pages(self, url: str) -> List[dict]:
        """Fetch all data from a paginated endpoint."""
        data = []
        with self._create_client() as client:
            while True:
                logger.debug(f"Fetching URL: {url}")
                try:
                    response = client.get(url)
                    response.raise_for_status()
                    json_resp = response.json()
                    data.extend(json_resp.get("data", []))
                    
                    links = json_resp.get("links", {})
                    url = links.get("next")
                    if not url:
                        break
                except httpx.HTTPStatusError as e:
                    logger.error(f"HTTP Error {e.response.status_code} for {e.request.url}: {e.response.text}")
                    raise
                except httpx.RequestError as e:
                    logger.error(f"Request Error for {e.request.url}: {str(e)}")
                    raise
        return data

    def get_invoices(self, date_from: datetime, date_to: datetime) -> List[Invoice]:
        """
        Fetch invoices for a date range.
        URL: .../invoices/v1.0?filter[issuedFrom]=...&filter[issuedTo]=...
        """
        # Format dates as YYYY-MM-DD HH:MM:SS (url encoded)
        f_str = urllib.parse.quote_plus(date_from.strftime("%Y-%m-%d %H:%M:%S"))
        t_str = urllib.parse.quote_plus(date_to.strftime("%Y-%m-%d %H:%M:%S"))
        
        url = f"{self.base_url}/invoices/v1.0?filter[issuedFrom]={f_str}&filter[issuedTo]={t_str}"
        
        raw_data = self._fetch_all_pages(url)
        invoices = []
        for item in raw_data:
            flat_item = self._flatten_dict(item)
            try:
                invoices.append(Invoice.model_validate(flat_item))
            except ValidationError as e:
                logger.error(f"Validation error for invoice {item.get('id')}: {e}")
                
        return invoices

    def get_sessions(self, date_from: datetime, date_to: datetime) -> List[Session]:
        """
        Fetch sessions for a date range.
        Keywords: startedAfter, startedBefore
        """
        f_str = urllib.parse.quote_plus(date_from.strftime('%Y-%m-%dT%H:%M:%SZ'))
        t_str = urllib.parse.quote_plus(date_to.strftime('%Y-%m-%dT%H:%M:%SZ'))
        
        url = f"{self.base_url}/sessions/v1.0?filter[startedAfter]={f_str}&filter[startedBefore]={t_str}"
        raw_data = self._fetch_all_pages(url)
        sessions = []
        for item in raw_data:
            flat_item = self._flatten_dict(item)
            sessions.append(Session.model_validate(flat_item))
        return sessions

    def get_transactions(self, date_from: datetime, date_to: datetime) -> List[Transaction]:
        """
        Fetch transactions for a date range.
        Keywords: createdAfter, createdBefore
        """
        f_str = urllib.parse.quote_plus(date_from.strftime('%Y-%m-%dT%H:%M:%SZ'))
        t_str = urllib.parse.quote_plus(date_to.strftime('%Y-%m-%dT%H:%M:%SZ'))
        
        url = f"{self.base_url}/transactions/v1.0?filter[createdAfter]={f_str}&filter[createdBefore]={t_str}"
        raw_data = self._fetch_all_pages(url)
        transactions = []
        for item in raw_data:
            flat_item = self._flatten_dict(item)
            transactions.append(Transaction.model_validate(flat_item))
        return transactions

    def get_receipt(self, receipt_id: int) -> Optional[Receipt]:
        """Fetch a single receipt by ID (since date filtering is broken per legacy code)."""
        url = f"{self.base_url}/receipts/v2.0/{receipt_id}"
        try:
            with self._create_client() as client:
                response = client.get(url)
                response.raise_for_status()
                data = response.json().get("data")
                flat_data = self._flatten_dict(data)
                return Receipt.model_validate(flat_data)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise
        except Exception as e:
            logger.error(f"Error fetching receipt {receipt_id}: {e}")
            raise

    def download_pdf(self, url: str, path: str) -> bool:
        """Download file from URL to path."""
        try:
            with self._create_client() as client:
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    with open(path, "wb") as f:
                        for chunk in response.iter_bytes():
                            f.write(chunk)
            return True
        except Exception as e:
            logger.error(f"Failed to download PDF from {url}: {e}")
            return False

    def _flatten_dict(self, d: dict, parent_key: str = '', sep: str = '.') -> dict:
        """Recursive dictionary flattener matching legacy behavior."""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            if isinstance(v, dict):
                items.extend(self._flatten_dict(v, new_key, sep=sep).items())
            else:
                items.append((new_key, v))
        return dict(items)
