import Rules.FMAPUtah
import Lean.Data.Json

open Lean Rules.FMAPUtah

private def datedRate (args : List String) : Option Json := do
  let [method,y,m,d,state] := args | none
  let fy ← Rules.FMAPAnnual.fiscalYear (← y.toNat?) (← m.toNat?) (← d.toNat?)
  let (edition,stage) ← match method with
    | "medicaid-fmap-utah-fy2018-original-filing" => some (Edition.original, "original_public_inspection")
    | "medicaid-fmap-utah-fy2018-correction-filing" => some (Edition.corrected, "corrected_public_inspection")
    | "medicaid-fmap-utah-fy2018-correction" => some (Edition.corrected, "corrected_published_issue")
    | _ => none
  let (regular,enhanced,increased) ← rate fy state edition
  return Json.mkObj [("status","published_row"),("federal_fiscal_year",toJson fy),("jurisdiction",toJson state),
    ("publication_stage",toJson stage),("published_medicaid_bp",toJson regular),
    ("published_enhanced_bp",toJson enhanced),("published_increased_chip_bp",toJson increased)]

def runFMAPUtah (args : List String) : IO Unit :=
  IO.println ((datedRate args).getD (Json.mkObj [("status","unassessed")])).compress
