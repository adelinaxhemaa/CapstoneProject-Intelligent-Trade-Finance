from __future__ import annotations

import json
import shutil
from copy import deepcopy
from pathlib import Path

import yaml
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
BUNDLES = ROOT / "bundles"

DOC_TITLES = {
    "lc.pdf": ("letter_of_credit", "IRREVOCABLE DOCUMENTARY CREDIT"),
    "invoice.pdf": ("commercial_invoice", "COMMERCIAL INVOICE"),
    "bl.pdf": ("bill_of_lading", "BILL OF LADING"),
    "packing_list.pdf": ("packing_list", "PACKING LIST"),
    "coo.pdf": ("certificate_of_origin", "CERTIFICATE OF ORIGIN"),
}

LABELS = {
    "lc.pdf": [
        ("Documentary Credit Number", "lc_number"),
        ("Date of Issue", "issue_date"),
        ("Date of Expiry", "expiry_date"),
        ("Place of Expiry", "expiry_place"),
        ("Applicant", "applicant"),
        ("Beneficiary", "beneficiary"),
        ("Currency", "currency"),
        ("Credit Amount", "amount"),
        ("Percentage Credit Amount Tolerance", "tolerance_pct"),
        ("Latest Date of Shipment", "latest_shipment_date"),
        ("Period for Presentation", "presentation_period_days"),
        ("Partial Shipments", "partial_shipment"),
        ("Transhipment", "transhipment"),
        ("Port of Loading", "port_of_loading"),
        ("Port of Discharge", "port_of_discharge"),
        ("Description of Goods", "goods_description"),
        ("Incoterms", "incoterms"),
    ],
    "invoice.pdf": [
        ("Invoice Number", "invoice_number"),
        ("Invoice Date", "invoice_date"),
        ("Seller", "beneficiary"),
        ("Buyer", "applicant"),
        ("Currency", "currency"),
        ("Total Amount", "amount"),
        ("Description of Goods", "goods_description"),
        ("Quantity", "quantity"),
        ("Unit Price", "unit_price"),
    ],
    "bl.pdf": [
        ("B/L Number", "bl_number"),
        ("Shipped on Board Date", "onboard_date"),
        ("Shipper", "shipper"),
        ("Consignee", "consignee"),
        ("Vessel", "vessel"),
        ("Flag State", "flag_state"),
        ("Port of Loading", "port_of_loading"),
        ("Port of Discharge", "port_of_discharge"),
        ("Description of Goods", "goods_description"),
        ("Quantity", "quantity"),
        ("Partial Shipment", "partial_shipment_indicator"),
        ("Transhipment", "transhipment_indicator"),
    ],
    "packing_list.pdf": [
        ("Packing List Number", "pl_number"),
        ("Total Packages", "total_packages"),
        ("Quantity", "quantity"),
        ("Description of Goods", "goods_description"),
        ("Gross Weight", "gross_weight"),
        ("Net Weight", "net_weight"),
    ],
    "coo.pdf": [
        ("Certificate Number", "coo_number"),
        ("Country of Origin", "origin_country"),
        ("Exporter", "exporter"),
        ("Consignee", "consignee"),
        ("Description of Goods", "goods_description"),
    ],
}


def base_data() -> dict[str, dict]:
    return {
        "lc.pdf": {
            "lc_number": "LC-2024-100001",
            "issue_date": "2024-05-01",
            "expiry_date": "2024-07-15",
            "expiry_place": "AT COUNTERS OF ISSUING BANK",
            "applicant": "Apex Imports Inc",
            "beneficiary": "Globex Trading Company Limited",
            "currency": "USD",
            "amount": "100,000.00",
            "tolerance_pct": "0",
            "latest_shipment_date": "2024-06-20",
            "presentation_period_days": "21",
            "partial_shipment": "PROHIBITED",
            "transhipment": "PROHIBITED",
            "port_of_loading": "Rotterdam",
            "port_of_discharge": "New York",
            "goods_description": "500 units stainless steel pumps model SP-200",
            "incoterms": "CIF New York",
        },
        "invoice.pdf": {
            "invoice_number": "INV-7781",
            "invoice_date": "2024-06-05",
            "beneficiary": "Globex Trading Company Limited",
            "applicant": "Apex Imports Inc",
            "currency": "USD",
            "amount": "100,000.00",
            "goods_description": "500 units stainless steel pumps model SP-200",
            "quantity": "500",
            "unit_price": "200.00",
        },
        "bl.pdf": {
            "bl_number": "BL-55231",
            "onboard_date": "2024-06-10",
            "shipper": "Globex Trading Company Limited",
            "consignee": "Apex Imports Inc",
            "vessel": "MV Blue Marlin",
            "flag_state": "Netherlands",
            "port_of_loading": "Rotterdam",
            "port_of_discharge": "New York",
            "goods_description": "500 units stainless steel pumps model SP-200",
            "quantity": "500",
            "partial_shipment_indicator": "NO",
            "transhipment_indicator": "NO",
        },
        "packing_list.pdf": {
            "pl_number": "PL-9911",
            "total_packages": "50",
            "quantity": "500",
            "goods_description": "500 units stainless steel pumps model SP-200",
            "gross_weight": "12000 KG",
            "net_weight": "11000 KG",
        },
        "coo.pdf": {
            "coo_number": "CO-3321",
            "origin_country": "Netherlands",
            "exporter": "Globex Trading Company Limited",
            "consignee": "Apex Imports Inc",
            "goods_description": "500 units stainless steel pumps model SP-200",
        },
    }


