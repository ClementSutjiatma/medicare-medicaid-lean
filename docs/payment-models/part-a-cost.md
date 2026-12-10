# Original Medicare Part A hospital and SNF cost sharing

A beneficiary who has already used 60 hospital days in the same benefit period owes **$853** in covered-day coinsurance for December 31, 2025 and January 1, 2026, assuming an ordinary covered stay, charges above both daily rates and a previously assessed deductible. Day 61 costs $419. Day 62 costs $434. January changes the service-day rate. The beneficiary keeps the existing day count and deductible history.

| Calendar year | Inpatient deductible per benefit period | Hospital days 61–90, per day | Lifetime reserve, per day | Skilled nursing days 21–100, per day |
| --- | ---: | ---: | ---: | ---: |
| 2024 | $1,632 | $408 | $816 | $204.00 |
| 2025 | $1,676 | $419 | $838 | $209.50 |
| 2026 | $1,736 | $434 | $868 | $217.00 |

Each annual CMS notice establishes rates for its calendar year and publishes a comparison with the prior year. The final countable service day selects the annual entry. Every day uses its own service year. Both endpoints must fit the reviewed Part 409 text. The 2026 review includes services through December 9, 2026. A separate cutoff governs access to the underlying authorities. [2024 notice, 88 FR 71551](https://www.govinfo.gov/content/pkg/FR-2023-10-17/pdf/2023-22850.pdf) · [2025 notice, 89 FR 89998](https://www.govinfo.gov/content/pkg/FR-2024-11-14/pdf/2024-26472.pdf) · [2026 notice, 90 FR 52075](https://www.govinfo.gov/content/pkg/FR-2025-11-19/pdf/2025-20249.pdf)

```sh
python3 scripts/payment_review.py calculate medicare-part-a-cost-2026 \
  --event first_service_day=2025-12-31 --event last_service_day=2026-01-01 \
  --as-of 2026-12-09 --input setting=hospital --input regular_used=60 \
  --input reserve_used=0 --input snf_used=0 --input deductible_assessed=yes \
  --input reserve_election=use --input daily_charge_cents=200000 --input ordinary_facts=yes
```

## Inputs and results

- **Countable service days.** Dates are inclusive. Every day must be in the same setting and period and otherwise eligible for Part A. The last countable care day can differ from physical discharge. The reviewer establishes admission, coverage, absence of interruptions and skilled-care eligibility. Opening counts include prior use across providers. A new benefit period follows a qualifying 60-day break. Supply zero regular hospital and SNF counts for that new period, preserve lifetime reserve use, and supply the new deductible history. The [benefit-day rules](../../Rules/Medicare.lean) implement that reset. [42 CFR 409.60–.65](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-part409.pdf)
- **Hospital.** The applicable deductible is charged once, on the first covered inpatient hospital services of the period. A first stay beginning December 31, 2024 and continuing into January 2025 uses the $1,632 deductible. Regular hospital days through 60 carry no daily coinsurance. For days 61–90 the charge is the lesser of actual daily charge and the coinsurance rate. A total hospital charge below the deductible caps the deductible. When a deductible is due, the supplied block must contain the complete relevant charge episode. An inconsistent deductible history or an unresolved allocation of charges requires review. [42 CFR 409.82–.83](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-part409.pdf)
- **Lifetime reserve.** Following 90 regular days, the remaining portion of 60 lifetime reserve days is available. A valid election against use preserves those days. Under the uniform actual daily charge premise, the average equals the daily charge. At or below the reserve rate the model records a deemed election against use. An ambiguous cross-year average between the two rates, an unknown material election, or varying charges requires separate determination. The use option includes ordinary automatic use when no election against it is in force. [42 CFR 409.61, .65 and .83(c)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-part409.pdf)
- **Skilled nursing.** For an otherwise eligible posthospital SNF stay, days 1–20 have zero daily coinsurance. Days 21–100 carry the lesser of actual daily charge and the SNF rate. The next day is reported as a day without a Part A SNF benefit and preserves the lifetime hospital reserve. The separate [SNF eligibility method](skilled-nursing.md) covers ordinary qualifying hospital stay and transfer timing for its published window. [42 CFR 409.61(b) and .85](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-part409.pdf)
- **Liability.** The output gives gross statutory cost sharing for covered days and counts exhausted or declined days separately. Patient liability for days without Part A benefits requires charge and notice evidence. Ordinary facts assume no QMB protection, other insurance, Medicaid, Medigap, waived liability, or other special adjustment. Psychiatric lifetime limits, blood charges, interrupted/leave days, disputed elections and exceptional coordination require separate review.

The proof `new_year_coinsurance` checks the $853 example. `new_year_first_deductible_once` checks that crossing New Year during a first stay incurs one deductible. `reserve_boundary` checks the 60th lifetime day, exhaustion and the deemed-election equality threshold. `snf_day_twenty_one` checks the actual-charge cap for every ordinary 21st SNF day.
