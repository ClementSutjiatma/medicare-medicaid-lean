namespace Rules.HistoricalCost

structure Amounts where
  inpatientDeductible : Nat
  ordinaryInpatientDaily : Option Nat
  reserveDaily : Option Nat
  snfDaily : Option Nat
  partBAnnualDeductible : Nat
  deriving DecidableEq, Repr

/-- Nominal calendar-year parameters in cents. A missing daily rate means the published
tier did not apply. Selection of a particular rate for a bill is a separate decision. -/
def annual : Nat → Option Amounts
  | 1966 => some ⟨4000, (some 1000), none, none, 5000⟩
  | 1967 => some ⟨4000, (some 1000), none, (some 500), 5000⟩
  | 1968 => some ⟨4000, (some 1000), (some 2000), (some 500), 5000⟩
  | 1969 => some ⟨4400, (some 1100), (some 2200), (some 550), 5000⟩
  | 1970 => some ⟨5200, (some 1300), (some 2600), (some 650), 5000⟩
  | 1971 => some ⟨6000, (some 1500), (some 3000), (some 750), 5000⟩
  | 1972 => some ⟨6800, (some 1700), (some 3400), (some 850), 5000⟩
  | 1973 => some ⟨7200, (some 1800), (some 3600), (some 900), 6000⟩
  | 1974 => some ⟨8400, (some 2100), (some 4200), (some 1050), 6000⟩
  | 1975 => some ⟨9200, (some 2300), (some 4600), (some 1150), 6000⟩
  | 1976 => some ⟨10400, (some 2600), (some 5200), (some 1300), 6000⟩
  | 1977 => some ⟨12400, (some 3100), (some 6200), (some 1550), 6000⟩
  | 1978 => some ⟨14400, (some 3600), (some 7200), (some 1800), 6000⟩
  | 1979 => some ⟨16000, (some 4000), (some 8000), (some 2000), 6000⟩
  | 1980 => some ⟨18000, (some 4500), (some 9000), (some 2250), 6000⟩
  | 1981 => some ⟨20400, (some 5100), (some 10200), (some 2550), 6000⟩
  | 1982 => some ⟨26000, (some 6500), (some 13000), (some 3250), 7500⟩
  | 1983 => some ⟨30400, (some 7600), (some 15200), (some 3800), 7500⟩
  | 1984 => some ⟨35600, (some 8900), (some 17800), (some 4450), 7500⟩
  | 1985 => some ⟨40000, (some 10000), (some 20000), (some 5000), 7500⟩
  | 1986 => some ⟨49200, (some 12300), (some 24600), (some 6150), 7500⟩
  | 1987 => some ⟨52000, (some 13000), (some 26000), (some 6500), 7500⟩
  | 1988 => some ⟨54000, (some 13500), (some 27000), (some 6750), 7500⟩
  | 1989 => some ⟨56000, none, none, (some 2550), 7500⟩
  | 1990 => some ⟨59200, (some 14800), (some 29600), (some 7400), 7500⟩
  | 1991 => some ⟨62800, (some 15700), (some 31400), (some 7850), 10000⟩
  | 1992 => some ⟨65200, (some 16300), (some 32600), (some 8150), 10000⟩
  | 1993 => some ⟨67600, (some 16900), (some 33800), (some 8450), 10000⟩
  | 1994 => some ⟨69600, (some 17400), (some 34800), (some 8700), 10000⟩
  | 1995 => some ⟨71600, (some 17900), (some 35800), (some 8950), 10000⟩
  | 1996 => some ⟨73600, (some 18400), (some 36800), (some 9200), 10000⟩
  | 1997 => some ⟨76000, (some 19000), (some 38000), (some 9500), 10000⟩
  | 1998 => some ⟨76400, (some 19100), (some 38200), (some 9550), 10000⟩
  | 1999 => some ⟨76800, (some 19200), (some 38400), (some 9600), 10000⟩
  | 2000 => some ⟨77600, (some 19400), (some 38800), (some 9700), 10000⟩
  | 2001 => some ⟨79200, (some 19800), (some 39600), (some 9900), 10000⟩
  | 2002 => some ⟨81200, (some 20300), (some 40600), (some 10150), 10000⟩
  | 2003 => some ⟨84000, (some 21000), (some 42000), (some 10500), 10000⟩
  | 2004 => some ⟨87600, (some 21900), (some 43800), (some 10950), 10000⟩
  | 2005 => some ⟨91200, (some 22800), (some 45600), (some 11400), 11000⟩
  | 2006 => some ⟨95200, (some 23800), (some 47600), (some 11900), 12400⟩
  | 2007 => some ⟨99200, (some 24800), (some 49600), (some 12400), 13100⟩
  | 2008 => some ⟨102400, (some 25600), (some 51200), (some 12800), 13500⟩
  | 2009 => some ⟨106800, (some 26700), (some 53400), (some 13350), 13500⟩
  | 2010 => some ⟨110000, (some 27500), (some 55000), (some 13750), 15500⟩
  | 2011 => some ⟨113200, (some 28300), (some 56600), (some 14150), 16200⟩
  | 2012 => some ⟨115600, (some 28900), (some 57800), (some 14450), 14000⟩
  | 2013 => some ⟨118400, (some 29600), (some 59200), (some 14800), 14700⟩
  | 2014 => some ⟨121600, (some 30400), (some 60800), (some 15200), 14700⟩
  | 2015 => some ⟨126000, (some 31500), (some 63000), (some 15750), 14700⟩
  | 2016 => some ⟨128800, (some 32200), (some 64400), (some 16100), 16600⟩
  | 2017 => some ⟨131600, (some 32900), (some 65800), (some 16450), 18300⟩
  | 2018 => some ⟨134000, (some 33500), (some 67000), (some 16750), 18300⟩
  | 2019 => some ⟨136400, (some 34100), (some 68200), (some 17050), 18500⟩
  | 2020 => some ⟨140800, (some 35200), (some 70400), (some 17600), 19800⟩
  | 2021 => some ⟨148400, (some 37100), (some 74200), (some 18550), 20300⟩
  | 2022 => some ⟨155600, (some 38900), (some 77800), (some 19450), 23300⟩
  | 2023 => some ⟨160000, (some 40000), (some 80000), (some 20000), 22600⟩
  | 2024 => some ⟨163200, (some 40800), (some 81600), (some 20400), 24000⟩
  | 2025 => some ⟨167600, (some 41900), (some 83800), (some 20950), 25700⟩
  | 2026 => some ⟨173600, (some 43400), (some 86800), (some 21700), 28300⟩
  | 2027 => some ⟨177600, (some 44400), (some 88800), (some 22200), 29200⟩
  | _ => none

