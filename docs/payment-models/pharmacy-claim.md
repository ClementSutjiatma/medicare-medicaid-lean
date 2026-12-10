# California retail prescription reimbursement

An illustrative July 23, 2025 Medi-Cal Rx claim for **100 acarbose 25 mg tablets** has a published NADAC of **$0.15059 per tablet**. California’s July MAIC list gives **$0.07490 per tablet**. The historical state ingredient file independently reports the same $0.07490 lowest cost for NDC **00054014025**. With the verified low-volume fee, a submitted $35 usual and customary charge and $40 gross amount due, the modeled allowance is **$20.69**. The allowed ingredient is $7.49 and the dispensing fee is $13.20. The provider, charges and eligibility are illustrative. [CMS NADAC dataset](https://data.medicaid.gov/dataset/f38d0706-1239-442c-a3cc-40ef1b686ac0) · [California July MAIC list](https://ca.main.mercerrx.us-east-1.prod.ext.oss2.mercer.com/api/v1/document/6839d21477c72890425afbe0/download)

| Reviewed July 23 ingredient evidence | CMS NADAC per EA | State historical lowest per EA | Interpretation |
| --- | ---: | ---: | --- |
| Acarbose 25 mg, 00054014025 | $0.15059 | $0.07490 | The July MAIC lists $0.07490. The state result supports the scenario that the FUL produces no further reduction. |
| Eliquis 5 mg, 00003089421 | $9.69129 | $9.69129 | The two amounts coincide. This supports a nonbinding-cap scenario without establishing individual FUL or MAIC absence. |
| Metformin HCl 500 mg, 23155084101 | $0.01446 | $0.01434 | A NADAC-only calculation would overstate the ingredient. The state figure alone does not identify which component lowered it. |

The cross-check uses the “Lowest Cost” column in `pfs_20261203.txt`, choosing the latest row effective on or before service for each NDC. The three applicable rows took effect July 1, July 23 and July 1, respectively. California DWC publishes these historical Medi-Cal-derived ingredient values for workers’ compensation. Its pharmacy fees and reimbursement rules are outside this calculation. The pinned ZIP was inspected December 9, 2026. The state replaces the ZIP at its published URL weekly, so retain the captured edition to reproduce the check. [DWC file description](https://www.dir.ca.gov/dwC/FeeSchedules/Pharmaceuticals/index.html) · [DWC file endpoint](https://www.dir.ca.gov/ftproot/PFSandNPI.zip)

## From the state plan to a paid claim

CMS approved California SPA 17-002 on August 25, 2017, effective April 1, 2017. Supplement 2 to Attachment 4.19-B sets the retail ingredient at the lowest applicable value among NADAC (or WAC when NADAC is unavailable), FUL, and MAIC. The federal regulation supplies the aggregate upper-limit framework. The California state plan applies its lower-of rule to individual retail claims. [CMS-approved state plan pages](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/CA/CA-17-002.pdf) · [42 CFR § 447.512](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol4/pdf/CFR-2024-title42-vol4-sec447-512.pdf)

The dispensing fee is $13.20 for verified prior-year volume below 90,000 prescriptions and $10.05 beginning at 90,000. Volume includes Medicaid and other payers. The July processing instructions take the lowest of ingredient plus fee, pharmacy U&C and submitted gross amount due. Effective July 18, an actually blank or zero U&C in NCPDP field 426-DQ triggers reject DQ. Missing evidence about what was submitted requests review. [2025 attestation bulletin](https://medi-calrx.dhcs.ca.gov/cms/medicalrx/static-assets/documents/provider/publications/2025.03_A_Pharmacy_Provider_Dispensing_Fee_Self-Attestation.pdf) · [July 18 FAQ, question 44](https://medi-calrx.dhcs.ca.gov/cms/medicalrx/static-assets/documents/faq/Medi-Cal_Rx_Transitioning_Medi-Cal_Pharmacy_Services_from_Managed_Care_to_FFS_FAQs.pdf) · [July 18 billing edit](https://medi-calrx.dhcs.ca.gov/cms/medicalrx/static-assets/documents/provider/publications/2025.07_A_Now_Active_Usual_Customary_Charge_Requirement.pdf)

## Run a claim

```sh
python3 scripts/payment_review.py calculate ca-medi-cal-retail-rx-20250723 \
  --event service=2025-07-23 --as-of 2026-12-09 \
  --input ndc=00054014025 --input quantity=100 --input pharmacy=ordinary-retail \
  --input tier=attested:89999 --input wac=unknown --input ful=nonbinding \
  --input maic=0.07490 --input usual_cents=3500 --input gross_cents=4000
```

For a second example, use NDC `00003089421`, quantity `60`, tier `attested-low`, `ful=nonbinding`, `maic=nonbinding`, `usual_cents=55000` and `gross_cents=60000`. Ingredient plus fee is $594.67740. The $550 U&C limits the allowance to exactly $550. For an NDC with a verified NADAC, the program ignores WAC even if the supplied WAC is lower.

| Input | Meaning |
| --- | --- |
| `ndc`, `quantity` | Use all 11 NDC digits and a positive whole quantity in EA. The claimant must verify the product, coverage, dispensed quantity, unit and eligibility. |
| `pharmacy` | `ordinary-retail` confirms a clean California, non-340B, single-ingredient retail legend fill with Medi-Cal primary, standard substitution, no patient share, third-party payment, special modifier or other claim-level adjustment. `payer-unknown` and `other-payer` request coordination review. `340b`, `other` and `unknown` leave separate routes unresolved. |
| `tier` | `attested:N` uses the accepted prior-calendar-year net prescription count for this pharmacy's fee assignment on the service date. `attested-low` and `assigned-standard` assert a verified applicable tier. `unknown` requests evidence. |
| `wac` | Unit WAC in USD. Used only for a verified missing NADAC row and a product otherwise established to qualify for WAC. `unknown` requests evidence when WAC is needed. A missing file, nonstandard row or unit mismatch never establishes missing NADAC. |
| `ful`, `maic` | Applicable unit USD limits to six decimals. `none` affirms no applicable limit. `nonbinding` affirms evidence that a limit cannot further reduce the selected ingredient amount. `unknown` stops the calculation. A numeric zero is distinct from absence and receives review of the zero-ingredient fee treatment. |
| `usual_cents`, `gross_cents` | Submitted whole-cent amounts. A confirmed blank or zero U&C triggers the missing-charge disposition. `usual_cents=unknown` requests evidence. Unknown, blank or zero gross due receives review. |

The result records ingredient and allowed price in **millionths of a dollar**. The fee and exact whole-cent allowance fields are in cents. A fractional-cent final result leaves the cash-remittance field empty pending the applicable rounding convention. The method does not determine patient debt, manufacturer rebates or ultimate federal matching.

## Check another NDC

The July 23 weekly snapshot has **30,374 rows** in the pinned CMS annual CSV. Both the normal accounting command and the standalone lookup require the service and access dates to pass their review gates. To query any NDC, populate the evidence cache and set its path. The three examples above also include tested row excerpts for offline replay.

```sh
python3 scripts/payment_evidence.py ../payment-evidence --method ca-medi-cal-retail-rx-20250723
export PAYMENT_EVIDENCE_CACHE=../payment-evidence
python3 scripts/pharmacy_claim.py --service 2025-07-23 --as-of 2026-12-09 --ndc 00003089431
```

The lookup verifies the SHA-256 of the complete annual source and the weekly row count, preserves leading NDC zeros, checks the individual row's effective date, and requires a unique matching community (`C/I`), each (`EA`), prescription (`OTC=N`) row. Rows with a corresponding generic comparison, another unit or a different pricing class request further review. A missing NDC in a complete verified snapshot may use WAC only after the claimant establishes that it is an otherwise eligible retail legend EA product. Absence from the price reference cannot establish that a drug is covered. The research date, weekly snapshot, individual price-effective date and annual source edition are each retained separately. [Annual source CSV](https://download.medicaid.gov/data/nadac-national-average-drug-acquisition-cost-12-31-2025.csv) · [Dated source registry](pharmacy-claim.json)
