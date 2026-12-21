import sys
import os
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone

CHECKOUT_URL = "https://github.com/Arthurdubois-dev/coretax-xml-preflight"
PARTNER_CONTACT = "arthurdubois.work@gmail.com"

def local_name(tag):
    return tag.split("}", 1)[1] if "}" in tag else tag

def check_16_digit_id(val):
    clean = re.sub(r"\s+", "", str(val or ""))
    if not clean.isdigit():
        return False, "Contains non-numeric characters"
    if len(clean) == 15:
        return False, "Legacy 15-digit NPWP detected (Coretax DJP PER-12/PJ/2026 requires 16-digit NPWP/NIK)"
    if len(clean) != 16:
        return False, f"Invalid length ({len(clean)} digits; expected 16-digit NPWP16 or NIK)"
    return True, "Valid 16-digit NPWP/NIK"

def check_22_digit_nitku(val):
    clean = re.sub(r"\s+", "", str(val or ""))
    if not clean:
        return False, "Missing 22-digit NITKU (Nomor Identitas Tempat Kegiatan Usaha)"
    if not clean.isdigit() or len(clean) != 22:
        return False, f"Invalid NITKU length ({len(clean)} digits; expected 16-digit NPWP + 6-digit branch code = 22 digits)"
    return True, "Valid 22-digit NITKU"

def check_nsfp(val):
    clean = re.sub(r"[\s.\-]", "", str(val or ""))
    if not clean:
        return True, "Empty (auto-assigned by Coretax DJP upon upload)"
    if not clean.isdigit() or len(clean) != 17:
        return False, f"Invalid NSFP length ({len(clean)} digits; Coretax DJP requires 17-digit format e.g. 04002600000000001)"
    return True, "Valid 17-digit NSFP"