structure SNF1989 where
  priorCoveredInYear : Nat
  coveredDays : Nat
  chargeableDays : Nat
  coinsuranceCents : Nat
  daysBeyondAnnualLimit : Nat
  deriving DecidableEq, Repr

/-- A verified contiguous block of otherwise covered 1989 extended-care days for an
ordinary new 1989 SNF admission, with known annual use across all stays. -/
def snf1989 (prior days : Nat) : Option SNF1989 :=
  if prior > 150 || days == 0 then none else
    let covered := min days (150 - prior)
    let chargeable := min covered (8 - prior)
    some ⟨prior, covered, chargeable, 2550 * chargeable, days - covered⟩

/-- Ordinary 1989 acute inpatient hospitalization after the transition exclusions
are independently checked. A transfer chain constitutes one hospitalization. -/
def inpatient1989 (firstSubjectPeriod : Bool) (imposed customary : Nat) : Nat :=
  if firstSubjectPeriod then min 56000 (max imposed customary) else 0

structure Opening1990 where
  regularHospitalDaysUsed : Nat
  skilledNursingDaysUsed : Nat
  lifetimeReserveDaysUsed : Nat
  deriving DecidableEq, Repr

/-- At January 1, 1990 carry only reserve usage incurred before 1989. -/
def opening1990 (reserveUsedBefore1989 : Nat) : Option Opening1990 :=
  if reserveUsedBefore1989 ≤ 60 then some ⟨0, 0, reserveUsedBefore1989⟩ else none

/-- The special prior-hospitalization waiver requires a continuous qualifying SNF
period over New Year. Once a break of 30 consecutive days is reached it ends. -/
def transitionalSNFWaiver (continuing : Bool) (longestBreak : Nat) : Bool :=
  continuing && longestBreak < 30

inductive PriorDeductible where | noneIn1989 | december | other1989 | unknown deriving DecidableEq

/-- Repeal Act §101(b)(1)(D). A negative answer refers only to these transition
exemptions; the ordinary deductible depends on the remaining benefit-period facts. -/
def deductibleWaiver1990 (spellStart : Nat) (continuous : Option Bool) (prior : PriorDeductible) : Option Bool := do
  if spellStart < 19900101 then return true
  if spellStart > 19900131 then return false
  match prior with
  | .december => return true
  | .noneIn1989 => return false
  | .other1989 => if spellStart == 19900101 then continuous else some false
  | .unknown => none

theorem januaryDecemberProtection :
    deductibleWaiver1990 19900131 (some false) .december = some true ∧
    deductibleWaiver1990 19900201 (some false) .december = some false := by decide

theorem ninthAnnualDay : (snf1989 8 1).map (·.coinsuranceCents) = some 0 := by decide
theorem maximumAnnualSNF : (snf1989 0 150).map (·.coinsuranceCents) = some 20400 := by decide
theorem reserveHistoryPreserved : opening1990 38 = some ⟨0,0,38⟩ := by decide
theorem thirtyDayBreak : transitionalSNFWaiver true 29 ∧ ¬ transitionalSNFWaiver true 30 := by decide

end Rules.HistoricalCost
