import Rules.FMAPUtahCLI
import Rules.PartBPremiumsCLI
import Rules.FMAPAnnualCLI
import Rules.TexasCrossoverHistoryCLI
import Rules.HistoricalFMAPCLI
import Rules.IrfAssessmentCLI
import Rules.HomeHealthEncounterCLI
import Rules.WisconsinCostSharingCLI
import Rules.DSHIMDCLI
import Rules.ExpeditedDrugNoticeCLI
import Rules.MinnesotaDSHCLI
import Rules.DSHExpenditureCLI
import Rules.ExpeditedDrugCLI
import Rules.CrossoverLedgersCLI
import Rules.DSHAllotmentCLI
import Rules.CrossoverComparisonsCLI
import Rules.InterstateProviderCLI
import Rules.CoinsuranceCrossoverCLI
import Rules.DSHModernizationCLI
import Rules.MilitaryRelocationCLI
import Rules.AirAmbulanceCLI
import Rules.PayerCrossoverCLI
import Rules.GroundAmbulanceCLI
import Rules.MedicaidDSHCLI
import Rules.StatePlanCrossoverCLI
import Rules.TherapyCLI
import Rules.WheelchairPaymentCLI
import Rules.HawaiiHealthCenterCLI
import Rules.LowIncomeDrugChangeCLI
import Rules.TerritoryAllotmentCLI
import Rules.HomeOxygenCLI
import Rules.AcuteInpatientCLI
import Rules.TerritorialCoordinationCLI
import Rules.ClinicCrossoverCLI
import Rules.LongTermHospitalCLI
import Rules.HomeHealthNoticeCLI
import Rules.InterstateCrossoverCLI
import Rules.HistoricalCostCLI
import Rules.InpatientPsychiatryCLI
import Rules.HomeHealthTimingCLI
import Rules.HomeHealthGroupCLI
import Rules.RegionalCrossoverCLI
import Rules.HospiceCapsCLI
import Rules.PartDLowIncomeCLI
import Rules.HomeHealthValueCLI
import Rules.EasternCrossoverCLI
import Rules.SnfPDPMCLI
import Rules.PreventableConditionsCLI
import Rules.AdditionalCrossoverCLI
import Rules.LungScreeningCLI
import Rules.PacificCrossoverCLI
import Rules.InpatientRehabCLI
import Rules.HomeHealthCLI
import Rules.SouthernCrossoverCLI
import Rules.EPSDTCLI
import Rules.DialysisCLI
import Rules.HospiceCLI
import Rules.StateCrossoverCLI
import Rules.LabCollectionCLI
import Rules.ThirdPartyCLI
import Rules.AdvantageRiskCLI
import Rules.OutpatientAPCCLI
import Rules.PharmacyClaimCLI
import Rules.MedicalLossCLI
import Rules.AccessReviewCLI
import Rules.PartACostCLI
import Rules.LaboratoryPricing
import Rules.DrugBenefitCLI
import Rules.DrugRebateCLI
import Rules.FederalMatchCLI
import Rules.StateFeeCLI
import Rules.CoverageEditionCLI
import Rules.HospitalPricingCLI
import Rules.ClaimsPublishedFeeCLI
import Rules.ClaimsDemonstrationCLI
import Rules.ClaimsNursingCLI
import Rules.ClaimsStateInpatientCLI
import Rules.ClaimsLocalCLI
import Rules.ClaimsMedicaidCLI
import Rules.ClaimsPlanCLI
import Rules.ClaimsRateCLI
import Rules.ClaimsMedicareCLI
import Rules.ReviewContext
import Rules.Crossover
import Rules.FederalCare
import Rules.StatePrograms
import Rules.InpatientPayment
import Rules.PhysicianFee

/-! Evaluate payment arithmetic on supplied facts. The historical review entry point checks
dated source dependencies in Lean before running a method. -/
open Rules

