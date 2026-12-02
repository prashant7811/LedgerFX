"""
Generates 10 realistic invoice PNG images in mock_data/invoices/
covering every multi-currency & validation edge case for interviewer demos.
"""

import os
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = os.path.join(os.path.dirname(__file__), "invoices")
os.makedirs(OUT_DIR, exist_ok=True)


def _get_font(size: int, bold: bool = False):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def render_invoice(filename: str, data: dict) -> None:
    width, height = 900, 1120
    img = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_title = _get_font(28, bold=True)
    f_h2 = _get_font(18, bold=True)
    f_body = _get_font(15, bold=False)
    f_bold = _get_font(15, bold=True)
    f_small = _get_font(13, bold=False)

    # Top accent bar
    draw.rectangle([0, 0, width, 12], fill="#0F172A")
    draw.rectangle([0, 12, width, 16], fill="#0D9488")

    # Header
    draw.text((50, 48), data["vendor_name"], fill="#0F172A", font=f_title)
    draw.text((50, 86), f"Vendor ID: {data['vendor_id']}  |  {data['vendor_address']}", fill="#64748B", font=f_small)
    draw.text((660, 48), "TAX INVOICE", fill="#0D9488", font=f_title)

    draw.line([(50, 125), (850, 125)], fill="#E2E8F0", width=2)

    # Metadata block
    y = 150
    meta_left = [
        ("Invoice Number:", data["invoice_number"]),
        ("Invoice Date:", data["invoice_date"]),
        ("Due Date:", data["due_date"]),
        ("PO Reference:", data["po_number"]),
    ]
    for label, val in meta_left:
        draw.text((50, y), label, fill="#64748B", font=f_body)
        draw.text((210, y), val, fill="#0F172A", font=f_bold)
        y += 28

    # Currency badge on right
    draw.rectangle([580, 150, 850, 225], fill="#F8FAFC", outline="#CBD5E1", width=1)
    draw.text((600, 162), "INVOICE CURRENCY", fill="#64748B", font=f_small)
    draw.text((600, 185), data["currency_label"], fill="#0F172A", font=f_h2)

    # Bill To
    y = 290
    draw.text((50, y), "BILL TO:", fill="#64748B", font=f_small)
    draw.text((50, y + 20), "LedgerFX Enterprise Procurement", fill="#0F172A", font=f_bold)
    draw.text((50, y + 42), "Accounts Payable Department", fill="#475569", font=f_body)

    # Line items table header
    y = 385
    draw.rectangle([50, y, 850, y + 38], fill="#0F172A")
    draw.text((65, y + 10), "#", fill="#FFFFFF", font=f_bold)
    draw.text((105, y + 10), "DESCRIPTION", fill="#FFFFFF", font=f_bold)
    draw.text((480, y + 10), "QTY", fill="#FFFFFF", font=f_bold)
    draw.text((570, y + 10), "UNIT PRICE", fill="#FFFFFF", font=f_bold)
    draw.text((720, y + 10), "TOTAL", fill="#FFFFFF", font=f_bold)

    # Line items
    y += 50
    for item in data["items"]:
        draw.text((65, y), str(item["line"]), fill="#475569", font=f_body)
        draw.text((105, y), item["desc"], fill="#0F172A", font=f_body)
        draw.text((480, y), str(item["qty"]), fill="#0F172A", font=f_body)
        draw.text((570, y), item["unit_price"], fill="#0F172A", font=f_body)
        draw.text((720, y), item["total"], fill="#0F172A", font=f_bold)
        y += 34
        draw.line([(50, y), (850, y)], fill="#F1F5F9", width=1)
        y += 14

    # Totals box
    y = max(y + 30, 620)
    draw.rectangle([490, y, 850, y + 175], fill="#F8FAFC", outline="#E2E8F0", width=1)
    ty = y + 20
    draw.text((515, ty), "Subtotal:", fill="#64748B", font=f_body)
    draw.text((700, ty), data["subtotal"], fill="#0F172A", font=f_bold)
    ty += 32
    draw.text((515, ty), data.get("tax_label", "Tax / GST:"), fill="#64748B", font=f_body)
    draw.text((700, ty), data["tax"], fill="#0F172A", font=f_bold)
    ty += 36
    draw.line([(510, ty), (830, ty)], fill="#CBD5E1", width=1)
    ty += 16
    draw.text((515, ty), "GRAND TOTAL:", fill="#0F172A", font=f_h2)
    draw.text((690, ty), data["total"], fill="#0D9488", font=f_h2)

    # Edge-case note footer (helpful during demo)
    draw.line([(50, 990), (850, 990)], fill="#E2E8F0", width=1)
    draw.text((50, 1010), f"Scenario: {data['notes']}", fill="#64748B", font=f_small)

    out_path = os.path.join(OUT_DIR, filename)
    img.save(out_path)
    print(f"Generated {out_path}")


