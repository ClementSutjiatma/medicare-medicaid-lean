import Rules.LabCollection
open Rules.LabCollection

private def number (raw : String) : IO Nat :=
  match raw.toNat? with
  | some n => pure n
  | none => throw <| IO.userError "Expected a nonnegative whole number."

private def amount (raw : String) : IO (Option Nat) := do
  if raw == "unknown" then return none
  return some (← number raw)

private def fact : String → IO Fact
  | "yes" => pure .yes | "no" => pure .no | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use yes, no or unknown."

private def place : String → IO Setting
  | "homebound" => pure .homebound | "homebound-hha" => pure .homeboundHha
  | "snf-no-staff" => pure .snfNoStaff | "facility-no-staff" => pure .facilityNoStaff
  | "facility-staff" => pure .facilityStaff | "hospital" => pure .hospital
  | "other" => pure .other | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unrecognized place or facility classification."

private def kind : String → IO Specimen
  | "venous-blood" => pure .venousBlood | "catheter-single" => pure .catheterSingle
  | "catheter-multiple" => pure .catheterMultiple | "pickup" => pure .pickup
  | "other" => pure .other | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unrecognized specimen classification."

private def visit : String → IO Encounter
  | "first" => pure .first | "duplicate" => pure .duplicate | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use first, duplicate or unknown."

private def journey : String → IO Trip
  | "first" => pure .first | "duplicate" => pure .duplicate | "no-trip" => pure .noTrip
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use first, duplicate, no-trip or unknown."

def runLabCollection (args : List String) : IO Unit := do
  match args with
  | ["medicare-clfs-specimen-collection", y, m, d, setting, specimen, test, tech, necessity, encounter] =>
    match collection (← number y) (← number m) (← number d) (← place setting) (← kind specimen)
        (← fact test) (← fact tech) (← fact necessity) (← visit encounter) with
    | .allowance p =>
      IO.println s!"{p.hcpcs} collection fee = {p.feeCents} cents. Beneficiary cost sharing = {p.beneficiaryCents} cents."
    | .notPayable why => IO.println s!"No separate collection allowance. {why}"
    | .review why => IO.println s!"Unresolved collection allowance. {why}"
  | ["medicare-clfs-specimen-travel", y, m, d, paid, trip, miles, locations, beneficiaries] =>
    match travel (← number y) (← number m) (← number d) (← fact paid) (← journey trip)
        (← amount miles) (← amount locations) (← amount beneficiaries) with
    | .allowance p =>
      let g := Nat.gcd p.tripCents p.paidBeneficiaries
      IO.println s!"{p.hcpcs} travel allowance. Trip = {p.tripCents} cents for {p.paidBeneficiaries} paid Medicare beneficiaries. Exact per-beneficiary allowance = {p.tripCents/g}/{p.paidBeneficiaries/g} cents. Beneficiary cost sharing = {p.beneficiaryCostSharingCents} cents."
    | .notPayable why => IO.println s!"No separate travel allowance. {why}"
    | .review why => IO.println s!"Unresolved travel allowance. {why}"
  | _ => throw <| IO.userError "Unexpected specimen collection method or inputs."
