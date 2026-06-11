"""
One-off helper to (re)generate valid sample PDFs for data/sample_bundle_001.
Run once:  python make_sample_bundle.py
Replace these with real trade documents whenever you have them.
"""
from pathlib import Path

import fitz  # PyMuPDF

DOCS = {
    "lc.pdf": """IRREVOCABLE DOCUMENTARY CREDIT
Letter of Credit
L/C No: LC-2024-0098
Applicant: Global Imports Ltd, Berlin
Beneficiary: Asia Textiles Co, Shanghai
Amount: USD 50,000.00
Currency: USD
Latest Shipment Date: 30 June 2024
Port of Loading: Shanghai
Port of Discharge: Hamburg
Description of Goods: 1000 units cotton fabric rolls""",

    "invoice.pdf": """COMMERCIAL INVOICE
Invoice No: INV-7741
Beneficiary: Asia Textiles Co, Shanghai
Applicant: Global Imports Ltd, Berlin
Amount: USD 50,000.00
Currency: USD
Description of Goods: 1000 units cotton fabric rolls""",

    "bill_of_lading.pdf": """BILL OF LADING
B/L No: BL-556677
Shipped on board
Port of Loading: Shanghai
Port of Discharge: Hamburg
Description of Goods: 1000 units cotton fabric rolls""",

    "packing_list.pdf": """PACKING LIST
Invoice No: INV-7741
Description of Goods: 1000 units cotton fabric rolls
Net Weight: 1200 kg
Gross Weight: 1300 kg""",

    "certificate_origin.pdf": """CERTIFICATE OF ORIGIN
Country of Origin: China
Beneficiary: Asia Textiles Co, Shanghai
Description of Goods: 1000 units cotton fabric rolls""",
}

out_dir = Path("data/sample_bundle_001")
out_dir.mkdir(parents=True, exist_ok=True)

for name, text in DOCS.items():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 60), text, fontsize=11)
    doc.save(out_dir / name)
    doc.close()

print(f"wrote {len(DOCS)} valid PDFs to {out_dir}")