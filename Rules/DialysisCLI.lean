import Rules.Dialysis
open Rules.Dialysis

private def number (raw : String) : IO Nat :=
  match raw.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative whole number."

private def optionalNat (raw : String) : IO (Option Nat) := do
  if raw == "unknown" then return none
  return some (← number raw)

private def coverage : String → IO Eligibility
  | "standard" => pure .standard | "exception" => pure .exception | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use standard, exception or unknown."

private def period : String → IO Onset
  | "maintenance" => pure .maintenance | "first120" => pure .first120 | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use maintenance, first120 or unknown."

private def comorbidity : String → IO Condition
  | "none" => pure .none | "gi-bleed" => pure .giBleed | "pericarditis" => pure .pericarditis
  | "myelodysplasia" => pure .myelodysplasia | "sickle-cell" => pure .sickleCell | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unrecognized qualified comorbidity category."

private def lowVolume : String → IO Volume
  | "ordinary" => pure .ordinary | "under3000" => pure .under3000
  | "3000-3999" => pure .from3000 | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use ordinary, under3000, 3000-3999 or unknown."

private def rural : String → IO Area
  | "urban" => pure .urban | "rural" => pure .rural | "rural-phaseout" => pure .ruralPhaseOut
  | "unknown" => pure .unknown | _ => throw <| IO.userError "Unrecognized rural status."

private def dollars (value places : Nat) : String :=
  let den := 10^places
  let remainder := toString (value % den)
  let zeros := String.mk (List.replicate (places - remainder.length) '0')
  s!"${value/den}.{zeros}{remainder}"

def runDialysis (args : List String) : IO Unit := do
  match args with
  | ["medicare-esrd-pps-2025", y,m,d,e,w,a,b,bmi,o,c,v,r] =>
    match treatment (← number y) (← number m) (← number d) (← coverage e) (← optionalNat w)
        (← optionalNat a) (← optionalNat b) (← optionalNat bmi) (← period o) (← comorbidity c)
        (← lowVolume v) (← rural r) with
    | some p =>
      IO.println s!"Wage-adjusted base {dollars p.wageAdjustedBaseCents 2}. Case/facility-adjusted base {dollars p.adjustedBaseDollar10000 4}. Allowance with post-TDAPA {dollars p.allowanceDollar10000 4}. Before cash rounding, beneficiary coinsurance {dollars (2*p.beneficiaryShare) 5}, network {dollars (2*p.networkShare) 5}, Medicare to facility {dollars (2*p.providerMedicareShare) 5} before sequestration."
    | none => IO.println "Unresolved ESRD payment. Verify the treatment scope, service date, wage index, patient and facility adjustments."
  | ["medicare-esrd-post-tdapa-comparison", y,m,d,factor] =>
    match comparePostTdapa (← number y) (← number m) (← number d) (← optionalNat factor) with
    | some c =>
      IO.println s!"Same Q1–Q3 treatment. Before patient case mix the original $0.4601 and corrected $0.4684 differ by $0.0083. With supplied case mix, original {dollars c.originalDollar100m 8}, corrected {dollars c.correctedDollar100m 8}, difference {dollars c.differenceDollar100m 8} before cash rounding."
    | none => IO.println "Unresolved comparison. Supply a Q1–Q3 2025 treatment date and positive verified case-mix factor."
  | _ => throw <| IO.userError "Unexpected ESRD treatment inputs."
