namespace Rules.InpatientPsychiatry

/-- Nonnegative integer arithmetic, nearest with ties up, as in the FY 2025 IPF Pricer. -/
def round (value unit : Nat) := (2 * value + unit) / (2 * unit)

def age100 (age : Nat) : Nat :=
  if age < 45 then 100 else if age < 55 then 102 else if age < 60 then 105 else
  if age < 65 then 106 else if age < 70 then 109 else if age < 80 then 111 else 113

def drg100 (drg fallback : Nat) : Nat :=
  match drg with
  | 56 | 947 | 918 => 112 | 57 => 111 | 948 => 109 | 876 => 129 | 880 | 884 => 108
  | 881 => 106 | 882 => 102 | 883 => 117 | 885 | 887 | 896 => 100 | 886 => 107
  | 894 => 86 | 895 => 90 | 897 => 95 | 917 => 119 | _ => fallback

def categoryFactor : Nat → Option Nat
  | 1 | 12 => some 104 | 3 | 9 | 14 => some 109 | 4 => some 106 | 5 => some 108
  | 6 => some 144 | 7 | 16 => some 105 | 8 => some 117 | 17 => some 116 | 13 => some 112
  | 15 | 18 => some 107 | _ => none

/-- Deduplicate in first-seen claim
    order before each four-decimal rounding as specified in the CMS calculation. -/
def comorb10000 (groups : List Nat) : Option Nat := do
  let mut factor := 10000
  for g in groups.eraseDups do
    let f ← categoryFactor g
    factor := round (factor * f) 100
  return factor

def day100 (day : Nat) (ed sameHospitalTransfer : Bool) : Nat :=
  match day with
  | 1 => if ed && !sameHospitalTransfer then 154 else 128
  | 2 => 120 | 3 => 115 | 4 => 112 | 5 => 108 | 6 => 106
  | 7 => 103 | 8 => 102 | 9 => 101 | _ => 100

def stayCents (perDiem prior days : Nat) (ed transfer : Bool) :=
  let first := min days (9 - prior)
  (List.range first).foldl (fun s i => s + round (perDiem * day100 (prior+i+1) ed transfer) 100)
    ((days-first)*perDiem)

structure Facts where
  days : Nat
  prior : Nat
  age : Nat
  drg : Nat
  fallback100 : Nat
  groups : List Nat
  ed : Bool
  transferD : Bool
  full : Bool
  ect : Nat
  wage10000 : Nat
  cola1000 : Nat
  rural1000 : Nat
  teaching100 : Nat
  ccr1000 : Nat
  charges : Nat
  deriving Repr

structure Amount where
  age : Nat
  drg : Nat
  comorb : Nat
  wageBase : Nat
  perDiem : Nat
  federal : Nat
  teaching : Nat
  ect : Nat
  threshold : Nat
  cost : Nat
  outlier : Nat
  total : Nat
  deriving Repr, DecidableEq

/-- The two portions round separately to five decimal dollars (thousandths of cents). -/
private def geographicMilliCents (rate wage10000 cola1000 : Nat) :=
  round (rate * 788 * wage10000) 10000 + round (rate * 212 * cola1000) 1000

def price (f : Facts) : Except String Amount := do
  if f.days == 0 || f.days > 99999 || f.prior > 999 || f.age == 0 || f.age > 125 ||
      f.drg == 0 || f.drg > 999 || f.ect > 999 || f.groups.length > 49 then
    throw "Verify discharge, age at admission, covered day count, grouped DRG and ECT units."
  if f.wage10000 == 0 || f.wage10000 > 999999 || f.cola1000 < 1000 || f.cola1000 > 1250 ||
      ![1000,1113,1170].contains f.rural1000 || f.teaching100 < 100 || f.teaching100 > 999 ||
      f.ccr1000 == 0 || f.ccr1000 > 9999 || ![100,102,108].contains f.fallback100 then
    throw "Verify dated facility factors, the CCR basis and any code-first factor."
  let some comorb := comorb10000 f.groups | throw "Unrecognized payable comorbidity category."
  let a := age100 f.age
  let d := drg100 f.drg f.fallback100
  let base := if f.full then 87653 else 85948
  let wage := round (geographicMilliCents base f.wage10000 f.cola1000) 1000
  let basis := wage * a * d * comorb * f.rural1000
  let denom := 100 * 100 * 10000 * 1000
  let per := round basis denom
  let teachingPer := round (basis * f.teaching100) (denom * 100)
  let fed := stayCents per f.prior f.days f.ed f.transferD
  let teach := stayCents (teachingPer-per) f.prior f.days f.ed f.transferD
  let ectRate := if f.full then 66152 else 64865
  let ect := f.ect * round (ectRate * (788 * f.wage10000 + 212 * f.cola1000 * 10)) 10000000
  let threshMilli := geographicMilliCents 3811000 f.wage10000 f.cola1000
  let threshold := round (threshMilli * f.rural1000 * f.teaching100) (1000*1000*100) + fed + teach + ect
  let cost := round (f.charges * f.ccr1000) 1000
  let excessPer := round (cost - threshold) f.days
  let first := min f.days (9 - f.prior)
  let outlier := round (excessPer * first * 80) 100 + round (excessPer * (f.days-first) * 60) 100
  return ⟨a,d,comorb,wage,teachingPer,fed,teach,ect,threshold,cost,outlier,fed+teach+ect+outlier⟩

theorem day_one_ed_only : day100 1 true false = 154 ∧ day100 1 true true = 128 ∧
    day100 2 true false = 120 ∧ day100 10 true false = 100 := by decide

theorem admission_age_boundaries : age100 44 = 100 ∧ age100 45 = 102 ∧ age100 60 = 106 ∧
    age100 80 = 113 := by decide

theorem duplicate_condition_once : comorb10000 [15,15,4] = some 11342 := by decide

theorem urban_case_witness :
    ((price ⟨4,0,60,885,100,[],true,false,true,0,8025,1000,1000,100,208,200000⟩).toOption.map (·.total)) =
    some 393050 := by decide +kernel

end Rules.InpatientPsychiatry
