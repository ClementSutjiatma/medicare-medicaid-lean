# Medicare and Medicaid policy workflows

The registry contains **61** Medicare and Medicaid methods. For each one, `scripts/payment_review.py list` gives the event dates, required inputs, sources and runnable examples. Table counts below describe records in identified editions. Each decision has its own service, jurisdiction and population limits.

| Policy | What the expanded implementation can decide |
|---|---|
| Medicare home health, CY2025 | In Autauga County, Alabama, four skilled-nursing visits reach the selected group's threshold and pay $1,988.55 gross. Three visits including a qualifying initial nursing visit pay $569.18. Covered visits have $0 patient cost sharing. [HIPPS, wage and visit logic](payment-models/home-health.md) |
| Medicare inpatient rehabilitation, FY2025 | Using the same facility and initial assessment, a three-day qualifying transfer pays $5,553.46 and a three-day home discharge pays $2,935.64 before additional claim settlement. [Facility and case-mix lookups](payment-models/inpatient-rehab.md) |
| Other state QMB crossovers | California and Washington distinguish ordinary Part B services from selected institutional claims. Texas and Florida treat the same $80 remaining Part B deductible differently. Texas also prices an inpatient hospital Part A crossover from a verified remittance. Each route specifies its service month, claim class and state fee requirements. [California and Washington](payment-models/pacific-crossover.md) · [Texas and Florida](payment-models/southern-crossover.md) |
| New York Medicare–Medicaid crossover | On an otherwise identical QMB physician service, June 30, 2015 yields $4 of state coinsurance and July 1 yields $0. The covered physician-administered drug example yields $20 state payment and $0 patient liability. New York later reported that some of these drugs had been underpaid. Stated coinsurance and Medicare cash after sequestration are separate inputs. [New York methods and reported error](payment-models/state-crossover.md) |
| Medicaid third-party liability | Tracks the February 2018 prenatal law change, the Q4 2025 preventive pediatric filing clock and general secondary payment. Mississippi's approved plan adds the provider's no-response override, patient collection ceiling, and monthly trauma recovery or preventive-claim invoice thresholds. [Dated claim and recovery paths](payment-models/third-party.md) |
| Pediatric Medicaid coverage | Massachusetts screening decisions combine Appendix W with enrollment, requests, prior screening and interperiodic needs. The federal follow-up method applies to medically necessary diagnostic and corrective services for qualifying people under 21. A payment route requires a rendered, classified service. [EPSDT reviews](payment-models/epsdt.md) |
| Medicare hospice, dialysis and laboratory collection | FY2025 hospice pricing covers four care levels, geographically adjusted payments and the last-week service intensity add-on. CY2025 adult dialysis uses the case mix, facility factors and applicable drug add-on, including a dated correction. Lab specimen collection and qualifying travel have separate 2024–25 allowances. [Hospice](payment-models/hospice.md) · [Dialysis](payment-models/dialysis.md) · [Specimen collection and travel](payment-models/lab-collection.md) |
| Medicare–Medicaid crossover | Uses the January 2025 Iowa physician schedule for 1,910 codes. Of those, 1,872 match at least one supported Medicare setting. A qualifying $80 office charge for 99214 yields $64 gross Medicare, $2.80 Iowa, $0 owed by the beneficiary and $13.20 protected from collection. [Iowa schedule and both payer amounts](payment-models/state-fees.md) |
| Medicare inpatient and outpatient hospitals | Prices the FY2025 IPPS operating component with the hospital wage index, MS-DRG and transfer branch. Prices 1,638 Q1 2025 outpatient service codes across 78 APCs under standard separate-payment conditions. Calculates covered Part A hospital and SNF cost sharing across 2024–26 annual boundaries. [IPPS](payment-models/hospital-pricing.md) · [OPPS](payment-models/outpatient-apc.md) · [Beneficiary cost sharing](payment-models/part-a-cost.md) |
| Medicare laboratory and coverage | Selects all eight 2024–25 national lab releases, including Q3 2025 V2. A separate method computes the statutory Pap payment minimum for 22 listed codes when the local fee and national limitation are evidenced. The Medicare Coverage Database lookup covers 357 NCD, 1,030 LCD and 2,188 article records in the captured exports. The acupuncture method applies the chronic lower back pain exception, visit limits and provider requirements. [Lab lookup](payment-models/laboratory-pricing.md) · [Coverage editions and clinical example](payment-models/coverage-editions.md) |
| Medicare Advantage and Part D | Computes a CY2025 community continuing-enrollee Part C risk factor from the two raw scores, and a local monthly payment component from an approved bid. Part D methods allocate covered standard fills across four parties, apply manufacturer discount phase-ins and settle the annual risk corridor for ordinary and participating demonstration plans. [MA risk adjustment](payment-models/advantage-risk.md) · [Part D](payment-models/drug-benefit.md) |
| Medicaid federal participation | Matches an eligible paid expenditure using all 56 FY2025 regular FMAP rows and applicable adjustments. Applies the separate 90% federal match for qualifying family planning. Territorial caps require separate evidence. [Matching and beneficiary amounts](payment-models/federal-match.md) |
| Medicaid drug payment and rebates | Calculates California retail pharmacy payment using July 23, 2025 NADAC, applicable state and federal caps, dispensing fee and submitted prices. Separately computes quarterly statutory unit rebates from evidenced manufacturer prices, including the 2024 AMP-cap transition. [California claim](payment-models/pharmacy-claim.md) · [Quarterly rebates](payment-models/drug-rebate.md) |
| Medicaid payment oversight | Reviews a rate-reduction SPA against the comparative-payment, expenditure and public-process requirements. Computes a managed-care medical loss ratio with credibility adjustments, with remittance depending on the contract. [SPA access analysis](payment-models/access-review.md) · [Managed-care loss ratio](payment-models/medical-loss.md) |