INVOICES = [
    (
        "01_same_currency_usd_exact.png",
        {
            "vendor_name": "Northstar Cloud Inc.",
            "vendor_id": "VEND-US-01",
            "vendor_address": "Seattle, WA, USA",
            "invoice_number": "INV-US-1001",
            "invoice_date": "2026-11-20",
            "due_date": "2026-12-20",
            "po_number": "PO-DEMO-USD-001",
            "currency_label": "USD (US Dollar)",
            "items": [
                {"line": 1, "desc": "Managed Kubernetes Cluster", "qty": "1", "unit_price": "USD 900.00", "total": "USD 900.00"}
            ],
            "subtotal": "USD 900.00",
            "tax_label": "Sales Tax (11.11%):",
            "tax": "USD 100.00",
            "total": "USD 1,000.00",
            "notes": "Same-currency exact match (USD -> USD, no conversion)",
        },
    ),
    (
        "02_cross_currency_eur_to_usd.png",
        {
            "vendor_name": "EuroTech GmbH",
            "vendor_id": "VEND-EU-02",
            "vendor_address": "Munich, Germany",
            "invoice_number": "INV-EU-2001",
            "invoice_date": "2026-11-20",
            "due_date": "2026-12-20",
            "po_number": "PO-DEMO-USD-002",
            "currency_label": "EUR (Euro)",
            "items": [
                {"line": 1, "desc": "Precision Industrial Sensor", "qty": "10", "unit_price": "EUR 92.00", "total": "EUR 920.00"}
            ],
            "subtotal": "EUR 920.00",
            "tax_label": "VAT (0%):",
            "tax": "EUR 0.00",
            "total": "EUR 920.00",
            "notes": "Cross-currency EUR invoice vs USD PO (deterministic FX conversion)",
        },
    ),
    (
        "03_within_tolerance_no_auto_approve.png",
        {
            "vendor_name": "Apex SaaS Systems",
            "vendor_id": "VEND-US-04",
            "vendor_address": "Austin, TX, USA",
            "invoice_number": "INV-US-4001",
            "invoice_date": "2026-11-21",
            "due_date": "2026-12-21",
            "po_number": "PO-DEMO-USD-004",
            "currency_label": "USD (US Dollar)",
            "items": [
                {"line": 1, "desc": "Annual Enterprise License (+1.5% fee)", "qty": "1", "unit_price": "USD 1,015.00", "total": "USD 1,015.00"}
            ],
            "subtotal": "USD 1,015.00",
            "tax_label": "Tax (0%):",
            "tax": "USD 0.00",
            "total": "USD 1,015.00",
            "notes": "Within 2% tolerance (+1.5%) -> must go to NEEDS_REVIEW (no auto-approve)",
        },
    ),
    (
        "04_exceeds_po_balance_inr.png",
        {
            "vendor_name": "Bharati Office Supplies Pvt Ltd",
            "vendor_id": "VEND-IN-05",
            "vendor_address": "Bengaluru, India (GSTIN: 29AAACB1234F1Z5)",
            "invoice_number": "INV-IN-5001",
            "invoice_date": "2026-11-22",
            "due_date": "2026-12-22",
            "po_number": "PO-DEMO-INR-005",
            "currency_label": "INR (Indian Rupee)",
            "items": [
                {"line": 1, "desc": "Ergonomic Workstations (Over-billed)", "qty": "6", "unit_price": "INR 9,180.79", "total": "INR 55,084.75"}
            ],
            "subtotal": "INR 55,084.75",
            "tax_label": "GST (18%):",
            "tax": "INR 9,915.25",
            "total": "INR 65,000.00",
            "notes": "Exceeds PO balance (INR 65,000 vs PO INR 50,000) -> FAIL_EXCEEDS_PO_BALANCE",
        },
    ),
    (
        "05_zero_decimal_jpy.png",
        {
            "vendor_name": "Tokyo Robotics KK",
            "vendor_id": "VEND-JP-06",
            "vendor_address": "Minato-ku, Tokyo, Japan",
            "invoice_number": "INV-JP-6001",
            "invoice_date": "2026-11-22",
            "due_date": "2026-12-22",
            "po_number": "PO-DEMO-JPY-006",
            "currency_label": "JPY (Japanese Yen)",
            "items": [
                {"line": 1, "desc": "Servo Actuator Module", "qty": "3", "unit_price": "JPY 50,000", "total": "JPY 150,000"}
            ],
            "subtotal": "JPY 150,000",
            "tax_label": "Consumption Tax (0%):",
            "tax": "JPY 0",
            "total": "JPY 150,000",
            "notes": "Zero-decimal ISO 4217 currency precision (JPY has 0 decimals)",
        },
    ),
    (
        "06_three_decimal_bhd.png",
        {
            "vendor_name": "Gulf Engineering WLL",
            "vendor_id": "VEND-BH-07",
            "vendor_address": "Manama, Kingdom of Bahrain",
            "invoice_number": "INV-BH-7001",
            "invoice_date": "2026-11-23",
            "due_date": "2026-12-23",
            "po_number": "PO-DEMO-BHD-007",
            "currency_label": "BHD (Bahraini Dinar)",
            "items": [
                {"line": 1, "desc": "Calibration & Telemetry Service", "qty": "2", "unit_price": "BHD 250.000", "total": "BHD 500.000"}
            ],
            "subtotal": "BHD 500.000",
            "tax_label": "VAT (0%):",
            "tax": "BHD 0.000",
            "total": "BHD 500.000",
            "notes": "Three-decimal ISO 4217 currency precision (BHD has 3 decimals)",
        },
    ),
    (
        "07_gst_tax_preservation_inr_to_usd.png",
        {
            "vendor_name": "Deccan Tech Services Pvt Ltd",
            "vendor_id": "VEND-IN-09",
            "vendor_address": "Hyderabad, India (GSTIN: 36AAACD9999K1Z2)",
            "invoice_number": "INV-IN-9001",
            "invoice_date": "2026-11-23",
            "due_date": "2026-12-23",
            "po_number": "PO-DEMO-USD-002",
            "currency_label": "INR (Indian Rupee)",
            "items": [
                {"line": 1, "desc": "Sensor Firmware Integration (HSN 998314)", "qty": "1", "unit_price": "INR 70,338.98", "total": "INR 70,338.98"}
            ],
            "subtotal": "INR 70,338.98",
            "tax_label": "IGST (18%):",
            "tax": "INR 12,661.02",
            "total": "INR 83,000.00",
            "notes": "INR GST invoice vs USD PO -> original GST retained, totals converted to USD",
        },
    ),
    (
        "08_missing_currency_ambiguous.png",
        {
            "vendor_name": "Ambiguous Global Traders",
            "vendor_id": "VEND-AMB-10",
            "vendor_address": "Freeport Zone",
            "invoice_number": "INV-AMB-8001",
            "invoice_date": "2026-11-24",
            "due_date": "2026-12-24",
            "po_number": "PO-DEMO-USD-001",
            "currency_label": "UNSPECIFIED",
            "items": [
                {"line": 1, "desc": "Hardware Components", "qty": "4", "unit_price": "250.00", "total": "1,000.00"}
            ],
            "subtotal": "1,000.00",
            "tax_label": "Tax:",
            "tax": "0.00",
            "total": "1,000.00",
            "notes": "No currency symbol/ISO code -> must NOT default to INR/USD -> NEEDS_REVIEW",
        },
    ),
    (
        "09_po_not_found.png",
        {
            "vendor_name": "Unknown PO Vendor LLC",
            "vendor_id": "VEND-UNK-11",
            "vendor_address": "London, UK",
            "invoice_number": "INV-UK-9002",
            "invoice_date": "2026-11-24",
            "due_date": "2026-12-24",
            "po_number": "PO-NONEXISTENT-999",
            "currency_label": "GBP (British Pound)",
            "items": [
                {"line": 1, "desc": "Advisory Services", "qty": "1", "unit_price": "GBP 450.00", "total": "GBP 450.00"}
            ],
            "subtotal": "GBP 450.00",
            "tax_label": "VAT (0%):",
            "tax": "GBP 0.00",
            "total": "GBP 450.00",
            "notes": "References non-existent PO -> FAIL_PO_NOT_FOUND -> NEEDS_REVIEW",
        },
    ),
    (
        "10_invalid_currency_xyz.png",
        {
            "vendor_name": "Mock Fantasy Corp",
            "vendor_id": "VEND-XYZ-12",
            "vendor_address": "Zurich, Switzerland",
            "invoice_number": "INV-XYZ-1010",
            "invoice_date": "2026-11-25",
            "due_date": "2026-12-25",
            "po_number": "PO-DEMO-USD-008",
            "currency_label": "XYZ (Unsupported Code)",
            "items": [
                {"line": 1, "desc": "Experimental Hardware", "qty": "1", "unit_price": "XYZ 500.00", "total": "XYZ 500.00"}
            ],
            "subtotal": "XYZ 500.00",
            "tax_label": "Tax:",
            "tax": "XYZ 0.00",
            "total": "XYZ 500.00",
            "notes": "Unavailable FX rate (XYZ -> USD) -> must NOT guess rate -> NEEDS_REVIEW",
        },
    ),
]


if __name__ == "__main__":
    for fname, payload in INVOICES:
        render_invoice(fname, payload)
    print(f"\nDone! Generated {len(INVOICES)} mock invoices in {OUT_DIR}")
