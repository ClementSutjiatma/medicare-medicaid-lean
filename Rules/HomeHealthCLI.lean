import Rules.HomeHealth
import Lean.Data.Json

open Rules.HomeHealth

private def whole (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative whole number."

private def optionalWhole (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  return some (← whole s)

private def counts (raw : String) : IO (Option Visits) := do
  if raw == "unknown" then return none
  match raw.splitOn "/" with
  | [a,m,o,p,n,s] => return some ⟨← whole a, ← whole m, ← whole o, ← whole p, ← whole n, ← whole s⟩
  | _ => throw <| IO.userError "Expected six counts in aide/mss/ot/pt/sn/slp order."

private def quality : String → IO Quality
  | "met" => pure .met | "missed" => pure .missed | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Expected met, missed or unknown for HHA quality reporting."

private def firstVisit : String → IO FirstVisit
  | "initial-sn" => pure .sn | "initial-ot" => pure .ot | "initial-pt" => pure .pt
  | "initial-slp" => pure .slp | "subsequent" => pure .subsequent | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unexpected initial visit classification."

private def periodClass : String → IO PeriodClass
  | "standard" => pure .standard | "transfer" => pure .transfer
  | "same-hha-readmit" => pure .sameHhaReadmit | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unexpected partial period classification."

private def visitLine (s : String) : IO OutlierVisit := do
  let [day, kind, quantity] := s.splitOn "/" | throw <| IO.userError "Expected a date/discipline/units visit."
  let some date := Rules.SourceTime.parseDate day | throw <| IO.userError "Invalid visit date."
  let d ← match kind with
    | "aide" => pure Discipline.aide | "mss" => pure .mss | "ot" => pure .ot
    | "pt" => pure .pt | "sn" => pure .sn | "slp" => pure .slp
    | _ => throw <| IO.userError "Unexpected home-health visit discipline."
  return ⟨date, d, ← whole quantity⟩

private def recordDate (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  let [day, id] := s.splitOn "/" | throw <| IO.userError "Expected evidence date/record-id."
  if id.trim.isEmpty || id == "unknown" then throw <| IO.userError "A record identifier is required."
  let some date := Rules.SourceTime.parseDate day | throw <| IO.userError "Invalid evidence date."
  return some date

def evaluateHomeHealthOutlierArgs (args : List String) : IO (Option OutlierPayment) := do
  let [sy,sm,sd,ey,em,ed,cutoff,elig,q,wt,t,w,visitList,f,p,days,claim,agency,paid,outliers] := args
    | throw <| IO.userError "Unexpected home health outlier arguments."
  let some asOf := Rules.SourceTime.parseDate cutoff | throw <| IO.userError "Invalid review cutoff."
  unless ["verified","exception","unknown"].contains elig do
    throw <| IO.userError "Expected verified, exception or unknown for the home health facts."
  let lines ← if visitList == "unknown" then pure [] else (visitList.splitOn ",").mapM visitLine
  let agencyDate ← recordDate agency
  let paidAmount ← optionalWhole paid
  let outlierAmount ← optionalWhole outliers
  let prior : Option AgencyTotals := do
    return ⟨← agencyDate, ← paidAmount, ← outlierAmount⟩
  let result := priceOutlier (← whole sy) (← whole sm) (← whole sd) (← whole ey) (← whole em)
    (← whole ed) asOf (← recordDate claim) (elig == "verified") (← quality q) (← optionalWhole wt)
    (← optionalWhole t) (← optionalWhole w) lines (← firstVisit f) (← periodClass p)
    (← optionalWhole days) prior
  return result

private def outlierOutput (args : List String) : IO Unit := do
  match ← evaluateHomeHealthOutlierArgs args with
  | none => IO.println <| Lean.Json.compress <| Lean.Json.mkObj [("status", "unresolved")]
  | some r =>
    let branch := match r.base.branch with | .full => "pdgm" | .shortened => "partial-period" | .lupa => "lupa"
    let status := if r.payableOutlier.isSome then "conditional_on_verified_claim" else "agency_cap_unresolved"
    IO.println <| Lean.Json.compress <| Lean.Json.mkObj [
      ("status", Lean.toJson status), ("branch", Lean.toJson branch), ("base_cents", Lean.toJson r.base.grossCents),
      ("eligible_period_for_outlier", Lean.toJson (r.base.branch != .lupa)),
      ("submitted_units", Lean.toJson r.submittedUnits), ("included_units", Lean.toJson r.includedUnits),
      ("imputed_cost_cents", Lean.toJson r.imputedCost), ("fixed_loss_cents", Lean.toJson r.fixedLoss),
      ("threshold_cents", Lean.toJson r.threshold), ("calculated_outlier_cents", Lean.toJson r.calculatedOutlier),
      ("payable_outlier_cents", Lean.toJson r.payableOutlier),
      ("gross_cents", Lean.toJson (r.payableOutlier.map (r.base.grossCents + ·)))]

def runHomeHealth (args : List String) : IO Unit := do
  match args with
  | "medicare-home-health-outlier-2025" :: rest => outlierOutput rest
  | ["medicare-home-health-pdgm-2025", sy,sm,sd,ey,em,ed,elig,q,wt,t,w,v,f,p,days] =>
    unless ["standard","exception","unknown"].contains elig do
      throw <| IO.userError "Expected standard, exception or unknown for coverage and payment scope."
    match price (← whole sy) (← whole sm) (← whole sd) (← whole ey) (← whole em) (← whole ed)
        (elig == "standard") (← quality q) (← optionalWhole wt) (← optionalWhole t)
        (← optionalWhole w) (← counts v) (← firstVisit f) (← periodClass p) (← optionalWhole days) with
    | none => IO.println "Unresolved home health payment. Verify the claim scope, period, quality reporting, case classification, locality and visits."
    | some payment =>
      let branch := match payment.branch with
        | .full => "30-day PDGM" | .shortened => "Partial-period PDGM" | .lupa => "LUPA per-visit"
      IO.println s!"{branch} gross HHA payment = {payment.grossCents} cents before sequestration. Included initial-visit premium = {payment.firstVisitPremiumCents} cents. Covered visit beneficiary cost sharing = 0 cents."
  | _ => throw <| IO.userError "Unexpected home health method or inputs."
