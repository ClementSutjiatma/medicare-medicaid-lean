# Public health payment rules in Lean

This repository implements selected payment rules across eight U.S. public coverage and care families in Lean 4.19.0, with a broader Medicare and Medicaid research inventory. It pairs the executable definitions with a larger collection of public source documents covering the federal programs and all 50 states. The source snapshot was assembled December 9, 2026. Each historical rule and table retains its own edition.

The registry has **221 executable Medicare and Medicaid methods** and **228 across the eight program families**. The dated cases include Medicare home health and inpatient rehabilitation, and selected QMB crossover payments in all 50 states and D.C. The federal text inventory covers both full Social Security Act title compilations and the 2025 annual edition of 42 CFR parts 400–456. The workflow guide records which provisions yield a decision, which inputs a reviewer must establish, and where the current implementation stops. [Medicare and Medicaid workflows](docs/MEDICARE-MEDICAID-WORKFLOWS.md) · [State-by-state gaps for a service date](docs/STATE-CROSSOVER-GAPS.md) · [Federal inventory by edition](docs/FEDERAL-CORPUS.md) · [Four-layer coverage audit](docs/PAYMENT-SOURCE-COVERAGE.md) [Amendment history and 317 original enactments](docs/STATUTORY-HISTORY.md)

## Start here

Run these commands from this directory with the pinned Lean toolchain installed. Lean uses only its standard library. All examples and proofs build without access to the source-document ZIPs.

```sh
lake build
lake env lean --run Main.lean
lake env lean checks/ProofDependencies.lean
```

