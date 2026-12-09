import Lean
import Rules.SourceTime
import Rules.LowIncomeDrugChange

open Lean Rules.LowIncomeDrugChange Rules.PartDLowIncome

private def futureStatus (message : String) : Json :=
  Json.mkObj [("status","unresolved"),("reason",toJson message)]

private def ruleCeiling (args : List String) : Json := Id.run do
  let [_,year,month,day,cutoff,place,tier,kind,prior,numer,denom,standard,record,first,last] := args
    | return futureStatus "Supply the plan-year facts."
  let some service := Rules.SourceTime.parseDate (String.intercalate "-" [year,month,day]) | return futureStatus "Invalid event."
  let some asOf := Rules.SourceTime.parseDate cutoff | return futureStatus "Invalid review date."
  let [available,id] := record.splitOn "/" | return futureStatus "Dated evidence is required."
  let some observed := Rules.SourceTime.parseDate available | return futureStatus "Invalid evidence date."
  let some fromDate := Rules.SourceTime.parseDate first | return futureStatus "Missing interval."
  let some throughDate := Rules.SourceTime.parseDate last | return futureStatus "Missing interval."
  if observed > asOf || id.trim.isEmpty || id == "unknown" || fromDate > service || throughDate < service then
    return futureStatus "Establish the inputs for this plan date in evidence available by the cutoff."
  if residence place != .stateOrDC || tier != "community-full-dual-at-or-below-100" then
    return futureStatus "This calculation requires the established ordinary LIS community full-benefit dual tier."
  let drug ← match kind with
    | "generic" => pure Class.generic
    | "preferred-multisource-nongeneric" => pure Class.preferredMultipleSource
    | "other-nonbiological" => pure Class.other
    | _ => return futureStatus "Verify the covered drug class. Biological products need separate classification authority."
  let some cap := ceiling2028 drug prior.toNat? numer.toNat? denom.toNat? standard.toNat? |
    return futureStatus "Verify the class-specific prior-year cap, applicable CPI increase, ordinary ceiling and any material tie."
  return Json.mkObj [("status","statutory_ceiling_evaluated"),("plan_year_copayment_ceiling_cents",toJson cap)]

def runLowIncomeDrugChange (args : List String) : IO Unit := IO.println (ruleCeiling args).compress
