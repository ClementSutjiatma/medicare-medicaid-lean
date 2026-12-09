# Hospital operating payments under FY 2025 IPPS

For a one-day stay assigned MS-DRG **291** at hospital **010011** in Jefferson County, Alabama, the model calculates an operating component of **$3,818.07** to the nearest cent. This February 1, 2025 scenario assumes a covered Original Medicare discharge to a qualifying postacute destination, a national-rate hospital that submitted quality data and qualified as a meaningful EHR user, and an ordinary unmodified DRG weight. The hospital and DRG rows are official. The stay and its facts are illustrative.

| Calculation | Source value or result |
| --- | ---: |
| Corrected capped DRG 291 weight | 1.3048 |
| Geometric mean stay | 3.9 days |
| Table 2 hospital wage index after the cap | 0.7742 |
| Separate transitional-exception comparator | 0.7764 |
| Table 1B labor and nonlabor shares | $4,107.12 and $2,517.27 |
| Full-discharge operating base at 0.7742 | $7,433.4486062592 |
| First transfer day, two per diems divided by 3.9 days | 20/39 of full base |
| Operating base after transfer | $3,812.024926… |
| Additional operating amount from the transition | $6.046017… |
| Combined operating component | $3,818.070943… |

Only the labor share is wage-adjusted. The program selects the already adjusted Table 1A amounts for an index above 1.0000 and Table 1B otherwise. Both tables have four columns for combinations of quality submission and meaningful EHR use. For a row with a transitional exception, the separate addition equals the difference in the modeled component under the exception index and the ordinary index. The hospital's final wage index retains its original value. The JSON result holds exact integer numerators and denominators in hundred-millionths of one US cent. Dollar rounding above is for display. [CMS interim final action, section II.B and Tables 1A and 1B](https://www.govinfo.gov/content/pkg/FR-2024-10-03/pdf/2024-22765.pdf)

## Run the verified tables

First populate `EVIDENCE` with the directory containing the registered hash-addressed files. The discharge controls which rate edition applies. The knowledge cutoff independently controls access to every source.

```sh
python3 scripts/payment_evidence.py "$EVIDENCE" --method medicare-ipps-table-pricing-fy2025
python3 scripts/hospital_pricing.py --cache "$EVIDENCE" --as-of 2026-12-09 \
  --discharge 2025-02-01 --ccn 010011 --drg 291 --update quality-ehr \
  --disposition postacute --stay-days 1 --standard-case yes
```

The source-row workflow hashes the two archives and returns the release, selected members, row keys, one-based text lines and exact raw-row digests. It resolves the interim-final wage ZIP inside the larger CMS wage archive. The hospital's capped wage and its exception occupy separate fields. The same row's pre-cap wage, out-migration adjustment and case-mix index cannot replace them. Direct `payment_review.py calculate` evaluates the Lean arithmetic conditional on supplied table values. [CMS Table 2 archive](https://www.cms.gov/files/zip/fy-2025-ipps-final-rule-tables-2-3-and-4a-and-4b.zip)

## Scope of the lookup

- **MS-DRGs.** The corrected Table 5 has 773 unique codes. There are 771 positive weights, 285 codes marked for postacute transfer, including 49 special-payment codes, and two rows without weights (998 and 999). The lookup retains leading zeros, the weight after the 10% cap, the geometric mean length of stay, and both transfer indicators. Clinical documentation, coding, and v42.0 grouping must establish the assigned DRG. The reviewed discharge interval runs from October 1, 2024 through March 31, 2025. [CMS corrected Table 5](https://www.cms.gov/files/zip/fy-2025-ipps-final-rule-table-5.zip) · [CMS grouper editions](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/ms-drg-classifications-and-software)
- **Hospitals.** The interim-final Table 2 text has 3,298 unique six-character keys, including 30 alphanumeric campus keys. A campus must match its own key. All keys are searchable. Of these, 3,177 clear this model's geographic filter. Alaska, Hawaii, Puerto Rico and Maryland return unresolved. Across the complete table, 121 rows include a separate transition comparator. Of these, 66 clear the geographic filter. A matching hospital row establishes its table factors. The actual hospital payment classification, coverage and quality/EHR designations require separate documentation. [CMS wage files and descriptions](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/acute-inpatient-files-download/files-fy-2025-final-rule-correction-notice)
- **Transfers.** A reviewer establishes the disposition and payable days. An acute transfer requires the same-day related readmission at a qualifying hospital under §412.4(b). For a postacute destination the reviewer checks §412.4(c), including a written home-health plan and services starting within three days where applicable. An ineligible Table 5 DRG takes the full base for that postacute destination. Qualifying transfers use double per diem on day one and single per diem thereafter, capped at the full amount. Special-payment postacute groups receive half the full rate plus half the graduated amount. DRG 789 is the newborn transfer exception. Ambiguous disposition or an unestablished covered standard case produces an unresolved result. [42 CFR 412.4, pp. 612–615](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-sec412-4.pdf)
- **Additional amounts.** This method ends at the national operating component. Capital, IME, DSH, uncompensated care, outlier and new-technology payments, readmission/value-based penalties or incentives, special hospital rates, cost settlements and remittance rounding require further methods. Case-specific changes to the underlying DRG weight, including a qualifying clinical-trial immunotherapy discharge in MS-DRG 018, require a separate determination. Use `standard-case no` or `unknown` if the supplied claim falls outside these premises. [CMS FY 2025 provider instructions](https://www.cms.gov/files/document/mm13734-inpatient-long-term-care-hospital-prospective-payment-system-fy-2025-changes.pdf)

The general Lean proof `transfer_fraction_bounded` checks that each successful disposition fraction is at most one. Additional proofs check the unchanged national rate at wage 1.0000, the example's transitional increment, acute versus special postacute treatment, and the newborn exception.