def draw_pdf(path: Path, doc_file: str, data: dict) -> None:
    _, title = DOC_TITLES[doc_file]
    c = canvas.Canvas(str(path), pagesize=letter)
    width, height = letter
    y = height - 60
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, title)
    y -= 14
    c.setFont("Helvetica", 8)
    c.drawString(50, y, "DEMONSTRATION DOCUMENT - SYNTHETIC DATA - NOT A NEGOTIABLE INSTRUMENT")
    y -= 28
    c.setFont("Helvetica", 9)
    for label, field in LABELS[doc_file]:
        if field not in data:
            continue
        line = f"{label}: {data[field]}"
        c.drawString(50, y, line)
        y -= 18
        if y < 60:
            c.showPage()
            c.setFont("Helvetica", 9)
            y = height - 60
    c.showPage()
    c.save()


def build_bundles() -> list[dict]:
    bundles = []

    clean = base_data()
    bundles.append(
        {
            "bundle_id": "01_clean_compliant",
            "scenario": "Clean presentation with all documents compliant - honour payment.",
            "expected_decision": "HONOUR",
            "presentation_date": "2024-06-25",
            "data": clean,
        }
    )

    bl_expiry = deepcopy(clean)
    bl_expiry["lc.pdf"]["expiry_date"] = "2024-06-08"
    bundles.append(
        {
            "bundle_id": "02_bl_after_expiry",
            "scenario": "Bill of lading on-board date after L/C expiry - major discrepancy raised.",
            "expected_decision": "REFUSE",
            "presentation_date": "2024-06-12",
            "data": bl_expiry,
        }
    )

    over_tol = deepcopy(clean)
    over_tol["invoice.pdf"]["amount"] = "100,300.00"
    over_tol["invoice.pdf"]["unit_price"] = "200.60"
    bundles.append(
        {
            "bundle_id": "03_amount_over_tolerance",
            "scenario": "Invoice amount exceeds L/C value by 0.3% - tolerance check triggered.",
            "expected_decision": "REFUSE",
            "presentation_date": "2024-06-25",
            "data": over_tol,
        }
    )

    partial = deepcopy(clean)
    partial["bl.pdf"]["partial_shipment_indicator"] = "YES"
    bundles.append(
        {
            "bundle_id": "04_partial_shipment_prohibited",
            "scenario": "Partial shipment presented but L/C prohibits partial shipments.",
            "expected_decision": "REFUSE",
            "presentation_date": "2024-06-25",
            "data": partial,
        }
    )

    name_var = deepcopy(clean)
    name_var["invoice.pdf"]["beneficiary"] = "Globex Trading Co Limited"
    bundles.append(
        {
            "bundle_id": "05_beneficiary_name_variation",
            "scenario": "Beneficiary name slight variation from L/C - fuzzy match needed.",
            "expected_decision": "REVIEW",
            "presentation_date": "2024-06-25",
            "data": name_var,
        }
    )

    vessel_flag = deepcopy(clean)
    vessel_flag["bl.pdf"]["flag_state"] = "North Korea"
    vessel_flag["bl.pdf"]["vessel"] = "MV Northern Star"
    bundles.append(
        {
            "bundle_id": "06_sanctions_vessel_flag",
            "scenario": "Sanctions hit on vessel flag state - immediate processing freeze.",
            "expected_decision": "FREEZE",
            "presentation_date": "2024-06-25",
            "jurisdictions": ["KP"],
            "data": vessel_flag,
        }
    )

    late = deepcopy(clean)
    bundles.append(
        {
            "bundle_id": "07_late_presentation",
            "scenario": "Late presentation (21-day rule breach) - issue refusal advice.",
            "expected_decision": "REFUSE",
            "presentation_date": "2024-07-05",
            "data": late,
        }
    )

    low_ocr = deepcopy(clean)
    bundles.append(
        {
            "bundle_id": "08_low_ocr_confidence",
            "scenario": "Low OCR confidence on invoice amount field - manual review route.",
            "expected_decision": "REVIEW",
            "presentation_date": "2024-06-25",
            "quality_flags": {"invoice.pdf": {"fields": ["amount"], "confidence": 0.55}},
            "data": low_ocr,
        }
    )

    sight = base_data()
    sight["lc.pdf"].update(
        {
            "lc_number": "LC-2024-200044",
            "issue_date": "2024-05-10",
            "expiry_date": "2024-08-01",
            "applicant": "Meridian Procurement LLC",
            "beneficiary": "Hanseatic Exports GmbH",
            "currency": "EUR",
            "amount": "75,000.00",
            "latest_shipment_date": "2024-07-01",
            "port_of_loading": "Hamburg",
            "port_of_discharge": "Felixstowe",
            "goods_description": "200 units industrial gearboxes type GX-9",
        }
    )
    sight["invoice.pdf"].update(
        {
            "invoice_number": "INV-3320",
            "invoice_date": "2024-06-18",
            "beneficiary": "Hanseatic Exports GmbH",
            "applicant": "Meridian Procurement LLC",
            "currency": "EUR",
            "amount": "75,000.00",
            "goods_description": "200 units industrial gearboxes type GX-9",
            "quantity": "200",
            "unit_price": "375.00",
        }
    )
    sight["bl.pdf"].update(
        {
            "bl_number": "BL-77810",
            "onboard_date": "2024-06-22",
            "shipper": "Hanseatic Exports GmbH",
            "consignee": "Meridian Procurement LLC",
            "vessel": "MV Hamburg Express",
            "flag_state": "Germany",
            "port_of_loading": "Hamburg",
            "port_of_discharge": "Felixstowe",
            "goods_description": "200 units industrial gearboxes type GX-9",
            "quantity": "200",
        }
    )
    sight["packing_list.pdf"].update(
        {
            "pl_number": "PL-4400",
            "total_packages": "20",
            "quantity": "200",
            "goods_description": "200 units industrial gearboxes type GX-9",
            "gross_weight": "8000 KG",
            "net_weight": "7400 KG",
        }
    )
    sight["coo.pdf"].update(
        {
            "coo_number": "CO-8842",
            "origin_country": "Germany",
            "exporter": "Hanseatic Exports GmbH",
            "consignee": "Meridian Procurement LLC",
            "goods_description": "200 units industrial gearboxes type GX-9",
        }
    )
    bundles.append(
        {
            "bundle_id": "09_clean_sight_lc",
            "scenario": "Clean sight L/C with all documents in order and within validity.",
            "expected_decision": "HONOUR",
            "presentation_date": "2024-07-05",
            "data": sight,
        }
    )

    return bundles


