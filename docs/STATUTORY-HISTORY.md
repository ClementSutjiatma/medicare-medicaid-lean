# Tracing Medicare and Medicaid amendments

The December 2, 2026 U.S. Code release contains 141 named sections in title 42, chapter 7, subchapter XVIII (Medicare) and 59 in subchapter XIX (Medicaid). The project indexes the printed text, source credits, amendment paragraphs and effective-date notes from the Office of the Law Revision Counsel (OLRC). Sections quoted within editorial notes stay with the enclosing section. An archived repealed section retains its identity. [December release](https://uscode.house.gov/download/releasepoints/us/pl/119/154/xml_usc42@119-154.zip) · [September release](https://uscode.house.gov/download/releasepoints/us/pl/119/118/xml_usc42@119-118.zip)

| December 2 edition | Medicare | Medicaid |
| --- | ---: | ---: |
| Named U.S. Code sections | 141 | 59 |
| Amendment paragraphs | 6,970 | 2,495 |
| Source credits | 134 | 58 |
| Effective-date-of-amendment notes | 630 | 251 |
| Original effective-date notes | 30 | 28 |
| Prospective-amendment notes | 0 | 5 |

A separate pass covers explicit links to enactments everywhere in these 200 sections, including the body, all notes and quoted material. There are **308 distinct numbered Public Laws and nine older Acts identified by date and chapter**. All 317 have a GovInfo PDF and identifying MODS metadata with verified SHA-256 digests. The archive includes the original Social Security Act of 1935 and the Social Security Amendments of 1965. Follow a row back to every referring section with the law-coverage query below. The denominator excludes unlinked references, legislation incorporated through other titles and laws that left no trace in this edition. Historical supersession, self-contained appropriations and uncodified provisions need their own searches. [Archive manifest](statutory-source-archive.json) · [1935 Act](https://www.govinfo.gov/content/pkg/STATUTE-49/pdf/STATUTE-49-Pg620.pdf) · [1965 amendments](https://www.govinfo.gov/content/pkg/STATUTE-79/pdf/STATUTE-79-Pg286.pdf)

## Four dates in an investigation

The enactment metadata identifies the signed law or the dated chapter in the Statutes at Large. An editorial amendment year groups paragraphs. An effective-date note may assign different dates to services, contracts, applications or plan years. Reviewer access records when the exact edition was established for this review. Both OLRC editions and the original enactment files have a conservative reviewer-access bound of December 9, 2026. A law date, a release currency date or a date mentioned in a note cannot substitute for that access record. Retrieving these sources now cannot establish when an earlier reviewer first saw them.

The comparison of September 30 and December 2 returns one changed section among the 200, **42 USC §1395m**. It compares normalized printed section text plus the source credits, amendment paragraphs and timing notes itemized above. Public Law 119-140 added a wheelchair payment rule, signed November 10, 2026 and applicable to specified wheelchairs furnished from January 1, 2028. This is an example of a change observable before its first applicable service. For a titanium or carbon-fiber base the method retains ordinary Medicare payment and calculates the maximum optional differential from an independently verified charge and payment for the same purchase or rental. Notice requirements and other patient protections must be resolved. The statute directs CMS to create separate coding groups. [Choices for Increased Mobility Act](https://www.govinfo.gov/content/pkg/PLAW-119publ140/pdf/PLAW-119publ140.pdf) · [Executable scope and sources](payment-models/wheelchair-material.json)

A separate prospective rule in Public Law 119-75 §6219 sets the generic copayment at zero starting in plan year 2028 for the reviewed community-dwelling full-benefit dual tier at or below the poverty line. For other covered classes, the method requires the prior cap, September CPI factor and applicable ordinary ceiling. With a hypothetical flat CPI, a $1.65 prior preferred multiple-source amount and a $5.80 ordinary ceiling, this class yields $1.65. Unknown or unsupported classifications and unresolved rounding are withheld. The examples use stipulated future facts. [Public Law 119-75 §6219](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf#page=484) · [Executable scope and sources](payment-models/partd-drug-change.json)

## A historical citation traced to two print editions

The References in Text note to 42 USC §1395i–1 cites the 1935 Railroad Retirement Act. The 1970 Code’s Supplement V prints the correct page, **49 Stat. 967**. The next main edition prints **49 Stat. 867**, and both modern OLRC XML releases retain that locator. Page 967 begins the relevant chapter. Page 867 contains different laws. The two printed editions bound the change. They do not date the editorial edit or establish any claim impact. [Original pages, dated editions and test](payment-models/railroad-act-locator.md)

## Reproduce the evidence

Run from the repository root with Python 3.11 or newer. The payment-source and original-enactment caches are independent. The delivery can be reconstructed from the public URLs and expected hashes. For a single historical law, add `--reference /us/pl/89/97` to the enactment command.

```sh
python3 scripts/payment_evidence.py "$PAYMENT_EVIDENCE_DIR" --source olrc-usc42-119-154
python3 scripts/payment_evidence.py "$PAYMENT_EVIDENCE_DIR" --source olrc-usc42-119-118
python3 scripts/public_law_evidence.py "$STATUTORY_EVIDENCE_DIR"
python3 scripts/public_law_evidence.py "$STATUTORY_EVIDENCE_DIR" --offline
python3 scripts/statutory_history.py --cache "$PAYMENT_EVIDENCE_DIR" --as-of 2026-12-09 --compare
python3 scripts/statutory_history.py --cache "$PAYMENT_EVIDENCE_DIR" --as-of 2026-12-09 --law-coverage --law-rows
python3 scripts/statutory_history.py --cache "$PAYMENT_EVIDENCE_DIR" --as-of 2026-12-09 --section 1395w-114 --law 119-75 --kind amendment --jsonl
python3 scripts/payment_review.py replay medicare-wheelchair-material-cy2028 --as-of 2026-12-09
python3 scripts/payment_review.py replay medicare-partd-lis-lower-copay-cy2028 --as-of 2026-12-09
```
