# Retrospective statutory amendment screen

The screen takes an inclusive enactment window and an independent evidence cutoff. It scans every section of the pinned Medicare and Medicaid U.S. Code subchapters and inventories every registered method in either program. A candidate identifies a paragraph and a method scope for review. Deciding the governing rule for a service, an overpayment or a failure to implement a law requires separate evidence.

```sh
python3.11 scripts/statutory_amendment_screen.py \
  --cache "$FEDERAL_CORPUS_CACHE" --law-cache "$PUBLIC_LAW_CACHE" \
  --enacted-from 2026-02-03 --enacted-through 2026-11-10 \
  --as-of 2026-12-09 --audience reviewer \
  --save-reviewer-receipt method-snapshot.json > amendment-screen.json

jq '.counts' amendment-screen.json
jq '.records[] | select(.kind == "amendment" and .ssa_section == "SSA § 1923")
    | {selector: .printed_selector, locator, comparisons: .subdivision_comparisons,
       text, references}' amendment-screen.json
jq '.methods | to_entries[] | select(.value.joined_ssa_sections == []) | .key' amendment-screen.json
```

Use the existing federal source cache and the GovInfo law PDF/MODS cache. If both reside in one directory, omit `--law-cache`. The program verifies local bytes and runs offline. It returns exit 3 with `unresolved_at_cutoff` if any of the three collection editions lacks an observation for the requested audience by that date. A missing in-window original is reported per record. A digest or identity mismatch stops the command. `--release 119-118` selects the September 30, 2026 OLRC edition. The default release 119-154 runs through December 2, 2026. The report flags any requested interval extending beyond the chosen release.

## Reading a result

- **Enactment.** `law_originals` records GovInfo’s cataloged original date, PDF and identifying MODS URLs, digests and dated access bounds. Each selected original is verified against the project’s archive metadata. The amendment window filters on this date, including both endpoints. An OLRC editorial year heading, a date inside a quotation and a service year each serve a different purpose.
- **Access.** `sources` records the separate public and reviewer observations for both SSA compilations and the OLRC release. A receipt dated December 9 establishes availability by December 9. Reconstruction at an earlier cutoff needs earlier evidence. Method comparisons require a separately dated project receipt for the selected audience. By default the current worktree is observed by the local reviewer today. It has no evidenced public date. Save the example receipt when running a review, then use `--method-receipt method-snapshot.json` with the same archived checkout for later replay. If the cutoff predates the observation or any tracked input differs, the official records are still screened and the method comparisons are withheld. A public-audience comparison requires a trusted receipt with a documented public observation of those exact digests. `--save-reviewer-receipt` records local observation only, writes a new file and refuses to overwrite an existing one.
- **Official records.** In `records`, the OLRC section identifier, archive member, release digest and source-relative locator identify the paragraph. Read the full normalized text, its digest and each literal cross-reference, including its full statutory path. Timing notes and broad section source credits have their own record kinds. A timing note can refer to one provision of a law that also changes other provisions of that section. The current code body snippet at a singular selector provides a cross-check. The governing text for earlier periods may differ.
- **Method scope.** `section_method_links` includes only the exact SSA section keys declared in `docs/policy-links.json`. It retains each scope and declared key. `same_subdivision` and `ancestor_or_descendant` compare the printed OLRC selector to a literal citation in that scope or a dated, digest-verified project link to a specific SSA node. `different_from_literal_targets` means the parsed targets differ. Other language in the scope may still matter. `section_only` means no subdivision could be compared. Complex ranges and abbreviated lists keep the printed text for manual review. These labels do not certify execution of the added text.
- **Unresolved coverage.** `ssa_crosswalk`, `code_sections`, `methods` and `unresolved_records` expose unmatched sections, methods lacking a joined federal statute and historical notes with no dated archived reference. The report lists other note topics and their locators. Missing links, typographical divergences and references to statutes outside the subchapters can explain absences. A pending bill, an uncodified rider, an amendment after the edition, a state instruction and an administrative correction each require another source. No report-of-error search is performed.

## Verified witnesses

**Military-family relocation in Medicaid.** Public Law 119–75 §6103(a)(1) and (2), enacted February 3, 2026, added SSA §§1902(a)(90) and 1902(yy). In release 119-154 the OLRC records at 42 U.S.C. §1396a, `notes/note[5]/p[4]` and `p[7]`, identify each change separately. The new paragraph describes state-plan residency treatment and conditional home- and community-based services waiting-list continuity for qualifying active-duty relocated individuals beginning January 1, 2030. The §1902(n) QMB crossover method addresses a different subdivision. The initial comparison exposed a gap in the earlier method inventory. The current `medicaid-military-hcbs-relocation-2030` now explicitly targets both subdivisions and takes separate evidence for residence, list retention and assistance. Individual rates, availability of assistance and actual state performance still require case evidence. Read the method scope next to the new paragraph. No erroneous claim has been identified here. [Enacted Division J, §6103, 140 Stat. 639–641](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf)

**Medicaid DSH.** The same law’s §6105(a) changed §1923(f)(6)(A)(vi), while §6106(a)(1)(A)(i) changed §1923(g)(1)(A). A method declaring §1923(g) overlaps the latter selector. The former prints a different target. Read §6106(b) separately for general applicability to state plan rate years beginning on or after enactment and the conditions on the state option for earlier rate years beginning on or after October 1, 2022. That option requires individual examination of the allotment, state and hospital facts and audit deadlines. [Enacted Division J, §§6105–6106, 140 Stat. 641–645](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf)

**Prospective wheelchair payment.** Public Law 119–140 was approved November 10, 2026. OLRC’s §1395m amendment paragraph points to new SSA §1834(a)(24). Both the enrolled law as enacted and the current code body specify January 1, 2028 for the covered ultralightweight manual wheelchairs. The current registry’s wheelchair-material method has the same explicit subdivision. Oxygen and ambulance methods sharing §1834 do not acquire wheelchair coverage through that association. [Public Law 119–140 §2](https://www.govinfo.gov/content/pkg/PLAW-119publ140/pdf/PLAW-119publ140.pdf)

## Reproducible scope

In the two pinned compilations 178 of 180 SSA sections joined uniquely to 200 OLRC sections. SSA §1845 has no direct U.S. Code citation note. In §1866G the printed note identifies §1395cc–7 while the embedded link ends at §1395cc. Both remain open. The Medicaid §1923 printed citation is complete even though its note lacks a hyperlink. The screen preserves its text as the mapping basis. The example interval returned 100 amendment paragraphs, 23 source-credit records and 3 timing notes across three verified enactments. The 537 records without a linked law remain outside the dated selection. These are counts of records within these editions. An individual enactment can have many distinct provisions. [GovInfo Title XVIII](https://www.govinfo.gov/bulkdata/COMPS/COMPS-8768.xml) · [GovInfo Title XIX](https://www.govinfo.gov/bulkdata/COMPS/COMPS-8765.xml) · [OLRC release 119-154, Title 42 XML](https://uscode.house.gov/download/releasepoints/us/pl/119/154/xml_usc42@119-154.zip)

```sh
FEDERAL_CORPUS_CACHE="$FEDERAL_CORPUS_CACHE" PUBLIC_LAW_CACHE="$PUBLIC_LAW_CACHE" \
  python3.11 -m unittest discover -s checks -p 'test_statutory_amendment_screen.py' -v
```

The small in-memory tests run without the caches. Set both variables to exercise the pinned source witnesses, the superseded OLRC edition and an empty law archive.
