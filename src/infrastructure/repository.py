import logging
import duckdb
from pathlib import Path
from typing import List, Optional, Any
from datetime import datetime, timezone

from src.config import settings
from src.domain.models import Invoice, Session, Receipt, Transaction

logger = logging.getLogger(__name__)

class DuckRepository:
    def __init__(self, db_path: Path = None):
        self.db_path = str(db_path or settings.database_path)
        self.init_db()

    def _get_connection(self):
        return duckdb.connect(self.db_path)

    def init_db(self):
        """Initialize database with schemas if they don't exist."""
        # Queries from specs
        sql_invoices = """
        CREATE TABLE IF NOT EXISTS facturas(id BIGINT, "type" VARCHAR, number BIGINT, date TIMESTAMP, userId BIGINT, periodFrom TIMESTAMP, periodTo TIMESTAMP, totalEnergy BIGINT, totalAmount DOUBLE, taxRate BIGINT, taxAmount DOUBLE, service VARCHAR, quantity DOUBLE, unitPrice DOUBLE, subtotal DOUBLE, downloadUrl VARCHAR, "client.type" VARCHAR, "client.name" VARCHAR, "client.email" VARCHAR, "client.id" VARCHAR, "client.taxId" VARCHAR, "client.taxAdministrationOfficeName" VARCHAR, "client.country" VARCHAR, "client.city" VARCHAR, "client.post_code" VARCHAR, "client.address" VARCHAR, lastUpdatedAt TIMESTAMP, "client.nif" VARCHAR);
        """
        # Note: TIMESTAMP_NS is effectively TIMESTAMP in DuckDB usually, but explicit TIMESTAMP is safer cross-version unless NS needed. 
        # Specs said TIMESTAMP_NS. DuckDB's TIMESTAMP is microsecond precision. TIMESTAMP_NS is nano. 
        # I will use TIMESTAMP_NS if supported, else TIMESTAMP. DuckDB supports TIMESTAMP_NS.
        
        sql_invoices = sql_invoices.replace("TIMESTAMP", "TIMESTAMP_NS")

        sql_sessions = """
        CREATE TABLE IF NOT EXISTS sessions(id VARCHAR, userId BIGINT, chargePointId BIGINT, evseId BIGINT, connectorId DOUBLE, status VARCHAR, reason VARCHAR, startedAt TIMESTAMP_NS, stoppedAt TIMESTAMP_NS, energy BIGINT, powerKw DOUBLE, amount DOUBLE, totalAmount MAP(VARCHAR, DOUBLE), tax STRUCT(taxId INTEGER, taxPercentage INTEGER), currency VARCHAR, nonBillableEnergy BIGINT, paymentType VARCHAR, paymentMethodId VARCHAR, terminalId INTEGER, paymentStatus VARCHAR, authorizationId BIGINT, idTag VARCHAR, idTagLabel VARCHAR, extendingSessionId DOUBLE, reimbursementEligibility BOOLEAN, tariffSnapshotId DOUBLE, electricityCost DOUBLE, externalSessionId VARCHAR, evsePhysicalReference VARCHAR, paymentStatusUpdatedAt TIMESTAMP_NS, receiptId DOUBLE, energyConsumption STRUCT(total INTEGER, grid INTEGER), billingStatus VARCHAR, power STRUCT(latest INTEGER, peak INTEGER, average DOUBLE), lastUpdatedAt TIMESTAMP_NS, socPercent DOUBLE, extendedBySessionId DOUBLE, originalSessionId DOUBLE, roaming VARCHAR, rn INTEGER);
        """

        sql_tickets = """
        CREATE TABLE IF NOT EXISTS tickets(id BIGINT, receiptNo BIGINT, userId BIGINT, totalKwh DOUBLE, periodStart TIMESTAMP_NS, periodEnd TIMESTAMP_NS, totalAmount DOUBLE, "tax.taxId" BIGINT, "tax.taxPercentage" BIGINT, paymentStatus VARCHAR, downloadUrl VARCHAR);
        """

        sql_transactions = """
        CREATE TABLE IF NOT EXISTS transactions(id BIGINT, number VARCHAR, date TIMESTAMP_NS, userId BIGINT, sessionId DOUBLE, paymentMethod VARCHAR, paymentMethodId VARCHAR, totalAmount DOUBLE, currency VARCHAR, status VARCHAR, "ref" VARCHAR, bankMessage VARCHAR, failureReason VARCHAR, invoiceId DOUBLE, invoiceNo VARCHAR, receiptId DOUBLE, purchaseResourceType VARCHAR, purchaseResourceId DOUBLE, lastUpdatedAt TIMESTAMP_NS, finalizedAt TIMESTAMP_NS, billingType VARCHAR, terminalId INTEGER, userEmail VARCHAR, cardDetails STRUCT("type" VARCHAR, last4 VARCHAR, expMonth VARCHAR, expYear VARCHAR, token VARCHAR));
        """

        with self._get_connection() as con:
            con.execute(sql_invoices)
            con.execute(sql_sessions)
            con.execute(sql_tickets)
            con.execute(sql_transactions)

    def get_max_date(self, table: str, column: str) -> Optional[datetime]:
        """Get the maximum date from a table to allow incremental updates."""
        try:
            with self._get_connection() as con:
                res = con.execute(f"SELECT MAX({column}) FROM {table}").fetchone()
                if res and res[0]:
                    return res[0]
        except Exception as e:
            logger.error(f"Error getting max date for {table}: {e}")
        return None

    def get_max_id(self, table: str, column: str = "id") -> Optional[int]:
        """Get max ID (useful for receipts)."""
        try:
            with self._get_connection() as con:
                res = con.execute(f"SELECT MAX({column}) FROM {table}").fetchone()
                if res and res[0]:
                    return int(res[0])
        except Exception as e:
            logger.error(f"Error getting max ID for {table}: {e}")
        return 0

    def exists(self, table: str, id_val: Any) -> bool:
        """Check if a record exists."""
        with self._get_connection() as con:
            # Prepare statement not always easy with simple f-strings, but ID is trusted int/str from code
            # We use parametrized query
            res = con.execute(f"SELECT 1 FROM {table} WHERE id = ?", [id_val]).fetchone()
            return res is not None

    def _sanitize_data(self, dicts: List[dict]) -> List[dict]:
        """
        Convert timezone-aware datetimes to naive UTC datetimes for DuckDB TIMESTAMP compatibility.
        Recursively handles nested dictionaries (though Pydantic dump is usually flat or specific structs).
        """
        sanitized = []
        for d in dicts:
            new_d = {}
            for k, v in d.items():
                if isinstance(v, datetime):
                    # Convert to UTC and make naive
                    if v.tzinfo is not None:
                        # Convert to UTC first
                        v = v.astimezone(timezone.utc)
                        # Remove tzinfo
                        v = v.replace(tzinfo=None)
                    new_d[k] = v
                elif isinstance(v, dict):
                    # Recursion for nested dicts (likely structs)
                    new_d[k] = self._sanitize_data([v])[0]
                elif isinstance(v, list):
                     # Handle lists if necessary (not expected in current models for DB)
                     new_d[k] = v
                else:
                    new_d[k] = v
            sanitized.append(new_d)
        return sanitized

    def save_invoices(self, invoices: List[Invoice]):
        if not invoices:
            return
        
        import polars as pl
        
        dicts = [i.model_dump(by_alias=True) for i in invoices]
        dicts = self._sanitize_data(dicts)
        
        df = pl.DataFrame(dicts)
        
        # Ensure column names match schema exactly. 
        # Pydantic alias 'client.name' matches schema "client.name".
        # Polars handles this well.
        
        with self._get_connection() as con:
            # Register df view and insert
            # Avoid inserting duplicates? The calling service should handle fetching only what's new, 
            # OR we use INSERT OR IGNORE / upsert logic if DuckDB supports it nicely.
            # DuckDB >= 0.7 supports INSERT OR REPLACE / ON CONFLICT.
            # For robustness, we will delete existing IDs in the batch and insert.
            
            ids = [i.id for i in invoices]
            if ids:
                ids_str = ",".join(map(str, ids))
                con.execute(f"DELETE FROM facturas WHERE id IN ({ids_str})")
            
            con.register('batch_df', df)
            con.execute("INSERT INTO facturas BY NAME SELECT * FROM batch_df")

    def save_sessions(self, sessions: List[Session]):
        if not sessions:
            return
        import polars as pl
        dicts = [i.model_dump(by_alias=True) for i in sessions]
        dicts = self._sanitize_data(dicts)
        # Pydantic dumps nested models as dicts. DuckDB STRUCTs need those dicts.
        # Polars -> DuckDB works great for structs.
        df = pl.DataFrame(dicts)
        with self._get_connection() as con:
            con.execute(f"DELETE FROM sessions WHERE id IN (SELECT id FROM df)")
            con.register('df', df)
            con.execute("INSERT INTO sessions BY NAME SELECT * FROM df")

    def save_transactions(self, transactions: List[Transaction]):
        if not transactions:
            return
        import polars as pl
        dicts = [i.model_dump(by_alias=True) for i in transactions]
        dicts = self._sanitize_data(dicts)
        df = pl.DataFrame(dicts)
        with self._get_connection() as con:
            con.execute(f"DELETE FROM transactions WHERE id IN (SELECT id FROM df)")
            con.register('df', df)
            con.execute("INSERT INTO transactions BY NAME SELECT * FROM df")

    def save_receipts(self, receipts: List[Receipt]):
        if not receipts:
            return
        import polars as pl
        dicts = [i.model_dump(by_alias=True) for i in receipts]
        dicts = self._sanitize_data(dicts)
        df = pl.DataFrame(dicts)
        with self._get_connection() as con:
            con.execute(f"DELETE FROM tickets WHERE id IN (SELECT id FROM df)")
            con.register('df', df)
            con.execute("INSERT INTO tickets BY NAME SELECT * FROM df")

    def get_invoices_in_range(self, date_from: datetime, date_to: datetime) -> List[Invoice]:
        """Fetch invoices for a date range to generate XML."""
        sql = "SELECT * FROM facturas WHERE date >= ? AND date < ?"
        with self._get_connection() as con:
            # Fetch as Polars DataFrame
            # DuckDB's .pl() returns a Polars DataFrame
            df = con.execute(sql, [date_from, date_to]).pl()
            
        if df.is_empty():
            return []
            
        # Convert to dictionary list
        # Polars to_dicts handles nulls as None by default
        records = df.to_dicts()
        
        results = []
        for r in records:
            try:
                # Ensure nested fields like 'client.name' are handled if they come back as flat keys with dots
                # DuckDB might return "client.name" as a column name if it was flattened?
                # Actually, in save_invoices we saved with `INSERT BY NAME` from a Polars DF that had "client.name" alias.
                # If the table creation had "client.name" with quotes, it is a single column.
                # If it was a STRUCT, it would be client['name'].
                # The schema definition has "client.name" VARCHAR. So it is a flat column with a dot in the name.
                # Polars `to_dicts` will return keys like "client.name".
                # Pydantic `model_validate` with `by_alias=True` should match this to `client_name = Field(alias="client.name")`.
                
                results.append(Invoice.model_validate(r))
            except Exception as e:
                logger.error(f"Error mapping invoice from DB: {e}")
        return results
