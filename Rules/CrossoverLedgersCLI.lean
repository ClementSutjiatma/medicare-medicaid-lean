import Rules.CrossoverLedgers
import Lean.Data.Json
import Std.Time
open Rules.CrossoverLedgers Lean Std.Time

private def num (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents or an integer.") .ok
private def opt (s : String) : Except String (Option Nat) := if s == "unknown" then pure none else some <$> num s
private def day (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected civil date.") .ok
private def ordinal (s : String) : Except String Int := do
  let _ ← day s
  return (← PlainDate.fromSQLDateString s).toDaysSinceUNIXEpoch.toInt
private def seen (s : String) : Except String Rules.SourceTime.AccessDay := do
  let [d,id] := s.splitOn "/" | throw "Supply date/record-identifier."
  if id.isEmpty then throw "Required source record has no identifier."
  return ⟨← day d⟩
private def state : String → Except String (Jurisdiction × String)
  | "ga-qmb-facility-ledger" => pure (.ga,"ga")
  | "me-qmb-listed-providers" => pure (.me,"me")
  | "nm-qmb-office-hospital" => pure (.nm,"nm")
  | "nd-qmb-professional-filing" => pure (.nd,"nd")
  | "wv-qmb-third-party-payment" => pure (.wv,"wv")
  | _ => throw "Unknown crossover method."
private def kind : String → Except String Kind
  | "assigned-physician-B" => pure .office
  | "assigned-inpatient-hospital-A" => pure .hospital
  | "outpatient-hospital-B" => pure .outpatient
  | "nursing-coinsurance-A" => pure .nursing
  | "qmb-only-hospital-A" => pure .qmbHospital
  | "confirmed-unlisted-assignment-required-B" => pure .qualifiedOther
  | "state-DRG-inpatient-A" => pure .drg
  | _ => throw "Unverified claim type."
private def packet (args : List String) : Except String Json := do
  let [id,y,m,d,py,pm,pd,asOf,program,start,finish,mem,rem,cls,verified,service,allowed,paid,ded,coins,
      fee,otherFee,pct,later,filing,eomb,sent,observed] := args | throw "Supply dates and complete verified facts."
  let (st,j) ← state id
  let serviceDate := y++"-"++m++"-"++d
  let eventDate := py++"-"++pm++"-"++pd
  let (es,er) ← if st == .nd then do
    let s ← ordinal sent
    let e ← ordinal eomb
    let r ← ordinal eventDate
    if e < (← ordinal serviceDate) || s < e || r < s || (← seen rem).value < (← day eomb) then
      throw "Original EOMB, provider submission, state receipt or access dates out of sequence."
    pure (some (s-e).toNat,some (r-e).toNat)
    else do
      if eomb != "not-applicable" || sent != "not-applicable" then throw "EOMB-issue and filing dates only apply to the North Dakota route."
      pure (none,none)
  let plus := program == j++"-qmb-plus"
  let c : Claim := ⟨plus || program == j++"-qmb-only",plus,verified == "yes",← day start,← day finish,[← seen mem,← seen cls],
    ← seen rem,← kind service,← num allowed,← num paid,← num ded,← num coins,← opt fee,← opt otherFee,← opt pct,← opt later,
    filing,es,er,← opt observed⟩
  let l ← settle st ⟨← day serviceDate⟩ ⟨← day eventDate⟩ ⟨← day asOf⟩ c
  return Json.mkObj [("status",if l.amount.isSome then "conditional_on_verified_claim" else "additional_evidence_required"),
    ("medicaid_cents",toJson l.amount),("beneficiary_medicare_sharing_cents",0),
    ("source_benchmark_cents",toJson l.benchmark),("alternate_cents",toJson l.alternate),("detail",toJson l.detail),
    ("eomb_to_submission_days",toJson es),("eomb_to_receipt_days",toJson er),
    ("observed_excess_cents",toJson (do let x ← c.observed; let a ← l.amount; pure (x-a) : Option Nat)),
    ("observed_shortfall_cents",toJson (do let x ← c.observed; let a ← l.amount; pure (a-x) : Option Nat))]
private def court (args : List String) : Except String Json := do
  let [_,y,m,d,ey,em,ed,cutoff,record] := args | throw "Supply the court-documented processing failure period and record."
  if (← day (y++"-"++m++"-"++d)) != 20011115 || (← day (ey++"-"++em++"-"++ed)) != 20030821 ||
      (← day cutoff) < 20150105 || record != "first-circuit-14-1557" then throw "Record or dates outside the published decision."
  return Json.mkObj [("status","published_judicial_record"),("missing_remittance_period_from","2001-11-15"),("missing_remittance_period_through","2003-08-21"),
    ("reported_medicare_bad_debt_disallowance_cents",toJson (285908300 : Nat)),("medicaid_crossover_amount_owed",Json.null),
    ("cause_identified",false),("individual_qmb_status",Json.null),("appeal_disposition","affirmed")]
def runCrossoverLedgers (args : List String) : IO Unit := do
  let res := if args.head? == some "me-crossover-failed-remittances-2001-2003" then court args else packet args
  IO.println (match res with | .ok r => r | .error s => Json.mkObj [("status","unresolved"),("reason",toJson s)]).compress
