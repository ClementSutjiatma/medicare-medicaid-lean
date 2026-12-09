namespace Rules.SnfPDPM

/-- FY 2025 CMS SNF Pricer component amounts in cents, indexed by HIPPS group letter.
    Each array follows the published A-through-last-group order for its component. -/
structure RateTable where
  urban : Array Nat
  urbanReduced : Array Nat
  rural : Array Nat
  ruralReduced : Array Nat

def ptRates : RateTable := ⟨
  #[10621, 11793, 13039, 13258, 9816, 11134, 11574, 8058, 7838, 9816, 10548, 7545, 8790, 10255, 10768, 7472],
  #[10417, 11566, 12788, 13003, 9627, 10920, 11351, 7902, 7687, 9627, 10345, 7400, 8621, 10058, 10560, 7328],
  #[12108, 13444, 14863, 15114, 11189, 12692, 13193, 9185, 8935, 11189, 12024, 8601, 10020, 11690, 12275, 8517],
  #[11874, 13184, 14576, 14822, 10973, 12447, 12939, 9008, 8762, 10973, 11792, 8435, 9827, 11465, 12038, 8353]⟩

def otRates : RateTable := ⟨
  #[9613, 10500, 10909, 9886, 9068, 10295, 10568, 7432, 7636, 9341, 9954, 7159, 8386, 9682, 10022, 7023],
  #[9429, 10298, 10699, 9696, 8894, 10097, 10365, 7289, 7489, 9161, 9763, 7021, 8225, 9496, 9830, 6888],
  #[10813, 11810, 12270, 11120, 10200, 11580, 11887, 8359, 8589, 10507, 11197, 8052, 9433, 10890, 11273, 7899],
  #[10606, 11584, 12035, 10907, 10004, 11358, 11659, 8199, 8425, 10305, 10982, 7898, 9252, 10681, 11057, 7748]⟩

def slpRates : RateTable := ⟨
  #[1750, 4704, 6892, 3774, 6044, 7713, 5279, 7385, 9135, 7740, 9573, 10885],
  #[1716, 4613, 6759, 3701, 5927, 7563, 5176, 7241, 8958, 7590, 9387, 10674],
  #[2205, 5927, 8684, 4755, 7616, 9718, 6651, 9304, 11510, 9752, 12061, 13715],
  #[2163, 5812, 8515, 4663, 7468, 9529, 6521, 9123, 11286, 9563, 11827, 13448]⟩

def nursingRates : RateTable := ⟨
  #[49029, 37027, 35367, 28983, 24004, 27068, 22472, 25153, 20940, 20812, 17237, 22599, 19535, 18769, 13151, 16215, 11364, 12513, 12002, 18897, 17748, 14683, 8555, 13662, 7916],
  #[48088, 36317, 34689, 28427, 23543, 26549, 22040, 24670, 20538, 20412, 16906, 22166, 19160, 18409, 12899, 15904, 11145, 12273, 11772, 18534, 17407, 14401, 8390, 13400, 7764],
  #[46844, 35377, 33791, 27692, 22934, 25862, 21470, 24032, 20006, 19884, 16469, 21592, 18664, 17933, 12565, 15493, 10857, 11955, 11467, 18055, 16957, 14029, 8173, 13053, 7563],
  #[45942, 34696, 33140, 27158, 22492, 25364, 21057, 23569, 19621, 19501, 16151, 21176, 18305, 17587, 12323, 15194, 10648, 11725, 11246, 17707, 16630, 13759, 8016, 12801, 7418]⟩

def nursingB20Rates : RateTable := ⟨
  #[57854, 43692, 41733, 34200, 28325, 31940, 26517, 29681, 24709, 24558, 20340, 26667, 23051, 22147, 15518, 19134, 13410, 14765, 14162, 22298, 20943, 17326, 10095, 16121, 9341],
  #[56744, 42854, 40933, 33544, 27781, 31328, 26007, 29111, 24235, 24086, 19949, 26156, 22609, 21723, 15221, 18767, 13151, 14482, 13891, 21870, 20540, 16993, 9900, 15812, 9162],
  #[55276, 41745, 39873, 32677, 27062, 30517, 25335, 28358, 23607, 23463, 19433, 25479, 22024, 21161, 14827, 18282, 12811, 14107, 13531, 21305, 20009, 16554, 9644, 15403, 8924],
  #[54212, 40941, 39105, 32046, 26541, 29930, 24847, 27811, 23153, 23011, 19058, 24988, 21600, 20753, 14541, 17929, 12565, 13836, 13270, 20894, 19623, 16236, 9459, 15105, 8753]⟩

def ntaRates : RateTable := ⟨
  #[29477, 23023, 16761, 12138, 8766, 6550],
  #[28911, 22581, 16440, 11904, 8598, 6425],
  #[28161, 21995, 16013, 11596, 8375, 6258],
  #[27623, 21575, 15707, 11374, 8215, 6138]⟩

