import Rules.SourceTime

namespace Rules.MinnesotaDSH

open Rules.SourceTime

structure Hospital where
  qualifyingObstetricians : Nat
  historicalOBException : Bool
  pediatricException : Bool
  medicaidDays : Nat
  inpatientDays : Nat
  exceedsMeanOrLowIncome : Bool
  localNonStateNonIHS : Bool
  deriving Repr

/-- The 1% floor is strict and tested before any rounding. For non-MSA hospitals
the supplied physician count includes qualifying physicians with obstetric privileges. -/
def minimum (h : Hospital) : Bool :=
  h.localNonStateNonIHS && h.inpatientDays > 0 && h.medicaidDays ≤ h.inpatientDays &&
    h.medicaidDays * 100 > h.inpatientDays &&
    (h.qualifyingObstetricians ≥ 2 || h.historicalOBException || h.pediatricException)

def ordinary (h : Hospital) : Bool := minimum h && h.exceedsMeanOrLowIncome

structure Priority where
  inpatient : Nat
  outpatient : Nat
  federalNumerator : Nat
  deriving Repr, DecidableEq

/-- Isolated residual for a single hospital after documented competing statewide
obligations. Whole-cent amounts are restricted to what the exact match can cover. -/
def minnesotaCare (h : Hospital) (qualifiesOrdinary optedOut : Bool) (inpatient outpatient totalRoom federalRoom fmap : Nat) :
    Except String Priority := do
  if qualifiesOrdinary && !ordinary h then throw "The declared ordinary qualification conflicts with the hospital facts."
  if !minimum h || (optedOut && !qualifiesOrdinary) then return ⟨0,0,0⟩
  if qualifiesOrdinary && optedOut then throw "An annual opt-out is unavailable to a hospital qualifying for an ordinary adjustment."
  if fmap == 0 || fmap > 10000 then throw "Verify the historically applicable federal matching rate."
  let room := min totalRoom (federalRoom*10000/fmap)
  let ip := min room inpatient
  let op := min (room-ip) outpatient
  return ⟨ip,op,(ip+op)*fmap⟩

def specialHospitals : List String :=
  ["hennepin-county-medical-center", "regions-hospital", "saint-marys-medical-center",
   "university-of-minnesota-medical-center-fairview"]

structure Basis where
  id : String
  cents : Nat
  deriving Repr

def weight (coordinated : Bool) (b : Basis) : Nat :=
  b.cents * (if coordinated && specialHospitals.contains b.id then 110 else 100)

structure Share where
  numerator : Nat
  denominator : Nat
  settlementNumerator : Int
  fitsHospital : Bool
  fitsFederal : Bool
  deriving Repr, DecidableEq

/-- Resolve formula shares first, and retain exact cents/denominator until the state
settlement or rounding convention is observed. A ceiling conflict is left unresolved. -/
def pool (coordinated : Bool) (hospital : String) (h : Hospital) (basis : List Basis)
    (funding hospitalRoom matchedTotalRoom interimOne interimTwo : Nat) : Except String Share := do
  if !ordinary h then throw "The target must be a qualifying ordinary DSH hospital for this pool."
  if !coordinated && funding > 3000000000 then throw "The entire temporary pool has a $30 million maximum."
  let some target := basis.find? (fun b => b.id == hospital) | throw "Target missing from the statewide roster."
  let denom := (basis.map (weight coordinated)).sum
  if denom == 0 then throw "Verify a nonzero statewide denominator."
  let num := funding * weight coordinated target
  let net := (num : Int) - ((interimOne + interimTwo)*denom : Nat)
  return ⟨num,denom,net,decide (num ≤ hospitalRoom*denom),decide (num ≤ matchedTotalRoom*denom)⟩

def temporaryWindow (when : EventDay) : Bool := when.value ≥ 20100601 && when.value < 20110301

def careWindow (when : EventDay) : Bool :=
  (when.value ≥ 20110901 && when.value < 20111001) || (when.value ≥ 20130701 && when.value < 20130801)

structure EnactedPool where
  lastService : Nat
  serviceMonths : Nat
  fundingReferenceMonths : Nat
  stateFY2010 : Nat
  stateFY2011 : Nat
  deriving Repr, DecidableEq

/-- Original and amended legislative snapshots are separate from the service date
and from the eventual approval of the state's DSH claiming methodology. -/
def enactedTemporary (when : EventDay) : Option EnactedPool :=
  if when.value < 20100326 || when.value > 20110630 then none
  else if when.value < 20100521 then some ⟨20101130,6,6,1538000,18462000⟩
  else some ⟨20110228,9,6,1538000,28462000⟩

theorem may_extends_services_and_increases_state_funding :
    (enactedTemporary ⟨20100520⟩).map EnactedPool.stateFY2011 = some 18462000 ∧
    (enactedTemporary ⟨20100521⟩).map EnactedPool.serviceMonths = some 9 ∧
    (enactedTemporary ⟨20100521⟩).map EnactedPool.fundingReferenceMonths = some 6 := by decide

theorem february_last_service : temporaryWindow ⟨20110228⟩ = true ∧ temporaryWindow ⟨20110301⟩ = false := by decide

theorem strict_percent_floor : minimum ⟨2,false,false,1,100,true,true⟩ = false ∧
    minimum ⟨2,false,false,1,99,true,true⟩ = true := by decide

theorem weight_specific_to_contracted_pool (n : Nat) :
    weight false ⟨"regions-hospital",n⟩ = n*100 ∧ weight true ⟨"regions-hospital",n⟩ = n*110 := by simp [weight,specialHospitals]

end Rules.MinnesotaDSH
