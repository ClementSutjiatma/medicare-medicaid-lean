# January 2025 Iowa physician fee

An ordinary participating physician furnishes one covered code 99213 service on assignment in Iowa (MAC 05102, locality 00), with no modifier. The model prices the physician's professional claim in a physician office (place of service 11) or outpatient hospital (22). It assumes the deductible has been met. A hospital's separate outpatient facility claim uses a different payment system.

| January 2025 input | Office | Hospital outpatient |
|---|---:|---:|
| Work RVU | 1.30 | 1.30 |
| Practice expense RVU | 1.35 | 0.57 |
| Malpractice RVU | 0.10 | 0.10 |
| Iowa work / expense / malpractice geographic indices | 1.000 / 0.913 / 0.457 | 1.000 / 0.913 / 0.457 |
| Conversion factor | $32.3465 | $32.3465 |
| Computed fee before cent rounding | $83.397363625 | $60.362127115 |
| CMS published fee | **$83.40** | **$60.36** |

The calculation multiplies each relative value unit (RVU) by its geographic index, sums the three products and multiplies by the conversion factor. The model uses scaled integers and rounds once to the nearest cent. Both calculated prices match the separate CMS pricing release, including the facility column. The two examples have no rounding ties. The input rows are in `PPRRVU25_JAN.csv` and `GPCI2025.csv`, and the comparison row is in `PFALL25.txt`. [CMS January RVU release](https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files/rvu25a) · [CMS published prices](https://www.cms.gov/medicare/payment/fee-schedules/physician/national-payment-amount-file/pfrev25a) · [2025 final rule](https://www.govinfo.gov/content/pkg/FR-2024-12-09/pdf/2024-25382.pdf)

If the physician charges $100 for the office service, the allowed amount is $83.40. The unadjusted Medicare share is $66.72 and standard coinsurance is $16.68. If the actual charge is $75.01, the allowed amount falls to $75.01. Calculations return those shares in exact fifths of a cent before claim rounding, sequestration, incentive or other payment adjustments. Beneficiary billability also depends on secondary insurance and billing protections such as QMB. Submitted charges in these examples are illustrative. [42 USC 1395w-4(a)(1)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395w-4.htm) · [42 CFR 410.152(a), (b)(4)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-sec410-152.pdf)

Run from the built repository:

```sh
python3 scripts/payment_review.py calculate medicare-ia-99213 \
  --event service=2025-01-15 --as-of 2026-12-09 \
  --input place_of_service=11 --input actual_charge_cents=10000
```

This case uses the frozen January 2025 edition for one service and locality. Each source's byte hash and the observed reviewer access date are in [the registry](physician-fee.json). The kernel checks agreement with both published prices, the lower-charge branch and the exact allocation of the allowed amount in `Rules/PhysicianFee.lean`.
