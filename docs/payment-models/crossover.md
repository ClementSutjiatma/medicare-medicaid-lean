# Iowa Medicare–Medicaid crossover review

An Iowa provider furnishes an otherwise covered Original Medicare Part B professional service to a Qualified Medicare Beneficiary (QMB). Medicare allowed $120, paid $96, and assigned $24 to coinsurance. Suppose Iowa Medicaid would allow $105 for that service. The approved Iowa method gives the provider $9 from Medicaid. The $15 of Medicare coinsurance left unpaid by the two programs creates no patient liability.

## Governing text and dates

Iowa SPA 17-004 uses the state-plan method for QMB Part B claims. For a Medicaid-covered service, subtract Medicare's payment from the applicable Medicaid fee, floor the difference at zero, and cap the result at the adjudicated Medicare deductible and coinsurance. The formula uses cents on a single fully adjudicated line. The state fee and the example dollar amounts are assumed inputs. [Iowa approved plan, Supplement 1 to Attachment 4.19-B, pp. 2–4, particularly the covered-service paragraph on p. 3](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/IA/IA-17-004.pdf#page=6)

Federal law permits states to limit these payments. When that limit reduces or eliminates a state's payment on a QMB service, Medicare's payment and any state payment satisfy the provider's claim against the patient for the service. If the state pays all of the Medicare cost sharing, the remaining amount is already zero. [2017 U.S. Code, 42 U.S.C. §1396a(n)(1)–(3), printed p. 3524](https://www.govinfo.gov/content/pkg/USCODE-2017-title42/pdf/USCODE-2017-title42-chap7-subchapXIX-sec1396a.pdf#page=27)

The Iowa amendment took effect July 1, 2017. Iowa submitted it August 1. CMS approved it October 13 and issued the approval letter October 16. This review covers service dates July 1 through October 13, inclusive. October 13 is the end of the examined interval. A later service date requires a check for superseding materials. The approval establishes the retroactive legal applicability. The dated federal compilation and approved Iowa package were retrieved for this review on December 9, 2026. This establishes an upper bound on public and team access to these exact editions. Their earlier availability to a historical reviewer remains unknown. [CMS approval letter and form](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/IA/IA-17-004.pdf#page=2)

## Draft comparison

The two proposed clauses below are invented for regression testing. The policy promise is to preserve the QMB billing protection.

- **Draft:** “Collect from the patient the Medicare cost sharing remaining after Medicaid pays.”
- **Revision:** “For a Qualified Medicare Beneficiary, the provider must accept Medicare's payment and any applicable Medicaid payment as payment in full for the protected Medicare cost sharing.”

| July 1 service, illustrative amounts | Approved plan | Draft as written | Revision |
|---|---:|---:|---:|
| Medicare already paid provider | $96 | $96 | $96 |
| Medicaid owes provider | $9 | $9 | $9 |
| Medicare cost sharing remaining after state payment | $15 | $15 | $15 |
| State text directs provider to collect from patient | $0 | $15 | $0 |
| Patient legally owes for Medicare cost sharing | $0 | $0 | $0 |

`Rules.Crossover.crossover_witness` checks all three results. `draft_conflict_iff` identifies every admitted line on which the draft directs an excess collection. The state rate minus the Medicare payment, floored at zero, must be less than the Medicare cost sharing. `revision_preserves_baseline` checks the revision on every input. One-cent controls exercise both the zero-payment boundary and the cap. The model also returns the protected Medicare liability when the applicable Medicaid fee is missing. [Lean model and proofs](../../Rules/Crossover.lean)

`iowaClaim` takes Iowa jurisdiction as a premise. Its flags require QMB status on the service date, an Original Medicare Part B professional claim, a Medicaid state-plan-covered service, no other payer, and no separate nominal Medicaid copay. A Medicare remittance must reconcile to the approved amount as primary payment plus deductible and coinsurance. Claims with sequestration or adjustments that break that equality require a different reconciliation. Medicaid-noncovered services use another formula in the same approval. A separate branch would be needed for them. The model reports out-of-scope lines separately from qualifying lines whose state payment computes to zero.

## Retrospective evidence about billing

In 2014, a CMS contractor interviewed 31 people in Michigan, Ohio and South Dakota who had experienced billing or access difficulties. Participants described providers charging them for protected Medicare cost sharing. The July 2015 report provides evidence of that kind of billing in the interviewed group. The sample was selected for these experiences. Its three states and earlier dates preclude attributing those bills to the 2017 Iowa amendment or the invented draft. The project reviewed the report on December 9, 2026. This retrospective link has no role in selecting a payment rule or establishing historical reviewer access. [CMS, *Access to Care Issues Among Qualified Medicare Beneficiaries*, Executive Summary and Appendix A](https://www.cms.gov/sites/default/files/repo-new/42/Access_To_Care_Issues_Among_Qualified_Medicare_Beneficiaries.pdf#page=6)
