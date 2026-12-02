# Interviewer Demo Guide — Multi-Currency Invoice Processor

This folder contains a complete set of **Purchase Orders** and **10 edge-case Invoice images** ready to demo all 12 core requirements and 6 validation rules.

## Step 1: Import the Mock Purchase Orders

1. Open **Purchase Orders** (`http://localhost:3000/purchase-orders`).
2. Click **Import JSON Array**.
3. Select `mock_data/purchase_orders.json`.
4. All 8 POs (`USD`, `EUR`, `GBP`, `INR`, `JPY`, `BHD`) are created in one click.

## Step 2: Upload All 10 Invoices at Once (Folder Batch)

1. Open **Process Invoice** (`http://localhost:3000/upload`).
2. Click **Select Folder** and choose `mock_data/invoices/`.
3. Leave the PO field blank (auto-detected from each invoice).
4. Click **Process Batch** — all 10 invoices run concurrently.

## Step 3: Edge Cases Covered

| # | File | Edge Case Demonstrated | Expected Outcome |
|---|---|---|---|
| 1 | `01_same_currency_usd_exact.png` | Same currency (`USD` → `USD`), no FX conversion | `MATCHED` |
| 2 | `02_cross_currency_eur_to_usd.png` | Cross-currency (`EUR` → `USD`) via live FX provider & invoice-date policy | Converted to `USD`, original `EUR 920.00` preserved |
| 3 | `03_within_tolerance_no_auto_approve.png` | `+1.5%` discrepancy (within `2%` tolerance) | `NEEDS_REVIEW` (proves no auto-approve on tolerance alone) |
| 4 | `04_exceeds_po_balance_inr.png` | `INR 65,000` vs PO balance `INR 50,000` | `NEEDS_REVIEW` (`FAIL_EXCEEDS_PO_BALANCE`) |
| 5 | `05_zero_decimal_jpy.png` | Zero-decimal ISO 4217 currency (`JPY 150,000`, 0 decimals) | `MATCHED` with `0` decimal precision |
| 6 | `06_three_decimal_bhd.png` | Three-decimal ISO 4217 currency (`BHD 500.000`, 3 decimals) | `MATCHED` with `3` decimal precision |
| 7 | `07_gst_tax_preservation_inr_to_usd.png` | Indian GST (`18% IGST`) invoice vs `USD` PO | Original `INR` + `18% GST` preserved; converted totals in `USD` |
| 8 | `08_missing_currency_ambiguous.png` | Missing/unspecified currency on invoice | `NEEDS_REVIEW` (never defaults to `INR` or `USD`) |
| 9 | `09_po_not_found.png` | References `PO-NONEXISTENT-999` | `NEEDS_REVIEW` (`FAIL_PO_NOT_FOUND`) |
| 10 | `10_invalid_currency_xyz.png` | Unavailable FX rate (`XYZ` → `USD`) | `NEEDS_REVIEW` (never guesses a rate) |
