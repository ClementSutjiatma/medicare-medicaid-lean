# Nationwide hospital exceptions for Medicaid DSH

The annual CMS workbooks contain **30,234 hospital-year records** for five federal fiscal years. Of these, **1,663 hospital-year records qualify** for the exception under Social Security Act §1923(g)(2). The two methods look up the hospital's published status and, for an independently verified ordinary state or DC program, apply the hospital-specific limit. A hospital may appear in several years. [CMS program and interactive release table](https://www.medicaid.gov/medicaid/financial-management/medicaid-disproportionate-share-hospital-dsh-payments) · [CMS release directory](https://www.medicaid.gov/sites/default/files/2025-09/dsh-exception-list-updated.json)

Public Law 119-75 §6106 superseded the former exception for state plan rate years beginning on or after February 3, 2026. The FY2026 workbook continues to establish what CMS published. For a rate year beginning February 3 or later its flag cannot select the hospital’s limit. Earlier rate years may qualify for a later optional distribution under the new law. [Enacted transition](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf#page=471)

| Start of the state plan rate year | National workbook | Hospital rows | Qualifiers | SSI days cutoff | SSI days as percent of all inpatient days | Published |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Oct 1, 2021–Sep 30, 2022 | [FY2022](https://www.medicaid.gov/medicaid/downloads/october-2021-exception-list.xlsx) | 6,024 | 333 | 7,041 | 11.85% | Apr 5, 2024 |
| Oct 1, 2022–Sep 30, 2023 | [FY2023](https://www.medicaid.gov/medicaid/downloads/october-2022-exception-list.xlsx) | 6,008 | 330 | 6,806 | 10.89% | Apr 5, 2024 |
| Oct 1, 2023–Sep 30, 2024 | [FY2024](https://www.medicaid.gov/medicaid/downloads/october-2023-exception-list.xlsx) | 6,038 | 329 | 6,972 | 10.01% | Apr 5, 2024 |
| Oct 1, 2024–Sep 30, 2025 | [FY2025](https://www.medicaid.gov/medicaid/downloads/october-2024-exception-list.xlsx) | 6,054 | 332 | 6,959 | 9.90% | Sep 11, 2024 |
| Oct 1, 2025–Sep 30, 2026 | [FY2026](https://www.medicaid.gov/medicaid/downloads/october-2025-exception-list.xlsx) | 6,110 | 339 | 6,888 | 9.56% | Sep 30, 2025 |

A state plan rate year starting July 1, 2022 uses the FY2022 list for the entire year through June 30, 2023. CMS established a one-year period from **list publication** for identifying mathematical or similar technical errors. The law's applicability date, the start of that correction period and the project's December 9, 2026 reviewer-access observation use separate fields. A public-audience lookup can reproduce what CMS had published on April 5, 2024 even though this project's private reviewer record begins later. No list covering starts from October 1, 2026 is registered in this packet. [Technical specification](https://www.medicaid.gov/medicaid/downloads/dsh-tech-specf.pdf) · [2024 final rule](https://www.govinfo.gov/content/pkg/FR-2024-02-23/pdf/2024-03542.pdf)

## How to reproduce a decision

Use the six-digit cost-report CCN and the provider jurisdiction printed on the CMS row. This query looks up an Alabama hospital on the date CMS first published the initial lists.

```sh
python3.11 scripts/payment_review.py calculate medicaid-dsh-national-exception \
  --audience public --as-of 2024-04-05 --event rate_year_start=2022-07-01 \
  --input ccn=010001 --input provider_jurisdiction=AL
```

The program tests nationwide inpatient Medicare Part A–SSI days and the percentage of all inpatient days represented by those days. Either published threshold suffices, including exact ties. The extractor independently reconstructs every hospital's rounded ratio, including a zero denominator and the 100% cap, and interpolates the 97th percentile of each entire national distribution. It cross-checks both ranked worksheets for every CCN, measure, threshold, jurisdiction and flag. The primary tab and ranked tabs agree on all 30,234 decisions. The national FY2022 and FY2023 Texas subsets also match all **1,169** rows of the state's two separate PDF releases, including explicit nonqualifiers. [CMS technical specification](https://www.medicaid.gov/medicaid/downloads/dsh-tech-specf.pdf) · [Texas FY2022](https://pfd.hhs.texas.gov/sites/default/files/documents/hospital-svcs/2022/2022-ffy-dsh-97th-percentile-list.pdf) · [Texas FY2023](https://pfd.hhs.texas.gov/sites/default/files/documents/hospital-svcs/2023/2023-dsh-97th-percentile-listing.pdf)

Two rows illustrate why the input values and both flags are retained. New Jersey CCN 314005 in FY2023 has 2,000 SSI days and 1,455 inpatient days. The specified ceiling produces the published 100.00% and qualifies the hospital. Michigan CCN 232031 reached the FY2025 cutoff exactly at 9.90%. The underlying service-level claims and cost-report source records would be needed to explain an unusual numerator or denominator. [FY2023 workbook](https://www.medicaid.gov/medicaid/downloads/october-2022-exception-list.xlsx) · [FY2025 workbook](https://www.medicaid.gov/medicaid/downloads/october-2024-exception-list.xlsx)

## Provider geography and payment authority

All five lists contain the 50 states, DC, Guam, Northern Mariana Islands, Puerto Rico and US Virgin Islands. The FY2024 and FY2025 books additionally contain American Samoa CCN 640001. A missing row, an omitted leading zero or conflicting provider jurisdiction yields an unresolved result. A public national roster describes a Medicare cost-report hospital. It does not establish a state's provider eligibility determination, financing, or authorization for an actual DSH payment. [CMS national releases](https://www.medicaid.gov/sites/default/files/2025-09/dsh-exception-list-updated.json)

Run `python3.11 scripts/payment_review.py replay medicaid-dsh-national-roster-limit --as-of 2026-12-09` for the financial comparisons. The method requires a separately identified paying state or DC, dated evidence of an applicable ordinary approved DSH route and complete reconciled hospital-specific net costs. An out-of-state facility can be assessed when the paying state's authority for that provider is established. The amount uses the primary-payer rule for an ordinary hospital and the greater of the primary and prior-law formulas for a qualifying hospital. Special hospital rules, demonstrations, territorial funding, eligibility, state awards and collections require further authority. Connected payment scenarios use synthetic verified-authority facts for testing. [Federal hospital-specific limit](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec447-295.pdf)

The model embeds the checked provider rows in `Rules/NationalDSHData.lean` so they participate in the repository's calculation fingerprint. The offline test invokes `scripts/extract_national_dsh.py` on the five checksum-pinned original workbooks and requires byte-for-byte reproducibility. Underlying MEDPAR/SSI eligibility, input Medicare cost-report selection, later CMS revisions and compound facility/provider crosswalks are outside this extraction.
