import re
import os
from pathlib import Path
from pdfminer.high_level import extract_text

def get_invoice_receipt_number_from_pdf(pdf_path: Path) -> str:
    """
    Extracts receipt/invoice number from PDF text and generates new filename.
    Based on legacy `get_invoice_receipt_number_frompdf`.
    """
    try:
        text = extract_text(str(pdf_path))
        # Regex from legacy code: r"(?:núm.|rie:|No.)\s(\d{10})"
        regex = r"(?:núm.|rie:|No.)\s(\d{10})"
        matches = re.findall(regex, text)
        
        original_name = pdf_path.name
        # Format: {original_prefix}_{extracted_number}.pdf
        # Legacy assumed original_name had some format splitting by '_'.
        # We will try to preserve the prefix if possible, or just append.
        
        prefix = original_name.split('_')[0] if '_' in original_name else original_name.replace('.pdf', '')
        
        if matches:
            number = matches[0]
            return f"{prefix}_{number}.pdf"
        
        return original_name
    except Exception as e:
        # Logger?
        print(f"Error reading PDF {pdf_path}: {e}")
        return pdf_path.name
