# Historical Medicaid matching percentages

The HHS historical table supplies a regular FMAP for each of the fifty states in FY1966–2011, or 2,300 state fiscal years. Its earlier “Federal percentage” columns measure a different program rate. DC and the territories have no rows. The final two column headings refer to FY2012, but **all 100 cells are blank**. The FY2012 annual notice supplies a separate table. The lookup applies the fiscal calendar in force on the date and leaves the July–September 1976 transition quarter unresolved. A published base rate alone does not establish state participation, the correct matching category, temporary increases, territorial allotment room, or money drawn. [HHS historical series](https://aspe.hhs.gov/federal-percentages-federal-medical-assistance-percentages-fy-1961-fy-2011) · [1974 Budget Act §§501–502](https://www.govinfo.gov/content/pkg/STATUTE-88/pdf/STATUTE-88-Pg297.pdf#page=25) · [FY2012 annual table](https://www.govinfo.gov/content/pkg/FR-2010-11-10/pdf/2010-28319.pdf)

## Florida and the 1987 hold-harmless rule

HHS announced a two-year rate, then published an annual recalculation for FY1987. Congress protected a state's §1903 payment when the switch would reduce it. The model compares the rates on the same eligible ordinary expenditure base. It requires the normal calendar-quarter and program scope and returns an exact fractional-cent result. All 112 percentages in the two 56-jurisdiction tables were transcribed and independently checked against the page images. [Original two-year table, 49 FR 46957](https://www.govinfo.gov/content/pkg/FR-1984-11-29/pdf/FR-1984-11-29.pdf#page=95) · [Recalculation, 51 FR 39915–16](https://www.govinfo.gov/content/pkg/FR-1986-11-03/pdf/FR-1986-11-03.pdf#page=76) · [P.L. 99-509 §9421, 100 Stat. 2065](https://www.govinfo.gov/content/pkg/STATUTE-100/pdf/STATUTE-100-Pg1874.pdf#page=192)

Congress also corrected a section reference in the original transition language, effective as if enacted with COBRA. The correction leaves the comparison of the two published rates intact. [P.L. 99-514 §§1895(c)(6), (e), 100 Stat. 2936, 2940](https://www.govinfo.gov/content/pkg/STATUTE-100/pdf/STATUTE-100-Pg2085.pdf)

| Florida, FY1987 | Rate | Federal share on a stipulated $1 million |
| --- | ---: | ---: |
| Earlier two-year rate | 56.16% | $561,600 |
| Annual recalculation | 55.54% | $555,400 |
| Protected §1903 comparison on that same base | 56.16% | $561,600 |

The difference is **$6,200 per $1 million**. Thirteen states had a lower recalculated rate. The historical HHS table marks the earlier rate in twelve of their starred cells. **Florida is the only one left blank.** A blank cell provides no zero rate. HCFA’s 1992 financing report lists 55.54% in Florida’s unqualified FY1987 column. Two orders in the same Florida Medicaid eligibility suit, issued October 5 and December 1, 1987, describe a 56.16% federal share for the nursing-home institutional care program. The opinions concern a particular program and postdate the fiscal year. To establish a payment error, a reviewer would need the original quarterly expenditure, its category, the state claim and the federal allowance or settlement. [HHS table and footnote](https://aspe.hhs.gov/federal-percentages-federal-medical-assistance-percentages-fy-1961-fy-2011) · [HCFA table 14.11](https://www.cms.gov/research-statistics-data-and-systems/research/healthcarefinancingreview/downloads/cms1191230dl.pdf#page=16) · [October order, 670 F. Supp. 1568](https://static.case.law/f-supp/670/cases/1568-01.json) · [December opinion, 674 F. Supp. 851](https://static.case.law/f-supp/674/cases/0851-01.json)

## Two apparent errors resolved by the original documents

### Florida’s observed expenditure reports

| Florida FY1987 medical assistance, thousands of dollars | Total computable | Federal share in the table |
|---|---:|---:|
| February 1988 staff table using Form HCFA-25 budget estimates submitted in November 1987 | 1,211,310 | 680,864 |
| May 1989 staff table using net expenditure reports from Form HCFA-64 | 1,211,310 | 684,430 |
| March 1990 staff table repeating the Form HCFA-64 series | 1,211,310 | 684,430 |

The reported net federal amount exceeded the earlier estimate by $3.566 million. The net amount includes HCFA adjustments. The compendia identify themselves as internal staff working documents. Neither the arithmetic average of 56.50% nor the change from estimate to reported spending isolates the matching rate for a particular category or quarter. The 1992 Health Care Financing Review separately gives Florida’s FY1987 Medicaid payments as $1,246 million in a table of state totals. Its presentation supplies no split of Florida’s federal and state shares. Testing the no-loss provision still requires the ordinary eligible expenditure base and related quarterly adjustments. [FY1989 estimate, printed pp. 127–128](https://upload.wikimedia.org/wikipedia/commons/c/c8/HCFA_data_compendium_-_fiscal_year_..._%28IA_hcfadatacompendi1989unit%29.pdf#page=187) · [FY1990 Form-64 table, printed pp. 142–143](https://upload.wikimedia.org/wikipedia/commons/2/21/HCFA_data_compendium_-_fiscal_year_..._%28IA_hcfadatacompendi1990unit%29.pdf#page=209) · [FY1991 Form-64 table, printed pp. 138–139](https://upload.wikimedia.org/wikipedia/commons/0/00/HCFA_data_compendium_-_fiscal_year_..._%28IA_hcfadatacompendi1991unit%29.pdf#page=200) · [1992 Supplement, table 13.6, printed p. 277](https://www.cms.gov/Research-Statistics-Data-and-Systems/Research/HealthCareFinancingReview/Downloads/CMS1191228dl.pdf#page=7)

The November 1984 Michigan cell reads 56.76%. A December 12, 1984 notice corrected it to 56.79%, which agrees with the later HHS historical series. The November 1986 rate of 56.88% exceeds both. The edition lookup returns 56.76% to a public reader before the correction and 56.79% afterwards. The 1986 notice also provides an OCR check. Its printed page names **49 FR 46957** as the prior source. The searchable transcription misreads the printed locator as 46757. The physical 1984 leaf is numbered 46957. [Michigan correction](https://archives.federalregister.gov/issue_slice/1984/12/12/48386-48388.pdf) · [1986 printed locator](https://www.govinfo.gov/content/pkg/FR-1986-11-03/pdf/FR-1986-11-03.pdf#page=75)

```sh
python3 scripts/payment_review.py replay medicaid-fmap-fy1987-hold-harmless --as-of 2026-12-09
python3 scripts/payment_review.py editions medicaid-fmap-fy1987-hold-harmless --event expenditure=1986-10-01 --audience public --as-of 1984-12-11
python3 scripts/extract_historical_fmap.py "$PAYMENT_EVIDENCE_DIR/d4069c4e03b425c28f6b2dc7fcb65ec5c605900cde2efd87eb9ff6ab092f721d"
```

[Searches for prior identification and quarterly evidence](../payment-history/prior-report-search/florida-fy1987.json) record the government reports and court decisions examined.

The historical table was acquired on December 9, 2026 Eastern. The model keeps the fiscal period, the date of a legal or editorial change, the publication evidence for each source, and the date when this project obtained it as distinct facts. No claim or settlement is inferred from a table discrepancy.
