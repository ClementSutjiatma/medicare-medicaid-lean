import Rules.Demonstration

open Rules.Demonstration Std.Time

private def parseDemoFacility : String → IO Facility
  | "inyo-adult-jail" => pure .inyoAdultJail
  | "not-participating" => pure .notParticipating
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use inyo-adult-jail, not-participating, other or unknown."

private def parseDemoMember : String → IO Member
  | "enrolled-pregnant-adult-inmate" => pure .enrolledPregnantAdultInmate
  | "not-medicaid-enrolled" => pure .notMedicaidEnrolled
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use enrolled-pregnant-adult-inmate, not-medicaid-enrolled, other or unknown."

private def parseDemoService : String → IO Service
  | "reentry-case-management" => pure .reentryCaseManagement
  | "ordinary-custody" => pure .ordinaryCustody
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use reentry-case-management, ordinary-custody, other or unknown."

private def parseDemoProvider : String → IO Provider
  | "qualified" => pure .qualified
  | "unqualified" => pure .unqualified
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use qualified, unqualified or unknown."

private def parseReleaseDate (s : String) : IO PlainDate := do
  match PlainDate.fromSQLDateString s with
  | .ok d =>
    if d.year.toInt < 1 || d.toSQLDateString != s then throw <| IO.userError "Use a valid civil date YYYY-MM-DD."
    return d
  | .error _ => throw <| IO.userError "Use a valid civil date YYYY-MM-DD."

private def parseForecast : String → IO Forecast
  | "unknown" => pure .unknown
  | "changed" => pure .changed
  | s => Forecast.documented <$> parseReleaseDate s

private def padTwo (n : String) := if n.length == 1 then "0" ++ n else n

def runDemonstration (args : List String) : IO Unit := do
  match args with
  | ["ca-calaim-prerelease-90d", y, m, d, facility, member, service, provider, forecast] =>
    let delivered ← parseReleaseDate s!"{y}-{padTwo m}-{padTwo d}"
    let result := preRelease delivered (← parseDemoFacility facility) (← parseDemoMember member)
      (← parseDemoService service) (← parseDemoProvider provider) (← parseForecast forecast)
    IO.println s!"CalAIM Title XIX pre-release expenditure window: {repr result}"
  | _ => throw <| IO.userError "Expected method, service year/month/day, facility, member, service class, provider and forecast."