### Earlier claim and review cases

| Decision | Executable result and boundary |
|---|---|
| Iowa Medicare–Medicaid crossover | For an otherwise covered January 15, 2025 office visit by a full-benefit QMB under 21, a $50 submitted charge produces $40 gross Medicare, $3.23 Medicaid and $0 beneficiary liability. The provider absorbs $6.77 of protected cost sharing. The example uses the actual January professional schedules and confirmed enrollment, assignment and deductible status. A separate 2017 method compares baseline, draft collection clause and revision. [January workflow](payment-models/medicaid-claim.md) · [2017 draft witness](payment-models/crossover.md) |
| Original Medicare Part A | Three pneumonia MS-DRGs have a dated FY2025 IPPS operating-base calculation. Provider adjustments and final settlement remain open. For post-hospital SNF care, the model applies the ordinary three-day inpatient stay and 30-day transfer rules from Pub. 100-02 to actual calendar dates. [IPPS](payment-models/inpatient.md) · [Skilled nursing](payment-models/skilled-nursing.md) |
| Original Medicare Part B physician services | The Iowa 99213 calculation derives the fee from RVUs, geographic adjustments and the conversion factor. A separate verified January 2025 lookup reads the national file by carrier, locality, code and setting. The lookup assumes coverage, assignment, deductible met, one unit and standard cost sharing. [Iowa fee formula](payment-models/physician-fee.md) · [Published prices](payment-models/published-fee.md) · [Proposed and final conversion factors](payment-history/pfs-2025.md) |
| National and local Medicare laboratory coverage | For a November 2024 assigned independent-lab screening G0328 claim, the NCD, claims manual, fee and sequestration yield $17.64 cash on an $18 charge with $0 owed by the beneficiary. A separate historical Palmetto LCD and coding article govern a specified Alabama vitamin D test and produce a $29.60 allowance before adjustments. Documentation, prior screening history and jurisdiction are explicit inputs. [National claim](payment-models/medicare-claim.md) · [Alabama local decision](payment-models/local-coverage.md) |
| Medicare Advantage and Part D | The local MA rebate operates on an approved bid, benchmark and quality rating. Part D has a 2025 defined-standard non-LIS, non-applicable-drug path across benefit phases and a separate annual federal reinsurance settlement on supplied plan totals. [Part C and D](payment-models/medicare-plans.md) |
| Medicaid fee-for-service | Iowa's January Medicaid-primary example pays $43.23 for an otherwise covered $100 child office visit. In South Carolina an October 2024 contracted short-term psychiatric hospital stay for a qualifying child yields $2,400 for three authorized days and $0 patient liability. The examples use approved state plan materials, provider rules, and dated rates. [Iowa 4.19-B](payment-models/medicaid-claim.md) · [South Carolina 4.19-A](payment-models/state-inpatient.md) |
| Medicaid payment oversight | §447.272 checks an inpatient aggregate upper payment limit for an ownership group, given a complete classification and a supported Medicare-principles estimate. §438.4(c) checks selected capitation-range and documentation conditions. The original state tables expose regular and enhanced FMAP for FY2026–27. [Rate review](payment-models/medicaid-rates.md) · [State matching percentages](../Rules/States.lean) |
| Section 1115 demonstration | One CalAIM reentry service in an identified California jail falls within the authorized window 90 days before the documented expected release. At 91 days it is too early. The decision checks this condition for federal participation. Additional expenditure, budget and matching evidence would be needed to calculate dollars. [CalAIM expenditure authority](payment-models/demonstration.md) |

