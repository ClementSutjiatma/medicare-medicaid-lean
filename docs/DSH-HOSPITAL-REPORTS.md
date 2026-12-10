# Which hospital DSH reports can a reviewer inspect?

CMS links 15 annual archives for Medicaid disproportionate share hospital (DSH) reports, one for each state plan rate year (SPRY) from 2005 through 2019. The review found a state-labeled workbook in 743 of the 765 possible state-year combinations across the 50 states and DC. The 923 posted workbooks include multi-part reports. CMS describes these as state submissions made available as received, with independent certified audits generally available by request. The captured directory ends at SPRY 2019. [CMS report directory](https://www.medicaid.gov/medicaid/financial-management/medicaid-disproportionate-share-hospital-dsh-payments) · [Source editions and retrieval timestamps](dsh-hospital-sources.json)

| SPRY | Jurisdictions with a labeled workbook | Jurisdictions absent from this ZIP |
|---|---:|---|
| 2005, 2006 | 48 each | Hawaii, Massachusetts, Tennessee |
| 2007–2010 | 50 each | Massachusetts |
| 2011 | 49 | Massachusetts, Minnesota |
| 2012–2013 | 50 each | Massachusetts |
| 2014 | 49 | Hawaii, Massachusetts |
| 2015–2018 | 50 each | Massachusetts |
| 2019 | 49 | Massachusetts, Montana |

Presence establishes that CMS packaged a workbook bearing the state’s name. Determining whether a state owed or submitted a report, paid a hospital, or received federal matching funds requires evidence for the corresponding payment and reporting periods. For example, a separate federal audit addresses Minnesota collections, but its period and measures differ from the missing SPRY 2011 hospital file. [State and member inventory](dsh-hospital-index.json) · [OIG report on Minnesota collections](https://oig.hhs.gov/documents/audit/7653/A-05-14-00018-Complete%20Report.pdf)

## Differences between CMS editions

CMS also distributes a national-catalog CSV titled “Disproportionate Share Hospital (DSH) Payments - Annual Reporting Requirements.” All 49 rows in that file describe California hospitals in SPRY 2013. Its catalog entry records January 18, 2018 as issuance and January 24, 2019 as modification. CMS’s annual ZIP contains three California files labeled `rev 5.16.17`. The first workbook and the catalog CSV could be matched for all 49 hospital names after trimming trailing spaces and footnote asterisks. The files agree on all 49 hospitals’ in-state DSH payments received. They give different total eligible uncompensated care costs for 23 hospitals. [CMS dataset](https://data.medicaid.gov/dataset/c491f14b-6dd5-5e00-9e8d-0c49420e7caa) · [CMS SPRY 2013 archive](https://www.medicaid.gov/medicaid/downloads/spry-2013.zip) · [Field counts and cell references](dsh-hospital-index.json)

For Arrowhead Regional Medical Center, the Medicaid provider number matches exactly. The revised workbook’s S11 shows **$5,138,144** in total eligible uncompensated care costs. The CSV shows **−$1,348,809**. Both record **$67,466,802** of in-state DSH payments received. The sources establish a disagreement in the published cost measure. Establishing an incorrect payment or dating the underlying change would require submission history, the governing method and supporting payment records. [California source workbook](https://www.medicaid.gov/medicaid/downloads/spry-2013.zip) · [CMS data distribution](https://download.medicaid.gov/data/disproportionate-share-hospital-dsh-payments-annual-reporting-requirements.88ti-fz9c.csv)

The SPRY 2018 ZIP contains 61 state-labeled workbooks and a nested ZIP with 61 more workbooks. Of the nested workbooks, 59 are byte-identical to posted workbooks under other names. The two remaining nested files are an Indiana audit-labeled workbook and a Missouri provider-number crosswalk. Delaware appears only at the outer level. Counting every audit-labeled file as independent corroboration would double-count identical evidence. The inventory retains each literal source filename and hash, including Alabama’s 2011 backup labeled `Orginal Version`, and distinguishes four temporary Office files and a shortcut in the 2015 ZIP. [CMS SPRY 2018 archive](https://www.medicaid.gov/medicaid/downloads/spry-2018.zip) · [File-level inventory](dsh-hospital-index.json)

## Time and scope

SPRY is CMS’s reporting label. Its exact starting and ending dates can depend on the state. No policy effective date is derived from the label. The manifest records the retrieval instant in UTC, the reviewer’s local date of December 9, 2026 in New York, and a conservative date by which each exact file was publicly retrievable. Earlier historical availability of the exact bytes remains open. HTTP modification timestamps, catalog issue dates and dates in revision filenames remain separate observations. This evidence describes hospital-level reports. Individual claims, wage factors, beneficiary eligibility, the causes of an edition difference and overpayment findings require separate evidence. [Recorded chronology](dsh-hospital-sources.json)

## Reproduce

The standalone public evidence bundle contains 10 exact originals, including the 2005, 2006 and 2008–2012 annual ZIPs. The 2007 ZIP contains an encrypted Nevada workbook. The 2013–2019 ZIPs contain contractor reports with explicit intended-user limitations. The manifest indexes these eight complete releases with their official URLs and hashes. Where an edition is missing locally, the optional fetcher retrieves it directly from CMS and accepts the bytes only if the recorded length and hash match.

The Python standard-library verifier takes a directory containing the original files named by the source manifest, or by their bare SHA-256. It checks all 18 source hashes, the directory’s annual link set and the catalog’s CSV descriptor. It then reads every non-directory ZIP member, verifies its CRC, hashes the original bytes, inspects the nested archive, and checks the California comparison against cached worksheet values. It preserves missing numeric cells separately from explicit zero.

```sh
python3 scripts/fetch_dsh_hospital_sources.py /path/to/sources
python3 scripts/dsh_hospital_index.py /path/to/sources --check \
  --public-as-of 2026-12-09 --reviewer-as-of 2026-12-09
python3 -m unittest discover -s checks -p test_dsh_hospital_index.py
```

Each cutoff uses the end of the specified New York local date. The public cutoff checks the exact edition’s documented public-by bound. The reviewer cutoff checks collection of those bytes. If any required edition has a missing or later bound, the command stops before emitting state-year results. Omitting both cutoffs replays the captured snapshot.

To regenerate the jurisdiction and workbook inventory, run the first command without `--check` and redirect its JSON output. The sources provide neither a national normalization of hospital-level amounts nor a historical series after SPRY 2019 through this directory. [Source manifest](dsh-hospital-sources.json)
