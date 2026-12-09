import Rules.SourceTime

namespace Rules.HawaiiHealthCenter

private def valid (d : Nat) := Rules.Enrollment.validDate (d/10000) (d/100%100) (d%100)
private def nextDay (d : Nat) :=
  if valid (d+1) then d+1 else if d/100%100 == 12 then (d/10000+1)*10000+101 else (d/100+1)*100+1

def addDays (d : Nat) : Nat → Nat
  | 0 => d
  | n+1 => nextDay (addDays d n)

private def quarterStart (endDate : Nat) :=
  endDate/10000*10000+(endDate/100%100-3)*100+101

/-- Medical rates for one identified billing site from the original signed QI-2603. -/
def publishedRate (provider visit : String) (day : Nat) : Option Nat :=
  if !valid day || provider != "014411" || visit != "medical" || day < 20241217 || day > 20261231 then none
  else if day < 20250101 then some 38729 else if day < 20260101 then some 40085 else some 41167

def priceVisit (service : Rules.SourceTime.EventDay) (cutoff : Rules.SourceTime.AccessDay)
    (provider visit : String) (units recordDay : Nat) (verified : Bool) : Except String (Nat × Nat) := do
  if !valid cutoff.value || !valid recordDay || service.value > recordDay || recordDay > cutoff.value ||
      !verified || units == 0 then throw "Verify eligible unduplicated visits and the dated encounter record."
  let some rate := publishedRate provider visit service.value | throw "No registered rate for this provider, service class and date."
  return (rate,units*rate)

inductive Mode where | quarter | annual
  deriving DecidableEq, Repr

inductive RateBasis where | memo2603 | verifiedExternal (rate : Nat) (available : Nat)
  deriving DecidableEq, Repr

structure Batch where
  day : Nat
  provider : String
  visit : String
  units : Nat
  basis : RateBasis

structure Remittance where
  /-- Signed total MCO ledger including itemized positive or negative excluded components. -/
  total : Int
  nonPPS : Nat
  riskAccrualsAndDistributions : Nat
  riskLosses : Nat
  bonusAndIncentives : Nat
  stateForPeriod : Nat
  returnedForSamePeriod : Nat

structure Facts where
  facilityRecord : Nat
  mcoRecord : Nat
  noticeRecord : Nat
  standardMethod : Bool
  completeAndAgreed : Bool
  beganReceivingSupplement : Bool
  reportFiled : Option Nat
  /-- Verified date both forms and written instructions existed for a §3 filing period. -/
  formsReady : Option Nat
  ordinaryFilingClock : Bool
  nextEstimate : Option Nat

structure Settlement where
  pps : Nat
  eligibleMCO : Nat
  stateNet : Nat
  dueToFacility : Nat
  dueFromFacility : Nat
  nextEstimateOffset : Option Nat
  nextEstimateRemaining : Option Nat
  uncollectedAfterNextEstimate : Option Nat
  /-- Nominal 150th day; holidays and operative instructions can affect filing timeliness. -/
  nominalReportDay : Option Nat
  deriving DecidableEq, Repr

private def benchmark (batched : List Batch) (first last cutoff : Nat) : Except String Nat := do
  let mut total := 0
  for row in batched do
    if !valid row.day || row.day < first || row.day > last || row.provider.isEmpty || row.units == 0 then
      throw "Each row needs an eligible provider, service date in this period and positive deduplicated encounter count."
    if !["medical","dental","behavioral"].contains row.visit then throw "Verify a reviewed PPS encounter class."
    if row.provider == "014411" && row.visit == "medical" && row.day < 20241217 then throw "QI-2603 first lists this new site from December 17, 2024."
    let rate ← match row.basis with
      | .memo2603 => do
        let some n := publishedRate row.provider row.visit row.day
          | throw "No QI-2603 rate for the encounter's billing site, service class and date."
        pure n
      | .verifiedExternal cents known => do
        if cents == 0 || !valid known || known > cutoff then throw "Verify the applicable dated Medicaid PPS rate and access evidence."
        if let some official := publishedRate row.provider row.visit row.day then
          if cents != official then throw "The external rate disagrees with the verified QI-2603 row. Check supersession."
        pure cents
    total := total + rate*row.units
  return total

