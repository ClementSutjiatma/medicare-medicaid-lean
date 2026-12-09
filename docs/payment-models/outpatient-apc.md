# Original Medicare hospital outpatient APC payment, Q1 2025

One qualifying on-campus service under code **93306** at hospital **010011** illustrates the difference between the national and geographic rates. January Addendum B assigns the code to APC **5524** with status **S**. Addendum A confirms **$548.30**. The applicable corrected Table 2 hospital row shows an OPPS wage index of **0.8376**. Wage-adjusting 60% and leaving the other 40% at the national rate yields **$494.873648**. With the standard minimum copayment, a satisfied Part B deductible and all ordinary facts established, the statutory beneficiary share is **$98.9747296** and Medicare's share is **$395.8989184** before remittance rounding. The CMS source rows are real; this is an illustrative service.

## Run the lookup

Use a local evidence cache containing the hash-identified CMS archives. Keep the licensed code tables in the local cache. The tool returns only the selected keys, rate inputs, archive or member identifiers, line numbers, and digests. Source coverage and access are checked before the lookup. Public posting dates and project observation dates are distinct from the service dates.

```sh
python3 scripts/payment_evidence.py "$EVIDENCE" --method medicare-opps-apc-q1-2025
python3 scripts/outpatient_apc.py --cache "$EVIDENCE" --service 2025-02-01 \
  --as-of 2026-12-09 --hcpcs 93306 --ccn 010011 --standard-line yes
```

**January source coverage.** Addendum B contains 18,561 unique five-character HCPCS keys. Addendum A contains 993 unique APC keys. The following counts are the code rows that pass this model's table checks, before claim, facility and coverage eligibility. Together they address 78 distinct clinical APCs. [CMS January Addendum A](https://www.cms.gov/medicare/payment/prospective-payment-systems/hospital-outpatient-pps/quarterly-addenda-updates/january-2025-addendum) · [CMS January Addendum B](https://www.cms.gov/medicare/payment/prospective-payment-systems/hospital-outpatient-pps/quarterly-addenda-updates/january-2025-addendum-b)

| Addendum B status | Total code rows | Pass ordinary minimum-copay branch | Claim requirement |
| --- | ---: | ---: | --- |
| S | 667 | 581 | Otherwise separately payable service |
| T | 1,049 | 1,037 | One undiscounted primary procedure |
| V | 21 | 20 | Qualifying separately payable visit |
| Combined | 1,737 | 1,638 | Matching A/B rate, positive clinical APC weight and ordinary minimum copayment |

**Service and site.** The reviewer must establish Original Medicare coverage, a standard on-campus hospital outpatient facility claim at an IPPS hospital paid under OPPS, full hospital outpatient quality reporting update, one unit, and applicable encounter and modifier edits. A hospital's presence in Table 2 does not establish any of these. The branch excludes off-campus or site-neutral adjustments, ASC, CAH, non-IPPS and nonstandard facilities, rural or cancer-hospital adjustments, nonstandard modifiers, multiple-procedure reductions, pass-through, outlier, hospital copayment elections, state models and other case-specific adjustments. For an unestablished prerequisite use `--standard-line unknown`. [CMS CY 2025 final rule, sections II.C, II.H and II.I](https://www.govinfo.gov/content/pkg/FR-2024-11-27/html/2024-25521.htm)

**Wage.** CMS directed contractors to use the corrected FY 2025 low-wage-policy values for CY 2025 OPPS. The model uses the **With Quartile and Cap** column of **CMS-1808-CN Tables 2.txt**. The outer CMS archive contains a separate interim-final member whose inpatient index can differ for the very same CCN. Here the interim-final inpatient row shows 0.7742 and a separate 0.7764 inpatient transition comparator. Neither value enters this OPPS calculation. The reviewer must confirm there is no separate CY-specific outpatient provider-file cap, special wage index, reclassification change or out-migration adjustment beyond the selected row. The program excludes Alaska, Hawaii, Maryland and Puerto Rico geographically. Missing or duplicate keys require review. [CMS Change Request 13933, section 20](https://www.cms.gov/files/document/r13032cp.pdf) · [CMS hospital wage archive](https://www.cms.gov/files/zip/fy-2025-ipps-final-rule-tables-2-3-and-4a-and-4b.zip)

**Claim-dependent statuses.** The snapshot has 2,227 packaged N codes, 3,141 J1 and 13 J2 comprehensive-APC codes, plus Q1/Q2/Q3/Q4 conditional or composite statuses. Even where the tables print a national price, these codes require the service mix and encounter edits. The lookup reports why it cannot price the line independently. Preventive cost-sharing waivers, nonminimum copayments and special payment rows require their own rules. [CMS quarterly addenda](https://www.cms.gov/medicare/payment/prospective-payment-systems/hospital-outpatient-pps/quarterly-addenda-updates)

**Liability.** For the published minimum-copay and deductible-satisfied branch, the formula uses one fifth of the geographic rate, limited to $1,676 per procedure, the CY 2025 inpatient deductible. The balance is the program share. The output retains exact units of one 250,000th of a cent and does not perform settlement rounding. Outstanding Part B deductible, special payment or copay status, QMB protections, secondary coverage and patient collections require additional evidence. [2025 OPPS final rule, section II.I](https://www.govinfo.gov/content/pkg/FR-2024-11-27/html/2024-25521.htm) · [CMS 2025 Part A deductible](https://www.govinfo.gov/content/pkg/FR-2024-11-14/pdf/2024-26472.pdf)

The Lean proofs cover conservation of the program and beneficiary shares, the per-procedure cap, the hospital example, and rejection of independent pricing for packaged services. Direct `payment_review.py calculate` evaluates supplied numeric inputs conditionally. The normal source-row workflow is `scripts/outpatient_apc.py`.
