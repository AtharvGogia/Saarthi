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