def write_bundle(spec: dict) -> None:
    target = BUNDLES / spec["bundle_id"]
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

    data = spec["data"]
    order = ["lc.pdf", "invoice.pdf", "bl.pdf", "packing_list.pdf", "coo.pdf"]
    documents = []
    for doc_file in order:
        doc_type, _ = DOC_TITLES[doc_file]
        draw_pdf(target / doc_file, doc_file, data[doc_file])
        documents.append({"type": doc_type, "file": doc_file})

    manifest = {
        "bundle_id": spec["bundle_id"],
        "scenario": spec["scenario"],
        "icc_ruleset": "UCP 600",
        "expected_decision": spec["expected_decision"],
        "presentation_date": spec["presentation_date"],
        "documents": documents,
    }
    if "jurisdictions" in spec:
        manifest["jurisdictions"] = spec["jurisdictions"]
    if "quality_flags" in spec:
        manifest["quality_flags"] = spec["quality_flags"]

    with open(target / "manifest.yaml", "w", encoding="utf-8") as handle:
        yaml.safe_dump(manifest, handle, sort_keys=False, allow_unicode=True)

    with open(target / "synthetic.json", "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)


def main() -> None:
    BUNDLES.mkdir(parents=True, exist_ok=True)
    specs = build_bundles()
    for spec in specs:
        write_bundle(spec)
    print(f"Generated {len(specs)} trade bundles in {BUNDLES}")


if __name__ == "__main__":
    main()
