# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

## [0.4.0] - 2027-01-02

### Added
- GST category codes `SR-GMS`, `SR-DSPS` and `NA`.
- `sgd_total_excl_gst` and `sgd_total_incl_gst` on `SGInvoice`, written to the XML with the SGD qualifier.
- `validate_invoice_sg` reports a purchase document without a buyer GST registration number: a warning, and an error for an issue date from 1 December 2027.
- `generate_invoice_sg` returns `warnings`.
- README: IRAS mandate timeline.

### Changed
- **An invoice in a currency other than SGD now requires `tax_total_in_accounting_currency`, `sgd_total_excl_gst` and `sgd_total_incl_gst`.** An SGD invoice must not set them.
- `validate_invoice_sg` no longer reports rules that IRAS withdrew in 2026 (IRASC5-045, 097 to 099), or a category code finding when every code is on the current list.
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.46.1` (was `>=1.46.0`).

### Fixed
- Foreign-currency invoices were generated without the GST and totals in SGD, and failed `validate_invoice_sg`.

## [0.3.6] - 2027-01-01

### Changed
- Reference documents are no longer included in the source distribution. The installed package is not affected.
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.46.0` (was `>=1.42.2`). Validation now refuses a document that contains a DOCTYPE, and a document to which no rule applies is reported as invalid.

## [0.3.5] - 2026-12-31

### Fixed
- `TaxCurrencyCode` is written once when the invoice states its accounting currency (`vat_accounting_currency_code`). It was written twice with `mcp-einvoicing-core` 1.42.2.

### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.42.2` (was `>=1.34.1`), the first version with the accounting currency (BT-6) and the GST total in that currency (BT-111).

## [0.3.4] - 2026-11-22

### Changed
- The IRAS GST category table (`SG_GST_CATEGORY_CODES`) moved from `models/invoice.py` to `standards/gst_categories.py`. No behavior change: `from mcp_invoicenow_sg.models import SG_GST_CATEGORY_CODES` still works and `get_gst_category_codes_sg` returns the same data. It stays a Python table because the only SG genericode list available is OpenPeppol content with no confirmed redistribution grant and lacks the rate and description columns.
- Audit script: `_IS_EN16931_FAMILY` is typed `bool`.

### Added
- README "Architecture" section.

## [0.3.3] - 2026-09-12

### Changed
- Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.34.1` (was `>=1.32.0`). This package's own CI now runs `CHECK_PUBLIC_HYGIENE`, the pre-publish audit check that blocks accidental citations of the private orchestration repo.

## [0.3.2] - 2026-09-09

Core audit Step 3 item 4: CORE-6, now fully resolved across
AE and SG.

### Changed
- **CORE-6** — Dropped the package-local `_build_party` override (duplicating core's
  element traversal plus a `_q()`/`_CAC`/`_CBC` helper set, identical to AE's own
  duplicate, fixed in `mcp-einvoicing-ae` v0.3.4) in favor of core's opt-in
  `_get_party_legal_entity_company_id` hook (core v1.32.0) on `EN16931UBLSerializer`. Pure
  internal refactor — output is byte-identical, confirmed by the existing
  `test_wire_formats.py` assertion passing unchanged.
- `mcp-einvoicing-core` floor pin bumped to `>=1.32.0,<2.0.0` (main dependency and the
  `xslt2` optional-extra).

### Fixed
- `tests/test_sg_scaffold.py`'s `test_version_matches_pyproject` asserted a hardcoded
  version literal instead of reading `pyproject.toml` dynamically — the same failure
  pattern behind `mcp-einvoicing-ae`'s AE-SC-1 incident, except this instance would have
  actively broken every future version bump as a hard test failure. Now reads
  `pyproject.toml` directly, matching `tests/test_metadata.py`'s existing pattern.

## [0.3.1] - 2026-09-06

### Fixed
- **CI: `mypy` type errors resolved (no behavior change).** `SGLineItem.line_allowances`,
  `SGInvoice.tax_lines`, `SGInvoice.allowances_charges`, and `SGInvoice.line_items`
  (`models/invoice.py`) narrow their base class's field type to a jurisdiction-specific
  subclass — the intended, documented subclassing pattern (see the root `CLAUDE.md`'s
  "Canonical invoice tree" rules) — but `list` is invariant, so mypy's structural check flags
  the narrowing; annotated `# type: ignore[assignment]` on each, matching the same pattern
  already used in `mcp-cfdi-mx`. `IRASC5Validator.validate` (`validators/schematron.py`)
  replaced a bare, unparameterized `metadata: dict` local with typed locals
  (`rulesets_run: list[str]`, `scope: str`) assembled into the returned metadata dict, avoiding
  `dict`'s missing type-arguments error. `ci.yml`'s `mypy` step has no `continue-on-error` for
  this package (unlike most others in the fleet), so these were live CI failures, not
  documented pre-existing debt.

## [0.3.0] - 2026-08-30

Resolves all 8 findings from the first SG compliance audit.

### Added
- `SGInvoice` model validator (`_require_document_uuid_for_gst_sg`) requiring
  `document_uuid` (`cbc:UUID`, BT-SG-003) whenever any tax line/line
  item/allowance uses a GST category in the new `SG_BR108_GST_SG_CATEGORIES`
  constant (`BR-108-GST-SG`) — SG-SC-1 (HIGH).
- `SGInvoice` model validator (`_require_party_uens`) requiring both
  `seller.uen` and `buyer.uen` (`IRASC5-026`/`IRASC5-034`) — SG-SH-1.
