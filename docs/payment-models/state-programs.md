# Separate CHIP, the Basic Health Program and Washington WA Cares

## Separate CHIP family charges

For separate CHIP, 42 CFR 457.560(a) places a cumulative ceiling on premiums, fees, deductibles, coinsurance, copayments and similar charges across a family for the child's eligibility period. The modeled input is the family's total income over that period. The state plan determines how previous charges count toward the ceiling. The caller resolves cost-sharing exemptions, any lower plan limits, and service-specific limits before supplying the otherwise allowable charge. This method returns the maximum additional family charge under this rule. Medicaid-expansion CHIP uses different cost-sharing provisions. [66 FR 33810, 33815, 33824](https://www.govinfo.gov/content/pkg/FR-2001-06-25/pdf/01-15910.pdf)

For the sample October 1, 2025 charge, family income of $20,000.19 permits at most $1,000.00 in aggregate whole-cent charges. A family at $999.99 can incur at most one additional cent of an otherwise permissible $5 charge. Exactly $1,000.00 leaves zero additional liability. An opening balance above the limit returns `none` for review. `chip_preserves_family_cap` proves the exact five-percent bound for every accepted result, including income amounts that yield a fractional-cent cap.

## Basic Health Program funding

The 2015 payment notice sets the federal rate per covered enrollee-month for each applicable payment cell. This model takes the ordinary cell's estimated premium tax credit (PTC) and cost-sharing reduction (CSR) **before** the 95% shares are applied. Each input already incorporates the applicable demographic, geographic and actuarial factors and adjustments. Callers must establish a certified state program and applicable cell. Multiplying the combined estimate by 19 gives twentieths of a cent when estimates are supplied in whole cents. Payment rounding, enrollment aggregation, quarterly transfers, reconciliation and later years' methodologies require further modeling. [79 FR 13887, §§ II.B and III.B](https://www.govinfo.gov/content/pkg/FR-2014-03-12/html/2014-05257.htm)

For January 2015, a $300 PTC estimate plus a $20 CSR estimate yields a $304 federal rate. With a one-cent PTC estimate and zero CSR, the exact unrounded amount is 0.95 cents. The funding authority is ACA §1331. A §1332 waiver requires its own authority and methodology.

For 2026, section 71302 repealed a special premium tax credit rule for taxable years beginning after December 31, 2025. CMS's funding bulletin specifies zero federal funding for BHP enrollees in the affected group whose estimated household income falls below 100% of the applicable poverty line. Model this group after confirming enrollment, lawful presence, and Medicaid ineligibility due to immigration status. At or above the threshold the method takes the independently adjusted unscaled PTC as input. The CSR component is zero under the 2026 methodology. A zero federal contribution does not decide enrollment. The bulletin distinguishes the statutory eligibility rule from CMS's enforcement discretion. [Public Law 119-21, § 71302](https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm) · [2026 CMS funding bulletin, pp. 2–3](https://www.medicaid.gov/federal-policy-guidance/downloads/cib12102025.pdf)

For the calendar tax year beginning January 1, 2026 and February 2026 coverage, take a hypothetical $20,000 poverty threshold and a $300 otherwise-adjusted credit. Household income of $19,999.99 produces zero federal funding. At $20,000 the example rate is $285. The threshold and credit illustrate the boundary rather than representing published household or rate-cell data.

## Washington WA Cares Fund

Beginning July 1, 2026, Washington pays a long-term services and supports provider on behalf of a qualifying in-state beneficiary. The law permits combining units in one day and charges only the amount used against the person's lifetime benefit. The example covers a Washington resident whom the state has approved for the full 2026 award of $36,500. The caller supplies an approved provider, an approved service, the amount otherwise payable, and the beneficiary's reconciled balance across all previous providers. The state's prorated transition pathway, out-of-state pathway, eligibility determinations, and post-2026 benefit adjustments are outside this method. [Washington Laws of 2025, ch. 380, §§ 5, 8, 51](https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/Senate/5291-S.SL.pdf) · [WA Cares Basics, July 2026, p. 6](https://wacaresfund.wa.gov/sites/default/files/2026-07/WA%20Cares%20Basics.pdf)

For an August 2026 service, suppose a beneficiary has $150 remaining and incurs approved payments of $120.01 and $100 from two providers. The first receives $120.01 and leaves $29.99. The second receives $29.99 and exhausts the benefit. The model reports amounts paid to providers and the remaining benefit. It makes no determination about liability for any unpaid provider charge.

## Replay

The arithmetic can also be evaluated directly after `lake build`. Source editions, the service or coverage dates above, and the review team's access date are recorded independently in [the source registry](state-programs.json).

```sh
lake env lean --stdin <<'LEAN'
import Rules.StatePrograms
open Rules.StatePrograms
#eval chipCharge 2000019 99999 500
#eval bhp2015RateTwentiethCents 30000 2000
#eval bhp2026RateTwentiethCents 1999999 2000000 30000
#eval waCaresPayment 15000 12001
#check chip_preserves_family_cap
#check bhp_csr_increment
#check wa_payment_conserves_balance
#check wa_two_provider_witness
LEAN
```
