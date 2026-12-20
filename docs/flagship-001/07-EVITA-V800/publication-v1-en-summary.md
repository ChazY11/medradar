# Dräger Evita V800 — English Summary

**Identity and regulatory.** Dräger Evita V800 (model 8422500; UDI-DI 04048675542148; K222024, decision 2023-05-16; product code CBK; advisory committee Anesthesiology) is an intensive-care ventilator for adults, pediatrics and neonates. UDI public version July 20, 2026; MR Unsafe; non-sterile; not single-use; Rx.

**Ventilation and hardware.** IFU SW 3.1n lists volume-controlled modes VC-CMV, VC-SIMV, VC-AC, VC-MMV and pressure-controlled modes PC-CMV, PC-BIPAP/SIMV+, PC-SIMV, PC-AC, PC-APRV, PC-PSV, plus Tube (invasive), NIV and O2 therapy modes. O2 therapy flow ranges are neonate 2–15 L/min, pediatric 2–30 L/min, adult 2–80 L/min. The Dräger product-page snippet claims HFNC support up to 80 L/min with a maximum pressure limit and maximum flow 180 L/min (grade C). IFU technical data: ventilation unit ~16.5 kg, display unit ~7 kg, combined ~23.5 kg, trolley ~34 kg; TFT LCD 469.9 mm (18.5 in) for V800, 1366×768, capacitive touch; O2 supply 2.7–6.0 bar, peak input flow 180 L/min, O2 therapy inlet average max 10 L/min; GS500 configuration ~180 W; PS500 battery ~8–14 kg; GS500 ~10.5 kg. A Dräger product-page snippet states 18.3 inches, which conflicts with the IFU 3.1n 18.5-inch value and needs reconciliation.

**Alarms, sensors and safety.** The IFU documents alarm signaling in §9 (p183), alarm limits p190, monitoring §10 (p202), and states that during endotracheal suction and preoxygenation minute-volume and disconnection alarms are deactivated, requiring continuous patient observation. Neonate mode requires the neonatal flow sensor; using the expiratory flow sensor in neonate mode impairs accuracy. These are explicit workflow/engineering risk boundaries.

**Postmarket and recall.** Brand-level MAUDE for Evita V800 (live openFDA recheck December 19, 2026): 168 reports (Malfunction 152, Injury 15, Other 1, Death 0); previous snapshot 167; these are report counts, not failure rates. Recall Z-1691-2021 (cfres 187114; res 87819; Terminated; initiated 2021-04-16; 18 units; catalog 8422500) cites Software design and three separate software problems in Evita V600/V800 and Babylog V600/VN800: ventilation-unit restart, incorrect FiO2 high/low alarms, and SmartCare/PS suspending weaning. An Urgent Medical Device Correction letter was issued in April 2021; the affected production range is listed as January 1–March 31, 2019 (FDA text typo preserved). Terminated status does not mean the problems never occurred.

**R&D questions.** (1) The recall provides concrete software-design failure modes: restart/recovery, alarm thresholds, and therapy state machine. (2) Deactivating some alarms during suction creates a hidden risk window requiring visible status, automatic/time-limited recovery and continuous observation. (3) The 18.3 vs 18.5-inch screen discrepancy must be resolved by measurement/configuration before use in comparisons.

**Limits.** Full intended use/contraindications text from the complete IFU was not extracted in this round; the Viet Nam MOH full download timed out and the Dräger product page returned 403. Missing: full IFU page count, all sensors/accessory BOM, independent clinical/engineering validation, software fix details, model/UDI-level MAUDE, patents and same-caliber competitors.

**Sources.** IFU 3.1n mirror text (Technical data and Operation), FDA K222024, openFDA UDI/MAUDE/recall Z-1691-2021, Dräger product-page snippets. Full package: ../../data/flagship/07-EVITA-V800.research-package-v1.json. Not clinical, legal or investment advice.

**Update 2026-12-20 — K253647.** openFDA (grade A) records FDA 510(k) K253647 with decision 2026-05-07 for Evita (V800)/Evita (V600), applicant Draegerwerk AG & CO Kgaa, product code CBK, Anesthesiology, Traditional, summary. The Innolitics mirror of the FDA summary (grade B) gives the Indications for Use: adults, pediatric patients and neonates weighing at least 0.4 kg; temporary or longer-term breathing support; stationary use in hospitals/medical rooms or intrahospital transport; use by qualified trained medical personnel. Summary enhancements include automated driving-pressure calculation, selectable minute-volume alarm sources, NTP synchronization and server-triggered software update delivery. Substantial equivalence was supported by bench testing and no clinical data were required (regulatory-summary fact, not clinical superiority). Official FDA PDF not downloaded here; follow-up: https://www.accessdata.fda.gov/cdrh_docs/pdf25/K253647.pdf


**PubMed recheck (2026-12-20).** Exact queries for Evita V800 and for Evita V600 OR Evita V800 returned 0 records; no product-level independent clinical or algorithm validation was identified. K222024/K253647 remain regulatory/bench-testing evidence; the K253647 summary states no clinical data were required, which does not establish clinical superiority.


---

## Sources and traceability

- The complete source table is in [product dossier sources](../../data/flagship/07-EVITA-V800.json) (12 entries with A-E grades and URLs); see the [research package](../../data/flagship/07-EVITA-V800.research-package-v1.json) and [media index](../../data/flagship/07-EVITA-V800.media-index.json).
- Numbers, evidence types and applicability limits are governed by the research package and dossier sources; this summary is not medical, legal or investment advice.

- 20-minute deep read: [deep-read-20min.md](deep-read-20min.md)
