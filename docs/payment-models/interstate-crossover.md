# Part B crossover in Kentucky, North Carolina, Oklahoma, Oregon and Tennessee

Six methods cover assigned Original Medicare Part B services for eligible full-benefit Qualified Medicare Beneficiaries (QMBs). Current methods cover December 1–9, 2026 in Kentucky, North Carolina, Oklahoma and Oregon. The two historical methods cover Oklahoma dialysis in January 2016 and Tennessee’s directly administered professional and pharmacy crossovers in January 2015. Claim and source evidence must be available by the reviewer cutoff. Each quoted amount below illustrates a rule and uses synthetic claim data. [Source register](interstate-crossover.json)

| Claim with $100 Medicare allowed, $80 credited and $20 coinsurance | Medicaid pays | Protected unpaid sharing |
|---|---:|---:|
| Kentucky physician or North Carolina covered physician, state fee $95 | $15 | $5 |
| Kentucky service independently verified as outside all 13 listed categories | $20 | $0 |
| Oklahoma dialysis under the January 2016 text, state fee $80 | $5 | $15 |
| Oklahoma dialysis under the successor text | $9.25 | $10.75 |
| Oklahoma IHS clinic or qualifying transportation under the successor | $20 | $0 |
| Tennessee regular professional in January 2015, $95 state maximum and $1 paid by another insurer | $4 | $15 |
| Tennessee enrolled pharmacy, full-benefit dual, qualifying Part B pharmacy service with no other payer | $20 | $0 |

### Oklahoma’s published figures differ by edition

The 2016 approved text for specified Part B medical and dialysis services paid 75% of the deductible and 25% of coinsurance, with minimum combined payments at the established state rate. If the state fee in the example were $92, the 2016 minimum would raise state payment from $5 to $12. The 2019 successor pays the full deductible and 46.25% of coinsurance. It pays the full deductible and coinsurance for IHS clinics and transportation. The earlier page was effective January 1, 2016 and approved April 20, 2016. Its successor was effective April 1, 2019, submitted May 1 and approved July 16. The calculator leaves fractional cents unresolved when an applicable rounding rule is missing. [2016 approved text, p. 4](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/OK/OK-16-13.pdf#page=4) · [2019 approved text, p. 4](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/OK/OK-19-0002.pdf#page=4)

The August 2025 MACPAC compendium’s **Physician Services** sheet for Oklahoma still cites TN 16-13 in cell B39 and quotes the 75%/25% formula in C39. The 2019 approved page expressly supersedes TN 16-13. Oklahoma’s March 2019 public notice said the amendment aligned the plan with existing practice and projected a budget-neutral change. The workbook comparison establishes a stale published reference. The first date the claims system applied the newer formula, the number of claims affected and any actual payment differences remain unknown. [MACPAC workbook](https://www.macpac.gov/wp-content/uploads/2025/08/State-Medicaid-Payment-Policies-for-Medicare-Cost-Sharing.xlsx) · [State notice, p. 2](https://oklahoma.gov/content/dam/ok/en/okhca/documents/a0401/23263.pdf#page=2) · [CMS approval listing](https://www.medicaid.gov/medicaid-spa/2019-12-08/5691)

### Kentucky

Section 3(3)–(4) of 907 KAR 1:006 caps 13 listed categories, including physician services and medical transportation, at the state rate less Medicare, subject to the remaining sharing. It pays full Part B sharing for eligible services outside those categories. Cases in that branch require a dated service classification. Kentucky’s state-level regulation is the executable methodology. The separate 2023 approved amendment documents removal of state nominal cost-sharing requirements. The register published in February 2004 preserves earlier rule text. [Kentucky regulation](https://apps.legislature.ky.gov/law/kar/titles/907/001/006/) · [February 2004 register, PDF pp. 39–40](https://apps.legislature.ky.gov/law/kar/registers/30KyR_2003-04/08_feb.pdf#page=39) · [Approved KY 23-0019](https://www.medicaid.gov/medicaid/spa/downloads/KY-23-0019.pdf)

### North Carolina

The checked boxes in Attachment 4.19-B, section 24, item VII limit Part B sharing to state rates. The NCTracks billing guide explains the difference between those rates and the primary payment for services covered by both programs. The same stamped page says the method for Medicare-only services is described elsewhere in Attachment 4.19-B. **The space after “Item(s)” is blank.** The method returns unresolved for those services. The page is effective October 1, 2001 and approved March 21, 2002. When the missing reference first appeared is unknown. [Plan compilation, PDF p. 1134](https://medicaid.ncdhhs.gov/media/11300/download?attachment=#page=1134) · [NCTracks billing guide, p. 3](https://www.nctracks.nc.gov/content/dam/jcr:8d16a44b-4b85-49cd-ac9b-ba4ef2b76e7d/TPL%20Billing%20Guide%20061522.2022-06-22-12-08-04.pdf#page=3)

### Oregon

Oregon applies the state ceiling to ordinary covered services. Its approved plan sets a special rate of 51% of Medicare’s rate for noninstitutional Medicare-only services. If Medicare assigns a $100 service entirely to the deductible, the state pays $51 and the remaining $49 is protected. The method leaves other Medicare-only lines unresolved pending evidence of how the state applies the special rate when Medicare has already paid part of the claim. The printed plan page is effective November 1, 1991 and was approved January 23, 1992. [State plan, PDF p. 1000 of the registered version](https://www.oregon.gov/oha/HSD/Medicaid-Policy/StatePlans/Medicaid-State-Plan.pdf#page=1000) · [OAR 410-120-1340 in the general rules](https://secure.sos.state.or.us/oard/displayDivisionRules.action?selectedDivision=1708)

### Tennessee

The January 2015 professional method uses the lower of the verified TennCare maximum and 85% of Medicare’s allowance. It then deducts Medicare and other prior payments, applies the billed-charge limit and protects remaining sharing. The historical maximum came from the January 2008 participating-provider Medicare fee basis, with a separate rule for services introduced later. A qualified enrolled pharmacy billing a full-benefit dual for a Part B pharmacy service used 100% of the Medicare allowance. The 2013–14 primary-care and vaccine-administration enhancements had ended. Current MCO pricing requires its own contract and service-date review. Tennessee’s July 2021 reprocessing notice sets out how to request correction of a payer keying or system error. It supplies no individual claims establishing that either fixture was mispaid. [Tennessee rule, pp. 3–5](https://s3.amazonaws.com/publications.tnsosfiles.com/rules/1200/1200-13/1200-13-17.20131113.pdf#page=3) · [Secretary of State rules compilation](https://s3.amazonaws.com/publications.tnsosfiles.com/rules/1200/1200-13/CurrentTennCareEffectiveRules_20220811.pdf) · [TennCare provider notice](https://tcmisweb.tenncare.tn.gov/tcmis/tennessee/security/logon.asp)

### Replay

```sh
python3 scripts/payment_review.py replay ok-qmb-dialysis-2016 --as-of 2026-12-09
python3 scripts/payment_review.py replay ok-qmb-part-b-crossover --as-of 2026-12-09
python3 scripts/payment_review.py corroboration ok-qmb-part-b-crossover --as-of 2026-12-09
python3 scripts/payment_review.py replay nc-qmb-part-b-crossover --as-of 2026-12-09
```
