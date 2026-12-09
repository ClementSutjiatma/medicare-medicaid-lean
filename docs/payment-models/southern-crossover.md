# Texas and Florida Medicare cost-sharing payments

A $100 Original Medicare Part B line can leave Medicaid with very different obligations even when both states recognize the same $16 Medicare payment. Here the remittance assigns $80 to the remaining deductible and $4 to coinsurance. The provider accepts assignment. A qualified Medicare beneficiary (QMB) has active fee-for-service coverage and owes $0 on each represented line. All amounts below are synthetic, for April 2025 services.

| State and service | How Medicaid settles the line | Medicaid | Provider receipts, including $16 Medicare |
|---|---|---:|---:|
| Texas, ordinary covered physician, $50 Medicaid rate | Pay the $80 deductible. The $16 already paid plus $80 exceeds the state fee, leaving no room for coinsurance. | $80.00 | $96.00 |
| Florida, ordinary covered physician, $50 Medicaid allowance | Pay up to the $50 allowance less $16, bounded by adjudicated cost sharing and billing limits. | $34.00 | $50.00 |
| Florida, Medicare-covered service outside the Medicaid plan | With no separate state rate or exception, compare half the $100 Medicare allowance with the $16 paid. | $34.00 | $50.00 |
| Texas, qualifying renal dialysis facility | Add the full deductible to 95% of the $4 coinsurance. | $83.80 | $99.80 |
| Florida, freestanding end-stage dialysis center | Pay the full $84 deductible and coinsurance. | $84.00 | $100.00 |

Texas also pays the full Part B amounts for represented ambulance and mental health exceptions. The mental health class here covers psychiatrists, psychologists and licensed clinical social workers. Texas also lists other exceptions. Portable x-ray equipment transportation, licensed marriage and family therapists, licensed professional counselors and separately billed nephrology services must be routed for separate review. Florida's represented full-payment exceptions also include emergency transportation and portable x-ray. An ordinary covered service with coinsurance needs a state fee. A verified Texas Part B line consisting solely of the deductible pays that deductible even when the fee is unavailable. For a Florida noncovered service, use `no-established-rate` only after confirming that no separate state rate applies. An unknown rate leaves the amount unresolved. The state exception must be separately established. For a line that falls between cents the calculation requests a remittance rounding rule. [Texas approved comparison and deductible provisions](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/TX/TX-13-01.pdf) · [Texas approved exceptions](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/TX/TX-13-25-MSPA.pdf) · [Florida Attachment 4.19-B, Supplement 1, p. 4](https://ahca.myflorida.com/content/download/4927/file/Attachment%204.19-B%20%28202504%29.pdf#page=79)

## Inpatient rehabilitation and Texas Part A

For a covered inpatient hospital stay, Texas compares the Medicaid-only allowance for the same stay with the recognized Medicare payment, then caps its contribution at adjudicated Part A cost sharing. In the case file Medicare pays $6,324 on an $8,000 amount with a $1,676 deductible remaining. Texas owes $676 at a $7,000 Medicaid allowance and $0 at a $6,324 allowance. In either case the QMB owes $0. For a rehabilitation admission the primary inputs must come from a reconciled Part A remittance with benefit-period cost sharing. The IRF prospective payment component by itself cannot establish these amounts. The Texas Part B deductible floor applies only to the Part B route. [Texas April 2025 manual §§2.7.2–2.7.5](https://www.tmhp.com/sites/default/files/file-library/resources/provider-manuals/tmppm/pdf-chapters/2025/2025-04-april/1_02_texas_medicaid_reimbursement.pdf) · [Medicare benefit-period rules](part-a-cost.md) · [IRF calculation](inpatient-rehab.md)

## Review dates and claim facts

Florida SPA 10-015 took effect October 1, 2010, was submitted December 30, 2010, and received CMS approval March 17, 2011. The repository checked that language in the April 2025 plan edition. The project's documented access to those exact bytes is December 9, 2026. These methods currently evaluate only April 2025 services. A later approval or later access cannot establish the date a state claims system began applying the rule. [CMS approval letter](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/FL/FL-10-015-ltr.pdf) · [Source windows and hashes](southern-crossover.json)

The calculation also requires the date and identifier of the evidence supporting the claim (including remittance and applicable state allowance). Coverage dates include both endpoints. Set the ordinary-facts flag only after confirming state enrollment, provider assignment and scope, Medicare adjudication, service and provider classification, any applicable billed or allowed ceilings, and no other payer, spenddown or nominal Medicaid copayment. The comparison amount credited by the state and the actual Medicare cash remittance can differ. Texas requires a full-benefit MQMB claim in this model. Florida accepts QMB or QMB Plus. The payment route covers Original Medicare and state fee-for-service. Medicare Advantage, Medicaid managed care and other facility classes need their own coordination rules.

```sh
python3 scripts/payment_review.py replay tx-qmb-inpatient-crossover --as-of 2026-12-09
python3 scripts/payment_review.py replay tx-qmb-part-b-crossover --as-of 2026-12-09
python3 scripts/payment_review.py replay fl-qmb-part-b-crossover --as-of 2026-12-09
```
