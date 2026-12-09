# February 2026 change to Medicaid hospital-specific DSH limits

Congress changed the hospital-specific cap again on **February 3, 2026**. A Medicaid state plan rate year starting that day or later uses the amended cap for every qualifying hospital. An earlier-starting rate year continues under the previous rule, subject to the optional increase and payment protection below. The national 97th-percentile workbooks remain historical evidence of CMS decisions. The February statute removes that selection from the amended mandatory cap. [Public Law 119–75, §6106, pp. 643–645](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf#page=471) · [CMS all-state call, February 24, slide 17](https://www.medicaid.gov/resources-for-states/downloads/covid19allstatecall02242026.pdf#page=17)

| Period defined by the start of the state's rate year | How to review the hospital |
| --- | --- |
| Before October 1, 2022 | Apply the historical rule for that rate year. Section 6106(b)(2)'s unspent-allotment option starts with October 1, 2022. |
| October 1, 2022 through February 2, 2026 | Preserve the historic cap for the original state payment. Review any optional increase under the prior-year method with evidence of the state's election and unspent federal funds. |
| February 3, 2026 onward | Use the new mandatory hospital/year formula. A July 2025–June 2026 rate year remains in the previous group, while July 2026–June 2027 is in the new group. |

## Costs and receipts

The method starts with eligible Medicaid-primary and service-specific uninsured net costs. It also includes Medicaid or waiver services for which the state was a payer after Medicare or an *applicable plan*. Section 1862(b)(8)(F) defines those plans as liability insurance including self-insurance, no-fault insurance, and workers' compensation. Verify a single complete classification for each hospital service. A patient having Medicaid eligibility alone does not establish that Medicaid was a payer for a service. Ordinary group health coverage alone does not satisfy the cited applicable-plan definition. [§6106(a)](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf#page=471) · [42 USC §1395y(b)(8)(F)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partE-sec1395y.pdf)

Pool **all eligible secondary service costs and corresponding Medicaid, waiver, Medicare and applicable-plan payments across the entire hospital and year**. Only a positive pooled shortfall enters the cap. The model retains any signed primary/uninsured margin, adds the included secondary shortfall, floors the combined result at zero and compares it with documented DSH paid. It can return a projected full-year limit on dated estimates for a currently incomplete rate year. It requires complete annual records for a retrospective actual-cost calculation.

For example, the synthetic test pools $1,750 in qualifying secondary costs against $1,450 in receipts. One no-fault group has a surplus. Pooling that surplus leaves a $300 secondary shortfall. The $750 primary/uninsured base then yields a $1,050 full-year estimate. The published percentile list and the patient's unrelated group health costs add nothing to this computation.

## Prior payments and increases

The period must start from October 1, 2022 through February 2, 2026 and have unspent federal allotment. Verify the original state rate year, applicable federal year, actual paid adjustments, available federal portion and payer-specific matching charge for the exact proposed increase. The state may elect an increase only within both the amended hospital limit and the applicable state allotment. The model evaluates a specific requested increase. A request exceeding either constraint is returned as ineligible at the requested amount.

If the existing state plan or waiver already authorizes the payment, establish its scope. If a retroactive change is required, verify the state requested the Secretary's approval **by the date its independent certified audit was required to be submitted** for that rate year, and establish that CMS approved the change. The request and approval have independent clocks. An increase that is actually paid must appear in the state's annual §1923(j)(1) report or, as the Secretary determines necessary, an amendment. The model's financial test does not assert that the payment, reporting or CMS-64 posting took place. [§6106(b)(2)(A), (C)–(D)](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf#page=472)

For a qualifying prior year, §6106(b)(2)(B) protects an earlier payment from **state recoupment** if it was consistent with the October 1, 2021 version of §1923(g). The supplied facts must establish the prior-year circumstances, payment and old-law compliance. The method returns unresolved when those facts are missing. It makes no determination about federal disallowances or other independent state remedies. [§6106(b)(2)(B)](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf#page=472)

## Reproduction

Run `scripts/payment_review.py replay` with `--as-of 2026-12-09` for `medicaid-dsh-2026-modified-hospital-limit`, `medicaid-dsh-2026-prior-year-increase` or `medicaid-dsh-2026-prior-state-recovery`. The registry records statutory activation, rate-year applicability, dated operational guidance and reviewer access separately. The model requires independent external evidence for the state election and plan terms, CMS approval, audit due date, paid versus projected costs, matching charge and aggregate allotment ledger. It has no registered FY2027 national exception workbook. The amended hospital calculation does not need one.
