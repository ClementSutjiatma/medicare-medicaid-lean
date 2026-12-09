# Medicare acute inpatient operating base

For a February 1, 2025 full discharge with assigned MS-DRG 195 and a hospital wage index of 1.0000, the model calculates an exact operating base of **$4,125.007653**. This example assumes an ordinary national-rate hospital in the contiguous United States that submitted quality data and was a meaningful EHR user. The CMS interim final wage table lists 1.0000 for CCN 270003 in Lewis and Clark County, Montana. That row supports the example wage input. The hospital classification and patient are scenario assumptions.

The labor and nonlabor shares at that index are $4,107.12 and $2,517.27. Multiply the labor share by 1.0000, add the nonlabor share, then multiply $6,624.39 by the corrected DRG weight of 0.6227. For an index above 1.0000, use the alternative published shares of $4,478.09 and $2,146.30. Both pairs are already adjusted national standardized amounts. [CMS interim final action, pp. 80405–80406 and 80414](https://www.govinfo.gov/content/pkg/FR-2024-10-03/pdf/2024-22765.pdf)

| MS-DRG | Coded simple pneumonia and pleurisy discharge | Corrected relative weight |
| --- | --- | ---: |
| 193 | With a major complication or comorbidity | 1.3177 |
| 194 | With a complication or comorbidity | 0.8200 |
| 195 | Without either | 0.6227 |

The CMS archive contains both the original and corrected releases. Use the “Weights - 10% Cap Applied” column of **FY2025 IPPS Correction Notice Table 5.txt**. The original file gives 0.6228 for DRG 195. The function accepts a previously assigned MS-DRG and a final hospital wage index in ten-thousandths, including applicable reclassifications, caps or transitions. [CMS Table 5 archive](https://www.cms.gov/files/zip/fy-2025-ipps-final-rule-table-5.zip) · [CMS wage tables](https://www.cms.gov/files/zip/fy-2025-ipps-final-rule-tables-2-3-and-4a-and-4b.zip)

The reviewed window covers version 42.0 discharges from October 1, 2024 through March 31, 2025. CMS introduced version 42.1 for discharges on April 1. The October 3, 2024 Federal Register action states an effective date of September 30, 2024. Its first day of applicability to FY 2025 discharges is October 1. Access evidence for this review is dated December 9, 2026. [CMS April 2025 grouper change](https://www.cms.gov/files/document/r12995cp.pdf)

The output unit is one hundred-millionth of a cent. Divide the returned integer by 10,000,000,000 for exact dollars. The function preserves fractional cents for subsequent steps. It covers the national operating component for a full discharge. Special hospital rates, transfers, capital, IME, DSH, uncompensated care, outliers, new technology, quality adjustments, sequestration, and beneficiary cost sharing require further calculations.

```sh
python3 scripts/payment_review.py calculate medicare-ipps-operating-fy2025 --event discharge=2025-02-01 --as-of 2026-12-09 --input ms_drg=195 --input wage_index_10000=10000
```
