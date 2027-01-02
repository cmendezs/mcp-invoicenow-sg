"""Tests for SGInvoice and related models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mcp_invoicenow_sg.models import (
    SG_BIS3_CUSTOMIZATION_ID,
    SG_BIS3_PROFILE_ID,
    SG_PINT_CUSTOMIZATION_ID,
    SGInvoice,
)


def test_sg_invoice_builds_from_valid_data(sg_invoice: SGInvoice) -> None:
    assert sg_invoice.invoice_number == "INV001"
    assert sg_invoice.currency_code == "SGD"
    assert sg_invoice.seller.uen == "200212345E"
    assert sg_invoice.tax_lines[0].category == "SR"


def test_sg_invoice_rejects_unknown_profile(sg_invoice_data: dict) -> None:
    sg_invoice_data["profile"] = "urn:not-a-real-profile"
    with pytest.raises(ValidationError):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_accepts_bis3_profile(sg_invoice_data: dict) -> None:
    sg_invoice_data["profile"] = SG_BIS3_CUSTOMIZATION_ID
    sg_invoice_data["business_process"] = SG_BIS3_PROFILE_ID
    invoice = SGInvoice.model_validate(sg_invoice_data)
    assert invoice.profile == SG_BIS3_CUSTOMIZATION_ID


def test_sg_invoice_rejects_mismatched_profile_business_process_pair(
    sg_invoice_data: dict,
) -> None:
    """TX2_Annex Annex B: CustomizationID and ProfileID are a matched pair."""
    sg_invoice_data["profile"] = SG_BIS3_CUSTOMIZATION_ID
    # business_process left as the PINT-SG value — mismatched pair
    with pytest.raises(ValidationError, match="must pair with ProfileID"):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_requires_business_process(sg_invoice_data: dict) -> None:
    del sg_invoice_data["business_process"]
    with pytest.raises(ValidationError):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_rejects_unknown_gst_category(sg_invoice_data: dict) -> None:
    sg_invoice_data["tax_lines"][0]["category"] = "VAT"  # not an IRAS GST code
    with pytest.raises(ValidationError):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_rejects_malformed_document_uuid(sg_invoice_data: dict) -> None:
    sg_invoice_data["document_uuid"] = "not-a-uuid"
    with pytest.raises(ValidationError):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_currency_defaults_to_sgd(sg_invoice_data: dict) -> None:
    del sg_invoice_data["seller"], sg_invoice_data["buyer"]
    sg_invoice_data["seller"] = {
        "name": "Seller",
        "address": {
            "line_one": "1 St",
            "city": "Singapore",
            "postcode": "123456",
            "country_code": "SG",
        },
        "uen": "200212345E",
    }
    sg_invoice_data["buyer"] = {
        "name": "Buyer",
        "address": {
            "line_one": "2 St",
            "city": "Singapore",
            "postcode": "654321",
            "country_code": "SG",
        },
        "uen": "200254321C",
    }
    invoice = SGInvoice.model_validate(sg_invoice_data)
    assert invoice.currency_code == "SGD"


def test_sg_invoice_accepts_non_sgd_currency(sg_invoice_data: dict) -> None:
    """SG-TC-1: currency_code is widened from a fixed 'SGD' Literal to any
    3-letter code; SGD stays the default."""
    sg_invoice_data.update(
        currency_code="usd",
        tax_total_in_accounting_currency="121.50",
        sgd_total_excl_gst="1350.00",
        sgd_total_incl_gst="1471.50",
    )
    invoice = SGInvoice.model_validate(sg_invoice_data)
    assert invoice.currency_code == "USD"


def test_sg_invoice_rejects_malformed_currency_code(sg_invoice_data: dict) -> None:
    sg_invoice_data["currency_code"] = "US1"
    with pytest.raises(ValidationError):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_requires_document_uuid_for_mandatory_gst_category(
    sg_invoice_data: dict,
) -> None:
    """SG-SC-1 / BR-108-GST-SG: category 'SR' is in SG_BR108_GST_SG_CATEGORIES,
    so omitting document_uuid must fail."""
    del sg_invoice_data["document_uuid"]
    with pytest.raises(ValidationError, match="document_uuid"):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_document_uuid_optional_for_non_mandatory_category(
    sg_invoice_data: dict,
) -> None:
    """'OS' (out of scope) is not in SG_BR108_GST_SG_CATEGORIES."""
    del sg_invoice_data["document_uuid"]
    sg_invoice_data["tax_lines"][0]["category"] = "OS"
    sg_invoice_data["line_items"][0]["tax_category"] = "OS"
    invoice = SGInvoice.model_validate(sg_invoice_data)
    assert invoice.document_uuid is None


def test_sg_invoice_requires_seller_uen(sg_invoice_data: dict) -> None:
    """SG-SH-1 / IRASC5-026 (Seller, IBT-030)."""
    del sg_invoice_data["seller"]["uen"]
    with pytest.raises(ValidationError, match="seller.uen"):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_invoice_requires_buyer_uen(sg_invoice_data: dict) -> None:
    """SG-SH-1 / IRASC5-034 (Buyer, IBT-047)."""
    del sg_invoice_data["buyer"]["uen"]
    with pytest.raises(ValidationError, match="buyer.uen"):
        SGInvoice.model_validate(sg_invoice_data)


def test_sg_party_accepts_valid_uen(sg_invoice_data: dict) -> None:
    sg_invoice_data["seller"]["uen"] = "200212345e"
    invoice = SGInvoice.model_validate(sg_invoice_data)
    assert invoice.seller.uen == "200212345E"


def test_sg_party_rejects_malformed_uen(sg_invoice_data: dict) -> None:
    sg_invoice_data["seller"]["uen"] = "not-a-uen"
    with pytest.raises(ValidationError):
        SGInvoice.model_validate(sg_invoice_data)


def test_profile_registry_has_sg_entries() -> None:
    from mcp_einvoicing_core.profile_registry import profile_registry

    assert profile_registry.get_guideline_id("SG", "PINT_SG", "UBL") == SG_PINT_CUSTOMIZATION_ID
    assert profile_registry.get_guideline_id("SG", "BIS3", "UBL") == SG_BIS3_CUSTOMIZATION_ID


@pytest.mark.parametrize(
    "missing",
    ["tax_total_in_accounting_currency", "sgd_total_excl_gst", "sgd_total_incl_gst"],
)
def test_foreign_currency_requires_each_sgd_amount(sg_invoice_data: dict, missing: str) -> None:
    data = sg_invoice_data | {
        "currency_code": "USD",
        "tax_total_in_accounting_currency": "121.50",
        "sgd_total_excl_gst": "1350.00",
        "sgd_total_incl_gst": "1471.50",
    }
    del data[missing]
    with pytest.raises(ValueError, match=missing):
        SGInvoice.model_validate(data)


@pytest.mark.parametrize(
    "extra",
    [
        {"sgd_total_excl_gst": "1.00"},
        {"tax_total_in_accounting_currency": "1.00"},
        {"vat_accounting_currency_code": "SGD"},
    ],
)
def test_sgd_invoice_rejects_accounting_currency_amounts(
    sg_invoice_data: dict, extra: dict
) -> None:
    with pytest.raises(ValueError, match="must not set"):
        SGInvoice.model_validate(sg_invoice_data | extra)


def test_sgd_amounts_are_limited_to_two_decimals(sg_invoice_data: dict) -> None:
    data = sg_invoice_data | {
        "currency_code": "USD",
        "tax_total_in_accounting_currency": "121.505",
        "sgd_total_excl_gst": "1350.00",
        "sgd_total_incl_gst": "1471.50",
    }
    with pytest.raises(ValueError, match="2 decimals"):
        SGInvoice.model_validate(data)
