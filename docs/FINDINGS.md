# Findings from the published rules

## What the December 9, 2026 build exposes

CMS left one hospital’s wages out of the FY2025 rural Missouri inpatient rehabilitation wage index. In the replay, changing only that index from 0.7887 to 0.7941 changes a ten-day stay from **$13,775.89 to $13,841.57**, a $65.68 difference in the prospective payment component. CMS identifies hospital 260163 as the omitted wage-data contributor. The simulated stay uses a different provider, 26T025. Establishing an actual underpayment would require the provider’s original remittance, the wage table its contractor used and any later adjustment. [CMS correction, effective October 1 and published October 2, 2024](https://www.govinfo.gov/content/pkg/FR-2024-10-02/pdf/2024-22497.pdf) · [Inputs, calculations and evidence](payment-models/inpatient-rehab.md)

| Finding | Evidence and limits |
|---|---|
| For 1,284 agencies, the published 2025 home health adjustment and historical provider file disagree for May 30. | A comparison against the separately archived October 2025 provider file reproduces the same discrepancy for 1,271. For two other agencies the October file agreed with the public percentage, and the later export contains a retroactively effective record updated in 2026. A final agency performance report and MAC claim history could establish which amount was applied. [Three-source comparison](payment-models/home-health-value.md#retrospective-source-comparison) |
| An Illinois crossover form passed the wrong Medicare amount. | Illinois reports the defect began June 3, 2014 and was fixed for claims submitted after 4:07 p.m. on June 26. In a synthetic replay, substituting the allowed amount for the amount paid suppresses $15 in Medicaid payment. New Jersey separately dates the change from “greater” to “less” in its physician comparison to July 20, 1998. [Official state reports and calculation](payment-models/eastern-crossover.md) |
| CMS corrected the FY2025 rural Missouri wage input for skilled nursing. | On the same facility, assessment and covered day, the gross amount increases $4.61. The correction was filed for public inspection September 27, effective October 1 and published October 2, 2024. [Correction history and CMS Pricer comparison](payment-models/snf-pdpm.md) |
| Home health manual step 4 reverses the regulatory subtraction. | A literal reading gives negative $652.00 on the synthetic case, while the CMS Pricer and regulatory method pay an eligible $521.60 outlier. The same reversed wording appears in a transmittal issued December 17, 2001. Its presence on that date does not establish its first introduction or any claim harm. [Dates, authorities and calculator comparison](payment-models/home-health.md) |
| CMS gave providers and contractors different expectations for referred 2022 lung-screening claims. | The April contractor instruction permits adjustment. The May provider article promises adjustment on referral. Both refer to services February 10 through October 3, 2022. An actual contractor disposition requires claim evidence. [Instructions and replay](payment-models/lung-screening.md) |
| Two state-plan listings differ from the underlying record. | Alabama’s signed form and letter establish an approval date one day earlier than the listing. A follow-up check of 18 CMS listings across ten states found that all 18 approval-file links returned aggregate statistics. Minnesota’s compiled plan supplies the stamped page for its crossover amendment. [18 listing comparisons](SPA-APPROVAL-LINKS.md) [Source comparison and limits](payment-models/additional-crossover.md) |
| Texas added two professions to its full-payment manual in March 2024. | TMHP records the addition of counselors and marriage and family therapists. The approved crossover page found in the search still names three earlier professions. A synthetic April 2025 line yields $0 or $20 from Medicaid, depending on the governing rule, and $0 from the beneficiary. The provider-specific authorization and first service date are unresolved. [Authority trace and replay](TEXAS-COUNSELOR-CROSSOVER.md) |
| Four state-plan directory entries give effective years in the first millennium. | The corresponding CMS approval documents put the effective dates in 2021 or 2024. Reading the directory literally would select the wrong historical window. The discrepancy can be reproduced against the archived entries and approved pages. [Four source comparisons](SPA-DATE-AUDIT.md) |
| A retroactive New York payment change underpaid some physician-administered drug crossovers. | The state reported the eMedNY problem. July 1, 2015 dates the affected services, January 2016 dates the reported implementation month, and April 2016 dates the public correction report. The first faulty system edit and individual adjusted claims remain unknown. [State notice](https://healthweb-back.health.ny.gov/health_care/medicaid/program/update/2016/2016-04.htm) |
| A CMS teaching slide and the Medicaid regulation send an exact 4.00% cut down different review paths. | Given the other qualifying facts, the regulation permits the initial analysis at exactly 4%. The slide's wording calls for additional analysis. The witness establishes a documentation discrepancy. Showing that a state was sent down the wrong path requires an actual submission and CMS decision. [Comparison and replay](#exactly-4-changes-which-medicaid-access-analysis-a-teaching-slide-suggests) |
| A generic Medicare cost-sharing formula gives the wrong amount for at least one state. | In an April 2025 scenario with $80 deductible, $4 coinsurance, $16 paid by Medicare and a $50 Medicaid allowance, Texas owes $80 and Florida owes $34. Both protect the QMB from collection. This is lawful state variation. An error would arise if an implementation applied the wrong state's formula. [Approved plans and calculations](payment-models/southern-crossover.md) |

### What the build still cannot establish

- **Historical knowledge.** All 80 Medicare/Medicaid methods select their required edition set for their checked-in example dates at the December 9, 2026 reviewer cutoff. At the *latest legal event in each example*, **0 of 80** have evidence of access to every required edition by this project reviewer. Only **3 of 80** have complete public-access evidence by those event dates. Agencies and reviewers may have had earlier access. Missing proof in this archive prevents the project from attributing that knowledge to them. Some individual documents and published corrections have earlier access evidence even when the complete set is unavailable.
- **Current jurisdictional reach.** Thirteen of the 56 indexed Medicaid jurisdictions have an executable QMB crossover method for selected claims. Seven of the eighteen methods cover a December 9, 2026 service in Alabama, Illinois, Massachusetts, Minnesota, New Jersey, Ohio and Pennsylvania. A state can have multiple provider, benefit, payer and contract exceptions within one month. [Jurisdiction inventory](../scripts/policy_inventory.py) · [Scope by service and state](MEDICARE-MEDICAID-WORKFLOWS.md)
- **Unimplemented provisions.** Of the 3,931 federal section records in the original section index, 77 have a partial model link and 3,854 are indexed only. Those counts describe links to sections. A partially linked section can still have many unencoded clauses. The edition-specific GovInfo XML inventory has a different denominator. [Source layers](PAYMENT-SOURCE-COVERAGE.md) · [Edition counts](FEDERAL-CORPUS.md)
- **Actual claims and causation.** The new home health method needs an established patient group. The agency factor can be applied when the source evidence agrees. Appeals, later settlement and complete IRF remittances require additional records. The high-cost outlier methods cover verified 2025 inputs and the IRF repricing path calculates approved principal. For a beneficiary-level finding the project needs dated eligibility, classification, rates and the original and corrected adjudications. An agency admission of a table error can establish its existence even when the number of affected claims and total loss remain unknown.

Run the following after installing the repository toolchain. The source-packet audit counts each method once, on its checked-in example events. It separately evaluates rule editions, access audience and cutoff. It does not measure how many individual claims were paid correctly.

```sh
lake build
lake env lean --run Main.lean
python3 scripts/payment_gap_audit.py --as-of 2026-12-09 --crossover-service 2026-12-09 --details
python3 scripts/policy_inventory.py summary
python3 scripts/policy_inventory.py jurisdictions
```

## A Medicare benefit period can cross January 1

The CMS Blue Button description for BENE_TOT_COINSRNC_DAYS_CNT associates a benefit period with a calendar year. Under 42 CFR 409.60(b), a benefit period ends following at least 60 consecutive days outside the specified inpatient settings. Section 409.61 ties the regular hospital-day count to the benefit period. These descriptions differ if implemented literally.

Suppose a patient used 60 countable hospital days, left on December 30, and was readmitted on January 2 for otherwise covered care. December 31 and January 1 supply two full intervening days. The next day is in the coinsurance tier. Resetting the count on January 1 puts the same day in the full-benefit tier. A second example with a 60-day gap entirely within one year gives the opposite result.

Lean checks both witnesses in `Rules/Medicare.lean` under `january_readmission_disagrees` and `same_year_readmission_disagrees`. The evidence establishes a documentation discrepancy. Whether a live payer follows the mistaken interpretation would require its actual logic or decisions.

Sources are [the CMS data dictionary](https://bluebutton.cms.gov/resources/variables/bene_tot_coinsrnc_days_cnt/), [42 CFR 409.60](https://www.ecfr.gov/current/title-42/section-409.60), and [42 CFR 409.61](https://www.ecfr.gov/current/title-42/section-409.61). The source bundle contains the data dictionary and pinned regulatory text.

## A one-cent difference can change a reserve-day election

Section 409.83(c)(2) addresses a daily charge below the applicable reserve coinsurance. Section 409.65(b) separately deems a beneficiary to have declined reserve days when the average daily charge is equal to or below the coinsurance amount. Implementing only the first comparison misses equality in a one-day case. Lean proves the difference for any representable deductible under `reserve_equality_boundary`. This example illustrates the interaction of compatible provisions.

## A rounded Medicaid performance measure can pass incorrectly

Under 42 CFR 447.45(d)(2)–(3), evaluate the 30-day and 90-day percentages on the qualifying cohort. Of 201 claims, 180 paid by day 30 is about 89.55%. Rounding to the nearest whole percent displays 90%. The 30-day threshold still fails. The Lean function tests exact integer cross-products and rejects inconsistent counts. See `rounded_percent_witness`.

## Ending a waiver protection requires a separate coverage decision

New York's November 2024 MRT approval protects qualifying children through the end of their sixth-birthday month, subject to exclusions and exceptions in Attachment R. Its terms call for renewal and consideration of eligibility on other bases. A program that automatically terminates Medicaid on the sixth birthday would skip both steps. The dated example in `Rules/ChildCoverage.lean` checks the birthday month and the next month. Determining a child's actual coverage also requires other applicable benefits and protections.

Source: [New York MRT approval and Attachment R](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ny-medicaid-rdsgn-team-dmnstrtn-appvl-11142024.pdf).


## A directory label can hide a changed state rule

The CMS directory for North Dakota waiver 0842 displays revision R03.00. Its approved application archive contains two revisions. Appendix B-1 of R03.00, effective November 1, 2023, gives the autism subgroup an age range of 0–17. R03.01, effective November 1, 2025, changes the range to 0–20. The current summary references the expanded range. An 18-year-old therefore fails this age condition on October 31, 2025, and passes on November 1. Other eligibility conditions still apply.

Lean checks the date-sensitive difference in `Rules/NorthDakota.lean`. Both PDFs are in `evidence/waiver-applications/82786.zip`. A similar comparison between the original Indiana application and an amended version explains why a summary may differ from the base PDF. Always compare the edition in force on the service date.

Source: [CMS waiver 82786 and approved application](https://www.medicaid.gov/medicaid/section-1115-demo/demonstration-and-waiver-list/82786).

## Reading the broader source comparisons

`docs/approval-age-checks.csv` compares extracted numeric Appendix B-1 subgroup rows against the CMS summary with the matching directory title. Ten subgroup rows across six waiver records showed numerical differences requiring interpretation. Different subgroups, later amendments, additional eligibility criteria, and checkboxes lost in PDF text extraction can all explain a difference. The table records individual comparisons rather than asserting ten legal errors. An empty maximum-age cell is left unresolved. The North Dakota comparison above was checked against both original PDFs.

## Exactly 4% changes which Medicaid access analysis a teaching slide suggests

On May 7, 2024, slide 70 of the CMS Medicaid and CHIP All State Call summarized the spending test for a proposed fee-for-service rate reduction as “reduction <4%”. The final rule published May 10, effective July 9, uses “no more than a 4 percent reduction”. The regulation applies separately to each affected benefit category and includes the cumulative effect of payment changes during the state fiscal year. The two formulations differ at precisely 4%. [CMS presentation, slide 70](https://www.medicaid.gov/resources-for-states/downloads/covid19allstatecall05072024.pdf#page=70) · [Final rule](https://www.govinfo.gov/content/pkg/FR-2024-05-10/pdf/2024-08363.pdf) · [42 CFR 447.203(c)(1)(ii), 2025 edition](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec447-203.pdf)

The synthetic October 15, 2025 submission affects one professional-services category. Its projected Medicaid base and supplemental rates total $80 against $100 for comparable Medicare services. All affected categories are included and the public process yielded no significant unaddressed access concerns. With baseline spending of $100 and projected spending of $96, the regulation allows the initial analysis and assurances. Reading the slide literally would send the state to additional analysis. Reducing projected spending by one more cent produces a 4.01% reduction and triggers additional analysis under the regulation too. Lean checks both outcomes in `Rules.AccessReview.four_percent_witness`. [42 CFR 447.203(c)(1)–(2)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec447-203.pdf) · [42 CFR 447.204](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec447-204.pdf)

This is a documented discrepancy in teaching material. May 7 dates the artifact showing the wording. The point when the wording was introduced remains unknown. December 9, 2026 is the recorded public and reviewer access date for the exact files. The slide is retained as validation evidence. An actual adverse decision would need a dated state submission and CMS correspondence showing how the agency applied the test. No such denial or individual payment error is established by this example. [Source registry and retrospective evidence](payment-models/access-review.json)

## New York reported underpayments after a retroactive crossover change

New York changed its ordinary Part B crossover method for services from July 1, 2015, and later implemented the change retroactively in eMedNY. In April 2016 the state reported that some physician-administered drugs had received too little and identified the full coinsurance treatment and planned reprocessing. For a verified $20 coinsurance amount, the corrected example yields $20 Medicaid and $0 patient liability. An actual adjustment for an individual claim requires its original remittance and reprocessing record. A separate State Comptroller audit concerns errors in the Medicare payment input. [State notice and model](payment-models/state-crossover.md)

## GAO identified incomplete implementation of prenatal third-party billing

Congress removed the special prenatal Medicaid pay-and-recover rule on February 9, 2018. GAO's August 2019 review found four of nine selected states reported fully implementing the change and identified incorrect June 2018 CMS guidance. CMS subsequently issued corrected instructions. The Lean comparison holds the claim facts fixed around the statutory change and prices a later primary adjudication. The nine-state report cannot establish which individual claims were affected, their dollar loss, or when a system configuration was first edited. [Legal change, public report and retrospective replay](payment-models/third-party.md#replay-the-law-change-and-compare-the-subsequent-reports)


## CMS corrected a published 2025 dialysis add-on

The November 2024 final rule published $0.4601 per base dialysis treatment for the post-TDAPA Korsuva add-on. CMS subsequently issued a corrected instruction for 2025, and in its July 2, 2025 Federal Register publication attributed the original figure to a calculation error. The corrected value is $0.4684. For a February treatment at unit patient case mix, the difference is $0.0083 before rounding. The ledger can reconstruct the original public figure at a February cutoff and the corrected figure once documented by July 2, while keeping the service date fixed. The agency's statement establishes the calculation error. An individual remittance or the first date a contractor used either rate requires separate evidence. [Historical query](../README.md#reconstruct-a-published-correction) · [CMS explanation, 90 FR 29353](https://www.govinfo.gov/content/pkg/FR-2025-07-02/pdf/2025-12368.pdf)
