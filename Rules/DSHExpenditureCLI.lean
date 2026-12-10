import Lean.Data.Json
import Rules.DSHExpenditure

open Lean Rules.SourceTime Rules.DSHExpenditure

private def runRow (compare : Bool) (args : List String) : Except String Json := do
  let y::m::d::cutoff::unit::rest := args | throw "Supply reporting date, evidence cutoff and official reporting unit."
  let some date := parseDate (y++"-"++m++"-"++d) | throw "Invalid civil day."
  let some known := parseDate cutoff | throw "Invalid evidence cutoff."
  let period := EventDay.mk date
  let year := Rules.DSHAllotment.federalYear period
  if known < year*10000+930 then throw "The annual reporting period must have ended."
  let base := [("report_federal_fy",toJson year),("reporting_unit",toJson unit)]
  if compare then
    unless rest.isEmpty do throw "Unexpected inputs."
    let some view := screen period unit | throw "Require both federal report lines and the corresponding printed state ceiling."
    return Json.mkObj (base ++ [("status",toJson "same_year_reconciliation_screen"),("federal_report_total_cents",toJson view.reportedFederal),
      ("published_federal_ceiling_cents",toJson view.displayedCeiling),("report_less_ceiling_cents",toJson view.difference),
      ("report_above_same_year_ceiling",toJson view.above),("allotment_edition_status",toJson (if year ≤ 2021 then "final" else "preliminary")),
      ("original_allotment_year_reconciled",false),("disallowed_federal_amount_cents",Json.null)])
  let [cat] := rest | throw "Specify inpatient or mental."
  let some row := reported period unit cat | throw "Missing specific source row, unit or supported service category."
  return Json.mkObj (base ++ [("status",toJson "reported_net_expenditure"),("service_category",toJson cat),("sheet",toJson row.sheet),("row",toJson row.row),
    ("total_computable_cents",toJson row.total),("federal_share_cents",toJson row.federal),("state_share_cents",toJson row.stateShare),
    ("federal_medicaid_cents",toJson row.medicaid),("federal_arra_cents",toJson row.arra),("federal_bipp_cents",toJson row.bipp),
    ("federal_covid_cents",toJson row.covid),("federal_less_published_components_cents",toJson (federalBreakdownResidual row)),
    ("original_allotment_year",Json.null),("individual_hospital",Json.null)])

def runDSHExpenditure (args : List String) : IO Unit := do
  let result := match args with
    | "medicaid-dsh-reported-net-expenditure" :: rest => runRow false rest
    | "medicaid-dsh-allotment-report-screen" :: rest => runRow true rest
    | _ => .error "Unknown FMR method."
  IO.println (match result with | .ok j => j | .error s => Json.mkObj [("status","unresolved"),("reason",toJson s)]).compress
