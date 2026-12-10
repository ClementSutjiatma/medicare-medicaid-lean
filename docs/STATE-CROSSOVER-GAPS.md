# Which state crossover rules can be reviewed for a given day?

The registry contains 78 selected Qualified Medicare Beneficiary crossover methods across all 50 states and D.C. A jurisdiction enters this count after its first scoped historical method. The count does not establish coverage of all types of providers or claims, all dates, Medicare Advantage crossover processing, or each Medicaid plan amendment. Five territories are inventoried separately. [State and territorial applicability](payment-models/territorial-coordination.md)

For **December 9, 2026** as both service date and reviewer cutoff, 22 methods in 20 jurisdictions select their sources on the service date alone. Another 31 need one or more event dates before selection can finish. For 25 methods, the supplied facts already leave at least one required source unresolved. Eight of those 25 also lack an event date. Supplying December 9 as a hypothetical same-day processing date increases the count to 35 methods in 31 jurisdictions. The audit never assumes this is when an actual claim was processed. A source-ready method can still require remittances, rate inputs, eligibility or provider facts to produce a decision.

## Read the state results

The `method_inventory` fingerprint identifies the exact checkout definitions, links and example files used for the calculation. It lets a reviewer distinguish a change in model coverage from a change in law. Historical knowledge cutoffs apply to the source records, while the method inventory describes the present checkout.

Each entry in `jurisdiction_details` identifies the method, which supplied events it used, the remaining dates it needs, and whether the sources available to the selected audience cover the supplied date. A known service date outside a reviewed interval stays visible even when the processing date is missing. Historical incident methods with no service-date trigger are flagged. They can corroborate an earlier failure but cannot make a present-day service reviewable.

```sh
python3.11 scripts/payment_gap_audit.py --as-of 2026-12-09 --crossover-service 2026-12-09 --details
python3.11 scripts/payment_gap_audit.py --as-of 2026-12-09 --crossover-service 2026-12-09 --crossover-processing 2026-12-09 --details
python3.11 scripts/payment_gap_audit.py --as-of 2026-12-09 --crossover-service 2026-12-09 --crossover-event failure_start=2001-11-15 --crossover-event failure_end=2003-08-21 --details
```

The third example selects the recorded period of the Maine incident while examining the current registry. The present-day service date does not enter the historical incident calculation. An earlier knowledge cutoff can independently withhold the court opinion and the plan material. [Maine chronology and original court opinion](payment-models/crossover-ledgers.md)

## Prior reporting of the Minnesota DSH discrepancy

On December 9, 2026, searches of public CMS, Medicaid.gov, HHS OIG and Minnesota government records for the two native FY2011 figures ($44,670,795 and $46,903,967), their $2,233,172 difference, and descriptions of the federal-share breakdown found the CMS financial report and a separate OIG investigation of collections. The OIG report addresses different CMS-64 transactions. These searches did not identify a report explaining the specific internal difference. Its origin, prior disclosure outside the reviewed records and any effect on cash remain unresolved. The two printed amounts and the same national difference are independently reproducible. [Native workbook and source comparison](payment-models/medicaid-dsh-fmr.md) · [OIG’s separate collections audit](https://oig.hhs.gov/documents/audit/7653/A-05-14-00018-Complete%20Report.pdf)
