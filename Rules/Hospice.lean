import Std.Time

namespace Rules.Hospice
open Std.Time

inductive Level where
  | routine | continuous | respite | generalInpatient
  deriving Repr, DecidableEq

inductive DeathStatus where
  | dischargedDead (daysAfterService : Nat)
  | inapplicable | unknown
  deriving Repr, DecidableEq

structure DayFacts where
  level : Level
  fullQualityRate : Bool
  stayDay : Nat
  continuousUnits : Nat
  nursingUnits : Nat
  consecutiveRespiteDay : Nat
  death : DeathStatus
  directRnUnits : Nat
  directSocialWorkerUnits : Nat
  wage10000 : Nat
  ordinaryVerified : Bool
  deriving Repr, DecidableEq

structure Amount where
  baseCents : Nat
  siaUnits : Nat
  siaCents : Nat
  deriving Repr, DecidableEq

def Amount.totalCents (a : Amount) := a.baseCents + a.siaCents

structure Components where
  laborCents : Nat
  nonlaborCents : Nat
  deriving Repr, DecidableEq

/-- CR 13707 tables 1 and 2 give already rounded labor and nonlabor dollars. -/
def components (full : Bool) (level : Level) (stayDay : Nat) : Components :=
  match full, level with
  | true, .routine => if stayDay ≤ 60 then ⟨14825, 7637⟩ else ⟨11677, 6015⟩
  | false, .routine => if stayDay ≤ 60 then ⟨14248, 7340⟩ else ⟨11223, 5782⟩
  | true, .continuous => ⟨121718, 40141⟩
  | false, .continuous => ⟨116986, 38581⟩
  | true, .respite => ⟨31646, 20232⟩
  | false, .respite => ⟨30415, 19446⟩
  | true, .generalInpatient => ⟨74298, 42706⟩
  | false, .generalInpatient => ⟨71410, 41046⟩

private def adjusted (p : Components) (wage : Nat) :=
  p.laborCents * wage + p.nonlaborCents * 10000

private def nearest (n denom : Nat) := (n + denom / 2) / denom

def qualifyingUnits (rn sw : Nat) := min (rn + sw) 16

theorem combined_visits_capped (rn sw : Nat) : qualifyingUnits rn sw ≤ 16 :=
  Nat.min_le_right _ _

/-- Return the direct visit units payable on an ordinary routine care day. -/
def siaUnits (d : DeathStatus) (rn sw : Nat) : Option Nat :=
  if rn + sw = 0 then some 0 else
    match d with
    | .dischargedDead days => some (if days ≤ 6 then qualifyingUnits rn sw else 0)
    | .inapplicable => some 0
    | .unknown => none

theorem eighth_day_no_add_on (d rn sw : Nat) (h : 6 < d) :
    siaUnits (.dischargedDead d) rn sw = some 0 := by
  simp [siaUnits, Nat.not_le_of_gt h]

def calculate (f : DayFacts) : Except String Amount := do
  if !f.ordinaryVerified || f.wage10000 = 0 then
    throw "Ordinary eligibility, classification and a verified applicable wage index are required."
  if f.level != .continuous && (f.continuousUnits != 0 || f.nursingUnits != 0) then
    throw "Continuous care units on another level require claim review."
  if f.level != .respite && f.consecutiveRespiteDay != 0 then throw "Inconsistent respite-day evidence."
  if f.level != .routine && (f.directRnUnits != 0 || f.directSocialWorkerUnits != 0) then
    throw "Service intensity visit units must be linked to routine home care."
  let daily := adjusted (components f.fullQualityRate f.level f.stayDay) f.wage10000
  match f.level with
  | .routine =>
    if f.stayDay = 0 then throw "A one-based hospice episode day across providers is required."
    let some units := siaUnits f.death f.directRnUnits f.directSocialWorkerUnits
      | throw "The death-discharge record or an established exclusion from the final seven days is required."
    let continuous := adjusted (components f.fullQualityRate .continuous 0) f.wage10000
    -- The SIA pricer rounds the local hourly amount to cents before applying the units.
    let hourlyCents := nearest continuous 240000
    return ⟨nearest daily 10000, units, nearest (units * hourlyCents) 4⟩
  | .continuous =>
    if f.continuousUnits < 32 then throw "Fewer than eight hours requires routine home care review."
    if f.continuousUnits > 96 || f.nursingUnits > f.continuousUnits then
      throw "Overlapping, out-of-range or inconsistent units require review."
    if 2 * f.nursingUnits ≤ f.continuousUnits then throw "Predominantly nursing care must be established."
    -- The CHC pricer truncates the hourly dollars to four decimals, then prices the quarter hours.
    let hourlyDollar10000 := daily / 2400
    return ⟨nearest (hourlyDollar10000 * f.continuousUnits) 400, 0, 0⟩
  | .respite =>
    if f.consecutiveRespiteDay = 0 then throw "The one-based day of consecutive respite care is required."
    if f.consecutiveRespiteDay > 5 then throw "From respite day six use the applicable routine home care rate and location."
    return ⟨nearest daily 10000, 0, 0⟩
  | .generalInpatient => return ⟨nearest daily 10000, 0, 0⟩

/-- A source-observation day cannot precede a relied-upon death or follow the knowledge cutoff. -/
def factWindow (service record cutoff : PlainDate) (d : DeathStatus) : Bool :=
  let event := service.toDaysSinceUNIXEpoch.toInt
  let acquired := record.toDaysSinceUNIXEpoch.toInt
  let earliest := match d with
    | .dischargedDead offset => event + (offset : Int)
    | _ => event
  decide (earliest ≤ acquired ∧ acquired ≤ cutoff.toDaysSinceUNIXEpoch.toInt)

def sample : DayFacts := ⟨.routine, true, 60, 0, 0, 0, .dischargedDead 6, 12, 8, 8475, true⟩

theorem autauga_payment : (calculate sample).toOption = some ⟨20201, 16, 23884⟩ := by decide

theorem new_tier : (calculate { sample with stayDay := 61, death := .inapplicable, wage10000 := 10000 }).toOption = some ⟨17692, 0, 0⟩ := by decide

theorem future_death_withheld :
    factWindow date("2025-01-15") date("2025-01-20") date("2025-02-01") (.dischargedDead 6) = false := by decide

end Rules.Hospice
