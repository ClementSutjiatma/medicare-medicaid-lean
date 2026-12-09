# Reported Medicaid DSH expenditures

The CMS Financial Management Reports contain 3,316 ordinary Title XIX DSH lines for federal reporting years 1997–2025. The two service categories are inpatient hospital DSH and mental health facility DSH. All years include the 50 states, DC, five territories and a national aggregate. In FY1997–2000 and FY2009 the workbooks also identify “Mass. Blind” as a distinct reporting unit. In those five years its DSH lines contain explicit zeros. [Official CMS report directory](https://www.medicaid.gov/medicaid/financial-management/state-budget-expenditure-reporting-for-medicaid-and-chip/expenditure-reports-mbes/cbes)

The lookup reports the native worksheet and row, total computable, federal and state shares, and each published federal component. An unavailable component returns null. The FY2003 Minnesota inpatient row retains its source figure of $56,195,386.66. Forty-one jurisdiction-level service rows show a negative net federal share. For example, the FY2025 Kentucky inpatient federal share is −$122,568,767. A net adjustment can reverse an earlier expenditure. [FY2002–11 archive](https://www.medicaid.gov/medicaid/downloads/fy02throughfy11netexpenditure.zip) · [FY2025 report](https://www.medicaid.gov/medicaid/financial-management/downloads/financial-management-report-fy2025.zip)

## Minnesota FY2011 source discrepancy

In the 2011 sheet of the original FY2002–11 archive, columns B through F identify total computable, total federal, Medicaid federal, ARRA federal and state share. The reported federal total is $2,233,172 lower than its published components in both the Minnesota inpatient DSH row and the national inpatient DSH row.

| Source row | Total computable | Federal | Medicaid federal | ARRA federal | State |
|---|---:|---:|---:|---:|---:|
| Minnesota, 4931 | $89,341,581 | $44,670,795 | $46,903,967 | $0 | $44,670,786 |
| National, 10608 | $14,349,578,699 | $8,147,596,942 | $8,149,830,114 | $0 | $6,201,981,757 |

Every state/jurisdiction amount rolls up exactly to the respective national column and total federal plus state reconciles throughout all 3,316 rows. Among the 1,940 DSH rows with federal component detail, the Minnesota row and corresponding national row are the only two with a nonzero federal-component difference. The state and national observations share a single underlying discrepancy. Each of the two rows contains the published numeric values in its original cells. [Original 2011 workbook](https://www.medicaid.gov/medicaid/downloads/fy02throughfy11netexpenditure.zip)

The archived SPRY2011 state-by-state hospital reports have no Minnesota-labeled member. OIG report A-05-14-00018 concerns Minnesota CMS-64 line 9 collections, including $2,805,097 in underreported federal share and $304,806 in unreported collections. The audit explicitly limits reconciliation findings for FY2009–11. It does not establish the cause of the $2,233,172 component discrepancy, whether any money was paid in error, or when an underlying accounting issue arose. Confirming causation would require the underlying Minnesota quarterly claim and adjustment lines or an audit identifying the same service, year, fields and amounts. [CMS SPRY2011 report archive](https://www.medicaid.gov/medicaid/downloads/spry-2011.zip) · [OIG audit A-05-14-00018](https://oig.hhs.gov/documents/audit/7653/A-05-14-00018-Complete%20Report.pdf)

## Same-year expenditure and allotment comparisons

The screening method combines both service categories’ reported federal shares, subtracts the annual printed federal maximum and returns the signed difference. For FY2020, four of 51 jurisdictions exceed the displayed state ceiling in this comparison. The counts are eight in FY2021, eleven in FY2022 and four in FY2023. Michigan’s FY2020 federal report total of $555,104,518 exceeds its displayed final ceiling of $339,882,865 by $215,221,653. The April 2023 edition lists final FY2020–21 ceilings and preliminary FY2022–23 ceilings. [FY2020 FMR](https://www.medicaid.gov/medicaid/financial-management/downloads/financial-management-report-fy2020.zip) · [CMS state allotment notice](https://www.govinfo.gov/content/pkg/FR-2023-04-14/pdf/2023-07927.pdf)

A reporting year can include transactions and adjustments charged to more than one original allotment. The report lacks hospital, service, original funding year and adjudication identifiers. Each result therefore records an unresolved original allotment year and no disallowance amount. The reported fiscal year, relevant legal dates, report publication and December 9, 2026 reviewer receipt are distinct. The first historical public release date of each exact ZIP edition remains unverified. [CMS expenditure reporting notes](https://www.medicaid.gov/medicaid/financial-management/state-budget-expenditure-reporting-for-medicaid-and-chip/expenditure-reports-mbes/cbes)

## Reproduce

```sh
python3.11 scripts/payment_review.py calculate medicaid-dsh-reported-net-expenditure \
  --as-of 2026-12-09 --event reporting_period=2011-09-30 --input reporting_unit=MN --input category=inpatient
python3.11 scripts/payment_review.py calculate medicaid-dsh-allotment-report-screen \
  --as-of 2026-12-09 --event reporting_period=2020-09-30 --input reporting_unit=MI
python3.11 scripts/extract_dsh_fmr.py /path/to/payment-evidence --check
```

The extractor verifies each archive SHA-256 before reading its original workbook, preserves signed cents, checks exact national and state share totals and recreates the Lean data. FY2010 Guam’s original sheet identifies that reporting block in column G and describes its figures as subject to change. It preserves FY2003 cent detail and excludes CHIP expansion, qualifying-state CHIP, administration and unrelated supplemental-payment lines. [Registry and archived evidence](medicaid-dsh-fmr.json)
