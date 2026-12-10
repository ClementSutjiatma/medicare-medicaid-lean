# Medicare clinical laboratory pricing, 2024–2025

For one covered, assigned, separately payable diagnostic test at an independent laboratory, `medicare-national-clfs` selects the national CMS fee by service quarter, code and modifier. It compares the billed charge with the published fee in whole cents. The smaller amount is the allowance and gross Medicare payment. Beneficiary cost sharing is zero for the covered line. Sequestration and other downstream adjustments are outside this amount. [42 U.S.C. § 1395l(a)(1)(D) and (b)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395l.pdf) · [42 CFR 414.507](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec414-507.pdf) · [Lean calculation and proof](../../Rules/LaboratoryPricing.lean)

## Release coverage

The eight CMS archives contain **16,550 quarterly rows**. Of these, **15,906 have a positive national price**, including 928 with modifier QW. The remaining 644 carry a local price indicator and require separate pricing review. A code that appears in successive quarters contributes a row in each quarter. These counts measure rows in the fee tables. They include specimen collection and Pap services that require separate payment calculations. Each claim requires its own coverage and payment findings. [CMS CLFS files](https://www.cms.gov/medicare/payment/fee-schedules/clinical-laboratory-fee-schedule-clfs/files) · [Release filenames, counts and SHA-256 hashes](../clinical-lab-releases.json)

| Service quarter | Edition | All rows | Positive national rows | Local rows |
| --- | --- | ---: | ---: | ---: |
| 2024 Q1 | V1 | 1,991 | 1,940 | 51 |
| 2024 Q2 | V1 | 2,000 | 1,941 | 59 |
| 2024 Q3 | V1 | 2,024 | 1,939 | 85 |
| 2024 Q4 | V1 | 2,068 | 1,939 | 129 |
| 2025 Q1 | V1 | 2,087 | 2,042 | 45 |
| 2025 Q2 | V1 | 2,105 | 2,039 | 66 |
| 2025 Q3 | V2 | 2,126 | 2,034 | 92 |
| 2025 Q4 | V1 | 2,149 | 2,032 | 117 |

The service date selects a quarter and its annual regulatory edition. The matching CSV row must also have the service year and an effective date on or before the service. Separately, `--as-of` limits the evidence available to the selected audience. The registry records access to these exact files by December 9, 2026. An earlier reviewer cutoff with missing evidence returns an unresolved result before the file opens. This preserves the distinction between a date printed in the schedule and when the reviewer could examine that edition. The reviewed 2025 Q3 file is V2. Reconstructing a decision based on Q3 V1 requires a separate copy and access evidence for V1. [Authority records and date windows](laboratory-pricing.json) · [CMS Q3 revision listing](https://www.cms.gov/medicare/payment/fee-schedules/clinical-laboratory-fee-schedule-clfs/files/25clabq3)

## Reproduce a claim

Use Python 3.11 or later and the pinned Lean toolchain from the repository root. Obtain the publisher-named files from the CMS archive and retain any required licensed downloads locally. The evidence command imports supplied files, validates their registered SHA-256 hashes and fetches remaining direct sources. For a populated cache, run the second command to verify its contents offline. [CMS download index](https://www.cms.gov/medicare/payment/fee-schedules/clinical-laboratory-fee-schedule-clfs/files)

```sh
python3 scripts/payment_evidence.py ./payment-evidence --method medicare-national-clfs \
  --from-downloads ./cms-downloads
python3 scripts/payment_evidence.py ./payment-evidence --method medicare-national-clfs --offline
lake build
python3 scripts/lab_fee.py --cache ./payment-evidence \
  --service 2025-07-01 --as-of 2026-12-09 --code 81003 --modifier QW \
  --charge-cents 200 --standard-line yes
```

This example selects row 639 in `CLFS 2025 Q3V2.csv`. Its row-effective date is January 1, 2025, and its national fee is $2.25. With a $2.00 charge, the allowance and gross Medicare amount are both **$2.00**, and beneficiary cost sharing is **$0.00**. The result identifies the exact archive, CSV member, row number, code, modifier, price indicator and row-effective date. With `--standard-line unknown`, the same source row is visible, and Lean returns `none` for the claim amount.

At the year boundary, code 81432 with a blank modifier illustrates a change in the published national fee. The December 31, 2024 service selects $679.05 from Q4 row 845. The January 1, 2025 service selects $1,303.95 from Q1 row 850. With a $1,000.00 charge and the ordinary claim prerequisites established, gross payment changes from $679.05 to $1,000.00. Both runs can use the same reviewer cutoff.

```sh
for day in 2024-12-31 2025-01-01; do
  python3 scripts/lab_fee.py --cache ./payment-evidence \
    --service "$day" --as-of 2026-12-09 --code 81432 \
    --charge-cents 100000 --standard-line yes
done
PAYMENT_EVIDENCE_DIR=./payment-evidence python3 -m unittest discover -s checks -p test_lab_fee.py -v
```

Use `--standard-line yes` only after establishing enrollment, assignment, coverage, a single separately payable unit and applicability of the national CLFS method. For QW, establish the specific test system and laboratory qualify for the claimed modifier. Hospital-packaged services, local pricing, special payment rules and other modifier combinations require separate review. A missing or ambiguous code/modifier pair withholds the amount. The lookup also rejects zero, missing or sub-cent prices and honors exact dollar values recorded with zero, one or two decimal digits. The generic `payment_review.py calculate` command accepts a caller-supplied fee. Use `lab_fee.py` to link the calculation to a verified source row. [Lookup implementation](../../scripts/lab_fee.py) · [Regression tests](../../checks/test_lab_fee.py)

## Services with their own payment rules

The lookup identifies the four separately priced specimen collection codes (36415, G0471, P9612 and P9615) and the two travel codes (P9603 and P9604). The returned `separate_method` names the executable for the service. Collection depends on the encounter and setting. Travel uses mileage or a flat fee with proration across qualifying beneficiaries. [Collection, travel, inputs and examples](lab-collection.md) For a July 2025 G0471 lookup, the file shows $11.09. The result preserves the published amount and withholds an ordinary diagnostic-test allowance, even when the caller sets `--standard-line yes`. [2024 CMS annual update, pricing information](https://www.cms.gov/files/document/r12426cp.pdf) · [2025 CMS annual update, pricing information](https://www.cms.gov/files/document/r12992cp.pdf#page=3) · [2025 claims-processing manual, chapter 16 §§60.1–60.2](https://www.cms.gov/files/document/r13078cp.pdf#page=12)

CMS also identifies 22 Pap payment codes subject to SSA §1833(h)(7). Their price depends on the local fee, national limitation amount and annual national minimum, subject to the actual charge cap. The minimum was $17.76 in 2024 and $18.19 in 2025. For July 2025, the national G0123 row shows $20.26. The ordinary method returns that row for inspection and requires the separate Pap calculation. The code lists in the annual CMS updates determine this specific exclusion. [2024 CMS instructions](https://www.cms.gov/files/document/r12426cp.pdf#page=3) · [2025 CMS instructions](https://www.cms.gov/files/document/r12992cp.pdf#page=3)

## Pap payment with the annual minimum

For a covered, assigned Pap service on the CMS list, `medicare-clfs-pap-minimum` first selects the smaller of the applicable local fee and national limitation. It raises this amount to the annual minimum if necessary, then caps the result at the actual charge. The resulting allowance and gross Medicare payment are equal. The covered line carries zero beneficiary cost sharing. The model requires one separately payable laboratory service and independent evidence of both fee inputs for the code, service date and applicable locality. The national fee-table lookup retains the published row and points to this calculation. [SSA §1833(a), (b) and (h)(7)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395l.pdf) · [2024 contractor instruction](https://www.cms.gov/files/document/r12426cp.pdf#page=3) · [2025 contractor instruction](https://www.cms.gov/files/document/r12992cp.pdf#page=3)

| Service date | Code | Local fee | National limitation | Charge | Gross Medicare |
| --- | --- | ---: | ---: | ---: | ---: |
| 2024-12-31 | G0123 | $15.00 | $20.00 | $40.00 | $17.76 |
| 2025-01-01 | G0123 | $15.00 | $20.00 | $40.00 | $18.19 |
| 2025-01-01 | G0123 | $15.00 | $20.00 | $5.00 | $5.00 |
| 2025-01-01 | G0123 | Unknown | $20.00 | $40.00 | Unresolved |

The local fee, national limitation and charge in the table are illustrative. The change in the first two results comes from the published year-specific minimum. The reviewer cutoff remains December 9, 2026 for both service dates. A missing price, an unlisted code, unverified coverage or a service date outside 2024–2025 withholds the payment amount.

```sh
python3 scripts/payment_review.py calculate medicare-clfs-pap-minimum \
  --event service=2025-01-01 --as-of 2026-12-09 \
  --input code=G0123 --input local_fee_cents=1500 --input national_limit_cents=2000 \
  --input charge_cents=4000 --input standard_line=yes
```
