import Lean
import Rules.SourceTime
import Rules.WheelchairPayment

open Lean Rules.WheelchairPayment

private def wheelchairReview (args : List String) : Json := Id.run do
  let pending := fun (reason : String) => Json.mkObj [("status","unresolved"),("reason",toJson reason)]
  let [_,y,m,d,cutoff,coverage,mode,material,charge,payment,notice,record,first,last] := args
    | return pending "Supply the separately established facts for this furnishing."
  let some event := Rules.SourceTime.parseDate (String.intercalate "-" [y,m,d]) | return pending "Invalid furnishing date."
  let some asOf := Rules.SourceTime.parseDate cutoff | return pending "Invalid cutoff."
  let [seen,id] := record.splitOn "/" | return pending "Supply dated source evidence for the assumptions."
  let some known := Rules.SourceTime.parseDate seen | return pending "Undated evidence."
  let some start := Rules.SourceTime.parseDate first | return pending "Missing applicability interval."
  let some stop := Rules.SourceTime.parseDate last | return pending "Missing applicability interval."
  if id.trim.isEmpty || id == "unknown" || known > asOf || start > event || event > stop then
    return pending "The dossier must cover the furnishing date and be accessible by the cutoff."
  if coverage != "ffs-payable-ultralight-manual-no-other-payer-or-collection-protection"
      || !["purchase","rental"].contains mode then
    return pending "Verify the wheelchair, ordinary payment route and other applicable beneficiary protections."
  let base ← match material with
    | "titanium" => pure Material.titanium
    | "carbon-fiber" => pure Material.carbonFiber
    | "both" => pure Material.both
    | "neither" => pure Material.neither
    | _ => return pending "Establish the construction material of the base."
  let grouping := materialGroup base
  if base == .neither then return Json.mkObj [("status","material_group_only"),("statutory_code_group",toJson grouping)]
  let some actual := charge.toNat? | return pending "Supply the actual supplier charge."
  let some paid := payment.toNat? | return pending "Establish the otherwise applicable payment for the same purchase or rental interval."
  if !["no-applicable-notice-requirement","required-prior-notice-satisfied"].contains notice then
    return pending "Resolve any applicable notice requirement and evidence of timely notice."
  return Json.mkObj [("status","statutory_difference_evaluated"),("statutory_code_group",toJson grouping),
    ("ordinary_payment_cents",toJson paid),("maximum_difference_under_clause_ii_cents",toJson (permittedDifference actual paid))]

def runWheelchairPayment (args : List String) : IO Unit := IO.println (wheelchairReview args).compress
