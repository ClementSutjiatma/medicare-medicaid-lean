-- Generated from exact CMS waiver-version matches by scripts/waiver_ages.py.
import Std
namespace Rules.Waivers
structure AgeBand where
  lower : Nat
  upper : Option Nat
  deriving Repr, DecidableEq

/-- Age condition of the stated subgroup only, by CMS directory node. -/
def publishedAgeBand : Nat → Option AgeBand
  -- AK  AK Adults with Physical and Developmental Disabilities Waiver (0262.R07.00)
  | 80951 => some ⟨21, none⟩
  -- AK  AK Children with Complex Medical Conditions Waiver (0263.R07.00)
  | 80956 => some ⟨0, some 21⟩
  -- AK  AK Individualized Supports Waiver (1566.R01.00)
  | 80971 => some ⟨0, none⟩
  -- AK  AK People with Intellectual and Developmental Disabilities Waiver (0260.R07.00)
  | 80961 => some ⟨0, none⟩
  -- AL  AL Community Waiver Program (1746.R00.00)
  | 127236 => some ⟨3, none⟩
  -- AL  AL HCBS Living at Home Waiver for Persons with Intellectual Disabilities (LAH) Waiver (0391.R05.00)
  | 80901 => some ⟨3, none⟩
  -- AL  AL Home and Community-Based Waiver for Persons with Intellectual Disabilities (0001.R10.00)
  | 80891 => some ⟨3, none⟩
  -- AL  AL SAIL Waiver (0241.R06.00)
  | 80896 => some ⟨18, some 63⟩
  -- AL  AL Technology Assisted (TA) Waiver (0407.R04.00)
  | 80906 => some ⟨21, none⟩
  -- AR  AR Autism Waiver (0936.R02.00)
  | 81026 => some ⟨1, some 7⟩
  -- AR  AR Community and Employment Support Waiver (0188.R06.00)
  | 81006 => some ⟨0, none⟩
  -- CA  CA HCBS Waiver for Californians with Developmental Disabilities (0336.R05.00)
  | 81051 => some ⟨0, none⟩
  -- CA  CA Home and Community Based Alternatives Waiver (0139.R06.00)
  | 81056 => some ⟨0, none⟩
  -- CA  CA Medi-Cal Waiver Program (MCWP) (0183.R06.00)
  | 81061 => some ⟨0, none⟩
  -- CA  CA Multipurpose Senior Services Program Waiver (0141.R07.00)
  | 81076 => some ⟨60, none⟩
  -- CA  CA Self-Determination Program for Individuals with Developmental Disabilities (1166.R02.00)
  | 81096 => some ⟨0, none⟩
  -- CO  CO Children's Extensive Support (CES) Waiver (4180.R06.00)
  | 81141 => some ⟨0, some 17⟩
  -- CO  CO Developmental Disabilities (HCBS-DD) Waiver (0007.R09.00)
  | 81151 => some ⟨18, none⟩
  -- CO  CO HCBS Waiver for Community Mental Health Supports (CMHS) (0268.R06.00)
  | 81106 => some ⟨18, none⟩
  -- CO  CO Persons with Brain Injury (HCBS-BI) Waiver (0288.R06.00)
  | 81111 => some ⟨16, none⟩
  -- CO  CO Supported Living Services (SLS) Waiver (0293.R06.00)
  | 81146 => some ⟨18, none⟩
  -- CT  CT ABI II Waiver (1085.R02.00)
  | 81241 => some ⟨18, none⟩
  -- CT  CT Acquired Brain Injury (ABI) Waiver (0302.R05.00)
  | 81186 => some ⟨18, none⟩
  -- CT  CT Home and Community Based Services Waiver for Elders (0140.R08.00)
  | 81201 => some ⟨65, none⟩
  -- CT  CT Home and Community Supports Waiver for Persons with Autism (0993.R02.00)
  | 81216 => some ⟨3, none⟩
  -- CT  CT Katie Beckett Waiver (4110.R08.00)
  | 81231 => some ⟨0, some 22⟩
  -- CT  CT Mental Health Waiver (0653.R03.00)
  | 81226 => some ⟨22, none⟩
  -- CT  CT Personal Care Assistance Waiver (0301.R06.00)
  | 81196 => some ⟨18, some 64⟩
  -- DC  DC Individual and Family Support (IFS) Waiver (1766.R01.00)
  | 103596 => some ⟨18, none⟩
  -- DC  DC People with Intellectual and Developmental Disabilities (IDD) Waiver (0307.R05.00)
  | 81281 => some ⟨18, none⟩
  -- DE  DE DDDS Lifespan Waiver (0009.R09.00)
  | 81266 => some ⟨12, none⟩
  -- FL  FL Developmental Disabilities Individual Budgeting Waiver (0867.R03.00)
  | 81351 => some ⟨3, none⟩
  -- FL  FL Familial Dysautonomia Waiver (40205.R04.00)
  | 81356 => some ⟨3, some 64⟩
  -- FL  FL Model Waiver (40166.R06.00)
  | 81361 => some ⟨0, some 20⟩
  -- GA  GA Comprehensive Supports Waiver Program (0323.R06.00)
  | 81431 => some ⟨5, none⟩
  -- GA  GA Independent Care Waiver Program (ICWP) (4170.R07.00)
  | 81436 => some ⟨21, some 64⟩
  -- GA  GA New Options Waiver (NOW) (0175.R07.00)
  | 81416 => some ⟨0, none⟩
  -- HI  HI HCB Services for People with Intellectual and Developmental Disabilities (I/DD) Waiver (0013.R09.00)
  | 81446 => some ⟨0, none⟩
  -- IA  IA Children's Mental Health Waiver (0819.R03.00)
  | 81671 => some ⟨0, some 17⟩
  -- IA  IA Home and Community Based Services - Brain Injury (BI) Waiver (0299.R06.00)
  | 81691 => some ⟨0, none⟩
  -- IA  IA Home and Community Based Services - Health and Disability (HD) Waiver (4111.R08.00)
  | 81666 => some ⟨0, some 64⟩
  -- IA  IA Home and Community Based Services - Physical Disability Waiver (0345.R05.00)
  | 81661 => some ⟨18, some 64⟩
  -- IA  IA Home and Community Based Services – AIDS/HIV Waiver (0213.R07.00)
  | 81686 => some ⟨0, none⟩
  -- IA  IA Home and Community Based Services – Elderly Waiver (4155.R07.00)
  | 81676 => some ⟨65, none⟩
  -- IA  IA Home and Community Based Services – Intellectual Disabilities (ID) Waiver (0242.R07.00)
  | 81681 => some ⟨0, none⟩
  -- ID  ID Adult Developmental Disabilities Waiver (0076.R07.00)
  | 81466 => some ⟨18, none⟩
  -- IL  IL Persons with Disabilities Waiver (0142.R08.00)
  | 81556 => some ⟨0, some 59⟩
  -- IL  IL Adults with Developmental Disabilities Waiver (0350.R05.00)
  | 81531 => some ⟨18, none⟩
  -- IL  IL Medically Fragile, Technology Dependent Waiver (0278.R06.00)
  | 81541 => some ⟨0, none⟩
  -- IL  IL Persons with Brain Injury Waiver (0329.R05.00)
  | 81536 => some ⟨0, none⟩
  -- IL  IL Persons with HIV or AIDS (0202.R07.00)
  | 81546 => some ⟨0, none⟩
  -- IL  IL Residential Waiver for Children and Young Adults with Developmental Disabilities (0473.R03.00)
  | 81566 => some ⟨3, some 21⟩
  -- IN  IN Community Integration and Habilitation Waiver (0378.R05.00)
  | 81616 => some ⟨0, none⟩
  -- IN  IN Family Supports Waiver (0387.R05.00)
  | 81621 => some ⟨0, none⟩
  -- IN  IN Health & Wellness Waiver (0210.R07.00)
  | 81606 => some ⟨0, some 59⟩
  -- IN  IN Traumatic Brain Injury Waiver (4197.R05.00)
  | 81601 => some ⟨0, none⟩
  -- KS  KS Autism Waiver (0476.R03.00)
  | 81751 => some ⟨0, some 5⟩
  -- KS  KS HCBS Brain Injury Waiver (4164.R07.00)
  | 81726 => some ⟨0, some 64⟩
  -- KS  KS HCBS Intellectual Disabilities and Developmental Disabilities (I/DD) Waiver (0224.R07.00)
  | 81731 => some ⟨5, none⟩
  -- KS  KS Home and Community Based Services for the Frail Elderly Waiver (0303.R06.00)
  | 81741 => some ⟨65, none⟩
  -- KS  KS Physical Disability Waiver (0304.R06.00)
  | 81736 => some ⟨16, some 64⟩
  -- KS  KS Serious Emotional Disturbance (SED) Waiver (0320.R05.00)
  | 81746 => some ⟨4, some 18⟩
  -- KS  KS Technology Assisted Waiver (4165.R07.00)
  | 81721 => some ⟨0, some 21⟩
  -- KY  KY Acquired Brain Injury Waiver (0333.R05.00)
  | 81761 => some ⟨18, none⟩
  -- KY  KY Acquired Brain Injury – Long Term Care Waiver (0477.R03.00)
  | 81786 => some ⟨18, none⟩
  -- KY  KY Community Health for Improved Lives and Development (CHILD) Waiver (2486.R00.00)
  | 186016 => some ⟨0, some 21⟩
  -- KY  KY Michelle P. Waiver (0475.R03.00)
  | 81781 => some ⟨18, none⟩
  -- KY  KY Model Waiver II (40146.R08.00)
  | 81776 => some ⟨0, none⟩
  -- KY  KY Supports for Community Living Waiver (0314.R05.00)
  | 81771 => some ⟨3, none⟩
  -- LA  LA New Opportunities Waiver (NOW) (0401.R04.00)
  | 81846 => some ⟨3, none⟩
  -- LA  LA Residential Options Waiver (ROW) (0472.R03.00)
  | 81826 => some ⟨0, none⟩
  -- MA  MA Acquired Brain Injury Non-Residential Habilitation (ABI – N) Waiver (40702.R03.00)
  | 82011 => some ⟨22, none⟩
  -- MA  MA Acquired Brain Injury with Residential Habilitation (ABI – RH) Waiver (40701.R03.00)
  | 82016 => some ⟨22, none⟩
  -- MA  MA Adult Supports Waiver (0828.R03.00)
  | 82031 => some ⟨22, none⟩
  -- MA  MA Community Living Waiver (0826.R03.00)
  | 82021 => some ⟨22, none⟩
  -- MA  MA Intensive Supports Waiver (0827.R03.00)
  | 82026 => some ⟨22, none⟩
  -- MA  MA Traumatic Brain Injury (TBI) Waiver (0359.R05.00)
  | 82041 => some ⟨18, none⟩
  -- MD  MD Brain Injury Waiver (40198.R05.00)
  | 81966 => some ⟨22, none⟩
  -- MD  MD Community Pathways Waiver (0023.R08.00)
  | 81941 => some ⟨0, none⟩
  -- MD  MD Model Waiver for Fragile Children (40118.R08.00)
  | 81936 => some ⟨0, none⟩
  -- MD  MD Waiver for Children with Autism Spectrum Disorder (0339.R05.00)
  | 81946 => some ⟨1, some 21⟩
  -- ME  ME Home and Community Based Services for Members with Brain Injury Waiver (1082.R02.00)
  | 81911 => some ⟨18, none⟩
  -- ME  ME Home and Community Services for Adults with Intellectual Disabilities or Autism Spectrum Disorder Waiver (0159.R08.00)
  | 81896 => some ⟨18, none⟩
  -- ME  ME Support Services for Adults with Intellectual Disabilities or Autism Spectrum Disorder Waiver (0467.R04.00)
  | 81901 => some ⟨18, none⟩
  -- MI  MI Children's Waiver Program (4119.R07.00)
  | 82086 => some ⟨0, some 17⟩
  -- MI  MI Habilitation Supports Waiver (0167.R07.00)
  | 82091 => some ⟨0, none⟩
  -- MI  MI Waiver for Children with Serious Emotional Disturbances (0438.R04.00)
  | 82081 => some ⟨0, some 21⟩
  -- MN  MN Brain Injury (BI) Waiver (4169.R07.00)
  | 82166 => some ⟨0, some 64⟩
  -- MN  MN Community Access for Disability Inclusion (CADI) Waiver (0166.R08.00)
  | 82181 => some ⟨0, some 64⟩
  -- MN  MN Community Alternative Care (CAC) Waiver (4128.R08.00)
  | 82171 => some ⟨0, some 64⟩
  -- MN  MN Developmental Disabilities (DD) Waiver (0061.R08.00)
  | 82186 => some ⟨0, none⟩
  -- MN  MN Elderly Waiver (0025.R09.00)
  | 82161 => some ⟨65, none⟩
  -- MO  MO Adult Day Care Waiver (1021.R03.00)
  | 82336 => some ⟨18, some 63⟩
  -- MO  MO AIDS Waiver (0197.R07.00)
  | 82291 => some ⟨21, none⟩
  -- MO  MO Children with Developmental Disabilities (MOCDD) Waiver (4185.R06.00)
  | 82306 => some ⟨0, some 17⟩
  -- MO  MO Developmental Disabilities (DD) Comprehensive Waiver (0178.R07.00)
  | 82316 => some ⟨0, none⟩
  -- MO  MO Division of Developmental Disabilities (DD) Community Support Waiver (0404.R04.00)
  | 82321 => some ⟨0, none⟩
  -- MO  MO Independent Living Waiver (0346.R05.00)
  | 82301 => some ⟨18, some 64⟩
  -- MO  MO Partnership for Hope Waiver (0841.R03.00)
  | 82311 => some ⟨0, none⟩
  -- MS  MS Intellectual Disabilities and Developmental Disabilities (ID/DD) Waiver (0282.R06.00)
  | 82241 => some ⟨0, none⟩
  -- MS  MS Traumatic Brain Injury and Spinal Cord Injury Waiver (0366.R05.00)
  | 82251 => some ⟨0, none⟩
  -- MT  MT Home and Community Based Waiver for Individuals with Developmental Disabilities (0208.R07.00)
  | 82381 => some ⟨0, none⟩
  -- MT  MT Severe and Disabling Mental Illness Home and Community Based Services Waiver (0455.R03.00)
  | 82396 => some ⟨18, none⟩
  -- NC  NC Community Alternatives Program for Children Waiver (4141.R07.00)
  | 82751 => some ⟨0, some 20⟩
  -- NC  NC Innovations Waiver (0423.R04.00)
  | 82756 => some ⟨0, none⟩
  -- NC  NC Traumatic Brain Injury (TBI) Waiver (1326.R01.00)
  | 82771 => some ⟨18, none⟩
  -- ND  ND Autism Spectrum Disorder (ASD) Birth through Twenty Waiver (0842.R03.00)
  | 82786 => some ⟨0, some 20⟩
  -- ND  ND Children's Hospice Waiver (0834.R03.00)
  | 82781 => some ⟨0, some 21⟩
  -- ND  ND Medicaid Waiver for Medically Fragile Children (0568.R04.00)
  | 82806 => some ⟨3, some 21⟩
  -- ND  ND Traditional IID/DD Home and Community Based Services Waiver (0037.R09.00)
  | 82796 => some ⟨0, none⟩
  -- NE  NE Comprehensive Developmental Disabilities Services Waiver (4154.R07.00)
  | 82446 => some ⟨0, none⟩
  -- NE  NE Developmental Disabilities Day Services Waiver for Adults (0394.R04.00)
  | 82466 => some ⟨21, none⟩
  -- NE  NE Traumatic Brain Injury Waiver (40199.R05.00)
  | 82451 => some ⟨18, none⟩
  -- NH  NH Developmental Disabilities Waiver (0053.R08.00)
  | 82526 => some ⟨0, none⟩
  -- NH  NH In Home Supports for Children with Developmental Disabilities (0397.R05.00)
  | 82536 => some ⟨0, some 21⟩
  -- NH  NH Acquired Brain Disorder Waiver (4177.R07.00)
  | 82531 => some ⟨22, none⟩
  -- NM  NM Developmental Disabilities Waiver Program (0173.R08.00)
  | 82616 => some ⟨0, none⟩
  -- NM  NM Medically Fragile Waiver (0223.R07.00)
  | 82641 => some ⟨0, none⟩
  -- NM  NM Mi Via - ICF/IDD Waiver (0448.R04.00)
  | 82626 => some ⟨0, none⟩
  -- NV  NV HCBS Waiver for Individuals with Intellectual and Developmental Disabilities (0125.R08.00)
  | 82501 => some ⟨0, none⟩
  -- NV  NV Waiver for the Frail Elderly (0152.R08.00)
  | 82511 => some ⟨65, none⟩
  -- NY  NY Traumatic Brain Injury (TBI) Waiver (0269.R05.00)
  | 82671 => some ⟨18, none⟩
  -- OH  OH Home Care Waiver (0337.R06.00)
  | 82826 => some ⟨0, some 59⟩
  -- OH  OH Individual Options (IO) Waiver (0231.R06.00)
  | 82836 => some ⟨0, none⟩
  -- OH  OH Level One Waiver (0380.R05.00)
  | 82871 => some ⟨0, none⟩
  -- OH  OH OhioRISE Waiver (2226.R00.00)
  | 137336 => some ⟨0, some 20⟩
  -- OH  OH Self Empowered Life Funding (SELF) Waiver (0877.R03.00)
  | 82861 => some ⟨0, none⟩
  -- OK  OK Community Waiver (0179.R08.00)
  | 82916 => some ⟨3, none⟩
  -- OK  OK Homeward Bound Waiver (0399.R05.00)
  | 82921 => some ⟨21, none⟩
  -- OK  OK In-Home Supports Waiver for Adults (0343.R05.00)
  | 82931 => some ⟨18, none⟩
  -- OK  OK In-Home Supports Waiver for Children (0351.R05.00)
  | 82926 => some ⟨3, some 17⟩
  -- OK  OK Medically Fragile Waiver (0811.R03.00)
  | 82936 => some ⟨19, none⟩
  -- OR  OR Behavioral (ICF/IDD) Model Waiver (40194.R05.00)
  | 82976 => some ⟨0, some 17⟩
  -- OR  OR Children’s HCBS Waiver (0117.R07.00)
  | 82966 => some ⟨0, some 17⟩
  -- OR  OR Medically Fragile (Hospital) Model Waiver (40193.R05.00)
  | 82971 => some ⟨0, some 17⟩
  -- OR  OR Medically Involved Children's Waiver (MICW) (0565.R04.00)
  | 82961 => some ⟨0, some 17⟩
  -- PA  PA Adult Autism Waiver (0593.R04.00)
  | 83056 => some ⟨21, none⟩
  -- PA  PA Medicaid Waiver for Infants, Toddlers and Families (0324.R06.00)
  | 83051 => some ⟨0, some 2⟩
  -- PA  PA OBRA Waiver (0235.R07.00)
  | 83061 => some ⟨18, some 59⟩
  -- SC  SC Community Supports (CS) Waiver (0676.R03.00)
  | 83106 => some ⟨0, none⟩
  -- SC  SC Head and Spinal Cord Injury (HASCI) Waiver (0284.R06.00)
  | 83121 => some ⟨0, none⟩
  -- SC  SC HIV/AIDS Waiver (0186.R08.00)
  | 83136 => some ⟨0, none⟩
  -- SC  SC Intellectual Disability and Related Disabilities (ID/RD) Waiver (0237.R06.00)
  | 83131 => some ⟨0, none⟩
  -- SC  SC Mechanical Ventilator Dependent Waiver (40181.R06.00)
  | 83116 => some ⟨21, none⟩
  -- SC  SC Medically Complex Children Waiver (0675.R03.00)
  | 83111 => some ⟨0, some 21⟩
  -- SD  SD CHOICES Waiver (0044.R09.00)
  | 83186 => some ⟨0, none⟩
  -- SD  SD Family Support 360 Waiver (0338.R05.00)
  | 83176 => some ⟨0, none⟩
  -- TN  TN Comprehensive Aggregate Cap Home and Community Based Services (CAC) Waiver (0357.R05.00)
  | 83216 => some ⟨0, none⟩
  -- TX  TX Community Living Assistance & Support Services (CLASS) Waiver (0221.R07.00)
  | 83256 => some ⟨0, none⟩
  -- TX  TX Deaf Blind with Multiple Disabilities Waiver (0281.R06.00)
  | 83271 => some ⟨0, none⟩
  -- TX  TX Home and Community-Based Services (HCS) Program Waiver (0110.R08.00)
  | 83251 => some ⟨0, none⟩
  -- TX  TX Home Living Program Waiver (0403.R04.00)
  | 83276 => some ⟨0, none⟩
  -- TX  TX Medically Dependent Children Program (MDCP) Waiver (0181.R07.00)
  | 83236 => some ⟨0, some 20⟩
  -- TX  TX Youth Empowerment Services (YES) Waiver (0657.R03.00)
  | 83241 => some ⟨3, some 18⟩
  -- UT  UT Acquired Brain Injury (ABI) Waiver (0292.R06.00)
  | 83331 => some ⟨18, none⟩
  -- UT  UT Community Supports Waiver for Individuals with Intellectual Disabilities and Other Related Conditions (0158.R08.00)
  | 83341 => some ⟨0, none⟩
  -- UT  UT Community Transitions Waiver (1666.R01.00)
  | 100591 => some ⟨0, none⟩
  -- UT  UT Medically Complex Children’s Waiver (1246.R02.00)
  | 83376 => some ⟨0, some 19⟩
  -- UT  UT Waiver for Individuals Age 65 or Older (0247.R07.00)
  | 83346 => some ⟨65, none⟩
  -- UT  UT Waiver for Technology Dependent, Medically Fragile Individuals (40183.R06.00)
  | 83326 => some ⟨0, some 20⟩
  -- VA  VA Building Independence Waiver (0430.R04.00)
  | 83406 => some ⟨18, none⟩
  -- VA  VA Community Living Waiver (0372.R05.00)
  | 83396 => some ⟨0, none⟩
  -- VA  VA Family and Individual Support Waiver (0358.R05.00)
  | 83401 => some ⟨0, none⟩
  -- WA  WA Basic Plus Waiver (0409.R04.00)
  | 83481 => some ⟨0, none⟩
  -- WA  WA Children's Intensive In-Home Behavioral Support Waiver (40669.R03.00)
  | 83466 => some ⟨8, some 20⟩
  -- WA  WA Community Protection Waiver (0411.R04.00)
  | 83471 => some ⟨18, none⟩
  -- WA  WA Core Waiver (0410.R04.00)
  | 83476 => some ⟨0, none⟩
  -- WI  WI Children's Long-Term Support Waiver Program (0414.R05.00)
  | 83586 => some ⟨0, some 21⟩
  -- WV  WV Intellectual and Developmental Disability Waiver (0133.R08.00)
  | 83541 => some ⟨3, none⟩
  -- WV  WV Traumatic Brain Injury (TBI) Waiver (0876.R03.00)
  | 83551 => some ⟨3, none⟩
  | _ => none

def ageCondition (node ageYears : Nat) : Option Bool := do
  let band ← publishedAgeBand node
  return band.lower ≤ ageYears && band.upper.all (ageYears ≤ ·)

theorem unknown_waiver (n age : Nat) (h : publishedAgeBand n = none) :
    ageCondition n age = none := by simp [ageCondition, h]
end Rules.Waivers
