# Medicaid inpatient upper payment limits and managed-care rate ranges

Both examples use the October 1, 2024 annual edition of Title 42. The service or rating-period data and the judgments supplied below are illustrative. The review observed the exact GovInfo PDFs by December 9, 2026. The registry stores their SHA-256 values and the single day examined separately from reviewer access. [Source records](medicaid-rates.json)

## Inpatient upper payment limit

For an inpatient hospital cohort in one state and period, §447.272(b) compares total subject Medicaid payments with a reasonable estimate of what Medicare payment principles would yield for that group’s services. Run the test separately for state-owned or operated facilities, other government facilities, and privately owned and operated facilities. The caller supplies the group estimate, classified hospital totals including ordinary and supplemental payments, and a determination that the data cover the cohort. Nursing facilities and ICFs/IID require their own demonstrations. [42 CFR §447.272(a)–(c), p. 545](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol4/pdf/CFR-2024-title42-vol4-sec447-272.pdf)

Suppose two private hospitals each contribute $100 to an illustrative $200 group estimate. Their subject payments are $120 and $80. The group meets its limit. Increasing the second hospital’s payment to $80.01 produces a one-cent excess. An independently classified §1923 DSH adjustment falls under §447.272(c)(2), with its separate DSH limits. The model accepts a DSH column to preserve that distinction. An entire facility goes in the `exempt` category only when the §447.272(c)(1) facility exception has been established. A hospital receiving a qualifying DSH adjustment can still have subject base and supplemental payments. The result reports both the group subject amount and the DSH amount excluded from included facilities.

`ownership` takes `state`, `local` (non-state government), or `private`. `cohort_complete` takes `yes`, `no`, or `unknown`. `medicare_principles_limit` takes cents or `unknown`. `providers` is a comma-separated list of `ID:ownership:classification:subject-cents:DSH-cents` rows, or `empty`. Use mutually exclusive `included`, `exempt` or `unknown` for classification. Unknown ownership and unknown subject payments are accepted as `unknown`. Assign each hospital one identifier, reconcile payments to the same services and period, and omit excluded DSH dollars from the subject field. The command rejects duplicate identifiers and distinguishes an unknown estimate, empty cohort, all-exempt cohort, and above-limit result.

```sh
python3 scripts/payment_review.py calculate medicaid-inpatient-hospital-upl \
  --event demonstration_as_of=2024-10-01 --as-of 2026-12-09 \
  --input ownership=private --input cohort_complete=yes \
  --input medicare_principles_limit=20000 \
  --input 'providers=A:private:included:12000:0,B:private:included:8000:1000,C:local:included:70000:0'
```

## Managed-care rate range

For one contract rate cell using the range option, §438.4(c)(1) limits the upper rate to 105% of the lower. The model uses whole cents per member-month and checks `100 × upper ≤ 105 × lower` before rounding. It also checks whether the selected capitation rate lies between the endpoints. With a $100 lower rate, $105 upper rate and $102 selected rate, those two numeric checks pass. At $105.01 the upper bound fails. [42 CFR §438.4(c), p. 292](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol4/pdf/CFR-2024-title42-vol4-sec438-4.pdf#page=2)

The six evidence inputs separately record whether the certification justifies the data, methods and assumptions for both endpoints, both endpoints carry actuarial certification, the state documented its selection criteria, the criteria exclude prohibited intergovernmental-transfer considerations, the state documented the actual payment point consistently with its criteria before the rating period, and it publicly posted the required endpoint and method disclosures before contract execution. Supply `yes`, `no` or `unknown` for each. A failed or unresolved condition remains visible alongside other results. A pass applies to these selected initial-range checks. §§438.4(b), 438.5, 438.6 and 438.7 supply additional requirements, including actuarial development and CMS review and approval. During-period changes have separate conditions in §438.4(c)(2)(ii)–(iii).

```sh
python3 scripts/payment_review.py calculate medicaid-capitation-rate-range \
  --event rating_period_start=2024-10-01 --as-of 2026-12-09 \
  --input lower=10000 --input upper=10500 --input selected=10200 \
  --input bound_methods_justified=yes --input both_bounds_certified=unknown \
  --input criteria_documented=yes --input permitted_criteria=yes \
  --input selection_documented_before_start=yes --input disclosures_posted_before_contract=yes
```

`hospital_group_witness` checks the two-hospital boundary with separately classified DSH dollars. `rate_range_witness` checks the 5% boundary, a one-cent excess, and the effect of missing actuarial evidence. [Verified Lean examples](../../Rules/MedicaidRateReview.lean)
