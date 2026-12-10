# Interstate Medicaid provider enrollment for care of a child

Public Law 119–75 was enacted on February 3, 2026. Division J §6101(c) puts the new enrollment process into effect three years later, on February 3, 2029. The project verified the original PDF, CMS’s February 24 presentation and OLRC’s prospective amendment on December 9, 2026. A documented case requires an observed record through the decision date. A prospective example uses an explicitly identified stipulation available by the review cutoff. [Enacted §6101, 140 Stat. 637–638](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf) · [CMS All State Call, slide 12](https://www.medicaid.gov/resources-for-states/downloads/covid19allstatecall02242026.pdf)

`medicaid-interstate-provider-enrollment-2029` reviews decisions from February 3, 2029 through February 2, 2035. The end is the extent of the project review. The statute specifies a start and contains no sunset in this provision. The decision addresses Medicaid provider enrollment. A Medicare enrollment record can establish part of one pathway. An eventual crossover claim still needs separate coverage, coordination, pricing and QMB collection evidence.

| Decision | Evidence and result |
|---|---|
| Provider location | The provider must be located in another one of the 50 states or D.C. A territory or a same-state request falls outside this provision. |
| Screening | Each route takes `limited-risk/screened/enrolled` with values `yes`, `no` or `unknown`. One complete route suffices. The Secretary’s Medicare determination and screening under §1866(j)(2) belong to the Medicare pathway. The provider’s home Medicaid state makes the determinations for the alternative under §1902(kk)(1). |
| Disqualifiers | The case must establish clearance of all three §1902(kk)(10)(B)(i)(III) disqualifiers. Check federal exclusions under §§1128 or 1128A, state exclusions under 42 CFR part 1002 or state law, and federal or state terminations for a reason in §1902(kk)(8)(A). That reason requires independent evidence. |
| Individual and activity | For the case-specific protection the individual must be under 21 and enrolled in the receiving state’s Medicaid plan or its waiver. Furnishing, ordering, prescribing, referring and certifying eligibility are separately selectable. The provider’s own status remains visible when the individual does not qualify. |
| Required information | Where the statutory conditions hold, a documented request exceeding the minimum necessary for payment is a review candidate. The statute gives name and NPI as examples and permits the Secretary to specify other information. The reviewer must establish the applicable minimum before making this comparison. |
| Term | An independently evidenced actual enrollment through this process starts a five-year period unless the provider is terminated or excluded during it. A mere application leaves the term untriggered. Missing intervening-action evidence leaves continuation open. A leap-day anniversary with an unresolved end-day convention is withheld at that boundary. |

The dated record supplied to the command must support the specific findings. An actual enrollment date asserts a documented enrollment **through this process**, independently of the case-specific child and activity under review. The model leaves the claim payment amount open. No particular provider’s screening, enrollment, exclusion or denial was established by these sources.

```sh
python3.11 scripts/payment_review.py calculate medicaid-interstate-provider-enrollment-2029 \
  --event decision=2029-02-03 --as-of 2026-12-09
```

OLRC records the prospective amendment and its effective-date clause separately under §1396a, `notes/note[1]` and `notes/note[7]`. Look up the exact paragraph in the verified edition before attributing other §1902 changes in the same law. [OLRC Title 42, release 119-154](https://uscode.house.gov/download/releasepoints/us/pl/119/154/xml_usc42@119-154.zip)
