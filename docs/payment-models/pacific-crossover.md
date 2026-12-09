# California and Washington Medicare Part B crossovers

California’s published nursing-facility billing example puts **$634.22** in the estimated amount due from Medi-Cal. The Medicare remittance contributes $534.22 of coinsurance and $100.00 of deductible. Washington’s ProviderOne guide pays the Medicare coinsurance on a qualifying FQHC encounter. Both states apply a ceiling to an ordinary physician crossover. [California nursing-facility billing examples, figure 2a and p. 11](https://mcweb.apps.prd.cammis.medi-cal.ca.gov/file/manual?fn=medicrltcex.pdf) · [Washington ProviderOne guide, Appendix J](https://www.hca.wa.gov/assets/billers-and-providers/appendix-j.pdf)

| Reviewed method | Accepted claim | Conditional state payment |
| --- | --- | --- |
| California, February 2025 | Single ordinary assigned physician service on CMS-1500, with comparable Medicare and Medi-Cal billing units and a known positive Medi-Cal allowance | The smaller of Medicare cost sharing and the positive difference between the lesser allowance and the prior payment credited by the state. |
| California, February 2025 | Nursing-facility Part B institutional UB-04 crossover billed to the Part A contractor with zero Medi-Cal share of cost | Full Medicare deductible plus coinsurance. The guide’s separate example with a share of cost is outside this route. |
| Washington, November 2026 | Single ordinary assigned physician service and code covered under both programs, with a known positive Apple Health allowance | The smaller of Medicare cost sharing and the positive difference between the lesser allowance and the prior payment credited by the state. |
| Washington, November 2026 | FQHC service on institutional bill 77x with billing taxonomy 261QF0400X and zero Medicare deductible | Full Medicare coinsurance on the crossover claim. The calculation ends at the encounter payment and excludes separate prospective payment settlements. |

California’s approved TN 98-016 took effect August 1, 1999. Pages 1–2 select state-plan rates for Part B QMB sharing and page 3 designates nursing-facility services for full Medicare-rate treatment. Its supplemental page also identifies a distinct psychiatric rule. The project inspected the supplement online. The cached approval packet for TN 24-0011, effective October 1, 2024, contains the coordinating section 3.2(b), which points to that supplement. The packet’s Part A premium buy-in start date has no role in the Part B calculations. The cached DHCS physician and nursing-facility instructions supply the operational rules. [Supplement 1 to Attachment 4.19-B, pp. 1–3](https://www.dhcs.ca.gov/wp-content/uploads/2025/10/StatePlan20Supplement20120to20Att204.19-B.pdf) · [CMS approval and California section 3.2(b), p. 29c](https://www.medicaid.gov/medicaid/spa/downloads/CA-24-0011.pdf) · [Medi-Cal crossover overview, pp. 1–2 and 12](https://mcweb.apps.prd.cammis.medi-cal.ca.gov/file/manual?fn=medicare.pdf) · [CMS-1500 instructions, pp. 8–10](https://mcweb.apps.prd.cammis.medi-cal.ca.gov/file/manual?fn=medicrcms.pdf)

Washington’s approved TN 03-019 took effect August 11, 2003. WAC 182-502-0110 requires assignment and distinguishes jointly covered care, Medicare-only services, long-term civil commitments and exhausted benefits. The November 2026 ProviderOne guide specifies the ordinary professional formula and institutional FQHC payment. Its account of December 20, 2015 identifies a change from denial code CARC 23 to an approved zero-dollar QMB claim when Medicare already exceeded the Medicaid ceiling. That change distinguished denial from a zero-dollar payment. [Washington plan, Supplement 1 to Attachment 4.19-B, pp. 1–3](https://www.hca.wa.gov/assets/program/SP_Att_4_Payment_for_Services.pdf) · [WAC 182-502-0110](https://app.leg.wa.gov/WAC/default.aspx?cite=182-502-0110) · [ProviderOne Billing and Resource Guide, pp. 125–126](https://www.hca.wa.gov/assets/billers-and-providers/providerone-billing-and-resource-guide.pdf)

## Facts and amounts

Use `ordinary_facts=yes` only for a timely, properly classified and adjudicated claim with verified QMB and Original Medicare Part B, state fee-for-service eligibility, assignment, an eligible provider, covered services, and the claim type specified above. The claim has no Medicaid nominal copayment, state share of cost, commercial supplement, additional payer, pending recoupment, quantity discrepancy, or exceptional billing rule. For a physician claim, verify its active comparable state rate. Unknown pricing, missing remittance facts, uncertain eligibility, and unreviewed settings return `unresolved`. These assumptions exclude Medicare Advantage, Part A inpatient and RHC payments, mixed claims and California’s nonphysician Charpentier supplement. For an otherwise supported claim, beneficiary liability for Medicare cost sharing is $0 even if the state pays $0. [42 U.S.C. §1396a(n)(2)–(3)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm) · [California CMS-1500 manual](https://mcweb.apps.prd.cammis.medi-cal.ca.gov/file/manual?fn=medicrcms.pdf) · [Washington crossover guide](https://www.hca.wa.gov/assets/billers-and-providers/appendix-j.pdf)

Enter the Medicare allowance, deductible, coinsurance, state-recognized prior payment, and Medicare cash as distinct amounts in cents. Use the primary remittance and state processing evidence to establish how any sequestration or contract adjustment was credited. The model computes the allowance less cost sharing and keeps the provider’s cash receipts separate. It applies no assumed sequestration percentage. When an adjustment’s state treatment is uncertain, enter `unknown` for `medicare_for_state`. In the published California illustration the $77.56 is a contract adjustment. DHCS instructs the facility to add it to the $2,227.39 Medicare cash for $2,304.95 in prior payments. The $2,939.17 allowance less $634.22 in cost sharing gives the same $2,304.95. Conditional combined cash is $2,861.61. The source supplies a billing example with an estimated amount due. A synthetic service date and confirmed QMB/no-share-of-cost assumptions make the example executable here. [DHCS figure 2a and billing formula](https://mcweb.apps.prd.cammis.medi-cal.ca.gov/file/manual?fn=medicrltcex.pdf)

A synthetic physician service with a $100 Medicare allowance, $20 coinsurance and $80 state-recognized Medicare payment yields $10 from Medicaid if the state allowance is $90. At an $80 or lower state allowance the secondary amount is $0. With $78.40 of actual Medicare cash, total conditional receipts in these two cases are $88.40 and $78.40. For a qualifying Washington FQHC claim with the same Medicare figures and no deductible, the guide yields $20 and $98.40. The unknown Medicaid fee is permitted only in the institutional branches that do not use it.

## Retrospective corroboration

On December 1, 1986, California’s Auditor General reported that delayed Medicare–Medi-Cal procedure-code matches resulted in $10 million of payments the auditor considered inappropriate. The report describes a September 1986 Controller follow-up. In its November 19 response the Department disputed the characterization, citing the difficulty of establishing equivalent procedures and the prospective implementation dates for newly matched rates. Its agreement to consider recovery was conditional on a pending legal opinion. The registry treats the audit as validation evidence for the comparable-rate question. It records neither an individual claim nor a recovery determination, and it makes no inference about the February 2025 training case. The report date, subsequent project access on December 9, 2026, and the reviewed 2025 service window remain separate. [California Auditor General report P-566, printed pp. 38 and 40–41](https://information.auditor.ca.gov/pdfs/oag/p-566.pdf)

## Replay

```sh
python3 scripts/payment_review.py calculate ca-qmb-part-b-crossover \
  --event service=2025-02-14 --as-of 2026-12-09 \
  --input coverage_from=2025-01-01 --input coverage_through=2025-12-31 \
  --input program=ca-qmb --input service_class=nursing-facility --input ordinary_facts=yes \
  --input medicare_allowed=293917 --input deductible=10000 --input coinsurance=53422 \
  --input medicare_for_state=230495 --input medicare_cash=222739 --input medicaid_allowed=unknown

python3 scripts/payment_review.py calculate wa-qmb-part-b-crossover \
  --event service=2026-11-16 --as-of 2026-12-09 \
  --input coverage_from=2026-01-01 --input coverage_through=2026-12-31 \
  --input program=wa-qmb --input service_class=fqhc --input ordinary_facts=yes \
  --input medicare_allowed=10000 --input deductible=0 --input coinsurance=2000 \
  --input medicare_for_state=8000 --input medicare_cash=7840 --input medicaid_allowed=unknown
```

The reviewed service months bound these two methods. Each registered edition has its own legal, public-availability and reviewer-access evidence. A historical event can still return an unavailable packet at an earlier reviewer cutoff. [Machine-readable source editions and inputs](pacific-crossover.json)