def RateTable.getGroup (t : RateTable) (rural reduced : Bool) (letter : Char) : Option Nat := do
  guard (letter ≥ 'A')
  let rows := if rural then (if reduced then t.ruralReduced else t.rural)
    else (if reduced then t.urbanReduced else t.urban)
  rows[letter.toNat - 'A'.toNat]?

structure Components where
  ptCents : Nat
  otCents : Nat
  slpCents : Nat
  nursingCents : Nat
  ntaCents : Nat
  nonCaseMixCents : Nat
  paidNta : Char
  deriving Repr, DecidableEq

/-- The claim-code remapping in Pub. 100-04 Ch. 6, Rev. 4409. The NTA
    character supplied on the claim is the one before the B20 adjustment. -/
def b20Nta (group : Char) : Char :=
  match group with
  | 'A' | 'B' | 'C' | 'D' => 'A'
  | 'E' => 'B'
  | 'F' => 'C'
  | other => other

def componentRates (hipps : String) (rural reduced b20 : Bool) : Option Components := do
  let code := if hipps == "ZZZZZ" then "PAYF1" else hipps
  let [therapies, speech, nurse, ancillary, assessment] := code.toList | none
  guard (assessment == '0' || assessment == '1')
  let nta := if b20 then b20Nta ancillary else ancillary
  let nursing := if b20 then nursingB20Rates else nursingRates
  let ncm := if rural then (if reduced then 11422 else 11646)
    else (if reduced then 11215 else 11434)
  return ⟨← ptRates.getGroup rural reduced therapies, ← otRates.getGroup rural reduced therapies,
    ← slpRates.getGroup rural reduced speech, ← nursing.getGroup rural reduced nurse,
    ← ntaRates.getGroup rural reduced nta, ncm, nta⟩

/-- Table 15, 100 = one unit. The supported Medicare stay uses days 1–100. -/
def therapyPercent (day : Nat) : Nat :=
  if day ≤ 20 then 100 else 98 - 2 * ((day - 21) / 7)

def ntaPercent (day : Nat) : Nat := if day ≤ 3 then 300 else 100

def rounded (value divisor : Nat) : Nat := (value + divisor / 2) / divisor

structure Line where
  days : Nat
  ptOtUnits100 : Nat
  ntaUnits100 : Nat
  therapyCents : Nat
  ancillaryCents : Nat
  otherCents : Nat
  preWageCents : Nat
  wageAdjustedCents : Nat
  prospectiveCents : Nat
  deriving Repr, DecidableEq

/-- Price one revenue-code 0022 segment. CMS adds the PT/OT utilization across its days,
    then rounds once per portion. Labor (72%) and nonlabor (28%) each round to cents.
    Apply the provider's 11-decimal VBP multiplier after geographic adjustment. -/
def price (rates : Components) (prior days wage10000 vbp100B : Nat) : Except String Line := do
  if days == 0 || days > 99 || prior > 999 then throw "Days do not fit a supported SNF revenue line."
  if wage10000 == 0 || wage10000 > 999999 || vbp100B == 0 || vbp100B > 999999999999 then
    throw "A positive, supported facility wage index and VBP multiplier are required."
  let paidDays := min days (100 - prior)
  let (therapyUnits, ntaUnits) := (List.range paidDays).foldl (fun (acc : Nat × Nat) i =>
    let day := prior + i + 1
    (acc.1 + therapyPercent day, acc.2 + ntaPercent day)) (0, 0)
  let therapy := rounded ((rates.ptCents + rates.otCents) * therapyUnits) 100
  let ancillary := rounded (rates.ntaCents * ntaUnits) 100
  let other := (rates.slpCents + rates.nursingCents + rates.nonCaseMixCents) * paidDays
  let base := therapy + ancillary + other
  let wageAdjusted := rounded (rounded (base * 72) 100 * wage10000) 10000 + rounded (base * 28) 100
  return ⟨paidDays, therapyUnits, ntaUnits, therapy, ancillary, other, base, wageAdjusted,
    rounded (wageAdjusted * vbp100B) 100000000000⟩

theorem daily_factor_boundaries :
    ntaPercent 3 = 300 ∧ ntaPercent 4 = 100 ∧ therapyPercent 20 = 100 ∧
    therapyPercent 21 = 98 ∧ therapyPercent 98 = 76 := by decide +kernel

theorem b20_group_cases :
    b20Nta 'D' = 'A' ∧ b20Nta 'E' = 'B' ∧ b20Nta 'F' = 'C' := by decide +kernel

theorem urban_day_three_witness :
    (do let r ← componentRates "AAAD1" false false false
        let line ← (price r 2 1 8025 100000000000).toOption
        pure line.prospectiveCents) = some 101959 := by decide +kernel

/-- Controlled rural Missouri comparison, with all other facility and service facts held fixed. -/
theorem missouri_wage_correction_witness :
    (do let r ← componentRates "AAAD1" true false false
        let old ← (price r 2 1 7887 100000000000).toOption
        let corrected ← (price r 2 1 7941 100000000000).toOption
        pure (old.prospectiveCents, corrected.prospectiveCents)) = some (100390, 100851) := by decide +kernel

end Rules.SnfPDPM
