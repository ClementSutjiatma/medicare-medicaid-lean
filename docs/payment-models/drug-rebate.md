# Medicaid covered outpatient drug rebates

The same illustrative innovator product owes **$100.00 per unit for Q4 2023** and **$122.10 per unit for Q1 2024** when quarterly average manufacturer price (AMP) and best price are both $100, the inflation-adjusted baseline is $1, and all other facts are held constant. Its basic rebate is $23.10 and its inflation rebate is $99.00. Section 1927 applied the 100% AMP ceiling to rebate periods beginning before January 1, 2024. With two eligible units the federal statutory rebate changes from $200.00 to $244.20. This is a manufacturer rebate to the state. Pharmacy reimbursement and supplemental rebates follow separate rules. [42 USC 1396r-8(c)(1)–(3), 2024 edition](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-8.htm) · [CMS Manufacturer Release 119, p. 3, footnote 4](https://www.medicaid.gov/prescription-drugs/downloads/mfr-rel-119.pdf#page=3)

## Supported calculation

| Quarterly classification | Basic per-unit amount | Additional amount |
| --- | --- | --- |
| Single-source or innovator multiple-source | Greater of 23.1% of AMP or AMP less best price | Positive excess of quarterly AMP over the CPI-adjusted baseline |
| Qualifying clotting factor or exclusively pediatric innovator | Same comparison using a 17.1% minimum | Same inflation rule |
| Noninnovator multiple-source | 13% of AMP | Inflation rebate using the applicable noninnovator baseline |
| Eligible innovator line extension | Ordinary or qualifying special basic rebate | Compare the standard URA against the basic amount plus the highest eligible original-strength inflation ratio times the extension's AMP |

The model uses quarterly AMP, best price, and baseline AMP in millionths of a dollar per reported unit. It takes both CPI-U indexes in thousandths of an index point, rounds the inflation-adjusted baseline to seven decimal places, and floors the additional rebate at zero. Basic and additional amounts retain seven decimals. CMS's worked examples round totals first to six and then to four decimals. A very small positive-AMP case whose calculated URA would round to zero requires the unrounded source amount and returns unresolved. [CMS URA methods](https://www.medicaid.gov/medicaid/prescription-drugs/medicaid-drug-rebate-program/unit-rebate-amount-calculation) · [CMS low-AMP rounding instructions, p. 3](https://www.medicaid.gov/medicaid-chip-program-information/by-topics/prescription-drugs/downloads/rx-releases/mfr-releases/mfr-rel-078.pdf#page=3)

For a confirmed line extension, the reviewer establishes which original products and strengths qualify for that quarter. The same manufacturer or a qualifying corporate relationship, active agreements, and product dates matter. The statutory definition excludes a designated abuse-deterrent formulation. For each eligible strength, the code rounds its additional URA from seven to six decimals, divides by its own quarterly AMP, truncates the ratio at nine decimals and selects the maximum. The complete CMS worked example yields **$251.6529 standard** and **$283.5857 alternative**. A confirmed absence of any eligible original yields the standard calculation. An unknown or incomplete original-strength set remains unresolved. [CMS Release 119, especially Q2, Q5, Q7 and Q18](https://www.medicaid.gov/prescription-drugs/downloads/mfr-rel-119.pdf) · [CMS worked line-extension calculation](https://www.medicaid.gov/medicaid/prescription-drugs/downloads/ura-calc-line-ext-drugs-ex.pdf)

## Replaying a quarter

Five rebate-quarter starts are reviewed, from October 1, 2023 through October 1, 2024. The quarter beginning date selects the legal cap. The knowledge cutoff gates the registered authorities. A separate dated reference identifies the particular version of the pricing and utilization evidence. That completed packet must have been observed after the quarter closed and by the cutoff. The reference should point to the controlled evidence for the selected audience. A revised input packet needs its own observation date and identifier.

```sh
python3 scripts/payment_review.py calculate medicaid-drug-quarterly-rebate \
  --event rebate_quarter=2024-01-01 --as-of 2026-12-09 \
  --input drug_class=innovator --input amp_micro=100000000 \
  --input best_price_micro=100000000 --input base_amp_micro=1000000 \
  --input base_cpi_milli=100000 --input quarter_cpi_milli=100000 \
  --input initial_strengths=none --input units_milli=2000 \
  --input input_record=2026-12-09/illustrative-cap-boundary --input verified_inputs=yes
```

- Set `drug_class` to `innovator`, `clotting`, `pediatric`, `noninnovator`, or `unknown`. For a noninnovator use `best_price_micro=na`.
- Set `initial_strengths=none` for an ordinary drug and `line-absent` for a verified line extension with no eligible active original product that quarter. Supply `unknown` for incomplete evidence. For a verified complete set, supply comma-separated pairs of original additional rebate in ten-millionths of a dollar and corresponding AMP in millionths. CMS's three-strength example uses `2000000000/280000000,1250000000/275000000,1100000000/270000000`.
- The completed input packet must identify the 11-digit NDC, unit type, dispensed or reimbursed FFS or MCO units as applicable, quarter, classification and designation records, manufacturer pricing and eligible original-strength set. Match the statutory baseline to the market history. For example, the noninnovator rule distinguishes the Q3 2014/September 2014 baseline from its later-marketed fifth-full-quarter rule. The quarterly CPI-U is the applicable index for the month preceding the rebate quarter. A missing, inapplicable, not-yet-established or disputed baseline requires review. Confidential manufacturer pricing must come from an authorized record. Public utilization data alone cannot establish this rebate. [42 USC 1396r-8(b)(3)(D), (c)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-8.htm)
- Include only eligible paid utilization. A reviewer must establish a covered outpatient drug subject to the rebate agreement, the correct unit type, and exclusion of 340B duplicate discounts and other ineligible units. Inputs assume a single applicable best price. Multiple-best-price arrangements, newly marketed drugs before the applicable baseline is established, price revisions without contemporaneous evidence, unit reversals, misclassification recoveries and supplemental rebates require separate work. Set `verified_inputs=unknown` or `no` if the packet does not establish the prerequisites.
- The output records the final URA in millionths of a dollar and the exact product in billionths of a dollar (`unitMicro × unitsMilli`). CMS's invoice format stores units to three decimals and the aggregate claim to two currency decimals. This calculation stops before invoice display, dispute and settlement. [CMS-R-144 data definitions, p. 2](https://www.medicaid.gov/medicaid/prescription-drugs/downloads/cms-r-144-state-invoice-data-definitions-jul-2021.pdf#page=2)
