import Rules.HospitalPricing

namespace Rules.AcuteInpatient
open Rules.HospitalPricing

def round (n scale : Nat) := (2*n+scale)/(2*scale)
def cent (nanoDollars : Nat) := round nanoDollars 10000000

def burn (drg : Nat) := [927,928,929,933,934,935].contains drg

def dshFactor (share : Nat) (limited : Bool) := Id.run do
  let raw := if share < 1500 then 0 else if share < 2020 then round ((share-1500)*65+25000) 100
             else round ((share-2020)*825+588000) 1000
  return if limited then min 1200 raw else raw

structure Claim where
  drg : Nat
  weight : Nat
  los10 : Nat
  days : Nat
  disposition : Disposition
  postacute : Bool
  special : Bool
  update : Update
  opCcr : Nat        -- 10^-3
  capCcr : Nat
  opIme : Nat        -- 10^-9
  capIme : Nat
  dshShare : Nat     -- 10^-4
  limitDsh : Bool
  capDsh : Nat       -- 10^-4
  uncomp : Nat       -- cents
  charges : Nat      -- cents
  lowVolume : Nat    -- 10^-6
  readmit : Nat      -- 10^-4, one for nonparticipants
  vbp : Nat          -- 10^-11, one for nonparticipants
  hac : Bool

structure Ledger where
  wage : Nat
  fraction : Nat
  drgOperating : Nat
  drgCapital : Nat
  marginalPercent : Nat
  fixedLoss : Nat
  opThresholdNano : Nat
  capThresholdNano : Nat
  opCostNano : Nat
  capCostNano : Nat
  opOutlier : Nat
  capOutlier : Nat
  opDsh : Nat
  capDsh : Nat
  opIme : Nat
  capIme : Nat
  uc : Nat
  lowVolume : Nat
  hrr : Int
  vbp : Int
  hac : Nat
  total : Nat
  deriving Repr

/-- CMS first tests combined cost. Once the gate is met, each component has its own
    threshold, excess and marginal rate. Negative component excess saturates at zero. -/
def excessAmounts (opCost capCost opThreshold capThreshold pct : Nat) : Nat × Nat :=
  if opCost+capCost < opThreshold+capThreshold then (0,0) else
    (cent (round ((opCost-opThreshold)*pct) 100),cent (round ((capCost-capThreshold)*pct) 100))

def delta (base factor scale : Nat) : Int :=
  if factor ≥ scale then (round (base*(factor-scale)) scale : Nat) else -(round (base*(scale-factor)) scale : Int)

/-- Ordinary national-rate case, full covered days and final adjusted CCRs. Intermediate
    threshold and case costs use integer billionths of a dollar, matching Pricer's scale. -/
def price (c : Claim) (wage geo : Nat) : Except String Ledger := do
  if c.drg == 0 || c.drg ≥ 998 || c.weight == 0 || c.days == 0 || c.los10 == 0 || wage == 0 ||
     geo == 0 || c.opCcr == 0 || c.capCcr == 0 || c.opCcr > 1283 || c.capCcr > 132 ||
     c.dshShare > 20000 || c.readmit < 9700 || c.readmit > 10000 ||
     c.vbp < 98000000000 || c.vbp > 200000000000 || c.lowVolume > 250000 ||
     (c.special && !c.postacute) then throw "Verify the source rows and covered national-rate claim."
  if c.drg == 789 && c.disposition != .ordinary then throw "Review neonatal transfer pricing separately."
  let some full := fullBase c.weight wage c.update | throw "Verify hospital reporting status."
  let some f := transferFraction ⟨c.drg,c.weight,wage,0,c.los10,c.postacute,c.special,c.update,c.disposition,c.days,true⟩ |
    throw "Verify the transfer classification."
  let fraction := round (10000*f.numerator) f.denominator
  let opBase := round (round full 10 * fraction) 10000
  let capBase := round (round (51214*geo) 10000 * c.weight * 1000 * fraction) 10000
  let op := cent opBase
  let cap := cent capBase
  let fixedLoss := round (4621700*fraction) 10000
  let labor := if wage > 10000 then 676 else 620
  let opShare := round (c.opCcr*1000000000) (c.opCcr+c.capCcr)
  let capShare := round (c.capCcr*1000000000) (c.opCcr+c.capCcr)
  let dsh := dshFactor c.dshShare c.limitDsh
  let opFixed := round (opShare*fixedLoss*(labor*wage+(1000-labor)*10000)) (10^9)
  let capFixed := round (capShare*fixedLoss*geo) (10^6)
  let opThr := round (opBase*(4000000000+4*c.opIme+dsh*100000)+opFixed*4000000000) 4000000000 + c.uncomp*10000000
  let capThr := round (capBase*(1000000000+c.capIme+c.capDsh*100000)+capFixed*1000000000) 1000000000
  let oc := c.charges*c.opCcr*10000
  let cc := c.charges*c.capCcr*10000
  let pct := if burn c.drg then 90 else 80
  let (oo,co) := excessAmounts oc cc opThr capThr pct
  let od := round (op*dsh) 40000
  let cd := round (cap*c.capDsh) 10000
  let oi := round (op*c.opIme) 1000000000
  let ci := round (cap*c.capIme) 1000000000
  let basic := op+cap+oo+co+od+cd+oi+ci+c.uncomp
  let lv := round (basic*c.lowVolume) 1000000
  let hr := delta op c.readmit 10000
  let vb := delta op c.vbp 100000000000
  let beforeHac := ((basic+lv : Nat)+hr+vb : Int).toNat
  let hac := if c.hac then round beforeHac 100 else 0
  return ⟨wage,fraction,op,cap,pct,fixedLoss,opThr,capThr,oc,cc,oo,co,od,cd,oi,ci,c.uncomp,lv,hr,vb,hac,beforeHac-hac⟩

theorem burn_boundaries : burn 927 = true ∧ burn 926 = false ∧ burn 935 = true := by decide
theorem combined_gate (a b x y p : Nat) (h : a+b < x+y) : excessAmounts a b x y p = (0,0) := by simp [excessAmounts,h]
theorem small_hospital_cap (n : Nat) : dshFactor n true ≤ 1200 := by unfold dshFactor; exact Nat.min_le_left ..
theorem no_performance_adjustment (amount n : Nat) : delta amount n n = 0 := by
  cases n with
  | zero => simp [delta,round]
  | succ n => simp [delta,round,Nat.div_eq_of_lt (show n+1 < 2*(n+1) by omega)]

end Rules.AcuteInpatient
