# New York Medicaid crossover for Medicare Part B coinsurance

On June 30, 2015, New York owed **$4** on an ordinary physician line with $20 Medicare coinsurance, an $80 Medicare comparison amount and a $70 Medicaid-only fee. On July 1, the same amounts produced **$0**. Both patients owed **$0**. The numerical inputs are synthetic. The change in the state's obligation comes from two CMS-approved editions of New York's Medicaid state plan. [TN 11-32, Supplement 1 to Attachment 4.19-B p. 3](https://healthweb-back.health.ny.gov/regulations/state_plans/status/non-inst/approved/docs/app_2011-12-23_spa_11-32.pdf) · [TN 15-0038, same page](https://healthweb-back.health.ny.gov/regulations/state_plans/status/non-inst/approved/docs/app_2015-12-15_spa_15-38.pdf)

## Which service and edition apply

`ny-qmb-part-b-coinsurance` selects the state-plan page by service date. The reviewed interval begins June 1, 2015 and ends after April 30, 2016. The plan page approved December 19, 2011 took effect October 1, 2011. Its successor, approved December 9, 2015, took effect retroactively on July 1, 2015. New York's June 2015 provider instruction sets out the new general practitioner rule, its exceptions and the provider's obligation to accept payment in full. [June 2015 New York Medicaid Update](https://healthweb-back.health.ny.gov/health_care/medicaid/program/update/2015/2015-06.htm) · [2014 edition of 42 USC 1396a(n)(2)–(3)](https://www.govinfo.gov/content/pkg/USCODE-2014-title42/pdf/USCODE-2014-title42-chap7-subchapXIX-sec1396a.pdf)

| Active service with no special payment provision | June 2015 | July 2015–April 2016 |
| --- | --- | --- |
| Ordinary physician service | When Medicare's comparison amount exceeds the Medicaid-only fee, pay 20% of the coinsurance. When it is equal to or below that fee, pay the full coinsurance. | Pay the smaller of the coinsurance and the positive difference between the Medicaid-only fee and Medicare's comparison amount. An equal or higher Medicare amount leaves zero. |
| Ordinary outpatient facility service certified under Public Health Law Article 28 | Apply the capped difference, including zero at equality. | Apply the same capped difference. |
| Ambulance, licensed psychologist, or qualifying outpatient facility certified under Mental Hygiene Law Article 16, 31 or 32 | Pay full coinsurance. | Pay full coinsurance. |
| Separately payable physician-administered drug | Outside the drug correction's reviewed service period. | Use `ny-qmb-physician-drug-correction` for the full coinsurance directed by the April 2016 correction. |

Use confirmed service and provider classifications. Products of Ambulatory Care clinics, clinics primarily serving people with developmental disabilities, COPS programs, overlapping enhanced-clinic provisions, inactive/no-fee procedures, Medicare Advantage and Part B deductibles require separate rules. Entering `special` or `unknown` sends a case for review. The earlier 20% calculation also sends fractional-cent results for review because the cited provision gives the percentage without a rounding instruction. [Approved 2011 plan page](https://healthweb-back.health.ny.gov/regulations/state_plans/status/non-inst/approved/docs/app_2011-12-23_spa_11-32.pdf) · [Approved 2015 plan page](https://healthweb-back.health.ny.gov/regulations/state_plans/status/non-inst/approved/docs/app_2015-12-15_spa_15-38.pdf)

## Claim facts and ledger

Both methods accept the same fields. Money inputs are whole US cents. Eligibility dates are inclusive.

| Fields in command order | Meaning |
| --- | --- |
| `coverage_from`, `coverage_through`, `program` | Document the patient's simultaneous Original Medicare Part B and NY Medicaid FFS QMB enrollment, including QMB-plus when applicable. Use `ny-qmb` for a verified determination. |
| `service_class`, `ordinary_facts` | Choose `physician`, `article28`, `ambulance`, `psychologist`, `mental-hygiene`, or `physician-drug`. A `yes` certifies an eligible, assigned, separately adjudicated line, authorized provider and certified setting, active covered service, Medicare-first processing, and absence of other payers, duplicate payments, a nominal Medicaid copayment or a special payment provision. The drug route also requires a drug furnished and billed by the physician. |
| `medicare_approved`, `coinsurance`, `deductible` | Medicare's adjudicated gross allowance, its stated coinsurance and the deductible assigned to the line. This branch requires a zero deductible. The gross Medicare share equals allowance minus coinsurance. |
| `medicare_for_ny`, `medicare_cash` | The Medicare amount credited in the state's comparison and the actual federal remittance. Supply independently verified figures on the same claim. This implementation covers claims where federally remitted cash is at most the state comparison basis and the latter is at most Medicare's gross share. Other adjustment patterns and an unverified comparison basis go to review. |
| `medicaid_rate` | The Medicaid-only rate applicable to the service and provider. A positive verified rate is required for an ordinary physician or Article 28 comparison. A full-coinsurance branch may use `unknown` when the rate is immaterial. An explicitly supplied zero needs review for the inactive/no-fee rules. |

Medicare adjudicates first. When the verified line has no other liable insurer or third party, Medicaid is the payer of last resort for the state-calculated amount. If coordination is unresolved, the payment stays unresolved. Section 1396a(a)(25) governs ascertainment of third-party liability. [42 USC 1396a(a)(25)](https://www.govinfo.gov/content/pkg/USCODE-2014-title42/pdf/USCODE-2014-title42-chap7-subchapXIX-sec1396a.pdf)

For a July 1 service with $100 Medicare allowance, $20 coinsurance, $80 credited by New York and $78.40 in Medicare cash, an Article 28 Medicaid-only fee of $90 gives a $10 Medicaid payment, $88.40 total provider cash and $10 unpaid Medicare coinsurance protected from collection. A qualifying ambulance service with the same primary amounts gives $20 Medicaid and $98.40 provider cash. The $1.60 difference in this illustration is supplied from a hypothetical remittance; the model does not infer New York's comparison basis from a general sequestration percentage. [Medicare cost-sharing protections](https://www.govinfo.gov/content/pkg/USCODE-2014-title42/pdf/USCODE-2014-title42-chap7-subchapXIX-sec1396a.pdf) · [NY DOH provider instructions](https://healthweb-back.health.ny.gov/health_care/medicaid/program/update/2015/2015-06.htm)

## An error that New York reported

New York identified a real eMedNY implementation error affecting **some physician-administered drugs**. The state said the general changes were implemented in **January 2016** for service dates from **July 1, 2015**, and that the resulting reductions were too large for this class. Its **April 2016** notice directed retroactive full Part B coinsurance for the affected drugs, described automated reprocessing and scheduled a system correction for **late April 2016**. The notice does not supply the exact deployment date, the completed reprocessing date, or a particular claim's original and corrected remittances. The separate drug route computes the amount due under that instruction. In the $20 example it gives $20 Medicaid and $0 beneficiary liability. The state's report establishes the existence of the class error. Recovering an individual underpayment would require its actual records. [April 2016 NY Medicaid Update, eMedNY corrections](https://healthweb-back.health.ny.gov/health_care/medicaid/program/update/2016/2016-04.htm)

A separate State Comptroller audit of practitioner claims billed directly to eMedNY identified up to $8.7 million in questionable or improper Part B cost-sharing payments during June 1, 2012–May 31, 2017. The audit helps explain why verified enrollee, Medicare adjudication and duplicate-payment evidence matter. Its figures concern a different issue from the physician-drug underpayments. The evidence registry records December 9, 2026 for this project's reviewer and its verified public endpoints, separately from each approval, service period and report date. [December 2018 Comptroller audit 2017-S-36](https://www.osc.ny.gov/files/state-agencies/audits/pdf/sga-2019-17s36.pdf) · [Edition, access and retrospective records](state-crossover.json)

```sh
python3 scripts/payment_review.py replay ny-qmb-part-b-coinsurance --as-of 2026-12-09
python3 scripts/payment_review.py replay ny-qmb-physician-drug-correction --as-of 2026-12-09
python3 scripts/payment_review.py corroboration ny-qmb-part-b-coinsurance --as-of 2026-12-09
```

To reproduce the earlier $4 line directly, select the June service date and supply the same adjudicated inputs:

```sh
python3 scripts/payment_review.py calculate ny-qmb-part-b-coinsurance \
  --as-of 2026-12-09 --event service=2015-06-30 \
  --input coverage_from=2015-01-01 --input coverage_through=2016-12-31 \
  --input program=ny-qmb --input service_class=physician --input ordinary_facts=yes \
  --input medicare_approved=10000 --input coinsurance=2000 --input deductible=0 \
  --input medicare_for_ny=8000 --input medicare_cash=7840 --input medicaid_rate=7000
```
