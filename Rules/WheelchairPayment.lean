namespace Rules.WheelchairPayment

inductive Material where | titanium | carbonFiber | both | neither deriving DecidableEq

def materialGroup (base : Material) : String :=
  if base == .neither then "base-without-titanium-or-carbon-fiber" else "base-with-titanium-or-carbon-fiber"

/-- Clause (B)(ii)'s optional charge ceiling given an independently established
ordinary payment under (B)(i). The result does not assess an individual debt. -/
def permittedDifference (actual ordinaryPayment : Nat) : Nat := actual - ordinaryPayment

theorem differenceBound (actual ordinaryPayment : Nat) :
    permittedDifference actual ordinaryPayment ≤ actual := Nat.sub_le _ _

theorem noExtraWhenCovered (actual ordinaryPayment : Nat) (h : actual ≤ ordinaryPayment) :
    permittedDifference actual ordinaryPayment = 0 := Nat.sub_eq_zero_of_le h

end Rules.WheelchairPayment
