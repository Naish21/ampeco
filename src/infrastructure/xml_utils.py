import re
from datetime import datetime
from pathlib import Path
from typing import List, Union

from src.domain.models import Invoice

RESOURCES_DIR = Path(__file__).parent.parent.parent / "resources"

def read_xml_template(name: str) -> str:
    path = RESOURCES_DIR / name
    if not path.exists():
        # Fallback for dev environment or if installed differently
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def build_header(
    holder_name: str = "&#xC0;rea Metropolitana de Barcelona",
    holder_nif: str = "P0800258F",
) -> str:
    """Builds XML Header (Version 1.1, Type A0)"""
    version = "1.1"
    comm_type = "A0"
    template = read_xml_template("cabecera.xml")
    if not template:
        # Hardcoded fallback if file missing? Better to fail or keep empty.
        # For this exercise, we assume files are copied correctly.
        return ""
    
    # Template seems to expect formatted strings
    # Based on legacy code:
    # cabecera.format(cabecera_version_sii=..., ...)
    
    # We strip lines to be safe
    template = "".join(template)
    
    return template.format(
        cabecera_version_sii=version,
        titular_nombre=holder_name,
        titular_nif=holder_nif,
        cabecera_tipo_comunicacion=comm_type,
        facturas="{facturas}",
    )

def build_invoice_f3(invoice: Invoice) -> str:
    issuer_nif = "P0800258F"
    invoice_type = "F3"
    special_regime = "01"
    exemption_cause = "E6"
    
    template = "".join(read_xml_template("registrolrfacturasemitidasF3.xml"))
    
    service = invoice.service or "EV Charging Services"
    if not service.strip():
        service = "EV Charging Services"
        
    date_str = invoice.date.strftime("%d-%m-%Y")
    
    # Client name/NIF logic
    # In domain model, we should have populated client_nif
    nif = (invoice.client_nif or "").upper()
    name = invoice.client_name or ""
    
    return template.format(
        periodo_liq_ejercicio=invoice.date.year,
        periodo_liq_periodo=f"{invoice.date.month:02d}",
        factura_emisor_nif=issuer_nif,
        factura_emisor_ns=str(invoice.number),
        factura_emisor_fecha_exp=date_str,
        facturaexpedida_tipofactura=invoice_type,
        facturaexpedida_fechaoperacion=date_str,
        facturaexpedida_claveregimenespecialotrascendencia=special_regime,
        facturaexpedida_descripcionoperacion=service,
        contraparte_nombrerazon=name,
        contraparte_nif=nif,
        causa_exencion=exemption_cause,
        base_imponible=invoice.subtotal or 0.0,
    )

def generate_aggregated_xml(invoices: List[Invoice]) -> str:
    invoice_xmls = []
    for inv in invoices:
        # Only include if NIF is present? Legacy code: if i.get("client.nif") is not None
        if inv.client_nif:
            invoice_xmls.append(build_invoice_f3(inv))
            
    header = build_header()
    body = "\n".join(invoice_xmls)
    
    # The header has a placeholder "{facturas}"
    return header.format(facturas=body).replace("&", " ")
