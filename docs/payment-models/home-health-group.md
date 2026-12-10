# Medicare home health HIPPS classification in CY 2025

Given a final 0329 or corrected 0327 home health claim, its matched OASIS assessment and the Medicare system’s period-timing and admission-source determination, the method calculates all five HIPPS characters. It then looks up the assigned weight and low-utilization payment adjustment (LUPA) visit threshold. Providing separate payment facts passes the assigned code to the [CY 2025 final payment calculation](home-health-value.md). A replacement is priced on its own underlying facts. Settlement against the original paid claim requires separate evidence.

## Source editions and dates

| Claim From date | CMS version | Posted | Reviewer verified |
|---|---|---|---|
| January 1 through September 30, 2025 | 06.0.25 | November 4, 2024 | December 9, 2026 |
| October 1 through December 31, 2025 | 06.1.25 | August 15, 2025 | December 9, 2026 |

The November 27, 2024 transmittal originally directed contractors to use version 06.1.25 from April 1. CMS later rescinded it. The May 9, 2025 transmittal explains that no April update was needed and adopts that version for October. The rescission PDF retains the original November date in its header. This project has no separate date of first public access for that PDF. The June 2025 GUI replacement contains a graphical application and its README. The code and date ranges above come from the production grouper editions. [CMS grouper releases](https://www.cms.gov/medicare/payment/prospective-payment-systems/home-health/home-health-grouper-software) · [January instruction](https://www.cms.gov/files/document/r12793cp.pdf) · [Original April instruction](https://www.cms.gov/files/document/r12982cp.pdf) · [Rescission](https://www.cms.gov/files/document/r12982cp.pdf-0) · [October instruction](https://www.cms.gov/files/document/r13214cp.pdf)

The archived outputs record the edition checksum, diagnosis table row, subgroup row, applicable interaction rows, assigned HIPPS row, case-mix weight and LUPA threshold. The service dates choose the legal interval and software edition. The reviewer or public cutoff independently selects available sources. The dated claim, matched assessment and FISS history can each separately withhold classification.

## Claim fields and assigned code

- **Position 1.** Enter the verified FISS determination of early or late, and occurrence code 61 or 62 for an eligible institutional stay. Use `community` for a verified community referral. Reconstructing timing or occurrence codes from a beneficiary’s prior claims is a separate step.
- **Position 2.** The claim principal diagnosis supplies a clinical group. A qualifying first secondary diagnosis can replace it. The procedure checks the selected edition’s ICD-10-CM table, principal restrictions and primary-awarding flag. A matched row can also identify a code-first sequencing condition for clinical review.
- **Position 3.** Seven OASIS items, M1800 through M1860, contribute response-specific points. M1033 adds 12 points when at least four of the first seven risks are present. Responses 8 and 9 do not count toward four. The tenth response, none of the above, is mutually exclusive with the others. The group-specific inclusive low and high cutoffs produce low, medium or high.
- **Position 4.** Up to 24 secondary diagnoses are evaluated in claim order. Exclude the promoted diagnosis and diagnoses in the principal diagnosis’s own ICD-10-CM subchapter. A qualifying pair overrides a low subgroup. An ordinary validly formatted secondary code absent from a single edition makes no contribution. A code absent at a boundary-spanning claim’s From date is routed for predecessor review.
- **Position 5.** The CMS placeholder is 1 for these editions.

The January and October archives contain 74,260 and 74,719 ICD-10-CM rows. Each contains 119 comorbidity subgroup records and 94 interaction rows. Lean derives the functional score, threshold, same-subchapter exclusion, high-before-low priority and assignment. The lookup reads the official edition’s diagnosis and interaction files from the verified cache. A supplied dated assessment establishes acceptance and matching. The model does not reconstruct clinical coding, admission history, OASIS acceptance, complete warning/return-code diagnostics or cross-edition predecessor assignment. The current wrapper covers periods that start and end in 2025. [CMS HH PPS Grouper Software](https://www.cms.gov/medicare/payment/prospective-payment-systems/home-health/home-health-grouper-software)

## A reproducible 44-point documentation discrepancy

The January package’s Installation and User Manual, table 6, places behavioral health in the high tier at 44 points. The final rule’s table 8 and both official runtime tables classify 44 as medium and 45 as high. Table 6 in the October manual agrees with the final rule. Both official CMS Java executables independently returned the following codes for synthetic early community periods with principal diagnosis F33.1, no secondary diagnoses, and M1033 reporting none of the above. [Final rule, 89 FR 88354, table 8](https://www.govinfo.gov/content/pkg/FR-2024-11-07/pdf/2024-25441.pdf) · [January and October software and user manuals](https://www.cms.gov/medicare/payment/prospective-payment-systems/home-health/home-health-grouper-software)

| Functional points | M1800/1810/1820/1830/1840/1850/1860 | Java and Lean HIPPS | CY 2025 weight |
|---|---|---|---|
| 43 | 0/0/2/5/0/2/4 | 1FB11 | 0.9916 |
| 44 | 0/0/2/5/2/0/4 | 1FB11 | 0.9916 |
| 45 | 0/0/0/5/2/2/4 | 1FC11 | 1.0912 |

Both HIPPS codes have a four-visit LUPA threshold. With four covered visits, satisfactory quality reporting, Autauga County, and a full period without an outlier, the two unadjusted bases are $1,807.05 and $1,988.55. The $181.50 difference measures the hypothetical consequence of following the January manual at 44 points. Establishing an actual payment error would require a matched assessment, the submitted and system-assigned HIPPS, contractor history and remittance. CMS’s own executable followed the final rule in these tests. The independent comparison also reproduces all 200 records in the two editions’ main test files, including 19 for which CMS assigned no HIPPS.

## Reproduce the 44-point case

```sh
python3.11 scripts/home_health_group.py --cache "$PAYMENT_EVIDENCE_DIR" \
  --period-start 2025-05-01 --period-end 2025-05-30 --as-of 2026-12-09 \
  --claim-record 2025-06-01/synthetic-claim --assessment-record 2025-05-01/matched-oasis \
  --timing-record 2025-06-01/synthetic-fiss --bill-type 0329 --timing early --referral community \
  --principal F33.1 --risk 0000000001 --adls 0/0/2/5/2/0/4
```

Repeat `--secondary` in original claim order to supply diagnoses. Pass `--payment-facts FILE.json` to calculate a payment. The JSON fields are `ccn`, `fips`, `eligibility`, `quality`, `first_visit`, `period_class`, `span_days`, `visit_lines`, `agency_record`, `prior_payments` and `prior_outliers`. The assigned code, claim record, service dates and review cutoff pass directly to the payment calculation.
