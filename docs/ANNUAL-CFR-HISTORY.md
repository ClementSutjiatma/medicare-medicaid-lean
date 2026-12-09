# Medicare and Medicaid regulations in the 1996–2025 annual CFR

The archive covers the 30 annual editions of Title 42 available in GovInfo's bulk repository for 1996 through 2025. The search follows printed section labels in parts 400–456. Each lookup returns the edition, official source URL, file digest and access date. An annual edition is a point-in-time publication. To decide whether a particular service is covered, a reviewer must also check the applicable Federal Register rule, corrections, effective dates and transition provisions. [GovInfo annual CFR series](https://www.govinfo.gov/bulkdata/CFR) · [GovInfo guide to annual revision dates](https://www.govinfo.gov/help/cfr)

## Reconstruct the missing volume text

The 1997 title ZIP contains the volume tables of contents but omits most section bodies. Its two relevant contents lists identify 34 numbered parts. GovInfo's individual XML granules supply all 34. The 2007 ZIP omits volume 3, covering the Medicare payment parts beginning with 414. Twelve official preformatted HTML part files supply the numbered covered parts. The 2009 volume 2 XML contains front matter only. Thirteen individual XML parts supply the section text for parts 400–413. Reserved and unused numbers need no inferred legal text. The source manifest identifies each supplemental part separately. [1997 annual edition](https://www.govinfo.gov/bulkdata/CFR/1997/title-42) · [2007 part 414](https://www.govinfo.gov/content/pkg/CFR-2007-title42-vol3/html/CFR-2007-title42-vol3-part414.htm) · [2009 part 413](https://www.govinfo.gov/content/pkg/CFR-2009-title42-vol2/xml/CFR-2009-title42-vol2-part413.xml) · [All pinned URLs and hashes](annual-cfr-sources.json)

Across editions the search returns 89,901 printed section records and 89,494 edition-and-label combinations. Repeated labels can denote a reprint in another volume or a separate editorial pointer to an amendment. Each record retains its own text and position. Sections reserved or reused in later years retain their literal labels. Counts exclude unnumbered matter and sections outside these parts. Searching text does not establish that the provision has an executable payment method.

For example, §414.610, the current ambulance payment-basis section, first appears under that label in the archived 2002 edition. The 2002 and 2003 normalized printed texts match, and 2004 differs. The 2007 rendition is HTML. A change of rendition is flagged for review when comparing with adjacent XML years. A missing label does not establish repeal, and a textual difference between two annual books does not establish a rule's effective date or a claims-processing defect. The source archive was verified on December 9, 2026. The 2026 annual Title 42 ZIP was unavailable at its GovInfo endpoint on that observation date.

## Reproduce the comparison

Acquire only the editions or section needed by supplying the corresponding options. Omitting the year range requests all 30 editions. A repeated run without the acquisition option verifies the local original before reading it. Historical audience cutoffs apply independently of the edition selected.

```sh
python3 scripts/cfr_history.py --cache "$CFR_EVIDENCE_DIR" --as-of 2026-12-09 --year 1997 --section 447.15 --text --acquire
python3 scripts/cfr_history.py --cache "$CFR_EVIDENCE_DIR" --as-of 2026-12-09 --year 1996 --through 2025 --section 414.610 --acquire
python3 scripts/cfr_history.py --cache "$CFR_EVIDENCE_DIR" --as-of 2026-12-09 --acquire
```

The 2025 CFR citation audit checks 2,442 printed Federal Register coordinates and traces seven verified differences to original amending pages. [Federal Register sources and edition history](FEDERAL-REGISTER-CITATIONS.md)

The original-page review classifies all 35 date disagreements found by the 2025 scan, including two effective dates and a disagreement between a bound issue and the printed leaf. [Date-by-date ledger](CFR-DATE-WITNESSES.md)
