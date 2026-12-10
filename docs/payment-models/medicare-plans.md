# Medicare plan payments and drug benefit allocation

## Part C local beneficiary rebate

For the October 1, 2025 regulatory edition the inputs are a local plan's approved risk-adjusted non-drug bid and benchmark in cents per enrollee-month. If the benchmark exceeds the bid, the MA organization credits 50%, 65% or 70% of the difference to benefits or premium reductions according to the applicable quality rating. A qualifying new plan receives the 3.5-star treatment. A $900 bid and $1,000 benchmark at 4.5 stars produce a $70 monthly credit. An equal or higher bid produces zero savings. The output unit is one hundredth of a cent. This component assumes the CMS bid, benchmark and rating have already been determined. It does not calculate an individual risk score, actual plan disbursement or the enrollee's mix of benefits. [42 CFR 422.264](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec422-264.pdf) · [42 CFR 422.266](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec422-266.pdf)

## Part D defined-standard benefit in CY2025

For a non-LIS enrollee with only covered, non-applicable drugs subject to the deductible, the enrollee pays up to the $590 deductible. They then pay 25% until their own spending reaches $2,000. In this restricted history that happens at $6,230 gross drug spending. Above that point the sponsor's share is 60%, gross federal reinsurance is 40%, and enrollee cost sharing is zero. Phase cost amounts are in cents. Shares are returned in twentieths of a cent. This computes an exact pre-rounding benefit allocation. It assumes no earlier claim rounding difference, exempt drugs, outside cost credits, enhanced coverage or payment-plan billing. Callers must independently establish covered drug, benefit and enrollee classification. [CMS final 2025 program instructions](https://www.cms.gov/files/document/finalcy2025partdredesignprograminstructionsg.pdf)

For $580 prior gross spending and a $5,700 fill, $10 falls in the deductible phase, $5,640 in initial coverage, and $50 in catastrophic coverage. The beneficiary share is $1,420, the net sponsor share before annual reconciliation is $4,260, and gross federal reinsurance is $20. Lean proves that the three amounts add to the price for every input and that additional beneficiary cost sharing stays zero above the threshold in this cohort.

## Part D annual reinsurance settlement

The settlement takes adjudicated annual plan totals. The two drug groups share the ratio of total direct and indirect remuneration (DIR) to total allowed costs. That ratio reduces each group's catastrophic cost base. The federal percentages then apply separately, 20% for applicable drugs and 40% for non-applicable drugs. The final subsidy minus prospective payments gives a signed amount due to or recoverable from the sponsor. A zero denominator or costs outside the admitted range return unresolved. The output is exact rational cents, before final remittance rounding.

CMS gives $500 and $200 of allowed costs, $400 and $50 of catastrophic costs, and $210 total DIR. The result is $56 + $14 = $70. Using an illustrative $71 advance gives a $1 recovery. The advance is a test input. The command does not infer actual plan costs or payments. [CMS worked example, pp. 14–15](https://www.cms.gov/files/document/finalcy2025partdredesignprograminstructionsg.pdf#page=14) · [Public Law 117-169 §11201](https://www.govinfo.gov/content/pkg/PLAW-117publ169/pdf/PLAW-117publ169.pdf)

Use `python3 scripts/payment_review.py replay METHOD --as-of 2026-12-09` with `ma-local-rebate`, `part-d-standard-nonapplicable`, or `part-d-reinsurance`. Registry dependencies and the access evidence for each source are in [medicare-plans.json](medicare-plans.json).
