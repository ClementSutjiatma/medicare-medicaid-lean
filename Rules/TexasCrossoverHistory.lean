import Rules.SouthernCrossover

namespace Rules.TexasCrossoverHistory

open Rules.SourceTime

inductive Kind where
  | ordinary | mentalThree | xrayTransport | emergencyAmbulance | hospitalTransfer | otherAmbulance | renalFacility
  deriving DecidableEq, Repr

inductive Basis where | ordinaryCap | deductibleFloor | fullSharing | combined95 | coinsurance95
  deriving DecidableEq, Repr

/-- The actual state-plan service-effective boundaries. The last day in this review is
2013-12-31. The document-availability cutoff is checked independently by the registry. -/
def basis (day : EventDay) (kind : Kind) : Option Basis := do
  if day.value < 20120101 || day.value >= 20140101 then none else
  if kind == .renalFacility then
    return if day.value < 20130101 then .combined95 else .coinsurance95
  if ((kind == .mentalThree || kind == .xrayTransport) && day.value >= 20120501) ||
     ((kind == .emergencyAmbulance || kind == .hospitalTransfer) && day.value >= 20120901) ||
      (kind == .otherAmbulance && day.value >= 20130901) then return .fullSharing
  return if day.value < 20130101 then .ordinaryCap else .deductibleFloor

/-- The renal percentage is exact. A fractional-cent observation remains open for the actual
remittance rounding authority. Deductible and coinsurance are Medicare-adjudicated amounts. -/
def stateAmount (rule : Basis) (d c fee medicare : Nat) : Option Nat :=
  match rule with
  | .ordinaryCap => some (Rules.Crossover.statePayment (d+c) fee medicare)
  | .deductibleFloor => some (Rules.SouthernCrossover.texasProfessionalAmount d c fee medicare)
  | .fullSharing => some (d+c)
  | .combined95 => if (d+c)%20==0 then some ((d+c)*19/20) else none
  | .coinsurance95 => if c%20==0 then some (d+c*19/20) else none

/-- Final annual Novitas Jurisdiction H transport fees in cents, before the single-trip allocation. -/
def localRate (period : EventDay) (state : String) : Option Nat := do
  let some i := ["AR","CO","LA","MS","NM","OK","TX"].idxOf? state | none
  let rates : List Nat := match period.value / 10000 with
    | 2024 => [23109,30018,20920,18659,31463,29564,32779]
    | 2025 => [23664,30738,21422,19107,32218,30274,33566]
    | 2026 => [24137,31353,21850,19489,32862,30879,34237]
    | 2027 => [24740,32137,22396,19976,33684,31651,35093]
    | _ => []
  rates[i]?

structure Trip where
  code : String
  modifier : String
  denominator : Nat
  deriving Repr, DecidableEq

/-- Count every patient seen on the one trip, including patients paid by other payers.
Chapter 13 assigns a fixed six divisor even for seven or more patients. -/
def trip (patients : Nat) : Option Trip :=
  match patients with
  | 0 => none
  | 1 => some ⟨"R0070","none",1⟩
  | 2 => some ⟨"R0075","UN",2⟩
  | 3 => some ⟨"R0075","UP",3⟩
  | 4 => some ⟨"R0075","UQ",4⟩
  | 5 => some ⟨"R0075","UR",5⟩
  | _+6 => some ⟨"R0075","US",6⟩

theorem ambulance_scope_changed_twice :
    basis ⟨20120831⟩ .hospitalTransfer = some .ordinaryCap ∧
    basis ⟨20120901⟩ .hospitalTransfer = some .fullSharing ∧
    basis ⟨20130831⟩ .otherAmbulance = some .deductibleFloor ∧
    basis ⟨20130901⟩ .otherAmbulance = some .fullSharing := by decide

theorem historical_renal_deductible_change :
    stateAmount .combined95 8000 400 5000 1600 = some 7980 ∧
    stateAmount .coinsurance95 8000 400 5000 1600 = some 8380 := by decide

theorem divisor_capped_at_six (extra : Nat) :
    trip (extra + 6) = some ⟨"R0075","US",6⟩ := by rfl

end Rules.TexasCrossoverHistory
