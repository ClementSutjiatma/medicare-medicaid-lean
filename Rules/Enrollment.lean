import Std
namespace Rules.Enrollment

/-- Month indices are consecutive calendar months from a common epoch. The
first eligibility month is determined upstream using 407.10 and 407.14(a)(2).
A deemed period, when applicable, must supply its own first month. -/
def initialWindow (firstEligible current : Nat) : Bool :=
  current + 3 ≥ firstEligible && current ≤ firstEligible + 3

/-- 42 CFR 407.15. month is zero-based: January = 0. -/
def partBGeneral (year : Nat) (month : Fin 12) : Bool :=
  month.val < 3 || (year == 1981 && month.val < 9)

def validDate (year month day : Nat) : Bool :=
  let leap := year % 4 == 0 && (year % 100 != 0 || year % 400 == 0)
  let maxDay := match month with
    | 2 => if leap then 29 else 28
    | 4 | 6 | 9 | 11 => 30
    | 1 | 3 | 5 | 7 | 8 | 10 | 12 => 31
    | _ => 0
  year > 0 && day > 0 && day ≤ maxDay

/-- 422.62(a)(2)(iii) and 423.38(b)(3), for following-year annual elections
from 2011 onward. Unknown for an invalid civil date or earlier edition.
This function checks one election window; other election periods coexist. -/
def annualCAndD (year month day : Nat) : Option Bool :=
  if year < 2011 || !validDate year month day then none else some
    ((month == 10 && day ≥ 15) || month == 11 || (month == 12 && day ≤ 7))

/-- 423.38(a)(3)(iii), retrospective entitlement. Includes the notification
month and the three following months. -/
def partDRetroactiveWindow (notified current : Nat) : Bool :=
  notified ≤ current && current ≤ notified + 3

theorem initial_window_symmetric (a b : Nat) : initialWindow a b = initialWindow b a := by
  simp only [initialWindow, ge_iff_le]; exact Bool.and_comm _ _

example : annualCAndD 2026 10 14 = some false ∧ annualCAndD 2026 10 15 = some true ∧
    annualCAndD 2026 12 7 = some true ∧ annualCAndD 2026 12 8 = some false := by decide
example : annualCAndD 2026 11 31 = none ∧ annualCAndD 2026 12 0 = none := by decide
end Rules.Enrollment
