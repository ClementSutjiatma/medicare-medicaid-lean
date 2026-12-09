# Alabama Medicare lab coverage and payment, 2024 Q1

On February 1, 2024, a treating clinician documents that a patient with stage 3a chronic kidney disease is at risk for vitamin D deficiency and orders an initial 25-hydroxy assay for diagnosis or treatment. A qualified independent lab bills one assigned, separately payable unit of 82306 to Palmetto GBA, Alabama Part B contract 10112. Its billed charge is $45. When the national coverage review leaves this question to the contractor and all claim conditions are met, the example yields an allowed amount of **$29.60 before payment adjustments**. [Palmetto LCD L39391, version 6](https://www.cms.gov/medicare-coverage-database/view/lcd.aspx?lcdid=39391&ver=6) · [CMS Q1 rate release](https://www.cms.gov/medicare/payment/fee-schedules/clinical-laboratory-fee-schedule-clfs/files/24clabq1)

| Decision | Evidence used on this line |
|---|---|
| National and local authority | Applicable national determinations bind the contractor. `national_route=local` represents a reviewed finding that local policy governs this question and is consistent with national requirements. `national` redirects to the governing determination. `unknown` requests an authority review. [42 CFR §405.1060(a)](https://www.govinfo.gov/content/pkg/CFR-2023-title42-vol2/pdf/CFR-2023-title42-vol2-sec405-1060.pdf) |
| Place and diagnosis | L39391 version 6 lists contract 10112 and includes patients at risk with CKD stage III or greater. This model checks the initial-assay branch for clinician-documented stage 3a and the associated diagnosis `N18.31`. Other MACs, clinical indications and repeat tests require a separate review. [LCD service indications and jurisdictions](https://www.cms.gov/medicare-coverage-database/view/lcd.aspx?lcdid=39391&ver=6) |
| Billing and documentation | Companion article A59170 version 5 includes `N18.31` in group 1 for 82306 and specifies ordering-provider information and supporting records. A missing diagnosis returns an incomplete-claim result. [A59170 guidance and Group 1](https://www.cms.gov/medicare-coverage-database/view/article.aspx?articleId=59170&ver=5) |
| Amount | The `CLFS 2024 Q1V1.csv` member of CMS's `24CLABQ1.zip` lists the blank-modifier 82306 row at $29.60. For an assigned clinical lab test in this branch the allowed amount is the smaller of the fee schedule amount and actual charge. A $25 charge yields $25. [CMS data file](https://www.cms.gov/files/zip/24CLABQ1.zip) · [42 U.S.C. §1395l(a)(1)(D)(i)(II)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395l.htm) |

`order_and_documentation=yes` confirms a treating-practitioner order for this specific medical problem, the supporting clinical record, and the required ordering practitioner name and NPI. `line_prerequisites=yes` confirms Original Medicare coverage, assignment, a properly qualified billing lab, one unit of the specified assay, the absence of a competing payable panel or bundling edit, and separately payable status. Use `no` or `unknown` for an unmet or unresolved prerequisite. The example computes a covered-line allowance. Other insurance, sequestration, recoupments and payment history can change the final payment.

The MCD revision start dates are July 27, 2023 for the LCD and October 1, 2023 for the article. The rate file has a January 1, 2024 effective date and January 10 revision. All five editions were observed by December 9, 2026 in this project. Earlier historical reviewer access would need independent evidence. The MCD page hashes identify the exact HTML inspected. CMS may change page metadata for an archived policy without changing its clinical criteria. [Edition identifiers and hashes](local-coverage.json)

```sh
python3 scripts/payment_review.py calculate medicare-palmetto-vitamin-d \
  --event service=2024-02-01 --as-of 2026-12-09 \
  --input contract=10112 --input national_route=local \
  --input indication=initial-at-risk-ckd3a --input diagnosis=N18.31 \
  --input order_and_documentation=yes --input line_prerequisites=yes --input charge=4500
```

`palmetto_lab_witness` checks the two price outcomes and `national_precedes_local` proves that a governing national determination takes precedence for every input. The model delegates other diagnoses or jurisdictional circumstances for review. [Lean decision and controls](../../Rules/LocalCoverage.lean)
