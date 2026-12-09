# Part B crossover payments in Alabama, Minnesota and Ohio

The methods cover selected Original Medicare Part B claims for full-benefit Qualified Medicare Beneficiaries (QMBs) in state fee-for-service Medicaid. They accept services from **December 1 through December 9, 2026**, with a separate reviewer cutoff and dated claim record. The examples are synthetic. The Minnesota example reproduces amounts published in the provider manual. It does not identify a December 2026 patient. [Source versions, dates and digests](additional-crossover.json)

| Example | Payment decision | Medicaid | Beneficiary |
|---|---|---:|---:|
| Alabama ground ambulance | Medicare credited $80 on a $100 service. The $95 state allowance leaves $15 toward the $20 coinsurance. | $15.00 | $0 |
| Alabama hospital outpatient | On the same $100 allowance and $80 payment, a **hypothetical** 90% hospital rate sets a $90 ceiling. The actual applicable percentage requires separate evidence. | $10.00 | $0 |
| Minnesota ordinary professional line | The agency example gives $34.79 Medicare allowed, $15.30 paid, $19.49 sharing, and $21.77 state allowed. | $6.47 | $0 |
| Minnesota psychologist or psychiatrist | An independently billed psychologist mental-health service with $20 coinsurance receives full sharing. An otherwise identical psychiatrist physician service with an $80 state fee and $80 Medicare payment receives $0. | $20.00 / $0.00 | $0 |
| Ohio hospital outpatient | For the whole claim, Medicare credited $80, another insurer paid $5, original sharing was $20, and the Medicaid-only allowance was $93. | $8.00 | $0 |

## Alabama

Under SPA AL-10-002 and rule 560-X-1-.14(3), ordinary medical and ambulance claims use the applicable Medicaid rate and credit the Medicare payment. The signed federal letter expressly identifies the ambulance change. For an outpatient hospital claim the approved page and rule 560-X-7-.26(2) instead set the ceiling by multiplying the Medicare allowed amount by the applicable outpatient percentage. The program checks that percentage in basis points. It leaves a binding fractional-cent result unresolved until the reviewer establishes the rounding instruction. The reviewed routes exclude a separate Medicaid copayment, a separate Medicare copayment and other insurers. [Approved page 10a](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AL/AL-10-002-Att.pdf) · [General payment and billing rule](https://admincode.legislature.state.al.us/api/rule/560-X-1-.14) · [Hospital outpatient rule](https://admincode.legislature.state.al.us/api/rule/560-X-7-.26)

**The CMS directory gives a different approval date from the signed records.** The directory says April 23, 2010. The approval letter bears that date and expressly says CMS approved the amendment on April 22. Both the signed HCFA-179 and the plan page give April 22. All of them date the service change to May 14, 2010. The project observed these versions on December 9, 2026. These records do not identify an individual payment affected by the metadata difference. [Directory entry](https://www.medicaid.gov/medicaid-spa/2019-12-09/45021) · [April 23 letter](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AL/AL-10-002-Ltr.pdf) · [Signed form, boxes 18–19](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AL/AL-10-002-179.pdf)

## Minnesota

Minnesota Statutes §256B.0625, subd. 57(a) gives January 1, 2012 as the service-effective date of the ordinary state-rate limit. Paragraph (b) exempts mental-health and ESRD dialysis services and expressly returns psychiatrist and mental-health specialty APRN physician services to the ordinary limit. The approved plan sets out the provider and service exceptions in Supplement 1 to Attachment 4.19-B, item B. In this implementation, the psychologist mental-health and ESRD dialysis routes pay the adjudicated deductible and coinsurance. Other institutional exemptions, DME competitive bidding and related supplemental payments require their own review. [Minnesota statute, subd. 57](https://www.revisor.mn.gov/statutes/2026/cite/256B.0625#stat.256B.0625.57) · [Compiled plan, PDF pp. 1669–1671](https://mn.gov/dhs/assets/mn-medicaid-state-plan_tcm1053-727987.pdf#page=1669) · [Provider manual and $6.47 example](https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=dhs16_146872#medicare_b)

The CMS listing for Minnesota SPA 20-0016 links a 187-byte JSON file under its approval-document heading. The file contains five annual percentages and counts for 2016 through 2020. The official Minnesota compilation contains the actual plan page with the June 24, 2021 approval stamp and October 1, 2020 effective date. The project checked the link on December 9, 2026. When the link first pointed to this file remains unknown. [CMS listing](https://www.medicaid.gov/medicaid-spa/2021-07-22/110161) · [Linked payload](https://www.medicaid.gov/media/file/1915camendpercapprove2021-07-02.json-2) · [Approved item B, PDF p. 1671](https://mn.gov/dhs/assets/mn-medicaid-state-plan_tcm1053-727987.pdf#page=1671)

## Ohio

The state prices the entire eligible outpatient hospital claim as if Medicaid were the sole payer. It subtracts the Medicare paid or payable amount and applicable prior payments, floors the difference at zero, and caps payment at the original Part B deductible, coinsurance and copayment. The input is the whole-claim state amount established under the applicable hospital payment method. Cash received from Medicare can differ from the amount the state credits. The model keeps those quantities distinct and requires reconciliation if the insurer and state payments together would exceed the outstanding cost sharing. [Approved SPA OH-22-0020, printed p. 3a](https://www.medicaid.gov/medicaid/spa/downloads/OH-22-0020.pdf#page=5) · [Authenticated rule 5160-2-25(B)(2)](https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/0/2/5160-2-25_20230709.pdf#page=2)

Under (B)(2)(c), if the department has liability and cannot calculate its maximum, it **may** pay full sharing. A documented agency determination is entered as `agency-unable`. The program reports the permitted full amount and leaves the state's payment open pending its decision. Use `unknown` when the reviewer lacks the maximum. The approved hospital page took effect June 2, 2022. CMS approved it September 1 and dated the letter September 2. The authenticated rule took effect July 9, 2023. All three methods use independent public and reviewer evidence records. [Signed approval and page](https://www.medicaid.gov/medicaid/spa/downloads/OH-22-0020.pdf) · [Discretionary rule, PDF p. 3](https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5160/0/2/5160-2-25_20230709.pdf#page=3)

```sh
lake build
python3 scripts/payment_review.py replay al-qmb-part-b-crossover --as-of 2026-12-09
python3 scripts/payment_review.py corroboration al-qmb-part-b-crossover --as-of 2026-12-09
python3 scripts/payment_review.py replay mn-qmb-part-b-crossover --as-of 2026-12-09
python3 scripts/payment_review.py replay oh-qmb-part-b-hospital-crossover --as-of 2026-12-09
```
