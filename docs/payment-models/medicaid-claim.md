# Iowa Medicaid office claim and Medicare crossover

These two methods price one unmodified 99213 line in an independent Iowa physician office for service dates January 8–21, 2025, inclusive. Both use the same published Iowa rate of **$43.23**. The Medicaid-primary method applies the actual-charge ceiling. The QMB method computes the Medicare physician fee for the same line before applying Iowa’s secondary payment rule.

## Claim and enrollment evidence

The caller supplies confirmed full-benefit Iowa FFS enrollment, its inclusive dates, and age on the service day. For a crossover, the interval must also establish full-benefit QMB status. A Medicaid ID by itself is insufficient. Iowa’s eligibility system reports full or limited benefits, managed care, provider restrictions, and other coverage. Managed care, other benefit packages, incomplete enrollment evidence, and a service outside the verified interval return a review result. Initial income, resource, and disability determinations are upstream. [Iowa All Providers Manual, chapter I, pp. 26–27](https://hhs.iowa.gov/media/13832/download?inline=)

The four evidence fields accept `yes`, `no`, or `unknown`. A monetary ledger requires affirmative evidence for all four.

| Claim field | Evidence supporting `yes` |
| --- | --- |
| `enrolled_md` | The rendering physician is a licensed Iowa Medicaid-enrolled MD of provider type 02. The claim is payable under the ordinary physician fee schedule. |
| `necessary_visit` | The record supports an established-patient office service at this code, within the physician’s scope and medically necessary. Applicable benefit limits, exclusions and provider restrictions have been checked. |
| `billing_clear` | One properly documented unit on a timely, valid professional claim, blank modifier, private office POS 11. No bundled, duplicate, facility, telehealth or separately adjusted line. The submitted amount is the provider’s actual charge. |
| `coordination_clear` | Verified payer order, zero spenddown and no additional third-party coverage or payment. For a crossover the record also establishes an assigned Medicare-primary line already adjudicated before Medicaid, with no adjustment to the standard allowance or cost sharing. |

The cash examples use a 17-year-old with verified enrollment. For the QMB examples, assume the child qualified for Medicare due to ESRD through a parent meeting the work requirement, completed the applicable waiting period, and enrolled in Original Medicare Parts A and B. Iowa separately determined full-benefit QMB eligibility and FFS status. The visit concerns an ordinary covered office problem outside any monthly renal-care bundle. These facts describe a possible synthetic claim. [CMS guidance on Medicare for children with ESRD](https://www.medicare.gov/sites/default/files/2024-03/11392-getting-started-medicare-for-children-with-end-stage-renal-disease.pdf)

## Coverage, payment and billing

Iowa covers medically necessary physician office services subject to state-law limits. State-plan attachment 4.19-B specifies a physician fee schedule. Under 441 IAC 79.1(1)(c), the Medicaid allowance equals the lesser of the provider’s charge and the fee. Paragraph (13)(e) exempts people under 21 from the Medicaid copayment, including the nominal crossover charge otherwise conditional on an applicable copay. The Medicaid provider accepts the permitted reimbursement as payment in full. A patient age 21 or older triggers review for the applicable cost-sharing rules. [Iowa coverage rule 78.1](https://www.legis.iowa.gov/docs/iac/chapter/01-08-2025.441.78.pdf) · [Iowa reimbursement rule 79.1](https://www.legis.iowa.gov/docs/iac/chapter/01-08-2025.441.79.pdf) · [State plan, attachment 4.19-B, p. 6](https://hhs.iowa.gov/media/10350/download#page=12)

The January 6 and January 21 extracts each contain a physician MD file named `C02.CSV`. Both give type of service 1, code 99213, blank modifier, F factor **$43.23** and X factor **$30.61**, in rows 14828 and 14827 respectively when counting the header. The row start is January 1, 2024. The end field is the open-ended sentinel 99999999. Rule 79.1(7)(b) reduces the physician fee in listed facility settings. Iowa identifies X as the site-of-service differential. POS 11 uses the ordinary F row. The review ends at January 22 exclusive, independently of the row’s legal end. [Iowa’s archived January 2025 schedule](https://publications.iowa.gov/52566/) · [Iowa site-of-service guidance](https://secureapp.dhs.state.ia.us/impa/Information/ViewDocument.aspx?viewdocument=%28a6e4d8be-1c73-45df-b037-e1933640f31b%29)

For QMBs, the Medicare calculation uses the January 2025 participating-physician office fee of $83.40 and caps its allowance at the charge. With the deductible met, the normal provider share is 80%. Iowa defines Medicare provider reimbursement as the allowed amount less Medicare cost sharing. For this branch the state owes the smaller of the standard coinsurance and the positive excess of the Medicaid allowance over that Medicare provider reimbursement. The beneficiary owes zero. The ledger shows gross Medicare liability and gross provider entitlement. A remittance can differ after sequestration, offsets or other adjustments. The 80/20 split must produce whole cents for this method, otherwise the result requests rounded Medicare amounts. [January 2025 Medicare fee model](physician-fee.md) · [Iowa rule 79.1(22)](https://www.legis.iowa.gov/docs/iac/chapter/01-08-2025.441.79.pdf) · [Iowa state-plan supplement, pp. 2–4](https://hhs.iowa.gov/media/10351/download?inline=) · [42 USC 1396a(n)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm)

| January 15 example | Charge | Gross Medicare | Iowa Medicaid | Patient | Gross provider total | Protected unpaid Medicare sharing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Medicaid only | $100.00 | $0.00 | $43.23 | $0.00 | $43.23 | $0.00 |
| Medicaid only, below schedule | $30.00 | $0.00 | $30.00 | $0.00 | $30.00 | $0.00 |
| QMB, Medicare exceeds Iowa allowance | $100.00 | $66.72 | $0.00 | $0.00 | $66.72 | $16.68 |
| QMB, partial state payment | $50.00 | $40.00 | $3.23 | $0.00 | $43.23 | $6.77 |
| QMB, state pays full coinsurance | $40.00 | $32.00 | $8.00 | $0.00 | $40.00 | $0.00 |

The executable checks dates, coverage, claims evidence, and both fee caps. `grossProviderCents` includes both payers. `uncollectibleChargeCents` measures the difference between the submitted charge and the gross payable total. Unpaid protected coinsurance is already part of this difference. The charge, eligibility and other clinical facts above are illustrative. The state and Medicare fee inputs are published.

```console
python3 scripts/payment_review.py replay ia-medicaid-ffs-99213 --as-of 2026-12-09
python3 scripts/payment_review.py replay ia-medicaid-qmb-99213 --as-of 2026-12-09
```

The registry’s `service` date selects the reviewed legal editions. `--as-of` selects source availability for the review. The lower-level calculation for the $50 example is also available directly.

```console
lake env lean --run PaymentMain.lean ia-medicaid-qmb-99213 2025 1 15 20250101 20250131 full-qmb 17 11 yes yes yes yes 5000 assigned-deductible-met
```

## Retrospective evidence of a 2024 error

| Date | Event supported by Iowa’s records |
| --- | --- |
| March 1, 2024 | Effective service date of an erroneous change on certain evaluation and management schedules, according to Iowa Medicaid. Its later correction was retroactive to that date. |
| October 9, 2024 | Iowa Medicaid says it corrected the affected schedules on its website. |
| October 10, 2024 | Iowa issued Informational Letter 2636-MC-FFS. The letter names provider type 02 among those impacted and lists code 99213 among affected codes. It describes payment adjustments for incorrectly paid FFS and MCO claims. |
| January 6 and 21, 2025 | The two archived physician extracts agree on the office fee used here. The January examples use synthetic charges and enrollment records. |
| December 9, 2026 | The project reviewer retrieved and hashed the published notice, January ZIP, state rules, plan pages and provider manual. Earlier issue, effect, and correction dates remain distinct from this observed access date. |

The letter corroborates a reported administrative error affecting certain schedules. It does not identify an individual claim, an incorrectly enacted legislative provision, the original configuration edit date, or a January 2025 mispayment. It is attached as a validation source, with the payment calculation depending on the January fee archive and governing provisions. [Iowa Medicaid Informational Letter 2636-MC-FFS, pp. 1–3](https://secureapp.dhs.state.ia.us/IMPA/Information/ViewDocument.aspx?viewdocument=07b376e8-0054-40ec-9536-e138abd3de58)
