# Medicare and Medicaid rules in Lean

This repository implements a subset of US Medicare and Medicaid policy in Lean 4.19.0. It pairs the executable definitions with a larger collection of public source documents covering the federal programs and all 50 states. The source snapshot was assembled December 9, 2026. Each historical rule and table retains its own edition.

## Start here

Run these commands from this directory with the pinned Lean toolchain installed. Lean uses only its standard library. All examples and proofs build without access to the source-document ZIPs.

```sh
lake build
lake exe examples
lake env lean checks/ProofDependencies.lean
```

[Findings](docs/FINDINGS.md) explains two discrepancies that change a modeled result. In Medicare, a calendar-year reading of a CMS data dictionary gives the wrong coinsurance tier for a January readmission. In North Dakota, the age limit for one Medicaid waiver changes across two approved editions bundled under the same CMS directory entry. The live claims systems were outside the scope of this work.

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

The [coverage map](docs/coverage.json) identifies specific paragraphs translated from 18 federal regulatory sections and lists the additional state sources. It records the scope of each definition. The executable coverage is partial. State-specific statutes, administrative codes, full approved plans, waivers, managed-care contracts and provider manuals still require source acquisition, interpretation and implementation. The broader collection has no designation as a complete body of law for any jurisdiction.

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

The 5,408 records in [the federal index](docs/federal-provisions) include the Chapter IV sections, an appendix and SSA section records. The index preserves text for finding and reading provisions. Only the Lean modules listed above express executable decisions. The amendment and waiver directories are moving publisher lists with records deduplicated by CMS node ID. Some entries have no attached document URL. The archive excludes most individual amendment attachments, most providers’ specialty manuals, and the full Medicare local coverage and billing-article corpora.

## Trace and reproduce

```sh
python3 scripts/provision.py '42 CFR 409.60'
python3 scripts/provision.py 'SSA § 1902'
python3 scripts/sources.py verify
```

The first two commands use the code archive alone. Verification needs all four source archives. [The manifest](docs/manifest.json) gives the SHA-256 and byte count for every bundled source. [The source URL list](docs/sources.json) identifies its publisher. A historical source snapshot can differ from the publisher’s latest response.

The ordinary build requires Lean only. To reproduce the extraction, use Python 3.11+, lxml and Poppler’s `pdftotext`. With the source archives in place, run the following commands.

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

Lean checks the definitions, examples and proofs in this repository. Source interpretation, missing inputs, date selection and correspondence with production systems require separate verification. Build output, example output and the dependency check for selected proofs are in `checks/`.
