# Utah’s FY2018 enhanced matching-rate correction

HHS originally printed **78.18%** as Utah’s ordinary enhanced federal medical assistance percentage. Its correction changed that one figure to **79.18%**. Utah’s regular Medicaid rate was 70.26%, and the temporarily increased CHIP percentage was 100.00%. Applying the ordinary 30% enhancement to the state share gives 79.182%, which rounds to the corrected 79.18%. The numerical difference alone establishes neither a federal draw nor a provider payment. [Original issue, 81 FR 80080](https://www.govinfo.gov/content/pkg/FR-2016-11-15/pdf/2016-27424.pdf) · [Technical correction, 81 FR 87941](https://www.govinfo.gov/content/pkg/FR-2016-12-06/pdf/2016-29184.pdf)

| Date the public could inspect the source | Document | Ordinary enhanced rate |
|---|---|---|
| November 14, 2016, 8:45 a.m. ET | Original table filed for inspection | 78.18% |
| November 15, 2016 | Original Federal Register issue | 78.18% |
| December 5, 2016, 8:45 a.m. ET | Technical correction filed for inspection | 79.18% |
| December 6, 2016 | Correction published | 79.18% |

HHS signed the correction on November 30. The verified public filing followed on December 5. All four editions apply to the same FY2018 expenditure dates, October 1, 2017 through September 30, 2018, inclusive. The project first retrieved these sources by December 9, 2026. Queries use civil-day cutoffs and treat a filing as available by the end of its filing day. [Original filing](https://public-inspection.federalregister.gov/2016-27424.pdf) · [Correction filing and publication imprint](https://public-inspection.federalregister.gov/2016-29184.pdf)

The command reconstructs the most recent accessible edition for that year, requires the selected documents and runs the corresponding registered Lean method. The [national lookup](annual-fmap.md) continues to return the original annual notice as printed.

```sh
python3 scripts/utah_fmap.py --expenditure-date 2018-04-01 --audience public --as-of 2016-12-04
python3 scripts/utah_fmap.py --expenditure-date 2018-04-01 --audience public --as-of 2016-12-05
python3 scripts/utah_fmap.py --expenditure-date 2018-04-01 --audience reviewer --as-of 2026-12-09
```
