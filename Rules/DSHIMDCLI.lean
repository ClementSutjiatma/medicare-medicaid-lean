import Lean.Data.Json
import Rules.DSHIMD
open Lean Rules.SourceTime Rules.DSHIMD

private def calculate (kind : String) (facts : List String) : Except String Json := do
  let [y,m,d,cutoff,state] := facts | throw "Supply a valid fiscal-period date, reviewer cutoff and state abbreviation."
  let some date := parseDate (y ++ "-" ++ m ++ "-" ++ d) | throw "Invalid fiscal date."
  let some _ := parseDate cutoff | throw "Invalid reviewer cutoff."
  let period := EventDay.mk date
  let some r := published period state | throw "No published state row for this fiscal year and jurisdiction."
  let fy := Rules.DSHAllotment.federalYear period
  let fields := [("federal_fiscal_year",toJson fy),("state",toJson state),
    ("edition_status",toJson (if fy ≤ 2021 then "final" else "preliminary")),
    ("inspection_pdf_page",toJson r.inspectionPage),("fy1995_mental_dollars",toJson r.mental1995),
    ("fy1995_combined_dollars",toJson r.combined1995),("printed_applicable_share_bp",toJson r.printedShareBP),
    ("maximum_enhanced_fmap_bp",toJson r.enhancedFMAP),("current_total_allotment_dollars",toJson r.totalAllotment),
    ("percentage_times_current_allotment_dollars",toJson r.percentageTimesAllotment),
    ("published_total_limit_dollars",toJson r.totalLimit),("published_federal_limit_dollars",toJson r.federalLimit),
    ("computed_lesser_limb_dollars",toJson (totalCeiling r.mental1995 r.percentageTimesAllotment))]
  if kind == "medicaid-dsh-imd-published-limit" then
    return Json.mkObj (("status","published_imd_limit") :: fields)
  if kind != "medicaid-dsh-imd-reported-spending" then throw "Unknown IMD method."
  let some x := compare period state | throw "Missing state report or IMD limit."
  return Json.mkObj (fields ++ [("status",toJson "same_year_screen"),("fmr_sheet",toJson x.report.sheet),
    ("fmr_row",toJson x.report.row),("reported_total_cents",toJson x.report.total),
    ("reported_federal_cents",toJson x.report.federal),("total_difference_cents",toJson x.totalDifference),
    ("federal_difference_cents",toJson x.federalDifference),("total_above",toJson (decide (x.totalDifference > 0))),
    ("federal_above",toJson (decide (x.federalDifference > 0))),("verified_disallowance_cents",Json.null)])

def runDSHIMD (args : List String) : IO Unit := do
  let result := match args with
    | name :: facts => calculate name facts
    | _ => .error "Missing IMD method."
  IO.println (match result with | .ok j => j | .error s => Json.mkObj [("status","unresolved"),("reason",toJson s)]).compress
