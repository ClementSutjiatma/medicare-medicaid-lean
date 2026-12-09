namespace Rules.LongTermHospital

/-- Monetary operands use integer cents. Fixed point factors carry their denominator in their name. -/
def round (x unit : Nat) := (2*x + unit) / (2*unit)

def psychRehab (drg : Nat) := [876,880,881,882,883,884,885,886,887,894,895,896,897,945,946].contains drg

def qualifies (drg : Nat) (direct : Bool) (icuDays : Nat) (vent : Bool) :=
  direct && !psychRehab drg && (decide (icuDays ≥ 3) || vent)

structure Claim where
  drg : Nat
  direct : Bool
  icuDays : Nat
  vent : Bool
  days : Nat
  quality : Bool
  ltWeight10000 : Nat
  ltLos10 : Nat
  ipWeight10000 : Nat
  ipLos10 : Nat
  wage10000 : Nat
  ipWage10000 : Nat
  cola1000 : Nat
  geo10000 : Nat
  opTeachingBillion : Nat
  capTeachingBillion : Nat
  capDsh10000 : Nat
  dsh10000 : Nat
  beds : Nat
  rural : Bool
  ccr1000 : Nat
  charges : Nat
  dpp : Bool
  deriving Inhabited

def operatingDsh (dsh beds : Nat) (rural : Bool) := Id.run do
  let raw := if dsh < 1500 then 0 else if dsh ≤ 2020 then round ((dsh-1500)*65 + 250*100) 100
             else round ((dsh-2020)*825 + 588*1000) 1000
  let capped := if beds < (if rural then 500 else 100) then min 1200 raw else raw
  return round (capped*6572) 10000

/-- CMS rounds operating and capital payments separately. The capital geographic and teaching
    exponentials are rendered from PSF and wage rows by the table-backed selector. -/
def ippsComparable (c : Claim) := Id.run do
  let (labor,nonLabor) := if c.ipWage10000 > 10000 then (447809,214630) else (410712,251727)
  let op := round ((labor*c.ipWage10000 + nonLabor*c.cola1000*10) * c.ipWeight10000 *
    (1000000000+c.opTeachingBillion+100000*(operatingDsh c.dsh10000 c.beds c.rural))) (10^17)
  let cola := round (10000000+3152*(c.cola1000-1000)) 10000
  let cap := round (51214*c.ipWeight10000*c.geo10000*cola*
    (1000000000+c.capTeachingBillion+c.capDsh10000*100000)) (10^20)
  return op+cap

def marginal (cost threshold : Nat) := round ((cost-threshold)*8) 10

structure Ledger where
  route : String
  cost : Nat
  ipFull : Nat
  ipDaily : Nat
  ltFull : Nat
  shortThreshold10 : Nat
  base : Nat
  threshold : Nat
  outlier : Nat
  beforeDpp : Nat
  total : Nat
  deriving Inhabited

def price (c : Claim) : Except String Ledger := do
  if c.drg == 0 || c.drg > 999 || c.days == 0 || c.ipWeight10000 == 0 || c.ipLos10 == 0 ||
     c.wage10000 == 0 || c.ipWage10000 == 0 || c.cola1000 < 1000 || c.geo10000 == 0 ||
     c.beds == 0 || c.ccr1000 == 0 || c.ccr1000 > 1368 || c.dsh10000 > 20000 then
    throw "Verify covered days, assigned DRG, provider and FY 2025 payment factors."
  let standard := qualifies c.drg c.direct c.icuDays c.vent
  if standard && (c.ltWeight10000 == 0 || c.ltLos10 == 0) then
    throw "The published standard MS-LTC-DRG weight and length of stay must be positive."
  let cost := round (c.charges*c.ccr1000) 1000
  let ip := ippsComparable c
  -- CMS truncates the per diem to mills before multiplying by the stay.
  let ipDaily := min ip (round ((ip*100/c.ipLos10)*c.days) 10)
  let rate := if c.quality then 4938326 else 4842436
  let federal := round (round (rate*728*c.wage10000) 1000 + round (rate*272*c.cola1000) 100) 10000
  let lt := round (federal*c.ltWeight10000) 10000
  let sso := round (c.ltLos10*5) 6
  let short := standard && decide (10*c.days ≤ sso)
  let useCost := !standard && decide (cost < round (ipDaily*954) 1000)
  let route := if standard then (if short then "standard-short" else "standard-full") else
               if useCost then "site-neutral-cost" else "site-neutral-ipps"
  let base := if short then Id.run do
      let blend := min 10000 (round (c.days*100000) (min sso 250))
      let amount := round ((lt*100/c.ltLos10)*c.days*12) 100
      return round (amount*blend) 10000 + round (ipDaily*(10000-blend)) 10000
    else if standard then lt else if useCost then round (cost*949) 1000
    else round (ipDaily*949*954) 1000000
  let threshold := if standard then base+7704800 else if useCost then 0 else ipDaily+4621700
  let outlier := if standard then marginal cost threshold else if useCost then 0 else
                 round (marginal cost threshold * 954) 1000
  let before := base+outlier
  let total := if c.dpp then ip+marginal cost (ip+4621700) else before
  return ⟨route,cost,ip,ipDaily,lt,sso,base,threshold,outlier,before,total⟩

theorem missing_prior_blocks (drg days : Nat) (vent : Bool) : qualifies drg false days vent = false := by rfl
theorem icu_boundary : qualifies 189 true 2 false = false ∧ qualifies 189 true 3 false = true := by decide
theorem rehab_exclusion : qualifies 945 true 3 true = false := by decide
theorem cost_threshold_boundary (n : Nat) : marginal n n = 0 := by simp [marginal,round]

end Rules.LongTermHospital
