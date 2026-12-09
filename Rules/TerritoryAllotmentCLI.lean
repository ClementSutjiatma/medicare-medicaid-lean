import Rules.TerritoryAllotment
import Lean.Data.Json

open Rules.TerritoryAllotment Lean

private def n (s : String) : Except String Nat := s.toNat?.elim (.error "Expected a nonnegative integer.") .ok
private def date (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected a valid ISO civil date.") .ok

private def factDate (s : String) : Except String Nat := do
  let [day,id] := s.splitOn "/" | throw "Expected evidence access date/record identifier."
  if id.isEmpty then throw "Supply a record identifier."
  date day

private def censusCell (s : String) : Except String Plan := do
  if s == "no-qualifying-plan" then return .excluded
  if s == "unverified" then return .unverified
  let ["approved",amount] := s.splitOn "/" | throw "Use approved/unduplicated-count, no-qualifying-plan or unverified."
  return .approved (← n amount)

private def amount (v : Amount) : Json :=
  Json.mkObj [("numerator",toJson v.numerator), ("denominator",toJson v.denominator), ("unit","cents")]

private def annual (method : String) (args : List String) : Except String Json := do
  let [y,m,d,cutoff,state,asOf,record,verified,sourceTotal,as,gu,mp,pr,vi] := args
    | throw "Expected fiscal date, source cutoff, approved-plan roster and annual funding facts."
  let year ← n (method.drop "territorial-eap-allocation-fy".length)
  let total ← if sourceTotal == "published-growth" then pure none else some <$> n sourceTotal
  let yearDate ← date (y ++ "-" ++ m ++ "-" ++ d)
  let roster := Census.mk (← censusCell as) (← censusCell gu) (← censusCell mp) (← censusCell pr) (← censusCell vi)
  let result ← allocate year ⟨yearDate⟩ ⟨← date cutoff⟩ state (← date asOf) (← factDate record) (verified == "yes") total roster
  let fiscalTreatment := if result.accountedInsideExistingCap then "inside_section_1108_limit" else "separate_section_1108_increase"
  let totalBasis := if year ≤ 2007 then "statutory_base" else if result.usingPublishedGrowth then "published_percentage_reference" else "verified_aggregate_input"
  return Json.mkObj [("status","conditional_on_verified_funding_facts"),("national_amount",amount result.national),
    ("territory_amount",amount result.fraction),("total_basis",totalBasis),("fiscal_treatment",fiscalTreatment),
    ("separate_administrative_ceiling",result.administrationLimit.elim Json.null amount)]

private def matchFunds (method : String) (args : List String) : Except String Json := do
  let [y,m,d,cutoff,state,kind,record,verified,award,used,admin,paid] := args
    | throw "Expected expenditure date, cutoff, actual award, prior federal draw balances and allowable net expenditure."
  let fy ← n (method.drop "territorial-eap-ffp-fy".length)
  let category ← match kind with
    | "approved-drug-assistance" => pure Expense.approvedDrugAssistance
    | "ordinary-plan-administration" => pure Expense.ordinaryAdministration
    | _ => throw "Use a separately verified allowable medical or ordinary administration expenditure."
  let result ← draw fy ⟨← date (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← date cutoff⟩ (← factDate record) state category
      (verified == "yes") (← n award) (← n used) (← n admin) (← n paid)
  return Json.mkObj [("status","conditional_on_verified_expenditure"),("matched_before_limits",amount result.matchedBeforeLimits),
    ("federal_claimable_cents",toJson result.federalClaimable),("expense_outside_this_federal_claim_cents",toJson result.unclaimedExpense),
    ("administration_used_after_cents",toJson result.administrationUsedAfter),("federal_award_balance_after_cents",toJson result.balanceAfter)]

def runTerritoryAllotment (args : List String) : IO Unit := do
  let outcome := match args with
    | method :: inputs =>
      if method.startsWith "territorial-eap-allocation-fy" then annual method inputs
      else if method.startsWith "territorial-eap-ffp-fy" then matchFunds method inputs
      else .error "Unknown territory funding method."
    | _ => .error "Specify a territory funding method."
  let packet := match outcome with
    | .ok j => j
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]
  IO.println packet.compress
