import Rules.OutpatientAPC
import Lean.Data.Json

open Rules.OutpatientAPC Lean

private def apcStatus : String → LineStatus
  | "S" => .separatelyPaid
  | "T" => .multipleProcedure
  | "V" => .visit
  | "N" => .packaged
  | "J1" | "J2" => .comprehensive
  | "Q1" | "Q2" | "Q3" | "Q4" => .conditional
  | _ => .other

def runOutpatientAPC (args : List String) : IO Unit := do
  match args with
  | ["medicare-opps-apc-q1-2025", status, national, wage, copay, ordinary] =>
    let some cents := national.toNat? | throw <| IO.userError "Supply the national APC rate in cents."
    let some index := wage.toNat? | throw <| IO.userError "Supply the OPPS wage index in ten-thousandths."
    if !(["yes","no","unknown"].contains ordinary) then throw <| IO.userError "Use yes, no or unknown for standard_line."
    match calculate (apcStatus status) cents index (copay == "minimum") (ordinary == "yes") with
    | .error e => IO.println <| (Json.mkObj [("status","unresolved"),("reason",toJson e)]).compress
    | .ok r =>
      IO.println <| (Json.mkObj [("status","calculated"),("basis","conditional on the supplied schedule and claim facts"),
        ("unit","one 250000th of one US cent"),("gross",toJson r.gross),
        ("beneficiary",toJson r.beneficiary),("medicare",toJson r.medicare)]).compress
  | _ => throw <| IO.userError "Expected one Q1 2025 outpatient APC line."
