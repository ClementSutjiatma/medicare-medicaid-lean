import Rules.PhysicianFee

namespace Rules.PublishedFee

inductive StandardLine where | confirmed | outsideScope | unknown
  deriving Repr, DecidableEq

inductive Decision where
  | conditionalAmounts (amounts : PhysicianFee.PhysicianAmounts)
  | reviewRequired (reason : String)
  deriving Repr, DecidableEq

/-- Standard assignment, met deductible, participating physician, one already
covered separately payable line and no special adjustment. Supplied fee and
charge are cents; shares retain exact fifths of a cent. The data wrapper verifies
and selects the CMS fee before calling this conditional calculation. -/
def calculate (fee charge : Nat) (standard : StandardLine) : Decision :=
  match standard with
  | .unknown => .reviewRequired "confirm coverage, assignment, status and payment conditions"
  | .outsideScope => .reviewRequired "another payment or coverage path is required"
  | .confirmed =>
    if fee = 0 then .reviewRequired "positive applicable schedule price required"
    else
      let allowed := min fee charge
      .conditionalAmounts ⟨fee, allowed, 4 * allowed, allowed⟩

theorem published_fee_shares (fee charge : Nat) (hfee : fee > 0) :
    calculate fee charge .confirmed =
      .conditionalAmounts ⟨fee, min fee charge, 4 * min fee charge, min fee charge⟩ := by
  simp [calculate, Nat.ne_of_gt hfee]

theorem published_fee_witness : calculate 8340 10000 .confirmed =
    .conditionalAmounts ⟨8340,8340,33360,8340⟩ ∧
    calculate 8340 7501 .confirmed = .conditionalAmounts ⟨8340,7501,30004,7501⟩ := by decide

end Rules.PublishedFee
