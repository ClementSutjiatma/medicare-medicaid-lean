import Rules.FMAPAnnual
import Lean.Data.Json

open Rules.FMAPAnnual Lean

private def rateOutput (fy : Nat) (state : String) : Option Json := do
  let r ← lookup fy state
  let pctNote := if fy == 2026 && state == "NE" then "disaster-adjusted-in-main-table"
    else "annual-table-column"
  return Json.mkObj [("status","published_row"),("federal_fiscal_year",toJson fy),("jurisdiction",toJson state),
    ("published_medicaid_bp",toJson r.publishedMedicaid),("published_enhanced_bp",toJson r.publishedEnhanced),
    ("published_increased_chip_bp",toJson r.increasedChip),("medicaid_column_basis",toJson pctNote),
    ("printed_page",toJson r.printedPage),("pdf_page",toJson r.physicalPage),
    ("row_footnote_marker",toJson (if r.marker == "-" then "" else r.marker)),
    ("table_footnotes",toJson (Rules.FMAPAnnualData.notes fy))]

private def result (args : List String) : Option Json := do
  let [method,y,m,d,state] := args | none
  let y ← y.toNat?
  let m ← m.toNat?
  let d ← d.toNat?
  let fy ← fiscalYear y m d
  if method == "medicaid-published-annual-fmap" then return ← rateOutput fy state
  if method == "medicaid-fmap-territory-fy2012-comparison" then
    let (published,statutory) ← territoryComparison fy state
    return Json.mkObj [("status","table_statute_comparison"),("federal_fiscal_year",toJson fy),
      ("jurisdiction",toJson state),("published_regular_bp",toJson published),("statutory_regular_bp",toJson statutory),
      ("difference_percentage_basis_points",toJson (statutory - published))]
  guard (["medicaid-published-disaster-fmap","medicaid-fmap-louisiana-fy2013-revision"].contains method)
  let rate ← disaster fy state (method == "medicaid-fmap-louisiana-fy2013-revision")
  return Json.mkObj [("status","published_disaster_adjustment"),("federal_fiscal_year",toJson fy),
    ("jurisdiction",toJson state),("ordinary_fmap_bp",toJson rate.ordinary),("adjusted_fmap_bp",toJson rate.adjusted),
    ("source",toJson rate.source)]

def runFMAPAnnual (args : List String) : IO Unit :=
  IO.println ((result args).getD (Json.mkObj [("status","unassessed")])).compress
