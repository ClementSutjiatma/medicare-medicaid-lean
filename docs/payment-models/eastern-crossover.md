# Part B crossover payments in Illinois, Massachusetts, New Jersey and Pennsylvania

Five methods price assigned Original Medicare Part B claims for full-benefit Qualified Medicare Beneficiaries (QMBs) enrolled in fee-for-service Medicaid. Four methods cover selected services from December 1 through December 9, 2026. A fifth covers Massachusetts ground ambulance services in January 2024. Each takes a service date, a separate reviewer cutoff, a dated claim record and the beneficiary’s enrollment dates. All amounts below are synthetic. [Source versions and dates](eastern-crossover.json)

| Claim | Calculation | Medicaid pays | QMB owes |
|---|---|---:|---:|
| Ordinary physician, Illinois, Massachusetts or Pennsylvania | State fee $95 less Medicare credit $80 leaves $15 toward $20 coinsurance. | $15 | $0 |
| Verified Medicare-only service, Illinois or Pennsylvania | Medicare allows $100, credits $64 and assigns $36 in cost sharing. The 80% comparison rate is $80. | $16 | $0 |
| Illinois qualifying pharmacy or DME provider | A verified listed product carries $20 Medicare coinsurance. | $20 | $0 |
| Massachusetts or New Jersey ground ambulance | A covered trip has $20 coinsurance and no other payer. | $20 | $0 |
| New Jersey physician | From a $95 state fee subtract $80 Medicare and $6 already received from another insurer. Outstanding sharing is $14. | $9 | $0 |

The output distinguishes Medicare credit from cash received. If Medicare credits $80 but disburses $78.40 on the New Jersey physician example, the state still pays $9 and provider cash totals $93.40. The remaining $5 in Medicare cost sharing is protected from collection. Unknown fees, an unsupported provider or service class, unverified facts and binding fractional-cent ceilings without a verified rounding rule return unresolved. The calculations exclude managed care, Medicare Part A, nominal Medicaid charges, denied claim lines and special institutional settlements. [Claim model](../../Rules/EasternCrossover.lean) · [Federal payment-in-full provision](https://www.govinfo.gov/content/pkg/USCODE-2023-title42/pdf/USCODE-2023-title42-chap7-subchapXIX-sec1396a.pdf)

## Illinois

The state establishes an 80% comparison rate for Medicare services outside its plan. It pays the full deductible and coinsurance on certain Medicare-covered drugs and supplies from pharmacy or DME providers. The exception requires separate evidence of the provider type and the item’s inclusion on the applicable list. The approved 2015 amendment restates these provisions on a page whose amendment concerned Medicare Advantage. Its effective date alone does not establish when each restated provision originated. [Illinois SPA 15-0011, p. 4](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/IL/IL-15-0011.pdf#page=4) · [Illinois general provider handbook, §120.2.1](https://www.illinois.gov/content/dam/soi/en/web/hfs/medicalproviders/handbooks/Chapter100GeneralHandbook.pdf#page=75)

Illinois identified a specific claims-processing error. On June 3, 2014, the MEDI crossover form began passing Medicare allowed as Medicare paid for affected noninstitutional and pharmacy provider submissions. HFS reported zero payments and rejections with code R36. It said the fix applied to claims submitted after June 26, 2014 at 4:07 p.m. and gave void-and-replace instructions. The state report identifies the affected submission mechanism and dates. It supplies no individual claims or amounts. The Lean witness gives a $15 difference for the first example if $100 allowed replaces $80 credited. [Illinois HFS system issue and resolution](https://hfs.illinois.gov/medicalproviders/systemissues/medicarecrossovers.html)

## Massachusetts

Chapter 54, approved October 17, 2023, required the Medicare rate for ground ambulance services subject to federal approval. Bulletin 387 announced January 1, 2024 as the service-effective date. CMS received the amendment on March 29, 2024 and approved it on May 31. A January 12 trip can therefore qualify under the later-approved amendment. The project obtained this copy on December 9, 2026. Setting the reviewer cutoff to January 2024 withholds it. Approval, implementation and project access have independent evidentiary requirements. [Session law](https://malegislature.gov/Laws/SessionLaws/Acts/2023/Chapter54) · [Bulletin 387](https://www.mass.gov/doc/all-provider-bulletin-387-ground-ambulance-medicare-crossover-claims-0/download) · [Signed 24-0010 transmittal, p. 3](https://www.medicaid.gov/medicaid/spa/downloads/MA-24-0010.pdf#page=3)

The October 1, 2024 successor retained the per-trip ground ambulance exception and added an aggregate supplemental payment. The December 2026 route prices the trip. An ordinary professional service remains subject to the state ceiling. Earlier bulletin 114 defined its January 2002 transition by **date the claim was received**, so the registry preserves that condition for historical investigation. [Successor SPA 24-0042, p. 6](https://www.medicaid.gov/medicaid/spa/downloads/MA-24-0042.pdf#page=6) · [130 CMR 450.318, p. 107](https://www.mass.gov/doc/all-250-amendments-to-the-administrative-and-billing-regulations-0/download#page=107) · [Bulletin 114](https://www.mass.gov/doc/all-provider-bulletin-114-payment-for-the-medicare-part-b-crossover-claims-repricing/download)

## New Jersey

The plan pays full Medicare sharing for qualifying ambulance services. The ordinary physician calculation uses the lower of the outstanding liability and the state fee less prior payments. The history accompanying NJAC 10:54-4.1(a)(2) locates a policy change on July 20, 1998. Rule R.1998 d.382 changed the comparison from “greater” to “less.” The 2026 readoption took effect February 17 and appeared in the March 16 Register. [Physician services, §10:54-4.1 and history, p. 40](https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_54%20%20PHYSICIAN%20SERVICES.PDF#page=40) · [2026 readoption](https://www.nj.gov/humanservices/notices/documents/rule-adoptions/10_54NoR%2858N.J.R.1194%28a%29%29.pdf)

The plan page’s printed identifier is 05-02-MA (NJ) and its printed predecessor is 03-06-MA (NJ). The neighboring handwritten transmittal identifier appears to read 03-06.MA. The same page records an effective date of January 1, 2005 and approval on June 15, 2005. These identifiers are retained for review. The first appearance of the discrepancy is unknown. [Stamped supplement, p. 307](https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/state-plan/Attachment4_Payments_and_Rates.pdf#page=307)

## Pennsylvania

The stamped payment page is effective January 1, 1998 and was approved July 24, 1998. It uses the state maximum for covered services and establishes a comparison rate of 80% of Medicare’s approved amount for Medicare-only services. It also specifies a separate rate for certain skilled nursing facility services outside this method. The state’s 1999 payment-in-full bulletin gives the example of a Medicare payment meeting or exceeding the Medicaid fee. The participating provider has no further collectible balance from the beneficiary. [Approved supplement, p. 44](https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/publications/documents/2023-medicaid-state-plan/0025-attachment-4-19b.pdf#page=44) · [55 Pa. Code §1101.64](https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter1101/s1101.64.html) · [Payment in Full, example 2](https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/publications/documents/forms-and-pubs-omap/d_004331.pdf)

## Reproduce the decisions

```sh
python3 scripts/payment_review.py replay ma-qmb-ground-ambulance-2024 --as-of 2026-12-09
python3 scripts/payment_review.py review ma-qmb-ground-ambulance-2024 --event service=2024-01-12 --as-of 2024-05-31
python3 scripts/payment_review.py corroboration il-qmb-part-b-crossover --as-of 2026-12-09
python3 scripts/payment_review.py replay nj-qmb-part-b-crossover --as-of 2026-12-09
```
