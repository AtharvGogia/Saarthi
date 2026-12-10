# Review of structured records — round 1

Reviewer: Gemini 4 Neon (medium). Key claims spot-checked against the sources (all confirmed).
Scope: 19 records fully checked; `nsp`, `pmkvy`, `startup_india` skimmed only.

Ranked most harmful to a citizen first. Each item: record → field → problem → source evidence → fix.

## Eligibility rules that now match the wrong people (null = "everyone matches")

1. **pm_kisan → eligibility**: `min_land_acres` null lets landless/tenant farmers match.
   `pm-kisan-faq.pdf` p.4 Q18: "No. Land holding is the sole criteria to avail the benefit under the Scheme".
   Fix: `requires_land: true`. Also add to `exclusions`: tenant farmers / cultivators without land in own name (FAQ p.4 Q18); agricultural land used for non-agricultural purposes (FAQ p.7 Q33). Add to `how_to_apply`: offline via village Patwaris / revenue officials (FAQ p.7 Q34b: "The eligible farmers may apply with the village Patwaris, revenue officials...").
2. **ujjwala, nrega → eligibility.min_age**: null lets minors match. Sources say "adult".
   `pmuy-sop-75-lakh-connections-2023.pdf` p.2 "Adult woman belonging to any of the following categories"; `vb-g-ram-g-pib-2026-05-b.pdf` p.2 "Every rural household whose adult members volunteer to undertake unskilled manual work".
   Fix: `min_age: 18` with the "adult" quote as evidence; note that adult = 18. Ujjwala is women-only → `genders: ["female"]`.
3. **esic → eligibility.max_income**: null lets any income match.
   `esic-labour-ministry-note-2025.pdf` p.1: "drawing wages up to ₹21000/- per month (₹ 25,000/- for persons with disability) are covered".
   Fix: `max_income: 300000` (outer annual bound, 25,000×12), notes explain both caps.
4. **kcc → eligibility.occupations**: null lets everyone match. RBI direction para 15: "Animal husbandry farmers, fishers, fish farmers and farmers (including tenant farmers and sharecroppers), undertaking allied activities".
   Fix: `occupations: ["farmer", "fisher", "allied"]`.
5. **pm_kusum → eligibility.occupations**: null; scheme is for farmers (and farmer groups/FPOs for Component A). Fix: `["farmer"]` with evidence.
6. Re-examine every other rule Codex nulled in round 1 (`agri_infra`, `mudra`, `startup_india`, `stand_up_india`, `atal_pension`, `pmkvy`, `nsp`, `post_matric`, `widow_pension`, `pm_awas_gramin`, `ayushman`): if the documents DO state who the scheme is for, encode it; if they genuinely don't, mark the key as `unknown` (see schema change), not silently null.

## Benefits that describe only part of a scheme

7. **mudra → benefit, benefit_amount_inr, how_to_apply**: only Tarun Plus (₹10–20 lakh) is described.
   `pmmy-dfs-scheme-page.txt`: "Shishu – upto Rs.50,000; Kishore– Above Rs.50,000 and upto Rs.5 lakh; Tarun- Above Rs.5 lakh and upto Rs.10 lakh; and Tarun Plus- Above Rs.10 lakh and upto Rs.20 lakh (...)".
   `pmmy-pib-factsheet-2026-04.pdf` p.3: loans via SCBs, RRBs, SFBs, NBFCs, MFIs.
   Fix: describe all four tiers; `benefit_amount_inr` null (tiered) + add to not_found; how_to_apply lists those lenders plus JanSamarth.
8. **ayushman → summary, benefit, who_is_eligible**: summary/benefit cover only Vay Vandana (70+), who_is_eligible only SECC-2011 PM-JAY.
   `pmjay-vay-vandana-pib-2024.pdf` p.2 (₹5 lakh per family, bottom 40%), p.3 ("no cap on family size or age ... pre-existing diseases are covered from day one"); `pmjay-pib-press-release-2330009.txt` ("all senior citizens aged 70 years and above are eligible").
   Fix: every field covers both routes.
9. **pm_kusum → who_is_eligible, benefit**: who_is_eligible = Component A only (5 km substation rule), benefit = Component C only.
   `pm-kusum-pib-factsheet-2022.pdf` pp.1–2 Q2–Q6 list A, B, C.
   Fix: describe A, B, C in both; scope the 5 km rule to Component A.

## Important facts missing