def audit_coretax_xml(filepath):
    with open(filepath, "r", encoding="utf-8-sig") as f:
        raw_xml = f.read()

    blockers = []
    warnings = []

    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as e:
        print(f"[FATAL] Malformed XML syntax: {e}")
        sys.exit(1)

    seller_tin = ""
    invoices = []

    for elem in root.iter():
        lname = local_name(elem.tag)
        if lname == "TIN" and not seller_tin and elem.text:
            seller_tin = elem.text.strip()
        elif lname == "TaxInvoice":
            invoices.append(elem)

    if not invoices and local_name(root.tag) == "TaxInvoice":
        invoices = [root]

    if seller_tin:
        ok_s, msg_s = check_16_digit_id(seller_tin)
        if not ok_s:
            blockers.append(f"Header Seller TIN '{seller_tin}': {msg_s}.")
    else:
        warnings.append("No root-level <TIN> found (verify whether single <TaxInvoice> or <TaxInvoiceBulk> wrapper is used).")

    if not invoices:
        blockers.append("No <TaxInvoice> elements found in XML payload.")

    for idx, inv in enumerate(invoices, 1):
        fields = {}
        goods = []
        for child in inv.iter():
            cl = local_name(child.tag)
            if cl in ("TaxInvoiceDate", "TaxInvoiceOpt", "TrxCode", "AddInfo", "CustomDoc", "RefDesc", "FacilityStamp", "SellerIDTKU", "BuyerTin", "BuyerDocument", "BuyerCountry", "BuyerDocumentNumber", "BuyerName", "BuyerAdress", "BuyerEmail", "BuyerIDTKU", "SerialNo"):
                fields[cl] = (child.text or "").strip()
            elif cl == "GoodService":
                g_item = {}
                for gc in child:
                    g_item[local_name(gc.tag)] = (gc.text or "").strip()
                goods.append(g_item)

        trx = fields.get("TrxCode", "")
        if not trx or len(trx) != 2 or not trx.isdigit():
            blockers.append(f"Invoice #{idx}: Invalid <TrxCode> '{trx}' (expected 2-digit DJP code e.g. 01, 04, 07, 08).")

        ok_stku, msg_stku = check_22_digit_nitku(fields.get("SellerIDTKU", ""))
        if not ok_stku:
            blockers.append(f"Invoice #{idx} <SellerIDTKU>: {msg_stku}.")

        b_doc = fields.get("BuyerDocument", "TIN")
        b_tin = fields.get("BuyerTin", "")
        if b_doc == "TIN" or b_tin:
            ok_btin, msg_btin = check_16_digit_id(b_tin)
            if not ok_btin:
                blockers.append(f"Invoice #{idx} <BuyerTin> '{b_tin}': {msg_btin}.")

        ok_btku, msg_btku = check_22_digit_nitku(fields.get("BuyerIDTKU", ""))
        if not ok_btku:
            blockers.append(f"Invoice #{idx} <BuyerIDTKU>: {msg_btku}.")

        ok_nsfp, msg_nsfp = check_nsfp(fields.get("SerialNo", ""))
        if not ok_nsfp:
            blockers.append(f"Invoice #{idx} <SerialNo>: {msg_nsfp}.")

        for g_idx, g in enumerate(goods, 1):
            try:
                tax_base = Decimal(g.get("TaxBase", "0") or "0")
                other_tax_base = Decimal(g.get("OtherTaxBase", "0") or "0")
                vat_rate = Decimal(g.get("VATRate", "12") or "12")
                vat_val = Decimal(g.get("VAT", "0") or "0")

                if trx == "04":
                    expected_dpp_nilai_lain = (tax_base * Decimal("11") / Decimal("12")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if abs(other_tax_base - expected_dpp_nilai_lain) > Decimal("1.00"):
                        blockers.append(
                            f"Invoice #{idx} Line #{g_idx} (Kode 04 DPP Nilai Lain): <OtherTaxBase> is {other_tax_base}, "
                            f"expected 11/12 * {tax_base} = {expected_dpp_nilai_lain} (PER-12/PJ/2026 rounding rule)."
                        )
                    expected_vat = (other_tax_base * Decimal("0.12")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if abs(vat_val - expected_vat) > Decimal("1.00"):
                        blockers.append(
                            f"Invoice #{idx} Line #{g_idx} (Kode 04 VAT 12%): <VAT> is {vat_val}, "
                            f"expected 12% * OtherTaxBase ({other_tax_base}) = {expected_vat}."
                        )
                elif trx == "01":
                    expected_vat = (tax_base * (vat_rate / Decimal("100"))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if abs(vat_val - expected_vat) > Decimal("1.00"):
                        blockers.append(
                            f"Invoice #{idx} Line #{g_idx} (Kode 01): <VAT> is {vat_val}, expected {expected_vat}."
                        )
            except Exception as e:
                blockers.append(f"Invoice #{idx} Line #{g_idx}: Numeric parse error in TaxBase/OtherTaxBase/VAT ({e}).")

    print("=" * 74)
    print(f"CORETAX DJP XML PRE-FLIGHT REPORT (100% OFFLINE) | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"File: {os.path.basename(filepath)} | Invoices Checked: {len(invoices)}")
    print("=" * 74)

    if not blockers and not warnings:
        print("[PASS] Zero Coretax DJP XML schema, NPWP16/NITKU, or DPP Nilai Lain blockers detected.")
    else:
        for b in blockers:
            print(f"[BLOCKER] {b}")
        for w in warnings:
            print(f"[NOTICE]  {w}")

    print("-" * 74)
    if blockers:
        print("BATCH XML AUTO-REPAIR & ERP LOCALIZATION CONNECTOR (ODOO / ERPNEXT / SAP):")
        print(f"-> Auto-pad NPWP16/NITKU, recalculate 11/12 DPP Nilai Lain & validate bulk XML:")
        print(f"   {CHECKOUT_URL}")
        print(f"-> Konsultan Pajak / ERP Integrator Partner Channel (>100 faktur): {PARTNER_CONTACT}")
    print("=" * 74)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python coretax_preflight.py <efaktur_coretax.xml>")
        sys.exit(1)
    audit_coretax_xml(sys.argv[1])

