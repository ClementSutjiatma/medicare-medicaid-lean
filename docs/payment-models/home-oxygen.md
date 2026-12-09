# Original Medicare home oxygen equipment rental in 2025

`medicare-home-oxygen-rental-2025` reviews an assigned Part B monthly equipment claim for a patient at home. It follows the clinical qualification, written order, prior rental payments and dated local fee through to the Medicare-approved amount, remaining deductible, calculated coinsurance and Medicare payment before sequestration. Beneficiary collection, an additional insurer or Medicaid crossover requires its own review. Home oxygen is a separate DME benefit and this fee is independent of the agency’s 30-day home health PPS amount. [42 USC 1395m](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395m.pdf) · [42 CFR 414.226](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec414-226.pdf)

## Rental claim coverage

| Input or decision | What the method verifies |
| --- | --- |
| Initial qualification | A practitioner-ordered and evaluated test performed by a qualified lab or practitioner, at medical need, awake and at rest on room air. For a hospital discharge it checks the two-day testing window. The supplied records must establish symptoms, expected home benefit, applicable orders, delivery and absence of national exclusions. |
| Group I | An arterial PO₂ of 55 mm Hg or lower, or oxygen saturation of 88% or lower. If contemporaneous ABG and oximetry were both obtained under the same conditions, ABG controls. “Absent” records that an ABG was not performed. An unknown ABG remains unresolved. |
| Group II | An arterial PO₂ of 56–59 mm Hg or saturation of 89%, plus supported dependent edema suggesting CHF, pulmonary hypertension, cor pulmonale or hematocrit strictly above 56%. |
| Continued payment | Group I requires ongoing reasonable and necessary oxygen use. Group II requires separate dates for the qualifying repeat test, practitioner evaluation and new written order. The ordinary pathway uses therapy days 61–90, counting initiation as day one. After the initial 90 days, a late follow-up can resume payments with dated confirmation of the resumption and a new order. Suspended months do not become paid months. |
| Billing modifiers | Use RR and N1 or N2 for the verified group. A previously covered rental from before April 1, 2023 can retain KX with documented prior Medicare coverage. Portable equipment additionally requires evidence of mobility in the home and benefit from portability. |
| Rental counter | Track payments across all suppliers and codes for the same stationary or portable equipment component. A separately documented portable start has its own clock. An uninterrupted component may receive 36 monthly rental payments. After the 36th payment, the rental and its associated coinsurance are zero during the reviewed five-year lifetime. A record of more than 36 prior payments produces an investigation flag. |

