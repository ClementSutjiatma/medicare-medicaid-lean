# Part D benefit allocation, manufacturer discounts and risk sharing for 2025

The claim method allocates a covered fill among the beneficiary, manufacturer, Part D sponsor and gross federal reinsurance. It handles the deductible, initial coverage and catastrophic phases, including a single fill that crosses both boundaries. The reviewer supplies the applicable-drug and manufacturer classification. The claim uses defined-standard non-LIS cost sharing and a deductible-subject history without external payments toward true out-of-pocket spending. The proof checks that the four gross shares sum to the price of every accepted fill before cash rounding. [Lean definition and proof](../../Rules/DrugBenefit.lean) · [Source editions and limits](drug-benefit.json)

A separate method computes the manufacturer's share on negotiated prices already allocated to eligible phases. In 2025, ordinary applicable drugs have a 10% initial discount and 20% catastrophic discount. Eligible specified-small-manufacturer drugs have a 1% discount in each phase. The specified-manufacturer phase-in also applies for eligible low-income subsidy enrollees. Apply the qualifying drug, agreement, marketing and manufacturer criteria before supplying a classification. The result provides the manufacturer share for those costs. [CMS December 2024 manufacturer guidance](https://www.cms.gov/files/document/revised-manufacturer-discount-programfinal-guidance122024.pdf)

The annual corridor uses the same plan's reconciled target and adjusted net allowable costs. For a $1,000 target and $1,120 of allowable costs, Medicare pays the plan $41 under the ordinary corridor or $75.50 under the participating individual standalone PDP demonstration. At $880 of costs, Medicare recovers $41 under either case. The participation category is a required fact. The transfer is exact before settlement rounding. [CMS demonstration announcement](https://www.cms.gov/files/document/july-29-2024-parts-c-d-announcement.pdf) · [42 CFR 423.336](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec423-336.pdf)

```sh
python3 scripts/payment_review.py replay part-d-four-party-allocation --as-of 2026-12-09
python3 scripts/payment_review.py replay part-d-manufacturer-discount --as-of 2026-12-09
python3 scripts/payment_review.py replay part-d-risk-corridor --as-of 2026-12-09
```

Each review supplies a fill date or benefit-year date and an independent evidence cutoff. For an actual settlement, the approved bid, reconciliation inputs, plan classification and participation must also be substantiated.