## Reproduce the crossover

From the repository root, with Lean 4.19.0 and Python 3.11 or later, build once and run the case. The first command after the build returns both January crossover examples with their source editions. The second holds the service date fixed and uses the earlier reviewer cutoff. It returns an unresolved packet and exit code 3.

```sh
lake build
python3 scripts/payment_review.py replay ia-medicaid-qmb-99213 --as-of 2026-12-09
python3 scripts/payment_review.py review ia-medicaid-qmb-99213 --event service=2025-01-15 --as-of 2025-01-15
```

A historical review supplies legally relevant events and an independent public or reviewer cutoff. The command validates each required edition in Python and in the Lean execution path. Approval, publication, observed reviewer access, and acquisition receipts have different meanings. Unknown access or an event outside the checked interval withholds the calculation. The bare Lean functions accept supplied premises for proofs and arithmetic experiments.

## Trace an issue to evidence

Iowa's October 2024 notice identifies a schedule error effective for certain services from March 1, 2024 and says the website was corrected on October 9. The source identifies the provider class and code associated with the January examples. The first configuration-edit date and the outcome for any particular claim remain unknown. The report is stored separately from the January fee authority. Only validation sources accessible by the selected cutoff appear in the corroboration command. [State notice and source chronology](payment-models/medicaid-claim.md#retrospective-evidence-of-a-2024-error)

```sh
python3 scripts/payment_review.py corroboration ia-medicaid-qmb-99213 --as-of 2026-12-09
python3 scripts/rule_history.py --service 2025-01-15 --as-of 2024-08-01 --audience public
python3 scripts/provision.py '42 CFR 447.272'
python3 scripts/policy_inventory.py list --program Medicaid --status indexed-only --limit 5
python3 scripts/policy_inventory.py summary
python3 scripts/policy_inventory.py jurisdictions --jurisdiction Iowa
```

## Scope remaining

| Area | Remaining work |
|---|---|
| Original Medicare facility and ancillary payment | Extend home health to assessment-to-HIPPS grouping, HHVBP and outliers. Extend IRF to impairment coding, high-cost outliers and full remittance. Other PPSs, rate years and claim-level edits also remain. Hospice caps, nonstandard dialysis treatments and final remittance adjustments require additional evidence and rules. |
| Medicaid state payments | Extend state-specific crossover, institutional, outpatient, pharmacy and long-term care methods across the other jurisdictions. Review each approved page, its amendments, the state code or contract and the applicable rates. |
| Coverage, settlement and evidence | Other clinical criteria and historical decisions, plan-specific contracts, waiver expenditure terms, and verification against actual remittance and recovery records remain open. |


The original section index contains 3,931 federal records for this scope. A separate edition-specific inventory covers the two complete GovInfo statutory compilations and the 3,669 section nodes of the 2025 annual CFR in scope. [Complete federal text inventory and edition differences](FEDERAL-CORPUS.md)

The inventory marks a section partially modeled when it has an identified provision-level implementation. It also contains 16,808 SPA and 711 waiver directory records, some with no attached text. A fee-table row can supply a price once coverage and billing conditions are known. A state directory record can identify a document for acquisition. Neither establishes that an entire policy has been formalized. The four-layer audit gives the remaining work by authority. [Source coverage](PAYMENT-SOURCE-COVERAGE.md) · [Machine-readable links](policy-links.json)
