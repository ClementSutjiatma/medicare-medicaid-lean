import Rules.PartDLowIncome

namespace Rules.TerritorialCoordination

/-- The organization is established to operate in this jurisdiction. Other
paragraph (h)(3) exceptions and (h)(1)(ii) enrollment rules are independent. -/
def onePlanTerritoryException (place : Rules.PartDLowIncome.Residence)
    (subjectToH1 adoptedMSP : Option Bool) : Option Bool :=
  match subjectToH1, place with
  | none, _ | _, .unknown => none
  | some false, _ | some true, .stateOrDC => some false
  | some true, .territory => adoptedMSP.map (!·)

theorem adoptedProgramEndsException :
    onePlanTerritoryException .territory (some true) (some true) = some false := rfl

theorem unknownAdoption :
    onePlanTerritoryException .territory (some true) none = none := rfl

end Rules.TerritorialCoordination
