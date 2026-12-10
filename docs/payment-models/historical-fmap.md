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

The November 1984 Michigan cell reads 56.76%. A December 12, 1984 notice corrected it to 56.79%, which agrees with the later HHS historical series. The November 1986 rate of 56.88% exceeds both. The edition lookup returns 56.76% to a public reader before the correction and 56.79% afterwards. The 1986 notice also provides an OCR check. Its printed page names **49 FR 46957** as the prior source. The searchable transcription misreads the printed locator as 46757. The physical 1984 leaf is numbered 46957. [Michigan correction](https://archives.federalregister.gov/issue_slice/1984/12/12/48386-48388.pdf) · [1986 printed locator](https://www.govinfo.gov/content/pkg/FR-1986-11-03/pdf/FR-1986-11-03.pdf#page=75)

```sh
python3 scripts/payment_review.py replay medicaid-fmap-fy1987-hold-harmless --as-of 2026-12-09
python3 scripts/payment_review.py editions medicaid-fmap-fy1987-hold-harmless --event expenditure=1986-10-01 --audience public --as-of 1984-12-11
python3 scripts/extract_historical_fmap.py "$PAYMENT_EVIDENCE_DIR/d4069c4e03b425c28f6b2dc7fcb65ec5c605900cde2efd87eb9ff6ab092f721d"
```

The historical table was acquired on December 9, 2026 Eastern. The model keeps the fiscal period, the date of a legal or editorial change, the publication evidence for each source, and the date when this project obtained it as distinct facts. No claim or settlement is inferred from a table discrepancy.
