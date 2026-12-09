import Rules.HospitalPricing
import Lean.Data.Json

open Lean (Json toJson)

open Rules.HospitalPricing

private def hospitalNat (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative whole-number input."

private def tableFlag : String → IO Bool
  | "yes" => pure true
  | "no" => pure false
  | _ => throw <| IO.userError "Expected a yes/no indicator from the CMS table."

private def hospitalUpdate : String → IO Update
  | "quality-ehr" => pure .qualityEhr
  | "quality-only" => pure .qualityOnly
  | "ehr-only" => pure .ehrOnly
  | "neither" => pure .neither
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unknown hospital reporting classification."

private def hospitalDisposition : String → IO Disposition
  | "ordinary" => pure .ordinary
  | "acute" => pure .acute
  | "postacute" => pure .postacute
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unknown disposition classification."

/-- The source-row wrapper is scripts/hospital_pricing.py. Direct calls are
conditional on the supplied weight, wage, stay and source classification. -/
def runHospitalPricing (args : List String) : IO Unit := do
  match args with
  | ["medicare-ipps-table-pricing-fy2025", drg, weight, wage, exceptionWage, geometricLos,
     postacute, special, update, disposition, days, confirmed] =>
    if !(["yes", "no", "unknown"].contains confirmed) then
      throw <| IO.userError "Expected yes, no or unknown for standard_case."
    let c : Case := ⟨← hospitalNat drg, ← hospitalNat weight, ← hospitalNat wage,
      ← hospitalNat exceptionWage, ← hospitalNat geometricLos, ← tableFlag postacute,
      ← tableFlag special, ← hospitalUpdate update, ← hospitalDisposition disposition,
      ← hospitalNat days, confirmed == "yes"⟩
    match calculate c with
    | none => IO.println <| (Json.mkObj [("status", "unresolved")]).compress
    | some r =>
      IO.println <| (Json.mkObj [
        ("status", "calculated"), ("basis", "conditional on table inputs and documented claim facts"),
        ("unit", "one hundred-millionth of one US cent"), ("full_discharge_base", toJson r.fullDischargeBase),
        ("transfer_fraction_numerator", toJson r.dispositionFraction.numerator),
        ("transfer_fraction_denominator", toJson r.dispositionFraction.denominator),
        ("operating_base_numerator", toJson r.ordinaryOperatingNumerator),
        ("transition_addition_numerator", toJson r.transitionAdditionNumerator),
        ("combined_operating_numerator", toJson r.combinedOperatingNumerator),
        ("denominator", toJson r.denominator)]).compress
  | _ => throw <| IO.userError "Expected hospital table inputs and reviewed discharge facts."
