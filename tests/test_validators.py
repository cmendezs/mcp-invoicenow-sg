"""Tests for SGDocumentValidator / IRAS C5 Schematron wiring."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcp_invoicenow_sg.models import SGInvoice
from mcp_invoicenow_sg.validators.schematron import (
    SUPPORTED_SG_RULESETS,
    SGDocumentValidator,
    UnsupportedSgRulesetError,
    get_sg_validator,
)
from mcp_invoicenow_sg.wire_formats import SGUBLSerializer

_SAMPLE_INVOICE = (
    Path(__file__).parent.parent
    / "specs"
    / "pint-sg"
    / "trn-invoice"
    / "example"
    / "PINT-SG INV example 02 - full valid invoice 1.xml"
)


def test_all_bundled_rulesets_resolve() -> None:
    """Every SUPPORTED_SG_RULESETS entry resolves, including en16931_base.

    The core artifact loads fine even though SGDocumentValidator does not
    call it — see validators/schematron.py's module docstring, "Why
    en16931_base is not run".
    """
    for ruleset in SUPPORTED_SG_RULESETS:
        validator = get_sg_validator(ruleset)
        assert validator is not None


def test_unsupported_ruleset_raises() -> None:
    with pytest.raises(UnsupportedSgRulesetError):
        get_sg_validator("not-a-real-ruleset")


@pytest.mark.skipif(not _SAMPLE_INVOICE.exists(), reason="PINT-SG sample invoice not present")
def test_official_sample_fails_iras_c5() -> None:
    """The official PINT-SG example has no buyer UEN — IRAS-C5-rejected."""
    result = SGDocumentValidator().validate(_SAMPLE_INVOICE.read_bytes())
    assert result.metadata["rulesets_run"] == ["iras_c5"]
    assert result.valid is False
    assert any("IRASC5-034" in e for e in result.errors)


def test_generated_invoice_round_trips_clean(sg_invoice: SGInvoice) -> None:
    xml = SGUBLSerializer().serialize(sg_invoice)
    result = SGDocumentValidator().validate(xml)
    assert result.valid is True, result.errors


def test_document_uuid_requirement_now_enforced_at_model_layer(sg_invoice_data: dict) -> None:
    """SG-SC-1 (resolved) supersedes the old Schematron-layer-only coverage gap.

    BR-108-GST-SG (document_uuid requirement) previously lived only in the
    bundled PINT-jurisdiction-aligned-rules.sch, removed 2026-08-28 for
    lacking a redistribution grant. As of SG-SC-1, SGInvoice itself enforces
    it (_require_document_uuid_for_gst_sg, see test_models.py) — a document
    missing document_uuid can no longer even be constructed, so it never
    reaches validate_invoice_sg to test the (still absent) Schematron-layer
    coverage. See models/invoice.py for the model-level test coverage.
    """
    del sg_invoice_data["document_uuid"]
    with pytest.raises(ValueError, match="document_uuid"):
        SGInvoice.model_validate(sg_invoice_data)


def test_missing_buyer_uen_now_rejected_at_model_layer_too(sg_invoice_data: dict) -> None:
    """SG-SH-1 (resolved): SGInvoice itself now requires both party UENs
    (_require_party_uens, see test_models.py), so this can no longer reach
    the serializer/validator at all — it fails at model_validate. The IRAS
    C5 Schematron layer (IRASC5-034) that used to be the only thing catching
    this stays wired as defense in depth for XML built outside SGInvoice
    (e.g. hand-authored or third-party documents)."""
    del sg_invoice_data["buyer"]["uen"]
    with pytest.raises(ValueError, match="buyer.uen"):
        SGInvoice.model_validate(sg_invoice_data)
    # IRASC5-034 stays wired as defense in depth for XML that never went
    # through SGInvoice (e.g. hand-authored or third-party documents) — see
    # test_official_sample_fails_iras_c5 above for that coverage.


def test_get_schema_version() -> None:
    assert (
        SGDocumentValidator().get_schema_version()
        == "IRAS C5 non_peppol_doc_validation v0.3.4, partly adjusted to the changes of "
        "7 December 2026 (EN16931 base unavailable)"
    )


def _with_category(data: dict, code: str) -> bytes:
    data["tax_lines"][0]["category"] = code
    data["line_items"][0]["tax_category"] = code
    return SGUBLSerializer().serialize(SGInvoice.model_validate(data))


@pytest.mark.parametrize("code", ["SR-GMS", "SR-DSPS"])
def test_new_category_codes_pass(sg_invoice_data: dict, code: str) -> None:
    result = SGDocumentValidator().validate(_with_category(sg_invoice_data, code))
    assert result.valid, result.errors


def test_unknown_category_code_is_still_rejected(sg_invoice: SGInvoice) -> None:
    xml = SGUBLSerializer().serialize(sg_invoice).replace(b">SR<", b">SR-XYZ<")
    errors = SGDocumentValidator().validate(xml).errors
    assert any("IRASC5-049" in e for e in errors)
    assert any("IRASC5-066" in e for e in errors)


def test_unit_price_with_more_than_two_decimals_passes(sg_invoice_data: dict) -> None:
    """IRAS withdrew the two-decimal limit on item prices (8 September 2026)."""
    sg_invoice_data["line_items"][0]["unit_price"] = "1000.0000"
    sg_invoice_data["line_items"][0]["quantity"] = "1"
    xml = SGUBLSerializer().serialize(SGInvoice.model_validate(sg_invoice_data))
    xml = xml.replace(b">1000.00</cbc:PriceAmount>", b">1000.0000</cbc:PriceAmount>")
    assert b"1000.0000</cbc:PriceAmount>" in xml
    result = SGDocumentValidator().validate(xml)
    assert result.valid, result.errors


def _purchase_document(data: dict, issue_date: str) -> bytes:
    xml = _with_category(data, "SR")
    xml = xml.replace(b"urn:peppol:bis:billing<", b"urn:peppol:bis:Payables<")
    xml = xml.replace(b">SR<", b">TX<")
    return xml.replace(b"<cbc:IssueDate>2026-08-27", f"<cbc:IssueDate>{issue_date}".encode())


@pytest.mark.parametrize(("issue_date", "is_error"), [("2027-11-30", False), ("2027-12-01", True)])
def test_buyer_gst_number_on_purchase_documents(
    sg_invoice_data: dict, issue_date: str, is_error: bool
) -> None:
    result = SGDocumentValidator().validate(_purchase_document(sg_invoice_data, issue_date))
    assert any("IRASC5-103" in e for e in result.errors) is is_error
    assert any("IRASC5-103" in w for w in result.warnings) is not is_error


def test_buyer_gst_number_satisfies_purchase_check(sg_invoice_data: dict) -> None:
    sg_invoice_data["buyer"]["vat_id"] = "M9-7654321-X"
    result = SGDocumentValidator().validate(_purchase_document(sg_invoice_data, "2027-12-01"))
    assert not any("IRASC5-103" in m for m in result.errors + result.warnings)
