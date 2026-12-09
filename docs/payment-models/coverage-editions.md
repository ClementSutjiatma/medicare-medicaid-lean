# Medicare coverage document editions

A November 1, 2026 lookup for contractor 15101 identifies CMS article A52430 version 12 as a general Article on clinical trials. The same release identifies NCD 30.3 as a national noncoverage record and NCD 30.3.3 as a national full-coverage record. Reading the two NCDs together establishes the chronic lower back pain exception. Individual eligibility for that exception depends on the diagnosis, provider and treatment history. [CMS article A52430 v12](https://www.cms.gov/medicare-coverage-database/view/article.aspx?articleid=52430&ver=12) · [CMS Transmittal 10128, manual §§30.3 and 30.3.3](https://www.cms.gov/files/document/r10128NCD.pdf)

## Selecting an edition

The reviewed CMS exports describe the database on November 29, 2026. The repository records public and reviewer access to these exact bytes on December 9, 2026. The document's own effective and termination dates determine which service days the edition can address. December 9 is the earliest cutoff supported by the recorded access evidence for these downloads. A release may contain only a later version of a document that existed on the service date. An absent or ambiguous version remains unresolved. [Source editions and SHA-256 digests](coverage-editions.json)

| Document | What the lookup establishes |
| --- | --- |
| NCD | Returns the manual section, version, implementation date and the national coverage-level flag. Implementation can follow legal effectiveness. The CMS dictionary defines the NCD termination date as its first inactive day. An unrecognized coverage-level code needs the national text. |
| LCD | Returns the version's revision-effective date, with original determination date as a fallback only for version 1. Proposed documents remain proposals. A local decision requires a matching linked contractor number. |
| Article | Returns the article's effective date, identity, linked contractors and published article type. The release distinguishes general articles, billing and coding articles, self-administered drug exclusions and responses to comments. A publication date alone cannot supply a missing article effective date. |

For an LCD or article, the lookup joins the document ID and version to the contractor reference, then resolves the contractor ID, type and version to its CMS contractor number. The caller establishes which contractor actually handled the service. The earliest recorded local revision end, document end or retirement date limits the edition. On that precise local boundary the method requests review. The response preserves the separately recorded dates. For example, LCD L33417 v41 gives September 26, 2026 as the revision end and September 27 as the retirement date. [CMS national export and dictionary](https://downloads.cms.gov/medicare-coverage-database/downloads/exports/ncd.zip) · [CMS LCD export and dictionary](https://downloads.cms.gov/medicare-coverage-database/downloads/exports/all_lcd.zip) · [CMS article export and dictionary](https://downloads.cms.gov/medicare-coverage-database/downloads/exports/all_article.zip)

From the repository root, verify the retained source files and run an exact lookup. Replace the example cache path with the directory holding the hash-addressed downloads.

```sh
python3 scripts/payment_evidence.py --offline --method medicare-mcd-article-edition ../payment-evidence
python3 scripts/mcd_review.py article 52430 --version 12 --contract 15101 \
  --service 2026-11-01 --as-of 2026-12-09 --cache ../payment-evidence
```

The result names document class `localArticle`, CMS type `1 / Article`, effective date December 4, 2025 and linked contractors 15101, 15102, 15201 and 15202. This result establishes an edition to consult. Financial liability and individual clinical coverage require their own facts and rules.

## Applying the chronic lower back pain exception

`medicare-acupuncture-national` implements the exception effective January 21, 2020. The NCD records June 24, 2020 as its implementation date. For this exception the pain has lasted at least 12 weeks, has no identifiable systemic cause, and has no association with surgery or pregnancy. Physicians meet applicable state requirements. PAs, NPs, CNSs and auxiliary personnel also need the qualifying accredited graduate degree and current, full, active and unrestricted acupuncture license. Auxiliary personnel need the applicable level of supervision. These qualifications and the course history are externally documented case inputs. [CMS Transmittal 10128](https://www.cms.gov/files/document/r10128NCD.pdf)

The first course permits up to 12 visits within 90 days, counting its first day. Up to eight additional sessions require documented improvement. The annual ceiling is 20 treatments and treatment stops for a stationary or regressing patient. The method checks counts before the proposed visit. It sends future course starts, a first visit inconsistent with the documented start, and provably contradictory counts for review. Where a course crosses calendar years, the caller must establish the applicable annual count rather than equating it to the lifetime of the course. The published limits determine national coverage, while pricing and cost sharing require separate rules. [CMS NCD 30.3.3](https://www.cms.gov/medicare-coverage-database/view/ncd.aspx?ncdid=373&ncdver=1)

```sh
python3 scripts/payment_review.py replay medicare-acupuncture-national --as-of 2026-12-09
```
