# Medicare and Medicaid policy workflows

The review registry contains 16 methods involving Medicare or Medicaid. Each row below identifies a decision, the factual evidence it assumes, and the stage at which its answer stops. The larger federal index and state directories support research into the remaining policies.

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
```

## Scope remaining

The scoped index contains 3,931 federal section records. The inventory marks a section partially modeled when it has an identified provision-level implementation. It also contains 16,808 SPA and 711 waiver directory records, some with no attached text. A fee-table row can supply a price once coverage and billing conditions are known. A state directory record can identify a document for acquisition. Neither establishes that an entire policy has been formalized. The four-layer audit gives the remaining work by authority. [Source coverage](PAYMENT-SOURCE-COVERAGE.md) · [Machine-readable links](policy-links.json)
