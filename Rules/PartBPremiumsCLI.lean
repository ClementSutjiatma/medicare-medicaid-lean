import Lean
import Rules.SourceTime
import Rules.PartBPremiums

open Lean Rules.PartBPremiums
namespace PartBPremiumsCLI

private def need (why : String) := Json.mkObj [("status","unresolved"), ("reason",toJson why)]
private def published (status : String) (fields : List (String × Json)) :=
  Json.mkObj ([("status",toJson status),("actual_withheld_cents",Json.null)] ++ fields)

def run (args : List String) : Except String Json := do
  let method :: y :: m :: d :: cutoff :: facts := args | throw "Supply the premium coverage month and source cutoff."
  let some date := Rules.SourceTime.parseDate (String.intercalate "-" [y,m,d]) | throw "Invalid coverage date."
  let some _ := Rules.SourceTime.parseDate cutoff | throw "Invalid source cutoff."
  let month := date / 100
  let year := month / 100
  match method, facts with
  | "medicare-part-b-standard-monthly-premium", [] =>
    let some (_,rate) := standard month | return need "No verified standard premium for this month."
    return published "published_standard" [("standard_monthly_cents",toJson rate),
      ("basic_component_cents",toJson (if year == 1989 then 2790 else rate)),
      ("catastrophic_monthly_supplement_cents",toJson (if year == 1989 then 400 else 0))]
  | "medicare-part-b-published-surcharge", [group, input] =>
    let some pct := input.toNat? | return need "Provide a printed whole-percent table row."
    if month > 202612 then return need "The reviewed SSA table ends in 2026."
    let some (base,total) := cell month group pct | return need "No applicable published cell for this month, category and surcharge."
    let estimate := benchmark base pct
    return published "published_surcharge_cell" [("category",toJson group),("surcharge_percent",toJson pct),
      ("category_base_cents",toJson base),("published_total_cents",toJson total),("benchmark_cents",toJson estimate),
      ("published_minus_benchmark_cents",toJson ((total : Int)-(estimate : Int))),("individual_liability_cents",Json.null)]
  | "medicare-part-b-premium-letter-comparison", [] =>
    let some letter := templateAmount month | return need "The paragraph does not list this month."
    let some (_,rate) := standard month | return need "No verified historical premium."
    return published "document_comparison" [("template_monthly_cents",toJson letter),("standard_monthly_cents",toJson rate),
      ("template_minus_standard_cents",toJson ((letter : Int)-(rate : Int))),("notice_sent",Json.null)]
  | "medicare-part-b-immunosuppressive-only-base", [] =>
    let some rate := Rules.PartBPremiumData.drugOnly year | return need "No reviewed annual Part B-ID rate."
    return published "published_drug_only" [("standard_drug_only_monthly_cents",toJson rate),("individual_eligibility",Json.null)]
  | _, _ => throw "Unknown premium method or unexpected arguments."

end PartBPremiumsCLI

def runPartBPremiums (args : List String) : IO Unit := do
  match PartBPremiumsCLI.run args with
  | .ok r => IO.println r.compress
  | .error e => throw <| IO.userError e
