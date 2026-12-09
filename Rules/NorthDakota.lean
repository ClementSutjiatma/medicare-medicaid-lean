import Rules.Enrollment

namespace Rules.NorthDakota
/-- Age condition alone in Appendix B-1 of ND.0842.R03.00 and .01.
The comparison covers the original and amended editions through the
snapshot date. Earlier and later service dates require another source. -/
def autismWaiverAge (year month day ageYears : Nat) : Option Bool :=
  if !Rules.Enrollment.validDate year month day then none else
    let date := year * 10000 + month * 100 + day
    if date < 20231101 || date > 20261209 then none
    else if date < 20251101 then some (ageYears ≤ 17)
    else some (ageYears ≤ 20)

theorem amendment_changes_age_result :
    autismWaiverAge 2025 10 31 18 = some false ∧
    autismWaiverAge 2025 11 1 18 = some true := by decide
end Rules.NorthDakota
