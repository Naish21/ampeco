import re
import string
import numpy as np
from datetime import datetime, timedelta
from typing import Optional

# --- DNI Constants & Helpers ---
LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"
ISO3166_1_ALFA3_EU = (
    "AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA",
    "DEU", "GRC", "HUN", "ISL", "IRL", "ITA", "LVA", "LIE", "LTU", "LUX",
    "MLT", "NLD", "NOR", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE", "CHE",
)

def check_letra(dni: str) -> bool:
    """Comprueba el digito de control del DNI-NIF-NIE es válido"""
    _dni = dni
    if not dni: return False
    if dni[0].isalpha():
        nie_dict = {"X": "0", "Y": "1", "Z": "2"}
        if dni[0] not in nie_dict: return False
        _dni = nie_dict.get(dni[0]) + dni[1:]
    if len(_dni) != 9:
        return False
    if not _dni[:-1].isdigit(): return False
    return dni[-1].upper() == LETRAS_DNI[int(_dni[:-1]) % 23]

def dni_format_valid(dni: str) -> bool:
    dni_regex = r"^([\dKLMXYZ]\d{7}[A-HJ-NP-TV-Z])$"
    match = re.search(dni_regex, dni.strip().upper())
    return bool(match)

def dni_valid(dni: str) -> bool:
    if not dni:
        return False
    char_split = [" ", "-"]
    dni = dni.strip()
    for _char in char_split:
        dni = "".join(dni.split(_char))
    if not dni_format_valid(dni):
        return False
    return check_letra(dni.upper())

# --- NIF Logic ---
def suma_digitos(numero: int) -> int:
    num = str(numero)
    if len(num) > 1:
        return sum(int(i) for i in num)
    return numero

def resta_diez(numero: int) -> int:
    num = str(numero)[-1]
    if num == "0":
        return 0
    return 10 - int(num)

def get_codigo_control(nif: str) -> int:
    codigo_control = {value: key for key, value in enumerate("JABCDEFGHI")}
    if nif[-1].isdigit():
        return int(nif[-1])
    return codigo_control.get(nif[-1].upper())

def nif_format_valid(nif: str) -> bool:
    nif_regex = r"^([A-HJUV]\d{8}|[P-SNW]\d{7}[A-J])$"
    match = re.search(nif_regex, nif.strip().upper())
    return bool(match)

def nif_valid(nif: str) -> bool:
    if not nif:
        return False
    nif = nif.strip()
    char_split = [" ", "-"]
    for _char in char_split:
        nif = "".join(nif.split(_char))
    if not nif_format_valid(nif):
        return False
    try:
        x = [int(i) for i in nif[1:-1]]
        suma_a = [suma_digitos(i) for i in x[1::2]]
        suma_b = [suma_digitos(i * 2) for i in x[0::2]]
        val = resta_diez(sum(suma_a) + sum(suma_b))
        
        # Check against control code
        # Note: get_codigo_control returns int representation
        return get_codigo_control(nif) == val
    except:
        return False

# --- Main Cleaning Logic ---

def clean_invoice_nif(client_id: Optional[str], client_tax_id: Optional[str]) -> Optional[str]:
    """
    Applies logic to extract a valid NIF from client_id or client_tax_id.
    Logic ported from legacy `nif_factura`.
    """
    regex_dni_nif_nie = r"([\dKLMXYZ]\d{7}[A-HJ-NP-TV-Z]|[A-HJUV]\d{8}|[P-SNW]\d{7}[A-J])$"
    
    final_id = None
    final_tax_id = None
    
    # Process client_id
    if client_id:
        # Regex search
        match1 = re.search(regex_dni_nif_nie, re.sub(r"[^\w]", "", client_id).upper())
        processed_id = match1.groups()[0] if match1 else client_id
        
        # Validate
        if dni_valid(processed_id) or nif_valid(processed_id):
            final_id = processed_id
    
    # Process client_tax_id
    if client_tax_id:
        match2 = re.search(regex_dni_nif_nie, re.sub(r"[^\w]", "", client_tax_id).upper())
        processed_tax_id = match2.groups()[0] if match2 else client_tax_id
        
        if dni_valid(processed_tax_id) or nif_valid(processed_tax_id):
            final_tax_id = processed_tax_id
            
    # Priority to tax_id, then id
    return final_tax_id or final_id
