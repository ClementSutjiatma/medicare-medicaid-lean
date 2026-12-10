import Rules.Enrollment

namespace Rules.MedicareClaim

/-- Answer to a specific documentation question, with absence of evidence kept explicit. -/
inductive Evidence where
  | yes | no | unknown
  deriving DecidableEq, Repr

/-- Latest *covered screening* guaiac or immunoassay FOBT; year and month use civil numbering. -/
inductive History where
  | verifiedNone | unknown | previous (year month : Nat)
  deriving DecidableEq, Repr

structure Claim where
  age : Option Nat
  writtenAttendingOrder : Evidence
  history : History
  qualifyingScreeningAssay : Evidence
  assignedIndependentLab : Evidence
  chargeCents : Nat
  deriving Repr, DecidableEq

structure Payment where
  allowedCents : Nat
  grossMedicareCents : Nat
  beneficiaryCents : Nat
  sequesterHundredthsOfCent : Nat
  netHundredthsOfCent : Nat
  /-- Set when the exact result is already denominated in whole cents. -/
  exactNetCents : Option Nat
  deriving Repr, DecidableEq

inductive Decision where
  | paid (payment : Payment)
  | deniedAge | deniedOrder | deniedFrequency
  | reviewAge | reviewOrder | reviewHistory | reviewAssay | reviewRoute
  | otherAssay | otherRoute | outsideQuarter | invalidDate | inconsistentHistory | noCharge
  deriving Repr, DecidableEq

def g0328FeeCents : Nat := 1805

def payment (chargeCents : Nat) : Payment :=
  let allowed := min chargeCents g0328FeeCents
  let net := allowed * 98
  ⟨allowed, allowed, 0, allowed * 2, net, if net % 100 = 0 then some (net / 100) else none⟩

/-- Selected clean single-line Original Medicare Part B claim, calendar Q4 2024.
All supported facts behind the affirmative assay and route values are specified in the model note.
Coverage or documentation failures return no beneficiary liability determination. -/
def screeningClaim (year month day : Nat) (c : Claim) : Decision := Id.run do
  unless Rules.Enrollment.validDate year month day do return .invalidDate
  unless year = 2024 && month ≥ 10 do return .outsideQuarter
  match c.assignedIndependentLab with
  | .no => return .otherRoute
  | .unknown => return .reviewRoute
  | .yes => pure ()
  match c.qualifyingScreeningAssay with
  | .no => return .otherAssay
  | .unknown => return .reviewAssay
  | .yes => pure ()
  match c.age with
  | none => return .reviewAge
  | some age => if age < 45 then return .deniedAge
  match c.writtenAttendingOrder with
  | .no => return .deniedOrder
  | .unknown => return .reviewOrder
  | .yes => pure ()
  match c.history with
  | .unknown => return .reviewHistory
  | .verifiedNone => pure ()
  | .previous priorYear priorMonth =>
    let previous := 12 * priorYear + priorMonth
    let current := 12 * year + month
    if priorYear = 0 || priorMonth = 0 || priorMonth > 12 || previous > current then
      return .inconsistentHistory
    if previous + 12 > current then return .deniedFrequency
  if c.chargeCents = 0 then return .noCharge
  return .paid (payment c.chargeCents)

theorem allowed_at_most_charge (charge : Nat) : (payment charge).allowedCents ≤ charge :=
  Nat.min_le_left _ _

theorem allowed_at_most_fee (charge : Nat) : (payment charge).allowedCents ≤ g0328FeeCents :=
  Nat.min_le_right _ _

theorem assigned_lab_cost_sharing_zero (charge : Nat) : (payment charge).beneficiaryCents = 0 := rfl

theorem payment_conservation (charge : Nat) :
    (payment charge).sequesterHundredthsOfCent + (payment charge).netHundredthsOfCent =
      (payment charge).grossMedicareCents * 100 := by
  simp only [payment]
  omega

def illustration : Claim := ⟨some 68, .yes, .previous 2023 11, .yes, .yes, 2500⟩

example : screeningClaim 2024 11 1 illustration =
    .paid ⟨1805, 1805, 0, 3610, 176890, none⟩ := by decide
example : screeningClaim 2024 11 1 { illustration with chargeCents := 1800 } =
    .paid ⟨1800, 1800, 0, 3600, 176400, some 1764⟩ := by decide
example : screeningClaim 2024 10 31 illustration = .deniedFrequency := by decide
example : screeningClaim 2024 11 1 { illustration with age := some 44 } = .deniedAge := by decide
example : screeningClaim 2024 11 1 { illustration with age := some 45, history := .verifiedNone } =
    .paid (payment 2500) := by decide
example : screeningClaim 2024 11 1 { illustration with writtenAttendingOrder := .no } = .deniedOrder := by decide
example : screeningClaim 2024 11 1 { illustration with history := .unknown } = .reviewHistory := by decide
example : screeningClaim 2024 11 1 { illustration with history := .previous 2025 1 } = .inconsistentHistory := by decide
example : screeningClaim 2024 11 1 { illustration with assignedIndependentLab := .no } = .otherRoute := by decide
example : screeningClaim 2025 1 1 illustration = .outsideQuarter := by decide
example : screeningClaim 2024 11 1 { illustration with chargeCents := 0 } = .noCharge := by decide

end Rules.MedicareClaim