def settle (mode : Mode) (period action : Rules.SourceTime.EventDay) (cutoff : Rules.SourceTime.AccessDay)
    (batches : List Batch) (m : Remittance) (f : Facts) : Except String Settlement := do
  let last := period.value
  if !valid last || !valid action.value || !valid cutoff.value || last < 20241231 || last > 20261231 ||
      action.value ≤ last || action.value > cutoff.value then throw "Verify period end, actual reconciliation date and reviewer cutoff."
  let mmdd := last % 10000
  if (mode == .annual && mmdd != 1231) || (mode == .quarter && ![331,630,930,1231].contains mmdd) then
    throw "Specify the final date of the calendar quarter or calendar year."
  if !f.standardMethod || !f.completeAndAgreed then throw "Verify the standard PPS contract, the complete period ledger and resolved provider/MCO differences."
  if !valid f.facilityRecord || !valid f.mcoRecord || !valid f.noticeRecord || f.facilityRecord < last || f.mcoRecord < last ||
      f.noticeRecord < action.value || f.facilityRecord > cutoff.value || f.mcoRecord > cutoff.value || f.noticeRecord > cutoff.value then
    throw "Verify facility/MCO records and a dated reconciliation or final program reimbursement notice accessible to the reviewer."
  let first := if mode == .annual then last/10000*10000+101 else quarterStart last
  let pps ← benchmark batches first last cutoff.value
  if m.returnedForSamePeriod > m.stateForPeriod then throw "Verify state supplemental receipts and returns attributed to the same period."
  let included := m.total + Int.ofNat m.riskLosses - Int.ofNat (m.nonPPS + m.riskAccrualsAndDistributions + m.bonusAndIncentives)
  if included < 0 then throw "The net MCO amount and itemized excluded components do not reconcile."
  let mco := included.toNat
  let paid := m.stateForPeriod - m.returnedForSamePeriod
  let allowedWrap := pps - mco
  let fromProvider := paid - allowedWrap
  let mut deadline := none
  if mode == .annual then
    if !f.beganReceivingSupplement || f.nextEstimate.isSome then
      throw "Verify a calendar year with actual supplemental receipts. Annual balances are established by the calculation notice."
    let some filed := f.reportFiled | throw "The annual settlement requires the provider's dated report."
    if !valid filed || filed ≤ last || filed > action.value then throw "Verify annual report filing after year end and before the final notice."
    if f.ordinaryFilingClock && f.formsReady.isSome then throw "Verify which filing rule governs this report."
    if let some both := f.formsReady then
      if !valid both || both > filed then throw "Verify when DHS adopted the applicable forms and issued the written filing instructions."
      deadline := some (addDays both 150)
    else if f.ordinaryFilingClock then deadline := some (addDays last 150)
  else if f.reportFiled.isSome || f.formsReady.isSome || f.ordinaryFilingClock then
    throw "Annual reporting dates do not select a quarterly reconciliation."
  let next := if mode == .quarter then f.nextEstimate else none
  return ⟨pps,mco,paid,allowedWrap-paid,fromProvider,next.map (min fromProvider),
    next.map (fun n => n-fromProvider),next.map (fun n => fromProvider-n),deadline⟩

private def single : Batch := ⟨20250319,"014411","medical",10,.memo2603⟩
private def money : Remittance := ⟨300000,10000,20000,5000,15000,40000,0⟩
private def records : Facts := ⟨20250402,20250403,20250415,true,true,true,none,none,false,some 2000⟩

theorem pps_rate_boundaries : publishedRate "014411" "medical" 20241216 = none ∧
    publishedRate "014411" "medical" 20241217 = some 38729 ∧ publishedRate "014411" "medical" 20250101 = some 40085 ∧
    publishedRate "014411" "medical" 20260101 = some 41167 := by decide +kernel

theorem quarterly_exclusions_affect_gap :
    (settle .quarter ⟨20250331⟩ ⟨20250415⟩ ⟨20261209⟩ [single] money records).toOption =
      some ⟨400850,260000,40000,100850,0,some 0,some 2000,some 0,none⟩ := by decide +kernel

theorem recoupment_is_limited_to_next_estimate :
    (settle .quarter ⟨20250331⟩ ⟨20250415⟩ ⟨20261209⟩ [single] {money with stateForPeriod := 145000} records).toOption =
      some ⟨400850,260000,145000,0,4150,some 2000,some 0,some 2150,none⟩ := by decide +kernel

theorem ordinary_filing_reference : addDays 20251231 150 = 20260530 := by decide +kernel

end Rules.HawaiiHealthCenter