private def printQmb (y m d : Nat) (line : Crossover.Line) : IO Unit := do
  for (label, clause) in [("baseline", Crossover.Clause.baseline),
                           ("illustrative draft", .collectResidual), ("revision", .protectedRevision)] do
    IO.println s!"{label} (USD cents): {repr (Crossover.iowaClaim y m d line clause)}"

private def natural (value : String) : IO Nat :=
  match value.toNat? with
  | some n => pure n
  | none => throw <| IO.userError s!"Expected a nonnegative integer, got {value}."

private def rate (value : String) : IO FederalCare.RateEvidence := do
  match value with
  | "absent" => return .absent
  | "unknown" => return .unknown
  | other => return .known (← natural other)

private def vaService : String → IO FederalCare.VeteransService
  | "alaska" => pure .authorizedCommunityAlaska
  | "ordinary" => pure .authorizedCommunityOrdinary
  | "facility" => pure .vaFacility
  | "champva" => pure .champva
  | _ => throw <| IO.userError "Choose alaska, ordinary, facility or champva."

private def resources : String → IO FederalCare.AlternateResources
  | "no-other-payer" => pure .checkedNoOtherPayer
  | "medicaid-paid" => pure .medicaidPaidForSameItem
  | "pending" => pure .otherPayerOrPending
  | _ => throw <| IO.userError "Choose no-other-payer, medicaid-paid or pending."

