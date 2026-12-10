import Rules.HomeHealthValue
import Rules.HomeHealthCLI

open Rules.HomeHealthValue

def runHomeHealthValue (args : List String) : IO Unit := do
  let _ :: sy :: sm :: sd :: ey :: em :: ed :: cutoff :: claimCcn :: publicCcn :: psfCcn ::
      status :: publicFactor :: psfFactor :: performance :: payment :: known :: rest := args
    | throw <| IO.userError "Expected agency-factor evidence and a dated home health claim."
  let some asOf := Rules.SourceTime.parseDate cutoff | throw <| IO.userError "Invalid review cutoff."
  let agency : AgencyFactor := ⟨claimCcn,publicCcn,psfCcn,status,publicFactor.toNat?,psfFactor.toNat?,
    performance.toNat?.getD 0,payment.toNat?.getD 0,Rules.SourceTime.parseDate known⟩
  let r ← evaluateHomeHealthOutlierArgs ([sy,sm,sd,ey,em,ed,cutoff] ++ rest)
  let result : Lean.Json := Id.run do
    let some base := r | return Lean.Json.mkObj [("status", "claim_unresolved")]
    let some f := resolveFactor agency asOf | return Lean.Json.mkObj [("status", "agency_factor_unresolved")]
    let some payment := price base agency asOf | return Lean.Json.mkObj [("status", "agency_cap_unresolved")]
    let gross := payment.base + payment.outlier
    return Lean.Json.mkObj [
      ("status", "conditional_on_verified_claim"), ("factor_100000", Lean.toJson f),
      ("pre_adjustment_gross_cents", Lean.toJson payment.before), ("adjusted_base_cents", Lean.toJson payment.base),
      ("adjusted_outlier_cents", Lean.toJson payment.outlier), ("gross_cents", Lean.toJson gross),
      ("value_code_qv_cents", Lean.toJson ((gross : Int) - (payment.before : Int)))]
  IO.println result.compress
