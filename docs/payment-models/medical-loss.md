# Medicaid managed-care medical loss ratio

`medicaid-managed-care-mlr` calculates the annual medical loss ratio (MLR) for one established Medicaid MCO, PIHP or PAHP under one approved contract in one state. The reviewed reporting year runs October 1, 2022 through September 30, 2023. An organization can have distinctly different amounts for medical spending, a projected rate benchmark, a contractual remittance and the state's federal share.

## Accounts and reporting population

Supply whole US cents. The field order below is also the Lean command order. Each amount must cover the same reporting population and year. The caller documents expense allocation, all Medicaid eligibility groups under the contract, the absence of a separate state-directed population calculation, and complete classified amounts under the 2022 regulation. The model covers an ongoing plan with no contract assumption, first-year exemption or separately eligible fraud-prevention expenditure. Mark `classification_verified` as `unknown` or `no` when a condition needs review. [42 CFR 438.8(a), (b), (e)–(i), (l), 2022 edition](https://www.govinfo.gov/content/pkg/CFR-2022-title42-vol4/pdf/CFR-2022-title42-vol4-sec438-8.pdf)

| Input | Evidence needed |
| --- | --- |
| `gross_incurred_claims` | Section (e)(2) claims total before the next three adjustments. Include covered direct payments, qualifying liabilities and reserve changes, applicable provider incentives, and net solvency-fund amounts once. Exclude administrative vendor fees, state remittances and §438.6(d) pass-through amounts. |
| `provider_recoveries`, `drug_rebates` | Recovered network-provider overpayments and prescription rebates received and accrued. Both are deductions. |
| `fraud_recoveries`, `fraud_reduction_expense` | Recovered claims payments and associated reduction costs. Add back the smaller of the two. Classify any corresponding provider recovery in the preceding deduction. Count distinct prevention costs separately when reviewing whether this route applies. |
| `quality_activities` | Qualifying §438.8(e)(3) expenditures after removing duplicates and checking the incorporated standards. |
| `premium_revenue`, `eligible_taxes_fees` | Section (f)(2) premium revenue, including applicable risk-sharing, reserves and other defined items, and separately verified eligible paragraph (f)(3) taxes, licensing and regulatory fees. Gross premiums exclude §438.6(d) pass-through payments. |
| `classification_verified` | `yes`, `no` or `unknown` for the accounting and scope conditions above. |
| `plan_type`, `member_months` | `ltss-only` for a plan covering only long-term services and supports. Use `standard` for other supported plans, including plans providing acute care and LTSS. Supply annual covered member months, or `unknown`. |
| `apply_adjustment` | `yes`, `no` or `unknown`. For a partially credible plan, document whether it applies the permitted adjustment. |
| `state_minimum_bps` | A documented state minimum in basis points, `none-higher` for the established 85% comparison standard or `unknown`. A mandated state threshold below 8,500 basis points needs review. |
| `remittance_terms` | `absent` confirms there is no contractual remittance, `required` establishes that a remittance applies on shortfall, and `unknown` leaves terms unresolved. `documented-shortfall` requires an actual contract provision establishing the shortfall formula below, or an explicitly hypothetical scenario. |

The numerator adds adjusted incurred claims and qualifying quality spending. The denominator subtracts eligible taxes and fees from premium revenue. A nonpositive denominator or deductions exceeding the supported claims total routes the report to review. Comparisons use exact integer cross multiplication. The command prints percentages rounded to two decimals for display.

## Credibility and remittance

The CMS bulletin supplies separate member-month tables for standard and LTSS-only plans. For standard plans, 5,400 through 380,000 member months are partially credible. For LTSS-only plans the interval is 630 through 45,000. Both endpoints are included. Within the interval the method interpolates neighboring table entries and rounds to the nearest tenth of a percentage point, following CMS Example 1 for a half-tenth. The adjustment is added to the raw ratio before comparison. Larger plans receive zero adjustment. A smaller plan is presumed to meet the standard. Its underlying expenditure ratio remains available. [CMS credibility bulletin, Table 1 and Examples 1–4](https://www.medicaid.gov/sites/default/files/federal-policy-guidance/downloads/cib073117.pdf)

The output compares the result with 85% and with the supplied state threshold. The 85% standard also figures in prospective actuarial rate setting. An actual transfer from plan to state depends on state terms. An established requirement without a formula returns `requiredAmountUnderContract` when the plan misses its documented target. For an expressly documented shortfall formula, Lean returns the positive adjusted-premium shortfall as an exact fraction of a cent. Contract-specific rounding, distributions and offsets require separate evidence. For a fully credible plan with $1,000 adjusted premium, $811 eligible spending and an 85% threshold, the hypothetical full-shortfall formula gives $39. With no contractual requirement the same case returns `noStateRequirement`. [42 CFR 438.8(c), (d), (h), (j)](https://www.govinfo.gov/content/pkg/CFR-2022-title42-vol4/pdf/CFR-2022-title42-vol4-sec438-8.pdf)

## Independent example and retrospective use

The 2017 CMS bulletin's Example 1 gives 81.1% before adjustment and 1,475 member months for an LTSS-only plan. Its 5.8-point adjustment yields 86.9%. The fixture uses synthetic $811 and $1,000 component amounts solely to reproduce that ratio. The comparison uses a supplied 85% threshold. Examples 3 and 4 independently illustrate fully credible and noncredible treatment. These are published numerical examples with hypothetical plans. [CMS credibility bulletin, pp. 4–5](https://www.medicaid.gov/sites/default/files/federal-policy-guidance/downloads/cib073117.pdf)

Run the fixture through the historical source gate:

```sh
python3 scripts/payment_review.py replay medicaid-managed-care-mlr --as-of 2026-12-09
```

For a separate claim of reporting error, retain the plan's original submissions, ledger classifications, state contractual terms and any corrected filings with their individual availability dates. Under §438.8(m), a retroactive capitation change affecting an already submitted report triggers recalculation and resubmission. A state's annual CMS summary includes plan numerators, denominators, ratios, member months and remittances owed. For a contractually required remittance the state reimburses CMS the federal share and reports its allocation methodology, accounting for applicable differences in matching rates. That dollar amount requires evidence beyond the plan MLR. The source registry preserves conservative December 9, 2026 access observations separately from the regulatory editions and the plan reporting dates. [42 CFR 438.8(k)–(n)](https://www.govinfo.gov/content/pkg/CFR-2022-title42-vol4/pdf/CFR-2022-title42-vol4-sec438-8.pdf) · [42 CFR 438.74(a)–(b)](https://www.govinfo.gov/content/pkg/CFR-2022-title42-vol4/pdf/CFR-2022-title42-vol4-sec438-74.pdf)