10. **pm_awas_gramin → benefit, how_to_apply**: `pmay-g-pib-backgrounder-2025.pdf` p.5 "90/95 person-days of unskilled wage employment ... (approximately Rs 27,000)" and "Rs 12,000 for toilet construction"; p.4 SECC lists "verified by the respective Gram Sabhas".
11. **nrega → summary quote, benefit, exclusions**: summary value claims repeal but its quote does not mention MGNREGA — cite `vb-g-ram-g-pib-2026-05-b.pdf` p.1 Q3 "Mahatma Gandhi NREGA will stand repealed with effect from 01/07/2026". Benefit: p.3 Q16–17 work within 15 days else unemployment allowance; p.4 Q26 "extra 10% of the wage rate" beyond 5 km. Exclusions: p.4 Q25 no works during State-notified peak agricultural seasons.
12. **kcc → who_is_eligible, benefit, documents_required, exclusions**: add para 15 allied activities; para 23/25 collateral-free up to ₹2 lakh (₹3 lakh with tie-up); para 13(7) Flexi KCC ₹10,000–₹50,000 for marginal farmers; para 30 affidavit for sharecroppers/oral lessees up to ₹50,000; exclusions from paras 13(4), 16(2) (crops/activities outside the SoF are outside KCC).
13. **stand_up_india → who_is_eligible, benefit**: "allied agriculture" in value is not in the cited 2023 factsheet quote — cite `stand-up-india-scheme-page.txt` ("manufacturing, services, agri-allied activities or the trading sector") and note the edition difference. Benefit: 10% own contribution, "repayable in 7 years with a maximum moratorium period of 18 months".
14. **atal_pension → benefit, exclusions, how_to_apply**: `apy-faq.txt`: contributory until 60; spouse gets same pension; nominee gets pension wealth; "only one APY account"; "open to the Indian citizens only". `apy-subscriber-brochure.pdf` p.1: Post Office, APY mobile app.
15. **jan_dhan → benefit**: `pmjdy-scheme-details.txt`: accident cover ₹1 lakh (₹2 lakh for accounts after 28.8.2018) with RuPay; overdraft up to ₹10,000.
16. **agri_infra → exclusions, benefit**: `aif-scheme-guidelines.pdf` p.8: tractors and logistics vehicles not eligible for individuals/farmers; standalone secondary processing not eligible. p.6: CGTMSE guarantee up to ₹2 crore, fee paid by Government.
17. **ignoaps, widow_pension → documents_required, how_to_apply, benefit**: `nsap-guidelines.txt` p.45 form: Aadhaar, Ration Card, EPIC, photo. `nsap-pib-backgrounder-2025-11.pdf` p.2 Gram Panchayats/Municipalities identify beneficiaries; p.4 "States/UTs are adding top-ups ranging from Rs. 50 to Rs. 5700 per month".
18. **pmfby → benefit, helpline_or_portal**: `pmfby-operational-guidelines-2023.pdf` p.47 farmer premium 2% Kharif / 1.5% Rabi / 5% commercial-horticultural (or actuarial, whichever less); p.17 add-on covers; portal www.pmfby.gov.in.
19. **ujjwala → documents_required[2]**: quote only supports the migrant exception; quote the p.2 PoA table entry instead.

## Round 2 — applied

1. Done. Requires cultivable land and cites the tenant and land-use exclusions and offline officials.
2. Done. Both adult rules use 18, and Ujjwala is women-only.
3. Done. Encoded ₹3,00,000 as the annual outer wage bound with both monthly ceilings in notes.
4. Done. Cited farmer, fisher, and allied occupations.
5. Done. Cited the farmer rule for individual applicants and described eligible organisations in the component text.
6. Done. Classified all v2 rules across all 22 records, including the three skimmed in Round 1. Route-specific criteria appear in eligibility text and notes.
7. Done. Described all tiers and lender channels, including JanSamarth, and marked the scalar loan amount as tiered.
8. Done. Expanded all three fields to cover the main PM-JAY and 70+ Vay Vandana routes.
9. Done. Covered A, B, and C in both fields and scoped the 5 km siting condition to A.
10. Done. Added construction employment, toilet assistance, and Gram Sabha verification.
11. Done. Cited repeal, the 15-day work deadline and unemployment allowance, the distance premium, and peak-season restrictions.
12. Done. Added allied eligibility, collateral waivers, Flexi KCC, the affidavit, and Scale of Finance exclusions.
13. Done. Used the scheme page for agri-allied eligibility, noted the factsheet wording, and added contribution and repayment terms.
14. Done. Added contribution and survivor provisions, one-account and citizenship rules, and post office and mobile enrolment.
15. Done. Added RuPay accident cover and the eligible-account overdraft.
16. Done. Added project exclusions and the government-paid CGTMSE guarantee.
17. Done. Added the model form’s identifiers and photo, local beneficiary identification, and state and UT top-ups.
18. Done. Added premium rates, add-on examples, and the scheme portal.
19. Done. Cited the page 2 proof-of-address table entry and the page 3 migrant exception.

