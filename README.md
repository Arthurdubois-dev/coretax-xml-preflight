> **Enterprise & CI/CD Batch Workflow ($29):** Upgrade to the CoreTax XML Pro Pack ($29) for multi-file folder batching, NPWP-16 / NITKU-22 CSV audit reports, and drop-in GitHub Actions CI blocking. [**Get Pro Batch & CI Pack ($29) &rarr;**](https://gumroad.com/l/gvwfxw)

# coretax-xml-preflight (MIT License)

## 100% Offline / Zero-Data-Upload Privacy Guarantee
- **Zero Network Calls:** Uses strictly Python built-in standard libraries (xml.etree.ElementTree, decimal, re). No socket, urllib, requests, or telemetry code exists anywhere in this tool.
- **100% Air-Gapped Execution:** Your sensitive NPWP, NIK, NITKU, buyer tax IDs, and invoice values never leave your local workstation or CI/CD runner.
- **Open-Source Auditable (MIT License):** Every line of code is inspectable for internal tax compliance and security sign-off.

## What It Validates Locally (PER-12/PJ/2026 & Nov 30, 2026 DJP XML Spec)
- 16-digit Seller/Buyer NPWP16 & NIK formatting (rejecting legacy 15-digit NPWP strings)
- 22-digit NITKU (<SellerIDTKU> / <BuyerIDTKU> = 16-digit NPWP + 6-digit branch code)
- 17-digit NSFP (<SerialNo>) formatting
- Kode Transaksi 04 DPP Nilai Lain math (11/12 * TaxBase = OtherTaxBase, and 12% * OtherTaxBase = VAT) using exact Decimal rounding

## Quick Start
Run in terminal: python coretax_preflight.py samples/broken_coretax_efaktur.xml

## Bulk Batch XML Auto-Repair & ERP Connector Support
Need automated bulk XML conversion (CSV/Excel/ERP export -> valid Coretax DJP XML), multi-branch NITKU mapping, or custom Odoo/ERPNext integration? Contact arthurdubois.work@gmail.com.