- `cbc:TaxCurrencyCode="SGD"` emission (BR-53 position) whenever
  `currency_code` differs from SGD — SG-TC-1.
- `server.py` registers core's `register_peppol_tools` with an SG id adapter
  (scheme `0195`, bare UEN) — SG-LC-2.
- `_INTENTIONAL_OVERRIDES` populated in `audit/audit_vs_core.py` across 13
  core modules — SG-AG-1. Audit gate: 0 blocking / 0 warnings.

### Changed
- `document_uuid` migrated onto core's own `EN16931Invoice.document_uuid`
  field (core >=1.25.0); the SG-specific `invoice_uuid` field and its manual
  serializer insertion are removed — `SGUBLSerializer` no longer builds
  `cbc:UUID` itself.
- `currency_code` widened from a fixed `"SGD"` `Literal` to any 3-letter ISO
  4217 shape (still defaulting to SGD) — SG-TC-1.
- `server.py`'s MCP instructions corrected to match the already-accurate
  `validate_invoice_sg` tool docstring (IRAS C5 acceptance layer only,
  UBL 2.1 XSD structural validation NOT checked) — SG-SC-2.
- Core dependency floor bumped to `mcp-einvoicing-core>=1.26.0,<2.0.0`
  (needed for the `_build_party` UBL 2.1 element-ordering fix).

### Fixed
- **[Confirmed]** Core's `EN16931UBLSerializer._build_party` emitted
  `cac:Party` children out of UBL 2.1 `xsd:sequence` order — fixed in
  `mcp-einvoicing-core` v1.26.0 (see that package's changelog). Proved via a
  new test-only XSD-validation test that SG's own serializer output is
  genuinely UBL 2.1-valid once the core fix is applied (SG-SC-3, partial —
  see below).

### Known limitation (not resolved)
- **SG-SC-3 stays partial.** UBL 2.1 XSD structural validation is proven via
  a test-only regression (`tests/fixtures/ubl-2.1/`) but is **not** wired
  into production `validate_invoice_sg` or shipped in the wheel: the OASIS
  UBL 2.1 schema files carry no locally-confirmed redistribution grant,
  following the same precedent `mcp-einvoicing-ae` set in v0.2.0 when it
  removed a bundled `peppol-tdd-1.0.0.xsd`. Tracked as `[NEED: OASIS UBL 2.1
  redistribution grant]`.

## [0.2.0] - 2026-08-28

### Fixed
- **Removed unlicensed bundled Peppol/PINT-SG Schematron overlay.**
  `PINT-jurisdiction-aligned-rules.xslt` and `PINT-UBL-validation-
  preprocessed.xslt` (compiled from OpenPeppol's `PINT-jurisdiction-aligned-
  rules.sch` / `PINT-UBL-validation-preprocessed.sch`) were bundled and
  shipped in the v0.1.0 wheel with no confirmed redistribution rights — the
  same absence of license found for `mcp-einvoicing-be`/`mcp-ksef-pl`'s Peppol BIS 3.0
  overlay. Both files are removed; validate_invoice_sg no longer compiles or
  ships any OpenPeppol-derived Schematron content.

### Changed
- `validate_invoice_sg` now runs IRAS's own C5 acceptance layer only. The
  CEN EN16931 base ruleset is wired (`en16931_base_schematron_validator()`,
  shared with `mcp-einvoicing-be`/`mcp-ksef-pl`) but deliberately not
  activated: `SGInvoice`'s IRAS GST category codes (`SR`/`ZR`/`ES33`/...)
  have no sourced crosswalk to the UNCL5305 code list the base ruleset's
  `BR-CL-17` requires. See `EN16931_BASE_UNAVAILABLE_WARNING` in every
  result (tracked as `[CORE-EN16931-BASE-SG-CROSSWALK-1]`) for what would unblock it.
- **Known coverage loss**: PINT-SG's own jurisdiction rules (e.g. the
  `invoice_uuid`/`BR-108-GST-SG` requirement) are no longer checked by
  `validate_invoice_sg`. This is a real, deliberate reduction in validation
  coverage, not a defect — see `EN16931_BASE_UNAVAILABLE_WARNING` and
  `result.metadata["scope"]`.

## [0.1.0] - 2026-08-28

First release. PINT-SG v1.4.1 / SG Peppol BIS Billing 3.0 sent-invoice support.

### Added
- `SGInvoice(EN16931Invoice)` model (TX2_Annex Annex B Type 1A), `SGParty` (UEN,
  validated via `TaxIdentifier.validate_sg_uen()`, core >=1.24.0), GST category
  codes narrowed to IRAS Annex E, `invoice_uuid` (BT-SG-003 jurisdiction
  extension field), and a `business_process`/`profile` matched-pair check
  (TX2_Annex Annex A/B).
- `SGUBLSerializer` — UBL 2.1 output (GST TaxScheme, UEN, UUID emission).
- `SGDocumentValidator` — PINT-SG Schematron (base + jurisdiction) plus IRAS's
  own C5 acceptance layer.
- 4 MCP tools: `generate_invoice_sg`, `validate_invoice_sg`,
  `get_gst_category_codes_sg`, `get_profile_urn_sg`.

### Known limitations (out of scope for this release)
- Ordering-family models (`Order`/`OrderResponse`/etc.).
- IRAS Access Point submission client — no publicly available document states
  an AP's actual base URL/auth flow.
- SG Peppol BIS Billing 3.0 Schematron — ships only raw ISO Schematron source,
  no pre-compiled XSLT.

See `specs/README.md` for
full detail and citations.
