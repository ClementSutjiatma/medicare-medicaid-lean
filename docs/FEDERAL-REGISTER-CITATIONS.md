# Tracing payment regulations back to their Federal Register pages

The 2025 annual edition of 42 CFR parts 400–456 contains 2,442 distinct explicit Federal Register volume/page pairs in the examined source, authority and editorial notes. They appear at part level and in 2,389 sections. GovInfo returned PDF destinations for 2,433 pairs. All of those printed page numbers lie inside the page spans of their 946 distinct cataloged documents or issues. Four valid 1994 pages required opening the full issue. Five other unresolved pairs had incorrect printed coordinates. A valid route can also lead to an unrelated document. [Annual edition and missing-volume history](ANNUAL-CFR-HISTORY.md) · [Frozen resolver observations, source hashes and page witnesses](cfr-citation-sources.json)

Of 7,620 occurrences with an immediately following printed date, 55 disagree with the issue date for the resolved coordinate. These represent **35 distinct volume/page/date combinations**. Repeated appearances in multiple sections count once in that second number. The [original-page review](CFR-DATE-WITNESSES.md) traces all 35 combinations using 61 page checks. Two dates match the stated legal effective dates, and one dated leaf disagrees with its bound issue. A disagreement identifies records for review. It takes the text of the amending rule to identify the intended authority. The issue date, a rule's effective date, its service or processing applicability and the date a reviewer could access it are separate facts.

## Seven incorrect source-note coordinates verified on the original pages

| 2025 section | Printed citation | Amending text in the original issue | Appearance in the 1996–2025 annual section text |
|---|---|---|---|
| §§405.501, 405.504, reasonable charges | 47 FR 63274 | [46 FR 63274, Dec. 31, 1981](https://www.govinfo.gov/content/pkg/FR-1981-12-31/pdf/FR-1981-12-31.pdf#page=82) | Already present in 1996. The two notes also give different years. |
| §440.165, Medicaid nurse-midwife services | 61 FR 61486, Nov. 30, 1996 | [60 FR 61486, Nov. 30, 1995](https://www.govinfo.gov/content/pkg/FR-1995-11-30/pdf/95-29194.pdf#page=4) | Already present in 1996. |
| §423.572, expedited Part D decisions | 74 FR 1564 | [74 FR 1546, Jan. 12, 2009](https://www.govinfo.gov/content/pkg/FR-2009-01-12/pdf/FR-2009-01-12.pdf#page=409) | Correct page in 2009. Transposed page in every edition from 2010. |
| §425.100, Medicare Shared Savings Program | 83 FR 68083 | [83 FR 68063, Dec. 31, 2018](https://www.govinfo.gov/content/pkg/FR-2018-12-31/pdf/FR-2018-12-31.pdf#page=392) | Incorrect coordinate appears from 2019. |
| §447.518, Medicaid pharmacy reporting | 86 FR 87104 | [85 FR 87104, Dec. 31, 2020](https://www.govinfo.gov/content/pkg/FR-2020-12-31/pdf/2020-28567.pdf#page=105) | The 2021 effective-date note gives volume 85. The section gives volume 86 from 2022. |
| §412.101, Medicare low-volume hospital adjustment | 49 FR 15030 | [79 FR 15030, Mar. 18, 2014](https://www.govinfo.gov/content/pkg/FR-2014-03-18/pdf/2014-05922.pdf#page=9) | Volume 49 directs the reviewer to 1984. It appears from 2014. The March rule distinguishes discharges before April 1, 2014. A determination for a later discharge must also consider subsequent legislation. |
| §§414.605, 414.610, Medicare ambulances | 68 FR 67693, Dec. 5, 2003 | [68 FR 67963, Dec. 5, 2003](https://www.govinfo.gov/content/pkg/FR-2003-12-05/pdf/03-30152.pdf#page=4) | Every edition from 2004 through 2025 carries the wrong page. Page 67693 is in the Dec. 3 issue and contains a [National Toxicology Program meeting notice](https://www.govinfo.gov/content/pkg/FR-2003-12-03/pdf/03-30122.pdf#page=2). |

The CMS ambulance rule identifies **January 1, 2004** as its effective date and specifies the calendar-year service interval for its 2004 inflation factor. The reviewer observed the exact catalog records and page images on December 9, 2026. These observations establish a defect in the trail of citations. They do not establish a claim amount, its disposition, when an earlier reviewer saw the defect, or whether another party previously reported it. [Rule dates on printed page 67961](https://www.govinfo.gov/content/pkg/FR-2003-12-05/pdf/03-30152.pdf#page=2)

The four unresolved 1994 routes are 59 FR 682, 1658, 1672 and 1674. The verified pages cover intermediary standards, inpatient payment and Medicaid income eligibility. The resolver’s failure on these four pairs is reproducible in the archived observation. The dated full issues contain each printed page. Some amendatory instructions extend across pages. [January 6, p. 682](https://www.govinfo.gov/content/pkg/FR-1994-01-06/pdf/FR-1994-01-06.pdf#page=40) · [January 12, p. 1658](https://www.govinfo.gov/content/pkg/FR-1994-01-12/pdf/FR-1994-01-12.pdf#page=52) · [p. 1672](https://www.govinfo.gov/content/pkg/FR-1994-01-12/pdf/FR-1994-01-12.pdf#page=66) · [p. 1674](https://www.govinfo.gov/content/pkg/FR-1994-01-12/pdf/FR-1994-01-12.pdf#page=68)

## Reproduce the check

Use Python 3.11 or later. With empty caches, add `--acquire` to retrieve pinned official originals. The catalog lookup verifies each MODS digest, rendition, issue date and printed page range. Whole-issue PDF fragments returned by the resolver can point to the cover. The independently identified PDF page numbers in the case table above locate the actual pages. Use Poppler's `pdftotext` for the optional printed-page check.

```sh
python3.11 scripts/cfr_citations.py --edition-cache "$CFR_EVIDENCE_DIR" --catalog-cache "$FR_CATALOG_CACHE" --as-of 2026-12-09 --check-pages --history
python3.11 scripts/cfr_citations.py --edition-cache "$CFR_EVIDENCE_DIR" --catalog-cache "$FR_CATALOG_CACHE" --as-of 2026-12-09 --section 414.610 --details
```

The 2025 extraction reads explicit pairs in direct part source, authority and citation elements, and direct section citation, effective-date and editorial-note elements. It excludes other cross-references, implicit citations and unexamined editions. Historical comparison searches the complete normalized section text for the exact pair because source notes were formatted differently in earlier editions. The first appearance is bounded by the annual editions available here. The default catalog run verifies metadata for the resolved documents. Page-image review covers the ten identified case originals.
