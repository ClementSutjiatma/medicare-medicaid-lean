import Lean
import Rules.SourceTime
import Rules.TerritorialCoordination

open Lean Rules.TerritorialCoordination Rules.PartDLowIncome

private def factValue (value : String) : Option Bool :=
  if value == "yes" then some true else if value == "no" then some false else none

private def territoryResult (args : List String) : Json := Id.run do
  let unknown := Json.mkObj [("status","unresolved"),
    ("reason","Supply dated organization and territorial policy evidence covering the contract date.")]
  let [_,y,m,d,cutoff,place,inScope,adopted,first,last,record] := args | return unknown
  let [seen,id] := record.splitOn "/" | return unknown
  let some event := Rules.SourceTime.parseDate (String.intercalate "-" [y,m,d]) | return unknown
  let some asOf := Rules.SourceTime.parseDate cutoff | return unknown
  let some observed := Rules.SourceTime.parseDate seen | return unknown
  let some start := Rules.SourceTime.parseDate first | return unknown
  let some stop := Rules.SourceTime.parseDate last | return unknown
  if id.trim.isEmpty || id == "unknown" || observed > asOf || start > event || event > stop then return unknown
  let some qualifies := onePlanTerritoryException (residence place) (factValue inScope) (factValue adopted) | return unknown
  return Json.mkObj [("status","territorial_exception_evaluated"),
    ("exempt_from_h1i_under_h3iv",toJson qualifies)]

def runTerritorialCoordination (args : List String) : IO Unit :=
  IO.println (territoryResult args).compress
