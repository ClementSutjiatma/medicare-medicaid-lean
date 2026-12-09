# Medicaid when another insurer may pay

A covered prenatal visit with a $100 net Medicaid rate illustrates the February 2018 change. On February 8, under the ordinary pre-amendment prenatal rule, Medicaid paid the provider and sought reimbursement from the probable primary insurer. On February 9 it returned the unpaid claim for primary adjudication. Once the insurer pays $70 on a qualifying $100 line, Medicaid owes $30. Returning the claim for primary processing leaves the ultimate Medicaid payment open. These are synthetic services with no patient cost sharing. [Public Law 115-123 §53102(a)](https://www.govinfo.gov/content/pkg/PLAW-115publ123/pdf/PLAW-115publ123.pdf) · [CMS clarified instructions, pp. 2–3](https://www.medicaid.gov/federal-policy-guidance/downloads/cib111419.pdf) · [Formal definitions](../../Rules/ThirdParty.lean)

## Replay the law change and compare the subsequent reports

For this comparison, service, filing and processing occur on the same day. The adult’s otherwise payable fee-for-service claim has an established probable payer, no prior third-party payment, no applicable state waiver or optional waiting election, and no pediatric or child-support exception. The project limits this historical comparison to January–March 2018. For earlier claims with a partial or disputed primary disposition the pre-amendment branch requests review. In the later branch a numerical primary amount means the final substantive disposition. An administrative rejection leaves liability unresolved.

```sh
for day in 2018-02-08 2018-02-09; do
  python3 scripts/payment_review.py calculate medicaid-prenatal-tpl-transition \
    --event same_day="$day" --as-of 2026-12-09 --input fee_cents=10000 \
    --input primary=probable-unresolved --input standard_facts=yes
done
python3 scripts/payment_review.py corroboration medicaid-prenatal-tpl-transition \
  --audience public --as-of 2019-08-09
```

Public Law 115-123 deleted the prenatal exception effective on enactment, February 9, 2018. The separate amendment to the pediatric waiting provision has its own implementation history. GAO interviewed officials in nine selected states and found inconsistencies between the June 2018 CMS guidance and the law. Four states reported fully implementing the prenatal change. The other five described being at earlier stages. GAO publicly released its report on August 9, 2019. CMS corrected its instructions on November 14. The project obtained the source editions on December 9, 2026. The public-audience command above can show the GAO finding on its release date. With the reviewer audience and the same cutoff the report is withheld. The report does not date an individual system edit or establish the payment of a particular claim. [GAO findings and public release date](https://www.gao.gov/products/gao-19-601) · [June 2018 guidance](https://www.medicaid.gov/federal-policy-guidance/downloads/cib060118.pdf) · [CMS correction](https://www.medicaid.gov/federal-policy-guidance/downloads/cib111419.pdf)

## Ordinary and preventive pediatric claims

For Q4 2025 the federal fee-for-service method distinguishes a probable but unresolved payer, a documented agency finding of no probable liability, unavailable benefits, an adjudicated amount, and missing reviewer evidence. An adjudicated payment equal to or greater than the Medicaid fee produces zero additional Medicaid payment. Where benefits are unavailable, Medicaid pays its schedule amount. A later recovery requires its own evidence and process. The amount here is gross Medicaid provider payment on a covered line with no patient cost sharing. [42 CFR 433.139(b)–(d)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec433-139.pdf)

For a verified preventive pediatric service, the usual route pays the full schedule amount and seeks recovery. A state may adopt the 90-day waiting option only with the required cost-effectiveness and access findings. In the example the initial bill to the insurer was October 1. At the start of December 30, day 90 is still open. At the start of December 31, 90 full days have passed after the filing date. A separate finding of continued nonpayment through processing, supplied as `unpaid_through_processing=yes`, allows the $100 Medicaid line to be paid. A probable payer identified at filing alone cannot establish nonpayment 90 days later. A positive previously adjudicated pediatric payment calls for individual reconciliation before authorizing additional payment. An unknown state election or initial filing date leaves the result unresolved when that fact controls. Title IV-D cases, special waivers, managed care, Medicare crossover and claims with a competing payer require their own payment rules. [42 USC 1396a(a)(25)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXIX-sec1396a.pdf) · [CMS compliance bulletin](https://www.medicaid.gov/federal-policy-guidance/downloads/cib082721.pdf)

```sh
python3 scripts/payment_review.py replay medicaid-ffs-third-party --as-of 2026-12-09
```

## Mississippi Attachment 4.22-B

| Decision | Result under the reviewed December 2020–March 2021 plan |
|---|---|
| Unanswered primary claim | An otherwise covered line billed to the primary insurer December 1, with a January 4 written inquiry, still unanswered on February 1, may go through the no-response override. A properly filed form dated February 1 and a verified $100 net fee yield $100 under the ordinary service policy with referral for future recovery. Without the filed form, the result describes eligibility to file. |
| Recovery of paid claims | Two trauma claims paid at $150 and $100 for one beneficiary in a complete month meet the inclusive $250 threshold. $249.99 is below it. For qualifying preventive pediatric or IV-D claims with the required claim indicators and no listed primary amount, $100 triggers a monthly invoice. A recovery action leaves the amount eventually recovered open. |
| What the patient can be charged | When the state-plan amount including approved cost sharing is $100, a settled $96 primary liability and a matching $96 cash payment with an approved $5 copayment allow at most $4 in collection. A documented $100 primary liability and only $96 actually paid still bar patient collection. A $100 or greater primary payment leaves zero collectible. When approved cost sharing is zero the model also computes the Medicaid balance. A nonzero approved copayment can require additional service-specific rules to price the state remittance. |

The plan requires a written inquiry after the 30-day response window and permits an override after 60 days. Day 30 and day 60 return a boundary review where the outcome would depend on the time of checking. An unknown inquiry record leaves the determination open. A recorded inquiry, the date of the properly filed form, absence of a primary reply and all other service-specific payment prerequisites are separate facts. Supply a civil date in `form_filed`, `no` for confirmed absence, or `unknown` where the evidence is missing. A bare `yes` leaves the filing date unresolved. An early form does not become valid merely because time passes. The examples assume no competing recovery or Medicare rule. [Approved SPA packet, Attachment 4.22-B pp. 1–1A](https://www.medicaid.gov/Medicaid/spa/downloads/MS-20-0009.pdf)

For the patient-limit route, `primary_liability_cents` is the documented legal obligation and `primary_cents` is cash actually paid on the same line. An outstanding obligation yields a positive Medicaid cash figure only after settlement and confirmation of the no-cost-sharing amount. The federal rule supplies the settled secondary-payment formula. [42 CFR 433.139(b)(1), 2020 edition](https://www.govinfo.gov/content/pkg/CFR-2020-title42-vol4/pdf/CFR-2020-title42-vol4-sec433-139.pdf)

The stamped pages and state announcement identify October 1, 2020 as effective and November 20 as the date of approval. The approval letter also uses “approved effective November 20, 2020.” To avoid deciding that inconsistency, these methods review events from December 2020 through March 2021. The historical override requires an original primary filing on or after November 20. None of these dates supplies a date of access for the project reviewer. [State announcement](https://medicaid.ms.gov/cms-approved-ms-spa-20-0009-third-party-liability/) · [Dated source records](third-party.json)

```sh
python3 scripts/payment_review.py replay ms-medicaid-tpl-override --as-of 2026-12-09
python3 scripts/payment_review.py replay ms-medicaid-tpl-recovery --as-of 2026-12-09
python3 scripts/payment_review.py replay ms-medicaid-tpl-patient-limit --as-of 2026-12-09
```
