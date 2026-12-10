import Lean.Data.Json
import Rules.DSHModernization

open Lean Rules.SourceTime Rules.DSHModernization

private def iso (s : String) := (parseDate s).elim (Except.error "Expected a valid calendar date.") Except.ok
private def d3 (y m d : String) := iso (y ++ "-" ++ m ++ "-" ++ d)
private def nat (s : String) := s.toNat?.elim (Except.error "Expected nonnegative cents.") Except.ok
private def optionalDate (s : String) : Except String (Option Nat) := if s == "unknown" then pure none else some <$> iso s
private def source (s : String) : Except String Nat := do
  let [day,id] := s.splitOn "/" | throw "Supply the source access date and identifier."
  if id.isEmpty then throw "Missing evidence identifier."
  iso day

private def pools (s : String) : Except String (List Pool) := do
  if s == "verified-empty" then return []
  let mut xs := []
  let mut keys := []
  for item in s.splitOn "," do
    let [id,kind,cost,m,t] := item.splitOn "@" | throw "Supply nonoverlapping cost, Medicaid and applicable payer receipt pools."
    if id.isEmpty || keys.contains id then throw "Pool identifiers must be nonempty and distinct."
    keys := id :: keys
    let k ← match kind with
      | "medicare" => pure Secondary.medicare
      | "liability" | "self-insured-liability" => pure .liability
      | "no-fault" => pure .noFault
      | "workers-comp" => pure .workersComp
      | "group-health-only" => pure .groupHealthOnly
      | "medicaid-not-payer" => pure .medicaidNotPayer
      | _ => throw "Unknown, overlapping or ambiguous payer classification."
    xs := ⟨k,← nat cost,← nat m,← nat t⟩ :: xs
  return xs

private def result (l : Limit) :=
  [("base_signed_cents",toJson l.base),("eligible_secondary_cost_cents",toJson l.secondaryCosts),
   ("eligible_secondary_payments_cents",toJson l.secondaryReceipts),
   ("included_aggregate_secondary_shortfall_cents",toJson l.included),("selected_raw_cents",toJson l.raw),
   ("nonnegative_limit_cents",toJson l.cap),("remaining_hospital_limit_cents",toJson l.room),("excess_over_limit_cents",toJson l.excess)]

private def hospital (prior : Bool) (args : List String) : Except String Json := do
  let sy::sm::sd::ey::em::ed::rest := args | throw "Supply rate year dates."
  let first ← d3 sy sm sd
  let last ← d3 ey em ed
  let (action,tail) ← if prior then do
    let y::m::d::remaining := rest | throw "Supply the dated state action."
    pure (some (← d3 y m d),remaining)
    else pure (none,rest)
  let cutoff::ccn::mode::verified::evidence::pc::pm::pt::uc::up::u1011::paid::parts::extra := tail
    | throw "Supply the hospital, source and ledger components."
  if ccn.length != 6 || !ccn.toList.all Char.isDigit || !["estimate","actual"].contains mode then throw "Verify the cost-report CCN and evidence basis."
  let cutoff ← iso cutoff
  let seen ← source evidence
  let ledger := Ledger.mk (← nat pc) (← nat pm) (← nat pt) (← nat uc) (← nat up) (← nat u1011) (← nat paid) (← pools parts)
  let l ← assess ⟨first⟩ ⟨last⟩ ⟨cutoff⟩ seen (mode == "estimate") prior (verified == "yes") ledger
  if !prior then
    if !extra.isEmpty then throw "Unexpected extra inputs."
    return Json.mkObj ([("status",toJson (if mode == "estimate" then "conditional_full_year_estimate" else "conditional_completed_year_limit")),
      ("ccn",toJson ccn),("annual_percentile_test_required",toJson false)] ++ result l)
  let [record,elect,verifiedAllotment,allot,spent,requested,matchAmt,route,submitted,deadline,approved] := extra
    | throw "Supply the option's jurisdictional funding, authority and reporting evidence."
  let when := action.getD 0
  if !["existing-approved","retroactive-modification"].contains route || seen < when then throw "Verify the authority route and ledger through the state action."
  let f := OptionFacts.mk when (← source record) (← nat allot) (← nat spent) (← nat requested) (← nat matchAmt)
    (route == "existing-approved") (route == "retroactive-modification") (← optionalDate submitted) (← optionalDate deadline)
    (← optionalDate approved) (elect == "yes") (verifiedAllotment == "yes")
  let x ← priorIncrease ⟨first⟩ ⟨last⟩ ⟨cutoff⟩ l f
  return Json.mkObj ([("status",toJson "conditional_prior_year_increase_review"),("ccn",toJson ccn),
    ("unspent_federal_allotment_cents",toJson x.unspentFederal),("fits_hospital_limit",toJson x.fitsHospital),
    ("fits_federal_allotment",toJson x.fitsFederal),("permissible_requested_increase_cents",toJson x.authorizedIncrease),
    ("corresponding_federal_charge_cents",toJson x.federalUse),
    ("annual_report_or_amendment_required_if_paid",toJson (decide (x.authorizedIncrease > 0))),("actual_payment_cents",Json.null)] ++ result l)

private def protect (args : List String) : Except String Json := do
  let [y,m,d,ay,am,ad,cutoff,paid,year,consistent,record] := args | throw "Supply the dated review of an actual prior payment."
  let start ← d3 y m d
  let action ← d3 ay am ad
  let observed ← source record
  if action < 20260203 || action < start || observed < action || observed > (← iso cutoff) then throw "Verify the timing of the state recoupment review."
  let some _ := priorProtection ⟨start⟩ (paid == "yes") (year == "yes") (consistent == "yes")
    | throw "State nonrecoupment under this clause requires a qualifying prior rate year and verified consistency with the October 1, 2021 limit."
  return Json.mkObj [("status","protected_from_state_recoupment_under_section_6106"),("state_recoupment_permitted_under_this_clause",false),
    ("federal_disallowance_determined",false)]

def runDSHModernization (args : List String) : IO Unit := do
  let row := match args with
    | "medicaid-dsh-2026-modified-hospital-limit" :: tail => hospital false tail
    | "medicaid-dsh-2026-prior-year-increase" :: tail => hospital true tail
    | "medicaid-dsh-2026-prior-state-recovery" :: tail => protect tail
    | _ => .error "Unknown section 6106 method."
  IO.println (match row with | .ok j => j | .error msg => Json.mkObj [("status","unresolved"),("reason",msg)]).compress
