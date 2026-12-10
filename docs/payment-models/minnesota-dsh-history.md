# Minnesota historical DSH payments

Minnesota’s historical additional disproportionate population adjustments used separate formulas for hospitals that contracted to provide coordinated general assistance care, hospitals drawing on a temporary uncompensated care pool, and hospitals paid by MinnesotaCare for people ineligible for Medicaid. The register of four executable methods preserves the service/admission date, legislative snapshot, separate approval, dated ledger and reviewer cutoff. [Original Minnesota 10-11 plan](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-10-011-Att.pdf) · [Minnesota 11-22 plan](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-11-22.pdf)

## When the two periods diverged

Chapter 200 signed March 26, 2010 originally used six months in both the eligible service window and the period for measuring the pool’s available money. First Special Session chapter 1 signed May 21 extended eligible services through February 28, 2011. Article 16 §42 changed subdivision 8(b) and carried forward the six-month funding reference in subdivision 8(d). The legislature also changed the second state fiscal year appropriation. The first year’s unused portion could carry into the second. [Original chapter 200, art. 1 §12 and art. 2 §2 subd. 4](https://www.revisor.mn.gov/laws/2010/0/200/laws.1.12.0) · [May amendment, art. 16 §42 and art. 25 §19](https://www.revisor.mn.gov/laws/2010/1/1/) · [2010 codification, §256D.031 subd. 8](https://www.revisor.mn.gov/statutes/2010/cite/256D.031)

| Enacted snapshot | Eligible services | Funding period named in subd. 8(d) | State FY2010 | State FY2011 | Appropriated total |
|---|---|---|---:|---:|---:|
| March 26 | June 1–November 30, 2010 | Six months | $1,538,000 | $18,462,000 | $20 million |
| May 21 | June 1, 2010–February 28, 2011 | Six months | $1,538,000 | $28,462,000 | $30 million |

DHS’s June 28, 2010 public notice explicitly described the $30 million pool and all nine service months. Approved Attachment 4.19-A §13.08 also covers those nine months and caps the entire pool at $30 million. The wording difference can thus be traced to a specific enactment and the agency interpretation to a later dated notice. Establishing a payment error would require a distribution or settlement record showing how the state actually used the period. [June 28, 2010 State Register, p. 1873](https://www.revisor.mn.gov/state_register/34/52/) · [Approved plan §13.08](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-10-011-Att.pdf)

## Historical amounts and limits

| Method | Verified basis | Returned value |
|---|---|---|
| Contracted coordinated-care distribution, §13.07 | Quarter funding and statewide calendar-2008 GAMC fee-for-service inpatient and outpatient payments to qualified contracted hospitals. Hennepin County Medical Center, Regions Hospital, Saint Mary’s Medical Center and University of Minnesota Medical Center–Fairview receive 110% basis weights. | Target weighted basis divided by the statewide weighted denominator, multiplied by verified quarter funds. |
| Temporary uncompensated-care pool, §13.08 | Noncontracted qualified hospitals submit eligible uninsured claims outside the coordinated system. Price inpatient/outpatient services under Supplement 1 excluding §15.23. The entire pool is capped at $30 million. | Target share of all qualifying priced claims times available funding. Reconcile two quarterly interim payments to the final amount due by June 30, 2011. A negative signed result identifies an excess interim amount for settlement review. |
| MinnesotaCare, §13.06 | Payments to the qualified hospital for people ineligible for Medicaid. Remaining state allotment after ordinary DPA, remaining hospital-specific limit and documented statewide claim-order reservations. | Recognize eligible FFS inpatient first, then eligible FFS outpatient within the remaining combined constraints. Admission rates exclude §§15.08 and 15.09. |

The standard hospital test requires the §13.01 obstetric condition or a documented exception, base-year Medicaid inpatient utilization strictly above 1%, and qualifying utilization under §13.01(D). An otherwise qualifying MinnesotaCare-only hospital uses the A-or-B and C requirements. Only a hospital outside the ordinary DPA payment qualification may elect to opt out annually under §13.06. The public examples use explicitly synthetic ledgers. The capped-pool formulas retain exact fractional cents. They require reconciliation if a proposed share exceeds applicable limits. [Approved MN-10-23 payment methods](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-10-23.pdf) · [Minn. Stat. §256B.199(e), 2011 edition](https://www.revisor.mn.gov/statutes/2011/cite/256B.199)

The state’s March and May 2010 acts concern appropriations. MN-10-011 was submitted June 30 and approved December 17, 2010 with an April 1 plan effective date. Its pool provisions name June 1 as the first service date. MN-10-23 was approved May 4, 2011 with a July 1, 2010 plan effective date. The later 11-22 text explicitly closes the old contracted pool at March 1. [Signed federal form](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-10-011-179.pdf) · [MN-10-23](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-10-23.pdf) · [MN-11-22](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-11-22.pdf)

The July 20, 2011 state act added MinnesotaCare matching for qualifying services beginning September 1, 2011. CMS approved MN-11-22 on May 25, 2012. The comparison covers September 2011 and an independently verified July 2013 edition, MN-13-18, approved September 16, 2014. Contemporary state law and payment eligibility help identify records to request for the Minnesota FY2011 Financial Management Report. They do not explain that report’s federal-component discrepancy. [2011 special session ch. 9 art. 6 §60](https://www.revisor.mn.gov/laws/2011/1/9/laws.6.60.0) · [MN-11-22](https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/MN/MN-11-22.pdf) · [MN-13-18](https://mn.gov/dhs/assets/13-18-spa_tcm1053-270690.pdf)

The registry uses America/New_York civil dates for evidenced public and reviewer observations. The dated June 28 register issue establishes earlier public availability of that specific notice. Project retrieval was December 9, 2026 EST. Verification receipts retain their full UTC timestamps, including those after 00:00 UTC December 10. [Edition and fixture metadata](minnesota-dsh-history.json)

```sh
python3.11 scripts/payment_review.py calculate mn-dsh-temporary-enacted-calendar \
  --event statutory_snapshot=2010-05-20 --as-of 2026-12-09 --input target_service_date=2011-01-15
python3.11 scripts/payment_review.py calculate mn-dsh-temporary-enacted-calendar \
  --event statutory_snapshot=2010-05-21 --as-of 2026-12-09 --input target_service_date=2011-01-15
```