For a rural Missouri rehabilitation stay, a corrected CMS wage table changes the modeled prospective component by $65.68. Run `python3 scripts/payment_gap_audit.py --as-of 2026-12-09` to compare evidence available at the original events with the evidence available for retrospective review. Other retrospective cases trace CMS’s corrected 2025 dialysis add-on, New York’s reported crossover drug underpayments, and GAO’s review of delayed implementation of Medicaid third-party billing changes. Earlier cases include a CMS presentation that used a different boundary at an exact 4% Medicaid rate reduction, a published Iowa schedule correction, Medicare readmission cost sharing and a North Dakota waiver amendment. Each case distinguishes the source language, the modeled consequence and the available evidence about operational outcomes. [Findings](docs/FINDINGS.md) · [Iowa agency report](docs/payment-models/medicaid-claim.md#retrospective-evidence-of-a-2024-error)

## Payment review

Texas added counselors and marriage and family therapists to its full Medicare cost-sharing instruction in the March 2024 provider manual. The review traces the earlier approved plan pages and shows the payment difference on a claim while the provider-specific approval remains unresolved. [Texas authority trace and replay](docs/TEXAS-COUNSELOR-CROSSOVER.md)

A covered January 2025 Iowa office lung screening with a $150 charge has a $125.75 gross Medicare payment and $0 patient cost sharing. This path checks the national screening criteria and selects the official locality fee. [Screening and pricing](docs/payment-models/lung-screening.md)

The January 2025 schedule lookup covers 1,910 Iowa physician codes with positive state fees, including 1,872 that match a supported Medicare setting. For a qualifying $80 office charge for 99214, Medicare pays $64 gross, Iowa pays $2.80 and the patient owes $0. The provider absorbs the remaining $13.20. [Reproduce the crossover from both official schedules](docs/payment-models/state-fees.md)

For a historical Iowa Part B claim for a Qualified Medicare Beneficiary (QMB), the example uses $120 approved, $96 already paid by Medicare, $24 coinsurance and a $105 state fee. Medicaid owes the provider $9. The invented collection clause directs the provider to collect the residual $15. Federal protection leaves the patient's liability for that cost sharing at $0. The revised clause restores the baseline on every modeled input. [Clause comparison and legal premises](docs/payment-models/crossover.md)

With Python 3.11+ and the pinned Lean toolchain, run these commands from the repository root.

```sh
lake build
python3 scripts/payment_review.py replay ia-medicaid-qmb-99213 --as-of 2026-12-09
python3 scripts/payment_review.py replay medicare-g0328-2024q4 --as-of 2026-12-09
python3 scripts/payment_review.py replay qmb-crossover --as-of 2026-12-09
python3 scripts/payment_review.py crossover --service 2017-07-01 --as-of 2026-12-09 \
  --approved 12000 --medicare 9600 --coinsurance 2400 --medicaid-fee 10500
python3 scripts/payment_review.py list
python3 -m unittest discover -s checks -v
```

Amounts supplied to the crossover command are in whole cents. Omit `--medicaid-fee` when the fee is unknown. The model then returns the protected patient amount and leaves the state payment unresolved. The command assumes the Iowa QMB professional-service premises listed in the packet.

| Program family | Payment methods implemented in this review |
|---|---|
| Medicare | Historical Parts A/B annual amounts and the 1989–90 transition, skilled nursing facility per diems, hospice caps, inpatient psychiatry and rehabilitation, home health assessment grouping and agency adjustments, acute inpatient, outpatient, hospice and adult dialysis payment, physician fees, national lab schedules, specimen collection and travel, coverage editions, Part A cost sharing, and selected MA and Part D plan payments and low-income subsidy decisions. [Medicare and Medicaid workflows](docs/MEDICARE-MEDICAID-WORKFLOWS.md) |
| Medicaid | Selected QMB crossovers in 23 states, Mississippi third-party billing, Massachusetts EPSDT screening and federal follow-up duties, South Carolina inpatient and California pharmacy payments, federal matching, rebates, managed care, SPA review and a California §1115 expenditure window. [Workflow assumptions and examples](docs/MEDICARE-MEDICAID-WORKFLOWS.md) |
| CHIP | Additional permissible whole-cent family charge under the separate CHIP cumulative cap. [CHIP method](docs/payment-models/state-programs.md) |
| Basic Health Program | Federal enrollee-month rate component in 2015 and funding at the poverty threshold for a specified 2026 cohort. [BHP methods](docs/payment-models/state-programs.md) |
| Military Health System and TRICARE | TRICARE secondary benefit for an ordinary purchased service covered by both Medicare and TRICARE. [Coordination method](docs/payment-models/federal-care.md) |
| Veterans Affairs | Contract rate selection and ordinary Medicare ceiling for authorized community care, including the Alaska schedule fallback. [VA method](docs/payment-models/federal-care.md) |
| Indian Health Service and tribal programs | Authorized outpatient Purchased/Referred Care payment hierarchy, participating tribal programs and the same-item Medicaid payment rule. [Indian health method](docs/payment-models/federal-care.md) |
| Independent state, territorial and local programs | Washington WA Cares provider payment from a beneficiary’s remaining full 2026 lifetime benefit. [Washington method](docs/payment-models/state-programs.md) |

Each method specifies jurisdiction, population, service, dated sources and inputs. The January 2025 Iowa pathway uses overlapping Medicare and Medicaid editions. The 2017 draft comparison has its own service window. [Four-layer source audit](docs/PAYMENT-SOURCE-COVERAGE.md)

### Reconstruct a published correction

For the same February 2025 dialysis treatment, the first command returns the $0.4601 add-on originally published for Korsuva. The second returns the documented $0.4684 correction. The change is $0.0083 per base treatment, before patient adjustments or rounding. The query follows explicit supersession links among the publications accessible to the selected audience. Claim pricing has its own evidence requirements. [CMS account of the calculation error, 90 FR 29353](https://www.govinfo.gov/content/pkg/FR-2025-07-02/pdf/2025-12368.pdf) · [Dialysis calculation and source editions](docs/payment-models/dialysis.md)

```sh
python3 scripts/payment_review.py editions medicare-esrd-pps-2025 --event service=2025-02-20 --as-of 2025-02-20 --audience public
python3 scripts/payment_review.py editions medicare-esrd-pps-2025 --event service=2025-02-20 --as-of 2025-07-02 --audience public
```

### Historical source selection

Every new payment method declares its required source editions and the event that selects each one. An inpatient discharge, a professional service and a tax-year start use different event keys. The registry records date bounds independently:

| Registry field | Meaning |
|---|---|
| `effective_from`, `effective_until` | Legal applicability boundaries when evidenced. A null value means unknown. Approval, where recorded, is its own event. |
| `reviewed_from`, `reviewed_until` | Finite interval for which the project checked that edition. Both kinds of interval include the start and exclude the end. |
| `public_by`, `reviewer_by` | Dated evidence that the version was accessible by that day to the public or the project reviewer. An observation gives an upper bound on first access. |
| `sha256` | Digest of the exact source file. The evidence downloader separately records acquisition and verification timestamps. |

For the July 1 Iowa service, a reviewer cutoff of October 13, 2017 returns `unresolved` (exit 3) because the evidence does not establish that reviewer's access then. Holding the service date fixed and advancing the cutoff to December 9, 2026 returns the reconstructed payment. Unknown dates remain unknown. The review command withholds a required edition with unestablished access and suppresses the calculation. Lean repeats the eligibility check before evaluating the selected method. The corroboration command can separately retrieve later reports at a chosen audience cutoff. The public-audience option uses separately evidenced public availability. This is an edition selector for the declared method. A blinded discovery evaluation also needs a separately frozen model, objective and case set.

```sh
python3 scripts/payment_review.py review qmb-crossover --event service=2017-07-01 --as-of 2017-10-13
python3 scripts/payment_review.py calculate chip-family-cost-sharing --as-of 2026-12-09 \
  --event charge=2025-10-01 --input period_income=2000019 \
  --input previous_charges=99999 --input otherwise_allowed=500
```

`list` displays required inputs, relevant dates and runnable examples for every new method. `review` checks editions. `replay` and `calculate` apply that same check before invoking Lean on example or supplied facts. Amounts retain the units named in each result, including fractional cents before a disbursement rule has applied. Successful packets identify the Lean definition, toolchain, source hashes and a digest of the model and registry files. Rates supplied by the caller still require evidence for a real claim.

With curl installed, `python3 scripts/payment_evidence.py /path/to/archive` captures and checks the registered official editions, federal XML collections and historical PFS proposal. For a CMS download requiring acceptance of terms, save the authorized publisher file under its original name and add `--from-downloads /path/to/downloads`. The importer verifies the exact version by SHA-256. Use `--method qmb-crossover` for just the first case and `--offline` to verify saved bytes. Preserve the archive if the publisher later replaces a file. The new source receipts distinguish a fresh download from a later observation of a cached copy. `python3 scripts/payment_review.py legacy` exports the original manifest with unassessed legal and access dates for each item. Existing Lean modules remain directly callable under their original edition assumptions.

## Executable coverage

| File | Policy encoded |
|---|---|
| [Medicare.lean](Rules/Medicare.lean) | Benefit periods, regular and reserve hospital days, psychiatric day limit, nursing-facility days, coinsurance and revocation of reserve-day elections. |
| [Enrollment.lean](Rules/Enrollment.lean) | Selected Part B, Medicare Advantage and Part D enrollment windows. |
| [Medicaid.lean](Rules/Medicaid.lean) | Advance notice and its exceptions, ordinary application deadlines, managed-care grievance and appeal time limits, and exact clean-claim payment thresholds. |
| [ChildCoverage.lean](Rules/ChildCoverage.lean) | Federal continuous eligibility for children and selected terms of New York’s 2024 approval implemented in 2025. |
| [States.lean](Rules/States.lean) | December 2023 CMS Medicaid child and pregnancy income thresholds in all 50 states and D.C. Baseline FY2026 and FY2027 regular and enhanced federal matching-rate lookups for 56 jurisdictions. [Generated parameters](Rules/StateTables.lean). |
| [Waivers.lean](Rules/Waivers.lean) | Age conditions from 170 CMS waiver summaries across 46 jurisdictions. Each entry concerns the group named in that summary. Some conditions differ across editions within the same CMS record. [Evidence and remaining conditions](docs/waiver-age-sources.csv). |
| [NorthDakota.lean](Rules/NorthDakota.lean) | A date-sensitive age test from two approved autism waiver applications, including the November 2025 amendment. |

The [original coverage map](docs/coverage.json) identifies specific paragraphs translated from 18 federal regulatory sections and lists the additional state sources. It records the scope of each definition. The executable coverage is partial. State-specific statutes, administrative codes, full approved plans, waivers, managed-care contracts and provider manuals still require source acquisition, interpretation and implementation. The broader collection has no designation as a complete body of law for any jurisdiction.

## Documents and inventory

Unzip the code archive and all document archives into the same parent directory. They share the project root `MedicareMedicaidRules/`. The four document archives together contain 1,336 source files totaling 1,438,616,118 bytes before outer ZIP compression. One archive contains general sources. Three contain 166 publisher application files, some of which contain several approved revisions. [Source-to-package mapping](docs/source-packages.json).

| Collection | Included material |
|---|---|
| Federal statutes | GovInfo compilations of Social Security Act Titles XVIII and XIX, the 2025 public law 119-21, and linked section pages from SSA. GovInfo labels Title XVIII amended through September 2, 2026 and Title XIX through February 3, 2026. |
| Federal regulations | Five 2025 annual Title 42 XML volumes and the eCFR response requested for December 7, 2026. The searchable Chapter IV index includes 5,233 section records. |
| Federal manuals | CMS Benefit Policy and Claims Processing manual index pages and linked chapter material, plus the CMS State Medicaid Manual index and published chapter archives. A manual may contain other cross-references or third-party material. Publisher terms and notices accompany the files. |
| State plans | 16,808 distinct CMS amendment directory records and 57 sample approval PDFs across the states, D.C. and territories. The directory covers amendments and includes historical editions. |
| Waivers | 711 directory records with downloaded detail pages, 8,804 linked-document entries, 48 jurisdiction-level description pages, and approved application archives where located for the age conditions. |
| Provider material | Selected state Medicaid provider references and publisher directories. State references vary by year, scope and format. The [unavailable list](docs/unavailable-sources.csv) records attempted files that could not be captured. |

The 5,408 records in [the federal index](docs/federal-provisions) include the Chapter IV sections, an appendix and SSA section records. The index preserves text for finding and reading provisions. The Lean modules and payment methods listed above express executable decisions. The amendment and waiver directories are moving publisher lists with records deduplicated by CMS node ID. Some entries have no attached document URL. The archive excludes most individual amendment attachments, most providers’ specialty manuals, and the full Medicare local coverage and billing-article corpora.

## Trace and reproduce

```sh
python3 scripts/provision.py '42 CFR 409.60'
python3 scripts/provision.py 'SSA § 1902'
python3 scripts/sources.py verify
```

The first two commands use the code archive alone. Verification needs all four source archives. [The manifest](docs/manifest.json) gives the SHA-256 and byte count for every bundled source. [The source URL list](docs/sources.json) identifies its publisher. A historical source snapshot can differ from the publisher’s latest response.

The Lean build requires only the pinned toolchain. On macOS, setting `MACOSX_DEPLOYMENT_TARGET` to a supported version (for example, 14.0 on Apple silicon) before a clean build also permits running native executables. The review CLI uses the Lean interpreter after the build. To reproduce the extraction, use Python 3.11+, lxml and Poppler’s `pdftotext`. With the source archives in place, run the following commands.

```sh
python3 scripts/index_law.py
python3 scripts/state_parameters.py
python3 scripts/waiver_ages.py
python3 scripts/approval_ages.py
lake build
```

The waiver extractor accepts one explicit age range attached to the named subgroup and requires the exact directory-listed title. The age test takes that subgroup and edition as prior determinations. Medical need, capacity, subgroup membership and other eligibility criteria require separate assessment. The cross-check reads the Appendix B-1 numeric rows from exact revision PDFs where available. A directory entry may retain a base-revision title after amendments. An empty maximum-age cell in PDF text can conceal a checkbox. See [the row-level comparisons](docs/approval-age-checks.csv).

The state income comparison expects countable income after applicable adjustments and a federal poverty level for the same geography, household size and period. The table is historical. Federal law, an approved waiver, or another eligibility category may independently protect coverage. The federal matching tables assume the expenditure has already been classified for that rate. Selecting a claim’s lawful rate requires additional rules.

For additional documents beyond the bundled sources, the downloader accepts one jurisdiction or the complete indexed inventory. It records failures and hashes, and reuses downloaded files on restart.

```sh
python3 scripts/fetch_state_material.py amendments --jurisdiction 'New York' --out extra-sources
python3 scripts/fetch_state_material.py waivers --all --out extra-waiver-sources
```

Lean checks the definitions, examples and proofs in this repository. Source interpretation, missing inputs, date selection and correspondence with production systems require separate verification. The original build log and example output, plus the current dependency check for selected proofs, are in `checks/`.

The 2025 CFR citation audit checks 2,442 printed Federal Register coordinates and traces seven verified differences to original amending pages. [Federal Register sources and edition history](docs/FEDERAL-REGISTER-CITATIONS.md)

The date audit compares every one of the 35 distinct publication-date disagreements with original Federal Register pages. Historical source-note changes, statutory effective dates and independently documented claim findings can be reviewed separately. [Reviewed cases and original pages](docs/CFR-DATE-WITNESSES.md)