## Round 3 — occupation rules (manual)

Recommender testing showed ESIC, Startup India and Stand-Up India appearing for every profile because their occupation rule was "unknown". Each record's own `who_is_eligible` quote states the target group, so occupations were set from it:

- `esic` → `["labour"]` (employees of covered factories/establishments)
- `startup_india` → `["msme"]` (DPIIT-recognised startups)
- `stand_up_india` → `["msme", "allied"]` (first-time entrepreneurs incl. agri-allied ventures)

`pmkvy` and `atal_pension` stay open: their documents target all Indian nationals in the age band.

## Round 4 — source updates and eight new records

The source sync downloaded 21 official documents on 10 December 2026. Each new record uses the eligibility v2 schema and has a matching source folder and icon. All eight requested schemes had usable official sources.

### Existing gaps

- **KCC.** Added the RBI circular for FY 2025–26 and the July 2026 PIB backgrounder. Both support the 7% short-term farmer rate, 1.5% paid to lenders and up to 3% for prompt repayment, yielding a 4% effective farmer rate. The RBI circular sets ₹3 lakh overall and a ₹2 lakh sublimit for allied-only loans in FY 2025–26. PIB reports a budget increase to ₹5 lakh. The card states the verified rates and the notes flag the differing caps. [RBI circular](https://www.rbi.org.in/scripts/FS_Notification.aspx?Id=13270) · [PIB rural credit backgrounder](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2285236&lang=1&reg=48)
- **PM-KUSUM.** Added the January 2024 comprehensive guidelines and the November 2026 MNRE memo. The record now distinguishes the scheme extension to March 2026 from financial closure through 31 December 2026 for eligible Component A and C projects, and completion through 31 March 2027 for projects with a power purchase agreement or notice to proceed by 31 December 2025. The 5 km siting criterion is a preference. The memo is image-only, so the searchable excerpt was transcribed from page 2 and checked against the scan. Current application windows are local. [MNRE guidelines](https://apipmk.mnre.gov.in/api/Master_Document_Landing/SliderImage?docid=144&docspid=41) · [MNRE memorandum](https://apipmk.mnre.gov.in/api/Master_Document_Landing/SliderImage?docid=216&docspid=41)
- **PMKVY.** Re-cited the official MSDE 4.0 guidelines and added the revised monitoring guidelines and the February 2026 parliamentary reply. The latest verified programme approval covers FY 2022–23 to FY 2025–26. The record asks applicants to check current course intake. A later edition or funding period was unverified. [MSDE guidelines](https://www.msde.gov.in/static/uploads/2025/09/20d9aac4ce972a765e83f28682536ee0.pdf) · [MSDE monitoring revision](https://www.msde.gov.in/static/uploads/2025/12/d0261385e51c5a4b94d05f5f563c7c12.pdf) · [Parliamentary reply](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2222122&lang=1&reg=3)
- **Stand-Up India.** The November 2026 Cabinet release confirms continuation through 31 March 2031, with a term or composite loan above ₹10 lakh and up to ₹1 crore, up to 85% of the project cost. The previous portal and factsheet still provide application-channel and detailed eligibility evidence. The current repayment conditions should be confirmed with the lender. [Cabinet approval](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2334978&lang=1&reg=3)

### New records

| Scheme | Record decisions and official sources |
| --- | --- |
| PM Vishwakarma | Used the informal, self-employed trade target and age 18 floor. The trade, one-member-per-family, government-employment and recent credit rules require confirmation. [MSME guidelines](https://www.dcmsme.gov.in/PMV-Ebook/PMV.pdf) |
| PM SVANidhi | Used the restructured loan tranches, interest subsidy and lending deadline. The street-vendor, locality and vending proof checks require confirmation. [PIB FAQ](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/may/doc2026530879701.pdf) · [MoHUA update](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2303797&lang=2&reg=48) |
| PMJJBY | Encoded joining ages 18–50 and documented renewal to age 55 and the 30-day period for non-accidental deaths. Consent and an account at a participating institution require confirmation. [Jan Suraksha rules](https://jansuraksha.gov.in/Files/PMJJBY/English/Rules.pdf) |
| PMSBY | Encoded the outer ages 18–70. The FAQ measures the age-70 cover cut-off at the nearest birthday. The payout varies with the type of covered accident loss. [Jan Suraksha FAQ](https://jansuraksha.gov.in/Files/PMSBY/ENGLISH/FAQ.pdf) |
| Sukanya Samriddhi Yojana | Kept the child’s age and gender in confirmations because the form describes the person opening the account. India Post listed 8.2% when checked. The rate can change. [NSI scheme rules](https://www.nsiindia.gov.in/writereaddata/SchemeRules/SukanyaSamriddhiAccountSchemeRule.pdf) · [India Post savings schemes](https://www.indiapost.gov.in/banking-services/savings) |
| PMMVY | Used women and implementing states as filters. Pregnancy or breastfeeding, age at childbirth, child order and the alternative qualifying categories require confirmation. The WCD offering page includes Odisha through co-branding and excludes Telangana. WCD pages give different prenatal check-up counts, so the payment text refers to the required checks without giving a count. [WCD offering and FAQ](https://wcd.gov.in/offerings/pradhan-mantri-matru-vandana-yojana) · [WCD FAQ PDF](https://wcd.gov.in/images/uploaded/1710098119_HDEXdpWMb1.pdf) · [Other WCD FAQ](https://wcd.gov.in/women/pradhan-mantri-matru-vandana-yojna) |
| e-Shram | Encoded ages 16–59 and the supported occupation buckets for informal workers. Worker status, tax payment and existing social insurance require confirmation. The UAN helps workers access other programmes. [e-Shram FAQ](https://eshram.gov.in/faqs) · [Registration criteria](https://www.eshram.gov.in/e-shram-objectives) |
| Lakhpati Didi | Used the women and participating-state filters, with rural DAY-NRLM self-help group membership and local identification in confirmations. The ₹1 lakh figure is a household earning benchmark. [PIB November backgrounder](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/nov/doc_10487_20261115_12104801.pdf) · [MoRD parliamentary reply](https://www.dord.gov.in/static/uploads/2025/07/287f5f362a3ba9db23745bf1796fd235.pdf) |

### Fetch and integration notes

- The former India Post rules URL returned HTTP 404. The National Savings Institute PDF downloaded. The Department of Economic Affairs quarterly rates PDF downloaded as an image-only scan. India Post’s current savings page supplied the rate. [Legacy India Post PDF](https://www.indiapost.gov.in/VAS/DOP_PDFFiles/Savings%20Bank/Sukanya%20Samriddhi%20Account%20Scheme%202019%20English.pdf) · [DEA rate notice](https://dea.gov.in/files/budget_division_documents/R.pdf)
- The Lakhpati Didi guidance URL redirected to a host returning HTTP 404. The portal’s About page returned too little readable text for sync. The PIB backgrounder and MoRD parliamentary reply downloaded. [Lakhpati Didi guidance](https://lakhpatididi.gov.in/how-do-i-become-a-lakhpati-didi/) · [Initiative landing page](https://lakhpatididi.gov.in/about-lakhpati-didi/)
- The main MNRE page and PM-KUSUM portal returned JavaScript shells to the sync extractor. The documents from the ministry’s API downloaded directly. [MNRE scheme page](https://mnre.gov.in/offerings/schemes-and-services/details/pradhan-mantri-kisan-urja-suraksha-evam-utthaan-mahabhiyaan-pm-kusum-kzM2IjMtQWa) · [PM-KUSUM portal](https://pmkusum.mnre.gov.in/)
- The record IDs and source folders match, so the RAG folder alias map needs no new entry. The sync ran with a temporary lock and archive because the assigned edit scope excluded the repository lock and archive. The builder and RAG use the repository lock to populate citation URLs. The generated lock entries should be merged there by the integration owner. The transcribed MNRE memo also needs its local path associated with the original source URL for clickable citations.
- The current form maps both artisans and vendors to `msme`. Both cards appear for that bucket and explain the exact checks. Literal `artisan` and `street_vendor` profile values do not match their cards. Distinct matches require occupation options in the form and corresponding values in the verifier and eligibility records. PMMVY uses female plus state and asks about pregnancy or breastfeeding because the form has no such field. Lakhpati Didi asks about rural SHG membership for the same reason.

### Validation

- The verifier checked 513 citations across 30 records with zero failures. It reported recoverable PDF cross-reference warnings.
- DeepSeek on OpenRouter translated 68 new or changed strings into each of the nine UI languages. All 185 card strings are present in each language, and the Hindi PMMVY card displays translated confirmations.
- The OpenRouter BGE-M3 build saved 3,137 chunks in 160 seconds and embedded one uncached chunk. A reload confirmed all eight new scheme folders, the KCC MISS rates and the PM-KUSUM page-2 dates.
- The profile check returned PM Vishwakarma for a woman artisan, PM SVANidhi for a street vendor and PMMVY for a pregnant woman using the current form’s occupation options.
