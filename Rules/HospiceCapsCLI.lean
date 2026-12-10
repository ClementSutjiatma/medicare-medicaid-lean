import Rules.HospiceCaps
import Rules.SourceTime
import Lean.Data.Json

open Rules.HospiceCaps Lean

private def date (s : String) : IO Nat := do
  let some d := Rules.SourceTime.parseDate s | throw <| IO.userError "Expected a civil date."
  return d

private def emit (status : String) (fields : List (String × Json)) : IO Unit :=
  IO.println (Json.mkObj (("status", toJson status)::fields)).compress

private def unknown (message : String) : IO Unit := emit "unresolved" [("reason",toJson message)]

private def frac (f : Fraction) : Json :=
  Json.mkObj [("numerator",toJson f.num), ("denominator",toJson f.den)]

private def money (f : Fraction) : Json :=
  Json.mkObj [("exact_cents", frac f), ("nearest_cents",toJson f.nearest)]

private def supportedRecord (period cutoff : Nat) (start provider scope through record : String)
    (selfFiled : Bool) : IO Bool := do
  if period != 20250930 || start != "2024-10-01" || scope != "yes" ||
      provider.length != 6 || !provider.toList.all Char.isDigit then return false
  let [known, id] := record.splitOn "/" | return false
  let some k := Rules.SourceTime.parseDate known | return false
  let some p := Rules.SourceTime.parseDate through | return false
  return !id.trim.isEmpty && id != "unknown" && (if selfFiled then 20251231 else period) ≤ p &&
    p ≤ k && k ≤ cutoff

private def runPeriod (name : String) (period cutoff : Nat) (args : List String) : IO Unit := do
  let start :: provider :: scope :: paidThrough :: record :: details := args |
    throw <| IO.userError "Expected hospice cap period, provider and dated accounting evidence."
  if !(← supportedRecord period cutoff start provider scope paidThrough record
      (name == "medicare-hospice-cgs-self-cap-fy2025")) then
    return ← unknown "Verify the regular FY 2025 provider period, applicable pathway and the PS&R snapshot available by the cutoff."
  let pre := [("provider",toJson provider), ("paid_through",toJson paidThrough), ("record",toJson record)]
  match name, details with
  | "medicare-hospice-inpatient-cap-fy2025", [total,gip,resp,paid,rhc] =>
    let some [t,g,r,p] := [total,gip,resp,paid].mapM String.toNat? |
      return ← unknown "Supply whole verified inpatient days and Medicare reimbursement cents."
    match inpatient t g r p rhc.toNat? with
    | .error e => unknown e
    | .ok l => emit "conditional_inpatient_cap" (pre ++ [("total_days", toJson t),
        ("gip_days",toJson g), ("respite_days",toJson r), ("allowable_days",frac ⟨t,5⟩),
        ("excess_days",frac ⟨l.excessFifths,5⟩), ("allowed",money l.allowableCents), ("refund",money l.refundCents)])
  | "medicare-hospice-cgs-self-cap-fy2025", [mac,method,count,net,demo] =>
    if mac != "CGS" then return ← unknown "The selected self-determination worksheet requires verified CGS jurisdiction."
    if !["proportional","legacy-streamlined"].contains method then return ← unknown "Verify the provider's established counting method."
    let some [c,n,d] := [count,net,demo].mapM String.toNat? |
      return ← unknown "Supply the reported four-decimal beneficiary count, net reimbursement and demo reduction."
    let l := aggregate c n d
    emit "conditional_cgs_self_determination" (pre ++ [("count_method",toJson method),("count_10000",toJson c),
      ("rate_cents",toJson fy25CapCents),("allowable",money l.allowedCents),("payments_cents",toJson l.paymentsCents),
      ("positive_excess",money l.excessCents),
      ("worksheet_K26_negative_display_magnitude_dollars",toJson (Fraction.mk l.excessCents.num (100 * l.excessCents.den)).nearest)])
  | "medicare-hospice-beneficiary-share-fy2025", [method,hospices,election,prior,providerDays,allDays] =>
    if !["proportional","legacy-streamlined"].contains method || !["single","multiple"].contains hospices then
      return ← unknown "Verify the counting method and the participating hospices."
    if method == "legacy-streamlined" && hospices == "single" &&
        (!["yes","no"].contains election || !["yes","no"].contains prior) then
      return ← unknown "The legacy single-hospice branch requires election and prior counting history."
    let some [p,t] := [providerDays,allDays].mapM String.toNat? | return ← unknown "Verify covered hospice days."
    match patientShare (if method == "proportional" then .proportional else .legacyStreamlined)
        (hospices == "multiple") (election == "yes") (prior == "yes") p t with
    | .error e => unknown e
    | .ok f => emit "conditional_beneficiary_share" (pre ++ [("count_method",toJson method),("share",frac f)])
  | _, _ => throw <| IO.userError "Unexpected hospice cap method or inputs."

def runHospiceCaps (args : List String) : IO Unit := do
  match args with
  | ["medicare-hospice-cap-example-2018", y,m,d,ey,em,ed,cutoff,basis] =>
    if basis != "published-versus-ordinary" || (← date (String.intercalate "-" [y,m,d])) != 20180930 ||
        (← date (String.intercalate "-" [ey,em,ed])) != 20181217 || (← date cutoff) < 20181217 then
      return ← unknown "This witness compares the FY 2018 year end with the December 17, 2018 effective example."
    let manual := wageCents 19278 0 14968
    let ordinary := wageCents 13246 6032 14968
    emit "published_example_sensitivity" [("published_rate_cents",toJson manual),("ordinary_rate_cents",toJson ordinary),
      ("published_refund_cents",toJson (reddingRefund manual)), ("conditional_refund_cents",toJson (reddingRefund ordinary))]
  | name :: y :: m :: d :: cutoff :: tail =>
    runPeriod name (← date (String.intercalate "-" [y,m,d])) (← date cutoff) tail
  | _ => throw <| IO.userError "Expected a registered hospice cap review."
