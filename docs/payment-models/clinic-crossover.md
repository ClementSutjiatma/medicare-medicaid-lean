# How facility, service and processing dates change a crossover payment

All examples concern a full-benefit Qualified Medicare Beneficiary with assigned Original Medicare and directly administered Medicaid. A dated remittance, provider classification, coverage and the absence of other payers are inputs. The amounts are in cents. The separate-claim beneficiary balance is zero in every priced case. A protected unpaid balance cannot be billed to the beneficiary.

## Wyoming reported a pricing problem and an interim payment policy

CMS approved Wyoming 16-0013 on December 2, 2016, effective January 1, 2017. The state plan pays the lesser of the Medicare sharing and the applicable state fee minus Medicare's payment, floored at zero. For eligible Medicare-only services, the comparator fee is half the Medicare allowance. Wyoming's later bulletin calls January 1 the approval date. The signed approval letter distinguishes approval from effectiveness. [CMS approval and approved plan](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/WY/WY-16-0013.pdf)

A bulletin marked for deployment to FQHC/RHC providers on January 30, 2020 says the new pricing method produced unexpected results for encounter claims. Wyoming describes an interim payment of full Medicare cost sharing. Beginning March 1, 2020, it applied the corrected calculation to claims and adjustments regardless of date of service. Original Part B FQHC lines were priced individually. The bulletin gives no first date of incorrect pricing, affected claim count, individual payment or statewide dollar estimate. [Wyoming provider bulletin, pages 1–3](https://wyomingmedicaid.com/portal/sites/default/files/inline-files/2020_Institutional/Medicare_Crossover_Policy_Change.pdf)

The synthetic case uses the bulletin's first set of fee and sharing amounts. A February 20, 2020 service has a $295.55 state fee, $30 paid by Medicare, $175 deductible and $135 coinsurance. Both replays hold the underlying service and provider fixed.

| Processing date | State payment under the reported processing policy | Approved-plan comparator | Beneficiary balance |
| --- | ---: | ---: | ---: |
| February 28, 2020 | $310.00 | $265.55 | $0.00 |
| March 1, 2020 | $265.55 | $265.55 | $0.00 |

The $44.45 difference reconstructs the reported policy change. No real claim is identified. A qualifying physician-administered pharmaceutical line with positive remaining sharing that prices at zero under the comparator instead receives one cent under the bulletin. Its second worked illustration reports a $100 allowance, $30 paid by Medicare and $100 deductible. Entered as given, those values fail the single-line reconciliation check. A separate synthetic line with $70 deductible reproduces the bulletin's $20 payment. [Wyoming worked illustrations](https://wyomingmedicaid.com/portal/sites/default/files/inline-files/2020_Institutional/Medicare_Crossover_Policy_Change.pdf)

## Other provider and facility distinctions

| Jurisdiction and service period | What changes the secondary payment |
| --- | --- |
| Hawaii, December 1–9, 2026 | An independent office practitioner can receive the full $20 in sharing. For eligible hospital and FQHC services with an $80 Medicare payment and a $90 applicable state limit, Medicaid pays $10. The off-site FQHC/RHC branch requires the separately documented encounter and residence criteria. [Approved HI 08-007, final page](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/HI/HI-08-007.pdf) |
| District of Columbia, December 1–9, 2026 | The Part B state limit applies to a jointly covered professional line. The plan uses Medicare rates for specific Medicare-only services with no special method. For Part A coinsurance, compare the coinsurance amount, District facility amount and Medicare DRG amount. The District facility amount is the APDRG amount for an APDRG facility or the District calculated rate for other facilities. The per-diem example is restricted to one day. [DC 95-04, pages 1–3](https://dhcf.dc.gov/sites/default/files/dc/sites/dhcf/publication/attachments/DHCFStatePlanAttach4-19bSup1.pdf) |
| Missouri, December 1–9, 2026 | On ordinary outpatient hospital claims, the manual pays 75% of allowable cost sharing. A public hospital operated by the Department of Mental Health receives the full amount. The approved plan also sets a floor on payments from all sources. A synthetic $80 primary payment plus $15 Medicaid satisfies a $95 state floor. A verified floor of $95.01 needs further evidence of how the state reconciles the amount. [Approved MO 10-11, pages 1 and 6–7](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MO/MO-10-11-Att.pdf), [Missouri Hospital Manual, section 1.2](https://dss.mo.gov/sites/mydss/files/media/file/2026/08/Hospital-Manual-Published-08-11-26.docx) |
| Louisiana, May 2009 | The pharmacy manual describes payment of covered Original Part B drug sharing and separate denial of diabetic-supply crossovers when those supplies are included in the Medicaid nursing facility per diem. The ordinary drug branch requires a state ceiling at least equal to the Medicare allowance. The historical example establishes no current rate or facility payment. [Louisiana pharmacy manual, sections 37.7.2 and 37.7.4](https://www.lamedicaid.com/provweb1/manuals/pharm_benefits_manual.pdf), [Louisiana Administrative Code title 50, part I, section 8303](https://doa.la.gov/media/ogee2gb4/50.docx) |

District transmittal 95-04 carries an April 22, 1995 effective stamp and an August 23, 1995 approval stamp. A later QMB policy cover gives March 1, 2015, while its page footers give December 1, 2014. Both dates precede the modeled claim interval. The effective date of that later directive remains unresolved between its two printed dates. [District QMB policy](https://dhcf.dc.gov/sites/default/files/dc/sites/dhcf/publication/attachments/QMB_Policy.pdf)

## Retrospective replay

Pass both a service event and a processing event to the payment reviewer. Wyoming's correction changes which processing method the reviewer selects for the same service. The evidence registry separately stores each edition's legal or operational date, applicable review window, public-access evidence and actual reviewer-access evidence. December 9, 2026 is the documented access date for these retrieved editions. A 2009 service date or a 2020 targeted bulletin deployment does not establish that the project had the source then.

```sh
python3 scripts/payment_review.py replay wy-fqhc-before-march-2020 --as-of 2026-12-09
python3 scripts/payment_review.py replay wy-fqhc-processing-march-2020 --as-of 2026-12-09
```
