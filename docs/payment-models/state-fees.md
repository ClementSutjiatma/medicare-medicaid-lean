# Iowa physician fee schedule and Medicare crossover, January 2025

For a covered Iowa physician office service billed at $80, code 99214 has a Medicaid fee of $66.80 and a Medicare fee of $117.48. In the synthetic Medicaid-only case, Iowa owes the physician $66.80. For a full-benefit Qualified Medicare Beneficiary (QMB) with the Part B deductible met, the charge caps Medicare's allowed amount at $80. Medicare's gross share is $64, Iowa owes $2.80, and the physician may collect $0 from the patient. The remaining $13.20 of Medicare coinsurance is protected. [Iowa fee archive](https://publications.iowa.gov/52566/) · [CMS January 2025 physician fee release](https://www.cms.gov/files/zip/pfrev25a-updated-01/10/2025.zip)

## Which schedule rows can be priced

The two state extracts dated January 6 and January 21 each contain 15,046 physician MD records covering 11,006 codes. The following counts use a January 15 service date. Each code is counted once in the code rows and once per applicable setting in the setting rows.

| Scope | Count |
| --- | ---: |
| Active, unmodified physician MD codes with medical type of service 1 | 10,968 |
| Codes with both the ordinary F and site-of-service X factors | 1,920 |
| Codes with one positive, consistent F/X pair that passes all state checks | 1,910 |
| Iowa prices for POS 11 and POS 22 | 3,820 |
| Iowa codes with a supported Medicare price in at least one setting | 1,872 |
| Crossover prices for POS 11 | 1,852 |
| Crossover prices for POS 22 | 1,871 |

For a standard professional line, the state pays the smaller of the actual charge and the applicable fee. The calculator accepts provider type 02, medical service type 1, a blank modifier, and one unit. Both snapshots must give the same prices and row-effective dates. An open-ended 99999999 is interpreted separately from the archived January service window. A finite end date equal to the service day is reserved for review. Ten codes have an X amount above the F amount in both extracts. The reviewed rule describes a facility reduction. Those ten codes are withheld pending further evidence. Single-factor, zero, manual, anesthesia, drug-specific and ambiguous pricing paths require separate review. [State plan Attachment 4.19-B, item 5a](https://hhs.iowa.gov/media/10350/download#page=12) · [Iowa rules 79.1(1)(c), (7) and (22)](https://www.legis.iowa.gov/docs/iac/chapter/01-08-2025.441.79.pdf) · [State guidance on the X factor](https://secureapp.dhs.state.ia.us/impa/Information/ViewDocument.aspx?viewdocument=%28a6e4d8be-1c73-45df-b037-e1933640f31b%29)

POS 11 selects the private office amount. POS 22 selects the professional fee for an on-campus hospital outpatient service. Hospital facility charges have their own payment method. For QMBs, the code, blank modifier and setting must also match the January CMS files in Iowa carrier 05102, locality 00. A verified positive fee and an applicable RVU setting are required. Of the 1,872 codes with a matched Medicare setting, 1,871 have status A and one has status T. The T route also requires confirmation of the same-day billing condition. These row counts measure price availability. Whether a particular person and service qualify still depends on the claim facts. [CMS January physician pricing and status checks](published-fee.md)

## Which claim facts are checked

The enrollment interval must include the service date. It must establish Medicaid-only FFS or full-benefit FFS plus QMB status, matching the selected route. This implementation limits the Medicaid copay exemption to a member under 21. Each affirmative claim input represents evidence from the eligibility response, patient record, submitted claim or remittance.

| Input | Required evidence |
| --- | --- |
| `enrolled_md` | An enrolled, participating MD rendered the service and qualifies for the indicated provider type and ordinary fee. |
| `clinical_coverage` | The member had the applicable benefit, the exact procedure was medically necessary and authorized where required, and this site of service was appropriate. For QMB, both programs cover the service. |
| `ordinary_billing` | A valid claim for one covered, separately payable professional unit at the actual charge, blank modifier, ordinary fee and no special payment adjustment. Bundling, global or multiple-procedure, professional/technical component, preventive cost-sharing and service-specific exceptions have been resolved. |
| `coordination_clear` | No spenddown or other third payer. For QMB, Medicare is primary, has adjudicated the service on assignment, and its standard cost sharing applies. |
| `medicare_status` | The crossover route requires `assigned-deductible-met`. The selected Medicare fee and charge must yield whole-cent standard shares. Fractional-cent results request the adjudicated Medicare amounts. |

A known failed or unknown prerequisite returns a review result. The ledger reports gross Medicare liability before sequestration, the amount due from Medicaid, the collectible patient amount, and gross provider entitlement. The protected unpaid Medicare sharing is part of the difference between charge and total entitlement. Remittance cash, offsets and recoveries require additional evidence. [Iowa physician coverage rule](https://www.legis.iowa.gov/docs/iac/chapter/01-08-2025.441.78.pdf) · [Iowa provider manual, chapter I](https://hhs.iowa.gov/media/13832/download?inline=) · [Approved crossover supplement](https://hhs.iowa.gov/media/10351/download?inline=) · [Federal QMB protection](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396a.htm)

## Reproduce a claim

Fetch the releases to a local evidence cache and run the calculation with the exact code, date and setting. The report includes the state records and, for QMBs, the matched CMS price and RVU records. Both Iowa witnesses use the scenario described in the [single-code claim model](medicaid-claim.md), including the possible under-21 Medicare entitlement.

```sh
python3 scripts/payment_evidence.py ./payment-evidence --method ia-md-schedule-qmb
python3 scripts/state_fee.py qmb --cache ./payment-evidence \
  --service 2025-01-15 --as-of 2026-12-09 --code 99214 --place-of-service 11 \
  --coverage-from 20250101 --coverage-through 20250131 --coverage-program full-qmb \
  --age-years 17 --enrolled-md yes --clinical-coverage yes --ordinary-billing yes \
  --coordination-clear yes --charge-cents 8000 --medicare-status assigned-deductible-met
python3 scripts/state_fee.py ffs --cache ./payment-evidence \
  --service 2025-01-15 --as-of 2026-12-09 --code 99214 --place-of-service 22 \
  --coverage-from 20250101 --coverage-through 20250131 --coverage-program medicaid-only \
  --age-years 17 --enrolled-md yes --clinical-coverage yes --ordinary-billing yes \
  --coordination-clear yes --charge-cents 8000
python3 scripts/state_fee.py inventory --cache ./payment-evidence \
  --service 2025-01-15 --as-of 2026-12-09
```

The POS 22 Medicaid-only example uses $49.07, the state’s X amount for the same code. Both routes check service applicability and reviewer or public access before opening the cached archives. The reviewed period is January 8–21, 2025, inclusive. The exact source bytes were observed during the December 9, 2026 project review. A direct registry replay exercises conditional Lean arithmetic on supplied prices. The archive-backed command above supplies the prices from the actual rows. [Registry](state-fees.json) · [Lean calculation](../../Rules/StateFee.lean)
