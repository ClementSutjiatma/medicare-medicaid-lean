# Federal provision inventory by edition

The inventory reads the complete GovInfo XML compilations for Social Security Act Titles XVIII and XIX and the October 1, 2025 annual edition of 42 CFR parts 400–456. A lookup returns the section or subdivision text, its source edition, the source file digest, and its exact path in that file. Availability to a reviewer is checked before the program opens the cache. A compilation date does not establish when each clause took legal effect. [Five source editions and access evidence](source-collections.json)

| Collection | Section nodes | Structural subdivisions | Paragraph text nodes |
| --- | ---: | ---: | ---: |
| Social Security Act XVIII, compiled through P.L. 119–103 of September 2, 2026 | 125 | 15,830 | 146 |
| Social Security Act XIX, compiled through P.L. 119–75 of February 3, 2026 | 55 | 5,865 | 58 |
| 42 CFR annual volume 2, within scope | 1,098 | — | 17,836 |
| 42 CFR annual volume 3, within scope | 1,477 | — | 26,035 |
| 42 CFR annual volume 4, within scope | 1,094 | — | 12,404 |

The statutes include seven structural levels below a section, from subsection through subitem. The separate paragraph-text count covers XML `p` elements, including notes. Thirteen structural subdivisions lack a number and an identifier. Twenty-two identifier strings in Title XVIII and four in XIX each occur twice. Every occurrence has its own structural path. The compilation’s own edition note and any text elisions remain part of its source. [Title XVIII XML](https://www.govinfo.gov/bulkdata/COMPS/COMPS-8768.xml) · [Title XIX XML](https://www.govinfo.gov/bulkdata/COMPS/COMPS-8765.xml)

The annual CFR files contain 3,669 section nodes, 56,275 `P` or `FP` records and 44 part nodes in scope, including reserved part 429. No part node appears for 404, 439, 443–446 or 448–454. A printed reserved section range counts as one source record. There are 297 paragraph-text elements outside a numbered section, including part-level notes, and 16 paragraphs have empty normalized text. All are retained. The XML often places paragraph labels such as (i) in flat sibling elements. Use a section-relative path such as `P[2]` to identify a unique record or a printed leading marker to return all matches. Tables, figures and notes remain within the enclosing section or part text where represented as text. The inventory does not assign a separate legal subdivision number to every XML element. [Annual volume 2](https://www.govinfo.gov/bulkdata/CFR/2025/title-42/CFR-2025-title42-vol2.xml) · [Annual volume 3](https://www.govinfo.gov/bulkdata/CFR/2025/title-42/CFR-2025-title42-vol3.xml) · [Annual volume 4](https://www.govinfo.gov/bulkdata/CFR/2025/title-42/CFR-2025-title42-vol4.xml)

## Look up and export

Use Python 3.11 or newer with a functioning standard-library XML parser and the five hash-addressed source files in the evidence cache. The summary enumerates missing labels, repeated identifiers, text-empty nodes, section mappings and edition differences. The statutory example retrieves the actual QMB paragraph, including its identifier and normalized text hash.

```sh
python3.11 scripts/federal_corpus.py --cache ./payment-evidence --as-of 2026-12-09
python3.11 scripts/federal_corpus.py --cache ./payment-evidence --as-of 2026-12-09 \
  --source govinfo-ssa-19 --section 'SSA § 1902' --subdivision '(n)(3)(B)'
python3.11 scripts/federal_corpus.py --cache ./payment-evidence --as-of 2026-12-09 \
  --source govinfo-cfr42-2025-vol4 --section '42 CFR 447.56' --subdivision 'P[2]'
python3.11 scripts/federal_corpus.py --cache ./payment-evidence --as-of 2026-12-09 \
  --source govinfo-ssa-19 --identifier '/us/sComp/74/271/tXIX/s1902/a/25/F/i'
python3.11 scripts/federal_corpus.py --cache ./payment-evidence --as-of 2026-12-09 \
  --source govinfo-cfr42-2025-vol4 --jsonl --part 447 > part-447-2025.jsonl
```

Use `--include-children` with `--section` to return each subdivision record. Use `--jsonl` without a filter to stream the full corpus. A structural path counts same-tag siblings starting at one. Resolve it together with `source_id` and `source_sha256`. The path hash is SHA-256 of the UTF-8 path, and the text hash is SHA-256 of concatenated XML text with whitespace runs collapsed to a single space. A missing lookup returns exit 1. Unestablished access for the requested audience returns exit 3 before reading the source files. Every source was observed on December 9, 2026. Earlier access to these exact files remains unestablished here.

## Compare with the existing index and payment models

The older SSA source paths omit XVIII §§1822, 1860D-14B, 1860D-14C, 1860D-14D, 1866G and 1899C, and XIX §§1947 and 1948. Conversely, the old paths contain XVIII §§1800 and 1899A and XIX §1926, for which these two compilations have no section node. Matching normalizes dash characters, letter case and zero-padding after the dash. These differences concern the two source inventories. Establishing a repeal, movement of text or legal effective date requires historical enactment evidence. [Older source paths](sources.json)

The local eCFR extraction is dated December 7, 2026. Within these parts it contains 3,757 distinct citation labels, including 89 absent from the 2025 annual section labels. One label in the annual inventory is absent from the later index. The summary compares labels and identifies the older index’s edition path. The two texts may differ even when their labels match. [Local federal provision shards](federal-provisions)

A section receives `related-section-has-scoped-model` only when its normalized citation appears in the baseline coverage map or has a named scoped method in the project’s links. All other section citations receive `no-section-model-link`. A child node carries the section’s related methods for navigation and `exact_node_model: unassessed`. Breadth of indexing alone establishes neither executable policy coverage nor service-date applicability of this edition. [Baseline model scopes](coverage.json) · [Method-to-provision links](policy-links.json)

## Trace a provision to a runnable case

Fifty-six distinct XML nodes have reviewed links to Lean methods and named replays. The 59 links reach nineteen statutory subdivisions and thirty-seven CFR paragraphs. A paragraph may support more than one example. Each link pins the edition digest, structural path and normalized text digest and explains which decision the example exercises. A link to a parent section does not propagate to its children. An unlinked record can still have related section-level work. The corpus command reports that distinction. The status of rule applicability for an individual service remains unassessed until the payment review selects an appropriate rule edition for that event. [Reviewed node-to-case mappings](federal-node-links.json)

For example, the Iowa QMB scenario is linked directly to the statutory payment-limit and patient-protection subdivisions. The other subdivisions of §1902(n) retain their own status. The day on which this project reviewed each link is independent of when an audience could obtain the source. Before that review date the inventory withholds the case annotation. A changed edition, changed text or missing path fails validation.

```sh
python3 scripts/federal_corpus.py --cache "$PAYMENT_EVIDENCE_DIR" --as-of 2026-12-09 \
  --source govinfo-ssa-19 --section 'SSA § 1902' --node-status scoped-case-linked
python3 scripts/federal_corpus.py --cache "$PAYMENT_EVIDENCE_DIR" --as-of 2026-12-09 \
  --source govinfo-cfr42-2025-vol4 --section '42 CFR 447.26' --node-status unassessed
python3 scripts/payment_review.py replay ia-medicaid-qmb-99213 --as-of 2026-12-09
```

The OLRC U.S. Code inventory separately resolves the 317 explicit references to original enactments in the two named subchapters. It can identify a changed body or amendment note between two editions. [Trace enactments, effective-date notes and edition changes](STATUTORY-HISTORY.md)

The historical lookup covers the 30 annual CFR editions from 1996 through 2025. The statutory amendment screen joins 178 of the 180 inventoried Social Security Act sections to their cited U.S. Code provisions and reports unresolved references. [Annual regulation text](ANNUAL-CFR-HISTORY.md) · [Amendment history by legal subdivision](STATUTORY-AMENDMENT-SCREEN.md)

Ten of the CFR links identify the substantive paragraphs of the 2025 Part D expedited-determination section, including the 14-day exception branch and independent review referral. The additional statutory links include pediatric interstate enrollment, military relocation and distinct Medicaid DSH provisions. The §1923(h)(2)(A)(ii)(III) link establishes the percentage in the Florida example. HCFA separately explained how it applied that percentage. [Drug notice content](payment-models/part-d-expedited-notice.md) · [Mental health DSH ceilings](payment-models/medicaid-dsh-imd.md)
