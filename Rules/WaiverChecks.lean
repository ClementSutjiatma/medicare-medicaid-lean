import Rules.Waivers

namespace Rules.Waivers

/-- Alaska's Children with Complex Medical Conditions, CMS node 80956.
Only the published age criterion is tested. The program also requires
medical fragility and a qualifying level of care. -/
example : ageCondition 80956 21 = some true ∧ ageCondition 80956 22 = some false := by decide

theorem below_published_minimum (node age : Nat) (band : AgeBand)
    (found : publishedAgeBand node = some band) (tooYoung : age < band.lower) :
    ageCondition node age = some false := by
  simp [ageCondition, found, Nat.not_le.mpr tooYoung]

end Rules.Waivers
