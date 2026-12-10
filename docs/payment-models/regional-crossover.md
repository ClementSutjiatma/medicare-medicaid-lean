# Medicare Part B crossover in Arkansas, Maryland, Montana, Utah and Virginia

The methods price selected Original Medicare Part B services for full-benefit Qualified Medicare Beneficiaries in state fee-for-service Medicaid. The current review covers December 1–9, 2026. Arkansas also has separate July 2013 and October 2014 methods. Service date selects the rule. A separate reviewer cutoff and dated claim record determine what can be established retrospectively. The project obtained these source versions on December 9, 2026. [Source editions, digests and effective dates](regional-crossover.json)

| Example | State result | Unpaid sharing protected from collection |
|---|---:|---:|
| Arkansas outpatient hospital. Medicare allowed $100, credited $80 and assigned $20 coinsurance. State fee $90. | $10 in July 2013, $20 in October 2014 and December 2026 | $10 in 2013, $0 in the later periods |
| Maryland ordinary physician with the same $100, $80 and $90 amounts as the first example | $10, reproducing the plan’s worked line | $10 |
| Maryland physician. $20 deductible only, $80 Medicare credit, $80 state fee. | $20 | $0 |
| Montana outpatient hospital dialysis. $185 deductible, $65 coinsurance, $225 paid by another insurer. | $25 | $0 |
| Utah verified unpriced code. $100 Medicare allowed, $64 paid and $36 sharing. | $16, using an $80 comparison price | $20 |
| Virginia verified Medicare-only physician service, same Medicare amounts | $36 | $0 |

Every priced example assigns $0 of Medicare sharing to the beneficiary. The examples use synthetic claim records. Montana’s manual supplies the sharing and other-insurer amounts in the dialysis example. Its fixture supplies the reconciled Medicare allowance and cash. Provider cash, Medicare credit and state payment remain separate. [Lean calculation and witnesses](../../Rules/RegionalCrossover.lean)

## Arkansas’s payment change and approval record

AR 13-004 capped inpatient and outpatient hospital sharing at the difference between the state rate and Medicare payment beginning July 1, 2013. AR 14-017 restored full sharing for the reviewed outpatient hospital service beginning October 1, 2014. AR 15-0008 restored a cap for **Part A inpatient hospital services** on January 1, 2016. The later amendment kept full Part B payment. The March 2024 sustainability review described full payment for physicians and hospital outpatients and projected savings from a possible cap. Those projections are evidence of a proposal. They do not establish improper claims or adoption. [2013 approval and calculation](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AR/AR-13-004-Ltr.pdf) · [2014 QMB-plus grid, p. 4](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AR/AR-14-017.pdf#page=4) · [2016 plan, pp. 4–5](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AR/AR-15-0008.pdf#page=4) · [2024 review, pp. 126–128](https://humanservices.arkansas.gov/wp-content/uploads/AR-Medicaid-Sustainability-Review_Final-Report-Draft-3.26.24.pdf#page=126)

**The CMS directory and the 2014 letter both print January 23, 2014 as the approval date.** The letter describes a submission dated December 18, 2014. Its accompanying CMS-179 gives that same receipt date in box 17, leaves box 18 blank, and gives October 1, 2014 as the effective date in box 19. Box 9 of the successor CMS-179 specifically identifies TN 14-17 and gives January 23, **2015** as its approval date. The registry retains each observation and attributes the reconstructed approval date to that later document. No dated receipt establishes when the directory first displayed the earlier year. [CMS listing](https://www.medicaid.gov/medicaid-spa/2019-12-09/29296) · [2014 letter and CMS-179, pp. 2–3](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AR/AR-14-017.pdf#page=2) · [2016 successor CMS-179, p. 3, box 9](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AR/AR-15-0008.pdf#page=3)

## Maryland

Maryland pays the full physician deductible. It caps ordinary coinsurance at the remaining Medicaid fee. It pays full coinsurance for specified exceptions, including qualifying mental health, anesthesia and by-report services. The approved state plan took effect July 1, 2010. The physician regulation expressly applies the coinsurance change to **services from August 1, 2010** and makes it subject to state budget limitations. The method requires verified applicability and uses the overlapping exception classes in the two texts. It leaves ordinary lines with both deductible and coinsurance unresolved pending evidence of the order of allocation. [CMS approval](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MD/MD-10-11-Ltr.pdf) · [Approved payment formula and example](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MD/MD-10-11-Att.pdf) · [COMAR 10.09.02.07(H)–(I)](https://regs.maryland.gov/us/md/exec/comar/10.09.02.07)

## Montana

Ordinary professional billing uses the Medicaid ceiling. An eligible outpatient hospital billing its facility service receives the full deductible and coinsurance. The dialysis method is confined to the intersection of the outpatient institutional plan provision and the dialysis billing manual. It deducts another insurer’s known payment from the outstanding sharing. Additional FQHC, RHC, Tribal, inpatient ancillary and nursing facility rules require their own pricing facts. [Approved MT 22-0007, p. 6](https://www.medicaid.gov/medicaid/spa/downloads/MT-22-0007.pdf#page=6) · [Physician-Related Services Manual](https://medicaidprovider.mt.gov/manuals/physicianrelatedservicesmanual) · [Dialysis Clinic Services Manual, payment examples](https://medicaidprovider.mt.gov/manuals/dialysisclinicservicesmanual)

## Utah and Virginia

Utah uses 80% of the Medicare price when an otherwise eligible claim code has no Medicaid price. A non-room-and-board nursing facility claim missing a required line HCPCS code uses 80% of the **total claim** Medicare allowance. Missing lookup evidence leaves the result unresolved. For anesthesia, Utah multiplies Medicare units by 1.25 and rounds upward. Four units become five, five become seven, and 1.5 becomes two. This component returns units. Pricing in dollars additionally requires the applicable anesthesia fee and other pricing facts. [UT 13-023, p. 5](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/UT/UT-13-023.pdf#page=5) · [Utah consolidated plan](https://medicaid.utah.gov/stateplan/spa/A_4-19-B.pdf) · [Utah provider manual](https://medicaid-documents.dhhs.utah.gov/Documents/manuals/pdfs/Medicaid%20Provider%20Manuals/All%20Providers%20General%20Information%20Section%20I/AllProvidersGeneralInfo_Section_1.pdf)

Virginia’s approved supplement and administrative code apply state rates for covered services and Medicare rates for verified Medicare-only services. The state expressly records that it has no special Medicare-only rates. The independently documented coverage status determines which comparison is appropriate. [Approved VA 98-07](https://www.dmas.virginia.gov/media/3381/419b-s2-payment-rates-other-types-of-care-medicare-part-a-b-deductible-coinsurance.pdf) · [12VAC30-80-170](https://law.lis.virginia.gov/admincode/title12/agency30/chapter80/section170/) · [QMB-plus eligibility provision](https://law.lis.virginia.gov/admincode/title12/agency30/chapter10/section320/)

## Reproduce the examples

```sh
python3 scripts/payment_review.py replay ar-qmb-hospital-outpatient-2013 --as-of 2026-12-09
python3 scripts/payment_review.py replay ar-qmb-hospital-outpatient-2014 --as-of 2026-12-09
python3 scripts/payment_review.py corroboration ar-qmb-hospital-outpatient-2014 --as-of 2026-12-09
python3 scripts/payment_review.py replay ut-qmb-anesthesia-units --as-of 2026-12-09
```
