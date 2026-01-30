from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_validator

from pydantic import BaseModel, Field, field_validator, ConfigDict

class AmpecoBaseModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

# --- INVOICES (Facturas) ---
class InvoiceClient(BaseModel):
    type: Optional[str] = Field(None, alias="client.type")
    name: Optional[str] = Field(None, alias="client.name")
    email: Optional[str] = Field(None, alias="client.email")
    id: Optional[str] = Field(None, alias="client.id")
    taxId: Optional[str] = Field(None, alias="client.taxId")
    taxAdministrationOfficeName: Optional[str] = Field(None, alias="client.taxAdministrationOfficeName")
    country: Optional[str] = Field(None, alias="client.country")
    city: Optional[str] = Field(None, alias="client.city")
    post_code: Optional[str] = Field(None, alias="client.post_code")
    address: Optional[str] = Field(None, alias="client.address")
    nif: Optional[str] = Field(None, alias="client.nif")

class Invoice(AmpecoBaseModel):
    id: int
    type: Optional[str] = None
    number: Optional[int] = None
    date: datetime
    userId: Optional[int] = None
    periodFrom: Optional[datetime] = None
    periodTo: Optional[datetime] = None
    totalEnergy: Optional[int] = None
    totalAmount: Optional[float] = None
    taxRate: Optional[int] = None
    taxAmount: Optional[float] = None
    service: Optional[str] = None
    quantity: Optional[float] = None
    unitPrice: Optional[float] = None
    subtotal: Optional[float] = None
    downloadUrl: Optional[str] = None
    lastUpdatedAt: Optional[datetime] = None
    
    # Client embedded fields (flattend in DB, but maybe nested from API)
    # We will assume we flatten them before creating this model or we use a nested model and flatten for DB.
    # Given the DuckDB schema uses "client.name" as column name, it suggests flattened structure.
    # However, Pydantic handles nested models best. 
    # Let's allow flexible input, but for the Data Layer we'll map to the DB schema.
    
    client_type: Optional[str] = Field(None, alias="client.type")
    client_name: Optional[str] = Field(None, alias="client.name")
    client_email: Optional[str] = Field(None, alias="client.email")
    client_id: Optional[str] = Field(None, alias="client.id")
    client_taxId: Optional[str] = Field(None, alias="client.taxId")
    client_taxAdministrationOfficeName: Optional[str] = Field(None, alias="client.taxAdministrationOfficeName")
    client_country: Optional[str] = Field(None, alias="client.country")
    client_city: Optional[str] = Field(None, alias="client.city")
    client_post_code: Optional[str] = Field(None, alias="client.post_code")
    client_address: Optional[str] = Field(None, alias="client.address")
    client_nif: Optional[str] = Field(None, alias="client.nif")

    @field_validator('lastUpdatedAt', 'date', 'periodFrom', 'periodTo', mode='before')
    @classmethod
    def parse_datetime(cls, v):
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        # Handle string formats if necessary, though httpx/pydantic usually handle ISO8601 automatically
        return v

# --- SESSIONS ---
class SessionPower(BaseModel):
    latest: Optional[int] = 0
    peak: Optional[int] = 0
    average: Optional[float] = 0.0

class SessionEnergyConsumption(BaseModel):
    total: Optional[int] = 0
    grid: Optional[int] = 0

class SessionTax(BaseModel):
    taxId: Optional[int] = None
    taxPercentage: Optional[int] = None

class Session(AmpecoBaseModel):
    id: str
    userId: Optional[int] = None
    chargePointId: Optional[int] = None
    evseId: Optional[int] = None
    connectorId: Optional[float] = None
    status: Optional[str] = None
    reason: Optional[str] = None
    startedAt: Optional[datetime] = None
    stoppedAt: Optional[datetime] = None
    energy: Optional[int] = 0
    powerKw: Optional[float] = None
    amount: Optional[float] = None
    # totalAmount MAP(VARCHAR, DOUBLE) -> Dict[str, float]
    totalAmount: Optional[Dict[str, float]] = None
    tax: Optional[SessionTax] = None
    currency: Optional[str] = None
    nonBillableEnergy: Optional[int] = None
    paymentType: Optional[str] = None
    paymentMethodId: Optional[str] = None
    terminalId: Optional[int] = None
    paymentStatus: Optional[str] = None
    authorizationId: Optional[int] = None
    idTag: Optional[str] = None
    idTagLabel: Optional[str] = None
    extendingSessionId: Optional[float] = None
    reimbursementEligibility: Optional[bool] = None
    tariffSnapshotId: Optional[float] = None
    electricityCost: Optional[float] = None
    externalSessionId: Optional[str] = None
    evsePhysicalReference: Optional[str] = None
    paymentStatusUpdatedAt: Optional[datetime] = None
    receiptId: Optional[float] = None
    energyConsumption: Optional[SessionEnergyConsumption] = None
    billingStatus: Optional[str] = None
    power: Optional[SessionPower] = None
    lastUpdatedAt: Optional[datetime] = None
    socPercent: Optional[float] = None
    extendedBySessionId: Optional[float] = None
    originalSessionId: Optional[float] = None
    roaming: Optional[str] = None
    rn: Optional[int] = None # Row number if needed

# --- RECEIPTS (Tickets) ---
class TicketTax(BaseModel):
    taxId: Optional[int] = Field(None, alias="tax.taxId")
    taxPercentage: Optional[int] = Field(None, alias="tax.taxPercentage")

class Receipt(AmpecoBaseModel):
    id: int
    receiptNo: Optional[int] = None
    userId: Optional[int] = None
    totalKwh: Optional[float] = None
    periodStart: Optional[datetime] = None
    periodEnd: Optional[datetime] = None
    totalAmount: Optional[float] = None
    tax_taxId: Optional[int] = Field(None, alias="tax.taxId")
    tax_taxPercentage: Optional[int] = Field(None, alias="tax.taxPercentage")
    paymentStatus: Optional[str] = None
    downloadUrl: Optional[str] = None

# --- TRANSACTIONS ---
class CardDetails(BaseModel):
    type: Optional[str] = None
    last4: Optional[str] = None
    expMonth: Optional[str] = None
    expYear: Optional[str] = None
    token: Optional[str] = None

class Transaction(AmpecoBaseModel):
    id: int
    number: Optional[str] = None
    date: datetime
    userId: Optional[int] = None
    sessionId: Optional[float] = None
    paymentMethod: Optional[str] = None
    paymentMethodId: Optional[str] = None
    totalAmount: Optional[float] = None
    currency: Optional[str] = None
    status: Optional[str] = None
    ref: Optional[str] = None
    bankMessage: Optional[str] = None
    failureReason: Optional[str] = None
    invoiceId: Optional[float] = None
    invoiceNo: Optional[str] = None
    receiptId: Optional[float] = None
    purchaseResourceType: Optional[str] = None
    purchaseResourceId: Optional[float] = None
    lastUpdatedAt: Optional[datetime] = None
    finalizedAt: Optional[datetime] = None
    billingType: Optional[str] = None
    terminalId: Optional[int] = None
    userEmail: Optional[str] = None
    cardDetails: Optional[CardDetails] = None