The standard rate route covers stationary E0424, E0439, E1390 and E1391, and portable E0431, E0433, E0434, E1392 and K0738. It requires uniform prescribed resting daytime and nighttime flow of 1–4 liters/minute. Sleep-only or exertional qualification, Group III and other MAC determinations, altered flow and QA–QR modifiers, replacement or new medical need, changed billing anniversaries, separately payable contents and maintenance all need additional facts or rules. A five-year anniversary alone never starts a new 36-payment cycle. [NCD 240.2](https://www.cms.gov/files/document/r11587ncd.pdf) · [DME MAC LCD L33797](https://www.cms.gov/medicare-coverage-database/view/lcd.aspx?lcdid=33797) · [Policy Article A52514](https://www.cms.gov/medicare-coverage-database/view/article.aspx?articleid=52514) · [CGS continued-coverage FAQs](https://www.cgsmedicare.com/jb/help/faqs/current/oxygen.html)

## National and local fee selection

The service date selects a quarterly CMS DMEPOS archive. The tool reconciles the documented service-date beneficiary address against the state/ZIP crosswalk, searches the quarter’s former competitive bidding area ZIP list, then uses either that area’s fee table or the state fee table with its DME-specific rural list. The December 2025 national ZIP file supplies an independent state check. The claim must also establish the address on its own service date. The wrapper returns the file’s SHA-256, CSV member, row, column and pricing region for the selected HCPCS/RR/oxygen-category row. [CMS quarterly files](https://www.cms.gov/medicare/payment/fee-schedules/dmepos/dmepos-fee-schedule) · [CMS 2025 payment instructions](https://www.cms.gov/files/document/mm13888-cy-2025-update-dmepos-fee-schedule.pdf)

Using the same qualifying E1390 RR line, $220 submitted charge and no remaining deductible yields the following July 2025 amounts. The CGS jurisdiction C fee file independently confirms the Texas state rural and nonrural values. The Austin amount comes from the separate CMS former CBA fee table. [CGS Q3 fee schedule, page 108](https://www.cgsmedicare.com/jc/coverage/fees/2025/jc_fees_q325.pdf#page=108)

| Texas ZIP | Rate area | Allowed | Calculated coinsurance | Medicare before sequestration |
| --- | --- | ---: | ---: | ---: |
| 79830 | Rural | $173.32 | $34.66 | $138.66 |
| 79601 | Nonrural, outside former CBA | $95.58 | $19.12 | $76.46 |
| 78701 | Austin former CBA | $91.18 | $18.24 | $72.94 |

The accepted charge limits the allowed amount. The deductible applies first, then the 20% coinsurance to the remainder. Missing deductible evidence still permits a supported allowed amount while withholding the Medicare portion. Payment is conditional on the identified evidence and the equipment being reasonable and necessary. [Medicare Claims Processing Manual, chapter 20](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/clm104c20.pdf)

## Policy as known at the time

The September 27, 2021 decision allowed a MAC to limit initial coverage for certain other conditions under section D to the shorter of **120 days** or the prescription. On July 8, 2022 CMS corrected 120 to **90 days** to conform to the statute, retaining the September 27, 2021 effective date. CMS issued the revised operational transmittal September 8, 2022 and specified January 3, 2023 for implementation. These are three distinct historical facts. The edition query returns the text publicly available at the cutoff for the same service date. Its record of the earlier wording is evidence of the discrepancy, rather than permission to pay for 120 days. Each reviewer observation remains separately dated. [Original decision](https://www.cms.gov/medicare-coverage-database/view/ncacal-decision-memo.aspx?ncaid=301&proposed=N) · [July 2022 reconsideration](https://www.cms.gov/medicare-coverage-database/view/ncacal-decision-memo.aspx?ncaid=307&proposed=N) · [CMS CR 12877](https://www.cms.gov/files/document/r11587ncd.pdf)

The 2023 Lincare settlement describes billing for oxygen rentals after 36 paid months. The Part B conduct covered E0434, E0439, E1392 and K0738 during 2011–2022. The agreement separately addresses Medicare Advantage plan limits and copays. CMS’s 2025 CERT report estimated a 12.3% improper-payment rate for E1390 in 247 sampled claims, with a 7.7%–17.0% confidence interval. The estimate and settlement concern different populations and defects. Reviewing a possible new case requires the same beneficiary’s item history across suppliers, qualifying test and order, actual claim, adjustment and remittance. [Executed settlement, paragraphs C–J](https://www.justice.gov/d9/2023-08/5._lincare_final_fully_executed_settlement_agreement.pdf) · [2025 CERT report, page 72](https://www.cms.gov/files/document/2025-medicare-fee-service-supplemental-improper-payment-data-report.pdf#page=72)

## Reproduce the calculation

```sh
python3.11 scripts/home_oxygen.py --record checks/home-oxygen-example.json \
  --cache "$PAYMENT_EVIDENCE_DIR" --as-of 2026-12-09
python3.11 scripts/payment_review.py editions medicare-home-oxygen-rental-2025 \
  --event service=2021-11-05 --audience public --as-of 2022-07-07
python3.11 scripts/payment_review.py editions medicare-home-oxygen-rental-2025 \
  --event service=2021-11-05 --audience public --as-of 2022-07-08
```

The JSON example is synthetic. Each monthly prior payment entry has a month, HCPCS and final paid or suspended status on the reconciled component history. The complete history, initial study and any continued-coverage records have independent observation dates. Read the medical values in tenths of the stated unit, such as 550 for 55.0 mm Hg, 890 for 89.0% saturation and 20 for a 2.0 L/min flow. An order or review completed after the service date cannot qualify earlier care. Where the evidence does not resolve qualification, the tool leaves the payment open.