set_option maxHeartbeats 400000 in
private def calculate (args : List String) : IO Unit := do
  if args.head?.any (fun method => method.startsWith "territorial-eap-") then
    return ← runTerritoryAllotment args
  match args with
  | "medicare-hospice-inpatient-cap-fy2025" :: _ | "medicare-hospice-cgs-self-cap-fy2025" :: _ | "medicare-hospice-beneficiary-share-fy2025" :: _ | "medicare-hospice-cap-example-2018" :: _ => runHospiceCaps args
  | "ar-qmb-part-b-crossover" :: _ | "ar-qmb-hospital-outpatient-2013" :: _ | "ar-qmb-hospital-outpatient-2014" :: _ | "md-qmb-part-b-crossover" :: _ | "mt-qmb-part-b-crossover" :: _ | "ut-qmb-part-b-crossover" :: _ | "ut-qmb-anesthesia-units" :: _ | "va-qmb-part-b-crossover" :: _ => runRegionalCrossover args
  | "medicare-home-health-group-2025" :: _ => runHomeHealthGroup args
  | "medicare-home-health-history-2025" :: _ => runHomeHealthTiming args
  | "medicare-ab-historical-cost-parameters" :: _ | "medicare-snf-cost-sharing-1989" :: _ | "medicare-acute-cost-sharing-1989" :: _ | "medicare-1990-opening-benefits" :: _ | "medicare-1990-transition-deductible" :: _ => runHistoricalCost args
  | "medicare-ipf-pps-fy2025" :: _ => runInpatientPsychiatry args
  | "ky-qmb-part-b-crossover" :: _ | "nc-qmb-part-b-crossover" :: _ | "ok-qmb-part-b-crossover" :: _ | "ok-qmb-dialysis-2016" :: _ | "or-qmb-part-b-crossover" :: _ | "tn-qmb-professional-2015" :: _ => runInterstateCrossover args
  | "medicare-home-health-notice-2025" :: _ => runHomeHealthNotice args
  | "medicare-dsnp-territory-one-plan-2027" :: _ => runTerritorialCoordination args
  | "medicare-ltch-pps-fy2025" :: _ => runLongTermHospital args
  | "wy-fqhc-before-march-2020" :: _ | "wy-fqhc-processing-march-2020" :: _ | "hi-qmb-part-b-provider" :: _ | "dc-qmb-part-b-crossover" :: _ | "dc-qmb-part-a-coinsurance" :: _ | "mo-qmb-outpatient-hospital" :: _ | "la-qmb-pharmacy-may-2009" :: _ => runClinicCrossover args
  | "medicare-ipps-claim-fy2025" :: _ => runAcuteInpatient args
  | "medicare-home-oxygen-rental-2025" :: _ => runHomeOxygen args
  | "medicare-wheelchair-material-cy2028" :: _ => runWheelchairPayment args
  | "medicare-partd-lis-lower-copay-cy2028" :: _ => runLowIncomeDrugChange args
  | "hi-health-center-qi2603-medical" :: _ | "hi-health-center-quarterly-wrap" :: _ | "hi-health-center-annual-wrap" :: _ => runHawaiiHealthCenter args
  | "medicare-outpatient-therapy-2025" :: _ => runTherapy2025 args
  | "medicare-therapy-reprocessing-2018" :: _ => runTherapyRecovery args
  | "ct-qmb-physician-crossover" :: _ | "in-qmb-icn-before-july-2024" :: _ | "in-qmb-icn-from-july-2024" :: _ | "in-qmb-only-4095-correction" :: _ | "mi-qmb-professional-crossover" :: _ | "wi-qmb-part-b-crossover" :: _ | "wi-qmb-part-a-crossover" :: _ => runStatePlanCrossover args
  | "medicaid-dsh-national-exception" :: _ | "medicaid-dsh-national-roster-limit" :: _ => runMedicaidDSH args
  | "medicaid-dsh-2026-modified-hospital-limit" :: _ | "medicaid-dsh-2026-prior-year-increase" :: _ | "medicaid-dsh-2026-prior-state-recovery" :: _ => runDSHModernization args
  | "medicaid-dsh-pre-caa-limit" :: _ | "medicaid-dsh-post-caa-limit" :: _ | "tx-medicaid-dsh-fy2022-limit" :: _ | "tx-medicaid-dsh-fy2023-limit" :: _ | "tx-medicaid-dsh-fy2022-published-audit" :: _ | "medicaid-dsh-audit-clocks" :: _ | "medicaid-dsh-uninsured-hospital-service" :: _ => runMedicaidDSH args
  | "medicare-ground-ambulance-2025" :: _ => runGroundAmbulance args
  | "az-qmb-state-ffs" :: _ | "az-qmb-contractor" :: _ | "ne-qmb-june-2017" :: _ | "ne-qmb-july-2017" :: _ | "co-qmb-crossover-exceptions" :: _ | "co-nf-february-2000-adjustment" :: _ | "ri-qmb-inpatient-cost-ratio" :: _ | "vt-qmb-inpatient-crossover" :: _ | "co-oig-part-b-2011-2012" :: _ => runPayerCrossover args
  | "medicare-air-ambulance-2025" :: _ => runAirAmbulance args
  | "medicaid-military-hcbs-relocation-2030" :: _ => runMilitaryRelocation args
  | "ak-qmb-hospital-exception" :: _ | "de-qmb-plan-crossover" :: _ | "de-qmb-outpatient-upl" :: _ | "id-qmb-december-2015" :: _ | "nv-qmb-fee-limits" :: _ | "nv-qmb-inpatient-psychiatric" :: _ | "sd-qmb-office" :: _ | "sd-qmb-snf-daily" :: _ | "sd-qmb-drg-reconciliation" :: _ | "nv-hospital-crossover-reprocessing-2864" :: _ => runCoinsuranceCrossover args
  | "medicaid-interstate-provider-enrollment-2029" :: _ => runInterstateProvider args
  | "ks-qmb-spa17-012" :: _ | "ms-qmb-part-a-b-sharing" :: _ | "nh-qmb-form-and-facility" :: _ | "sc-qmb-comparison-base" :: _ | "sc-qmb-august-2011-processing" :: _ => runCrossoverComparisons args
  | "medicaid-dsh-federal-published-allotment" :: _ | "medicaid-dsh-earlier-preliminary-allotment" :: _ | "medicaid-dsh-quarterly-match-and-allotment" :: _ | "medicaid-dsh-national-reduction-schedule" :: _ | "medicaid-dsh-tennessee-statutory-allotment" :: _ | "medicaid-dsh-assigned-quarterly-reduction" :: _ => runDSHAllotment args
  | "ga-qmb-facility-ledger" :: _ | "me-qmb-listed-providers" :: _ | "nm-qmb-office-hospital" :: _ | "nd-qmb-professional-filing" :: _ | "wv-qmb-third-party-payment" :: _ | "me-crossover-failed-remittances-2001-2003" :: _ => runCrossoverLedgers args
  | "medicare-partd-expedited-determination-2009" :: _ | "medicare-partd-expedited-determination-2026" :: _ => runExpeditedDrug args
  | "medicaid-dsh-reported-net-expenditure" :: _ | "medicaid-dsh-allotment-report-screen" :: _ => runDSHExpenditure args
  | "mn-dsh-minnesotacare-priority" :: _ | "mn-dsh-coordinated-care-pool" :: _ | "mn-dsh-temporary-uncompensated-settlement" :: _ | "mn-dsh-temporary-enacted-calendar" :: _ => runMinnesotaDSH args
  | "medicare-partd-expedited-notice-2009" :: _ | "medicare-partd-expedited-notice-2026" :: _ => runExpeditedDrugNotice args
  | "medicare-home-health-initial-encounter-2025" :: _ | "medicare-home-health-initial-encounter-2026" :: _ => runHomeHealthEncounter args
  | "medicare-irf-pai-before-repeal" :: _ | "medicare-irf-pai-after-repeal" :: _ => runIrfAssessment args
  | "medicaid-historical-fmap-aspe" :: _ | "medicaid-fmap-fy1987-hold-harmless" :: _ => HistoricalFMAPCLI.run args
  | "tx-historical-part-b-crossover" :: _ | "tx-portable-xray-crossover" :: _ | "medicare-portable-xray-transport-allocation" :: _ | "medicare-jh-portable-xray-annual-rate" :: _ => runTexasCrossoverHistory args
  | "medicaid-published-annual-fmap" :: _ | "medicaid-published-disaster-fmap" :: _ |
    "medicaid-fmap-territory-fy2012-comparison" :: _ | "medicaid-fmap-louisiana-fy2013-revision" :: _ => runFMAPAnnual args
  | "medicare-part-b-standard-monthly-premium" :: _ | "medicare-part-b-published-surcharge" :: _ | "medicare-part-b-premium-letter-comparison" :: _ | "medicare-part-b-immunosuppressive-only-base" :: _ => runPartBPremiums args
  | "medicaid-fmap-utah-fy2018-original-filing" :: _ | "medicaid-fmap-utah-fy2018-correction-filing" :: _
    | "medicaid-fmap-utah-fy2018-correction" :: _ => runFMAPUtah args
  | "wi-medicaid-2020-copay-refund" :: _ | "wi-medicaid-2020-copay-limit" :: _ | "wi-badgercare-2020-ed-copay" :: _ => WisconsinCostSharingCLI.run args
  | "medicaid-dsh-imd-published-limit" :: _ | "medicaid-dsh-imd-reported-spending" :: _ => runDSHIMD args
  | "medicare-partd-lis-financial-tests" :: _ | "medicare-partd-lis-copayment" :: _ | "medicare-partd-lis-2027-table-comparison" :: _ => runPartDLowIncome args
  | "medicare-snf-pdpm-fy2025" :: _ => runSnfPDPM args
  | "il-qmb-part-b-crossover" :: _ | "ma-qmb-part-b-crossover" :: _ | "ma-qmb-ground-ambulance-2024" :: _ | "nj-qmb-part-b-crossover" :: _ | "pa-qmb-part-b-crossover" :: _ => runEasternCrossover args
  | "medicare-home-health-value-2025" :: _ => runHomeHealthValue args
  | "medicare-surgical-error-lines" :: _ | "medicaid-ppc-federal" :: _ | "fl-medicaid-outpatient-ppc-201207" :: _ => runPreventableConditions args
  | "al-qmb-part-b-crossover" :: _ | "mn-qmb-part-b-crossover" :: _ | "oh-qmb-part-b-hospital-crossover" :: _ => runAdditionalCrossover args
  | "medicare-ldct-screening" :: _ | "medicare-ldct-global-price-2025-jan" :: _ | "medicare-ldct-transition-review" :: _ => runLungScreening args
  | "ca-qmb-part-b-crossover" :: _ | "wa-qmb-part-b-crossover" :: _ => runPacificCrossover args
  | "medicare-irf-pps-fy2025" :: _ | "medicare-irf-outlier-fy2025" :: _ | "medicare-irf-outlier-reconciliation-fy2025" :: _ => runInpatientRehab args
  | "medicare-home-health-outlier-2025" :: _ | "medicare-home-health-pdgm-2025" :: _ => runHomeHealth args
  | "tx-qmb-inpatient-crossover" :: _ | "tx-qmb-part-b-crossover" :: _ | "fl-qmb-part-b-crossover" :: _ => runSouthernCrossover args
  | "ma-medicaid-epsdt-screen" :: _ | "medicaid-epsdt-followup" :: _ => runEPSDT args
  | "medicare-esrd-pps-2025" :: _ | "medicare-esrd-post-tdapa-comparison" :: _ => runDialysis args
  | "medicare-hospice-day-fy2025" :: _ => runHospice args
  | "ny-qmb-part-b-coinsurance" :: _ | "ny-qmb-physician-drug-correction" :: _ => runStateCrossover args
  | "medicare-clfs-specimen-collection" :: _ | "medicare-clfs-specimen-travel" :: _ => runLabCollection args
  | "medicaid-prenatal-tpl-transition" :: _ | "medicaid-ffs-third-party" :: _ | "ms-medicaid-tpl-override" :: _ | "ms-medicaid-tpl-recovery" :: _ | "ms-medicaid-tpl-patient-limit" :: _ => runThirdParty args
  | "ma-partc-risk-2025" :: _ | "ma-local-basic-payment-2025" :: _ => runAdvantageRisk args
  | "medicare-opps-apc-q1-2025" :: _ => runOutpatientAPC args
  | "ca-medi-cal-retail-rx-20250723" :: _ => runPharmacyClaim args
  | "medicaid-managed-care-mlr" :: _ => runMedicalLoss args
  | "medicaid-spa-access-review" :: _ => runAccessReview args
  | "medicare-part-a-cost-2024" :: _ | "medicare-part-a-cost-2025" :: _ | "medicare-part-a-cost-2026" :: _ => runPartACost args
  | "medicare-national-clfs" :: _ | "medicare-clfs-pap-minimum" :: _ => runLaboratoryPricing args
  | "part-d-four-party-allocation" :: _ | "part-d-manufacturer-discount" :: _ | "part-d-risk-corridor" :: _ => runDrugBenefit args
  | "medicaid-drug-quarterly-rebate" :: _ => runDrugRebate args
  | "medicaid-fmap-fy2025" :: _ | "medicaid-ffs-family-planning-fy2025" :: _ => runFederalMatch args
  | "ia-md-schedule-ffs" :: _ | "ia-md-schedule-qmb" :: _ => runStateFee args
  | "medicare-mcd-ncd-edition" :: _ | "medicare-mcd-lcd-edition" :: _ | "medicare-mcd-article-edition" :: _ | "medicare-acupuncture-national" :: _ => runCoverageEdition args
  | "medicare-ipps-table-pricing-fy2025" :: _ => runHospitalPricing args
  | "ia-medicaid-ffs-99213" :: _ | "ia-medicaid-qmb-99213" :: _ => runMedicaidClaim args
  | "medicare-pfs-published-2025-jan" :: _ => runPublishedFee args
  | "ca-calaim-prerelease-90d" :: _ => runDemonstration args
  | "medicare-snf-ordinary-transfer" :: _ => runSkilledNursing args
  | "sc-medicaid-short-term-psychiatric" :: _ => runStateInpatient args
  | "medicare-palmetto-vitamin-d" :: _ => runLocalCoverage args
  | "ma-local-rebate" :: _ | "part-d-standard-nonapplicable" :: _ | "part-d-reinsurance" :: _ => runPlanClaim args
  | "medicaid-inpatient-hospital-upl" :: _ | "medicaid-capitation-rate-range" :: _ => runRateReview args
  | "medicare-g0328-2024q4" :: _ => runMedicareClaim args
  | ["qmb-crossover", y, m, d, a, p, s, fee] =>
    let f ← if fee == "unknown" then pure none else some <$> natural fee
    let line := { Crossover.sample with
      approved := ← natural a
      medicarePaid := ← natural p
      sharing := ← natural s
      medicaidFee := f }
    printQmb (← natural y) (← natural m) (← natural d) line
  | ["medicare-ia-99213", site, charge] =>
    let amount := PhysicianFee.iowa99213 (← natural site) (← natural charge)
    IO.println s!"Iowa physician fee and allowed amount (cents), base shares (fifths of a cent): {repr amount}"
  | ["medicare-ipps-operating-fy2025", drg, wage] =>
    let amount := InpatientPayment.fy2025Base (← natural drg) (← natural wage)
    IO.println s!"IPPS base operating component (hundred-millionths of a cent): {repr amount}"
  | ["tricare-medicare-secondary", gross, medicare, other, sole] =>
    let amount := FederalCare.tricareSecondary .medicarePrimaryJointlyCovered (← natural gross)
      (← natural medicare) (← natural other) (← natural sole)
    IO.println s!"TRICARE secondary benefit (cents): {repr amount}"
  | ["va-community-rate", service, contract, medicare, alaska] =>
    let amount := FederalCare.vaCommunityRate (← vaService service) (← rate contract)
      (← rate medicare) (← rate alaska)
    IO.println s!"VA rate result (cents): {repr amount}"
  | ["ihs-purchased-outpatient", other, charges, negotiated, medicare, repriced, mfc] =>
    let amount := FederalCare.indianPurchasedPayment .authorizedPurchasedOutpatient (← resources other)
      (← natural charges) (← rate negotiated) (← rate medicare) (← rate repriced) (← rate mfc)
    IO.println s!"Purchased outpatient payment (hundredths of a cent): {repr amount}"
  | ["chip-family-cost-sharing", income, prior, allowed] =>
    let amount := StatePrograms.chipCharge (← natural income) (← natural prior) (← natural allowed)
    IO.println s!"Maximum additional family charge (cents): {repr amount}"
  | ["bhp-2015-rate-cell", ptc, csr] =>
    let amount := StatePrograms.bhp2015RateTwentiethCents (← natural ptc) (← natural csr)
    IO.println s!"Federal enrollee-month rate (twentieths of a cent): {amount}"
  | ["bhp-2026-federal-funding", income, fpl, ptc] =>
    let amount := StatePrograms.bhp2026RateTwentiethCents (← natural income) (← natural fpl) (← natural ptc)
    IO.println s!"Federal enrollee-month rate (twentieths of a cent): {repr amount}"
  | ["wa-cares-lifetime-balance", balance, approved] =>
    let ledger := StatePrograms.waCaresPayment (← natural balance) (← natural approved)
    IO.println s!"Provider payment and remaining beneficiary balance (cents): {repr ledger}"
  | _ => throw <| IO.userError "List supported payment methods and inputs with python3 scripts/payment_review.py list."

/-- The review entry point binds economic calculations to the event and source
editions named by the registry. Bare arithmetic calls retain their original API. -/
def main (args : List String) : IO Unit := do
  match args with
  | "review-context" :: context :: method :: inputs =>
    calculate (← Rules.ReviewContext.admitAndPrepare context method inputs)
  | _ => calculate args
