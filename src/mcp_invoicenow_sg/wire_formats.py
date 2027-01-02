"""UBL 2.1 serializer for SGInvoice — PINT-SG / SG Peppol BIS Billing 3.0.

Reuses mcp_einvoicing_core.wire_formats.EN16931UBLSerializer wholesale (both
SG profiles are UBL 2.1, per the package's own compliance reference) and overrides
three SG-specific behaviors confirmed against
`specs/pint-sg/trn-invoice/example/PINT-SG INV example 02 - full valid
invoice 1.xml`:

  - TaxScheme/ID is "GST", not the base serializer's hardcoded "VAT"
    (PartyTaxScheme, TaxCategory, and AllowanceCharge/TaxCategory all use the
    same qualifier in the worked example).
  - SGParty.uen (BT-30/47, omitted from core's EN16931Party — see
    models/invoice.py) is emitted as PartyLegalEntity/CompanyID when present,
    via core's opt-in _get_party_legal_entity_company_id hook (v1.32.0,
    CORE-6) — mirrors mcp_einvoicing_ae.wire_formats.AEUBLSerializer's
    identical override for AEParty.trade_license_number. Previously a
    package-local _build_party override duplicating core's element
    traversal.
  - On a foreign-currency invoice, the SGD totals without and with GST
    (BT-SG-001/002) are written as cac:AdditionalDocumentReference, with
    DocumentTypeCode "sgdtotal-excl-gst" / "sgdtotal-incl-gst" (PINT-SG INV
    example 16). cbc:TaxCurrencyCode and the GST total in SGD (BT-111) come
    from core's serializer; SGInvoice sets the currency code.

BT-SG-003 (cbc:UUID) is no longer built here — it comes from core's own
EN16931Invoice.document_uuid emission (core >=1.25.0), re-declared with a
format constraint on SGInvoice (see models/invoice.py). SG never needs to
touch it separately.

No new XML-building logic is written for anything EN 16931 already covers;
this module only patches the documented divergences.
"""

from __future__ import annotations

from decimal import Decimal

from lxml import etree
from mcp_einvoicing_core.en16931 import EN16931Invoice, EN16931Party
from mcp_einvoicing_core.wire_formats import UBL_NSMAP, EN16931UBLSerializer

from mcp_invoicenow_sg.models.invoice import SGInvoice, SGParty

_CAC = UBL_NSMAP["cac"]
_CBC = UBL_NSMAP["cbc"]


def _q(local: str, ns: str = _CAC) -> str:
    return f"{{{ns}}}{local}"


class SGUBLSerializer(EN16931UBLSerializer):
    """Serialize an SGInvoice to UBL 2.1 XML bytes (PINT-SG / SG BIS 3.0)."""

    def serialize(self, invoice: EN16931Invoice) -> bytes:
        root = self._build_root(invoice)
        # TaxScheme/ID: SG uses "GST" everywhere the base serializer emits
        # "VAT" (PartyTaxScheme, TaxCategory, AllowanceCharge/TaxCategory).
        for tax_scheme in root.iter(_q("TaxScheme")):
            id_el = tax_scheme.find(_q("ID", _CBC))
            if id_el is not None and id_el.text == "VAT":
                id_el.text = "GST"
        if isinstance(invoice, SGInvoice):
            self._add_sgd_totals(root, invoice)
        return self._to_bytes(root)

    @staticmethod
    def _add_sgd_totals(root: etree._Element, invoice: SGInvoice) -> None:
        # UBL sequence: AdditionalDocumentReference comes before ProjectReference
        # (Invoice only) and the supplier party.
        anchor = root.find(_q("ProjectReference"))
        if anchor is None:
            anchor = root.find(_q("AccountingSupplierParty"))
        if anchor is None:
            return
        totals: list[tuple[str, Decimal | None]] = [
            ("sgdtotal-excl-gst", invoice.sgd_total_excl_gst),
            ("sgdtotal-incl-gst", invoice.sgd_total_incl_gst),
        ]
        for type_code, amount in totals:
            if amount is None:
                continue
            reference = etree.Element(_q("AdditionalDocumentReference"))
            for tag, text in (
                ("ID", "SGD"),
                ("DocumentTypeCode", type_code),
                ("DocumentDescription", f"{amount:.2f}"),
            ):
                etree.SubElement(reference, _q(tag, _CBC)).text = text
            anchor.addprevious(reference)

    def _get_party_legal_entity_company_id(
        self, party: EN16931Party
    ) -> tuple[str, str | None] | None:
        """SGParty.uen (BT-30/47), no schemeAgencyID."""
        if isinstance(party, SGParty) and party.uen:
            return (party.uen, None)
        return None
