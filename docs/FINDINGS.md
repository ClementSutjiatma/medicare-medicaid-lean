# Findings from the published rules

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
