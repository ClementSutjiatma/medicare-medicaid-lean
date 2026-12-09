# Medicare lung cancer screening under NCD 210.14

On February 9, 2022, a 50-year-old current smoker with 20 pack-years fell below both national thresholds for low-dose CT (LDCT) screening. On February 10 the same facts met both thresholds. The upper age remained 77. A covered preventive screening still required an asymptomatic beneficiary, an order and a qualifying facility and reader. The deductible and coinsurance for the screening were waived. This is a change in coverage for Original Medicare Part B. [2015 determination](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/downloads/r185ncd.pdf) · [2022 determination](https://www.cms.gov/files/document/r11388ncd.pdf#page=6)

| Claim fact | Before February 10, 2022, from February 5, 2015 | From February 10, 2022, through the reviewed November 29, 2026 snapshot |
|---|---|---|
| Age and smoking history | Age 55–77, at least 30 pack-years | Age 50–77, at least 20 pack-years |
| Smoking status and symptoms | Current smoker or quit within 15 years, asymptomatic | Same |
| Order and counseling | Documented written order with date of birth, actual pack-years, smoking and quit history, asymptomatic statement and ordering NPI. Physician or qualified PA, NP or CNS. Detailed eligibility and shared decision-making documentation applies for a first scan and for a counseling visit elected for a repeat scan. | LDCT order required. Before the first scan a documented visit must establish eligibility, use a decision aid, and address adherence, comorbidities, willingness or ability to pursue diagnosis and treatment, and smoking counseling. The former practitioner restriction was removed. |
| Reading radiologist | Board certified or eligible, documented diagnostic radiology and radiation safety training, participation in at least 300 chest CT acquisitions in the preceding three years as specified by CMS, and continuing medical education | Board certified or eligible with the American Board of Radiology or an equivalent organization |
| Facility | Size-adjusted radiation dose protocol, standardized nodule reporting, smoking cessation resources for current smokers, and collection and submission of required data to a CMS-approved registry | Standardized nodule identification, classification and reporting |

The input for the original counseling visit covers the five discussion topics in the original text (benefits and harms, follow-up testing, overdiagnosis, false positives and radiation), the detailed eligibility determination, and furnishing the order when appropriate. The original facility dose input covers the standard-size limit of 3.0 mGy and size adjustments. Each flag requires documentary evidence for the relevant scan. Use the whole-number floor of documented pack-years for the two integer thresholds. A quit-history classification is supplied from the clinical record. A prior paid screening and a prior screening of any kind are separate facts. Twelve calendar-month indices between the two paid screening months leave eleven complete intervening months. An early repeat routes to MAC review of the frequency edit. [Original claims manual](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/downloads/R3374CP.pdf) · [Revised claims manual, chapter 18 §220](https://www.cms.gov/files/document/r11388cp.pdf)

## From screening to the January 2025 office payment

The pricing method applies the national criteria, then looks up the published participating rate for an assigned, unmodified global office line (71271). In the Iowa example, carrier 05102 and locality 00 select PFALL25 row 671495 and a **$125.75** fee. Medicare's gross amount is **$125.75** for a $150 charge and **$100** for a $100 charge. The beneficiary owes **$0** in both examples. The lookup covers all 109 carrier/locality pairs in the January file. [CMS fee release](https://www.cms.gov/files/zip/pfrev25a-updated-01/10/2025.zip) · [CMS RVU release and setting indicator](https://www.cms.gov/files/zip/rvu25a-updated-01/10/2025.zip) · [42 CFR 410.152](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-sec410-152.pdf)

The price uses a single global service where the participating entity furnishes both components. It assumes an ordinary payable claim, correct site, code and billing particulars, and no other payer or separate payment adjustment. It computes the gross amount before sequestration and final remittance. Separate professional or technical components, hospital outpatient pricing, a counseling-only line, and diagnostic imaging require their own rules. Missing clinical facts, claim records first seen after the cutoff, and unsupported fee localities withhold the affected decision. [Lean calculation](../../Rules/LungScreeningCLI.lean) · [Rebuild the rate rows from CMS files](../../scripts/ldct_fees.py)

## A difference in the instructions for earlier claims

For services February 10 through October 3, 2022, CMS instructed contractors to refrain from searching for LDCT claims. For a claim a provider brought to their attention, business requirement 12691-04.3 permits an adjustment. CMS's provider article tells the provider to expect an adjustment. Its release history dates that statement to May 3, 2022. The underlying coverage change took effect February 10. The transmittals are dated April 29, with an October 3 implementation date. The project verified the files on December 9, 2026. [Contractor instruction, BR 12691-04.3](https://www.cms.gov/files/document/r11388cp.pdf#page=3) · [Provider guidance and release history, p. 2](https://www.cms.gov/files/document/mm12691-national-coverage-determination-ncd-21014-reconsideration-screening-lung-cancer-low-dose.pdf#page=2)

The transition replay preserves both statements, a dated record of whether the provider referred the claim, and an empty field for the actual adjustment. Establishing what happened on a particular claim requires the original remittance, the referral and the contractor's response or adjusted remittance. The cited documents establish neither the number of claims affected nor an unreported payment error.

```sh
lake build
python3 scripts/payment_review.py replay medicare-ldct-screening --as-of 2026-12-09
python3 scripts/payment_review.py replay medicare-ldct-global-price-2025-jan --as-of 2026-12-09
python3 scripts/payment_review.py replay medicare-ldct-transition-review --as-of 2026-12-09
python3 scripts/ldct_fees.py --cache ../payment-evidence | diff - Rules/LungScreeningFees.lean
```
