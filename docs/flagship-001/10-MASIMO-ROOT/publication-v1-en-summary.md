# Masimo Root Patient Monitoring Platform — English Summary

**Identity and regulatory.** Masimo Root (Product Code MWI; K142394 original decision November 25, 2014; K151644 decision February 12, 2016; 21 CFR 870.2300 Cardiac Monitor, Class II; K151644 additional Product Codes DXN, DQA, FLL) is a modular patient-monitoring and connectivity platform. Configured models include 9515 (Root; UDI 00843997008280/00843997013642), 9695 (Root with NIBP and temperature; 00843997011907/00843997013666), 9904 (UHS Root NIBP, Temp, ISA NomoLine Capnography Kit; 00843997014151), 9905 (UHS Root NIBP, Temp Kit; 00843997014168); accessory ISA AX+Root 4376 (00843997012904). Non-sterile, not single-use, Rx, no MRI safety labeling.

**Platform and K151644.** Root functions as the user interface/display for connected internal and external modules and as a pass-through between devices and network systems (K151644 p11). Compared with primary predicate K142394, K151644 adds internal temperature and internal NIBP modules and connects their patient-applied parts (p8/p12). K151644 p9 specifications: 11×10.5×5.5 in (27.9×26.7×14 cm), 3.37 kg, operating 0–50°C, storage -40 to 70°C, 10–95% non-condensing humidity, continuous operation. Optional modules mentioned include ISA CO2/AX+/OR+ sidestream gas analyzers, Radical-7 Pulse CO-Oximeter, Radius-7 Wearable Pulse Oximeter, and MOC-9 expansion modules.

**Verification and clinical evidence.** K151644 p13 lists alarm testing per IEC 60601-1-8, usability testing per FDA Human Factors draft guidance, software verification per FDA Software guidance, and states **Clinical Testing Not applicable** — no clinical performance testing was performed for Root to support substantial equivalence. Root-specific clinical evidence is therefore absent; module-level clearances must not be presented as Root whole-system clinical outcomes.

**Postmarket.** Brand/manufacturer-level MAUDE Root + Masimo: 245 reports (Death 2, Injury 2, Malfunction 241); sample100 Malfunction 98/Injury 1/Death 1; models 9695 64, 9515 18, 25062 3, 26224 3. Report counts are not incidence; multiple configurations/modules are mixed. OpenFDA recall queries for Masimo Root returned no matches; negative query is not proof of absence.

**R&D takeaways.** (1) Do not claim Root-specific clinical validation; K151644 explicitly had no Root clinical performance testing. (2) K151644's platform change is internal NIBP/temperature modules plus interface/pass-through; evaluate each module's own clearance. (3) Select a single target configuration before substantiating performance; brand-level MAUDE is not configuration-specific.

**Sources and gaps.** FDA K151644 PDF pp. 1,3–5,7–9,11–13; openFDA UDI/PMA/MAUDE/recall; Masimo MOC/NomoLine snippets; Masimo product page (403). Full package: ../../data/flagship/10-MASIMO-ROOT.research-package-v1.json. Missing: selected single configuration, full module inventory/compatibility, module-level clinical/engineering validation, software versions, patents, same-caliber competitor evidence, UDI/configuration-level MAUDE audit.

**Official IFU/brochure update (2026-12-20).** Masimo Root Operator's Manual lab-9274g (172 PDF pages; downloaded 10,832,828 bytes) p11-12: intended for healthcare professionals to monitor multiple physiological parameters in healthcare environments and transmit data for supplemental remote viewing/alarming; compatible with optional Radical-7, ISA product family, Radius-7 and/or SedLine module and connected modules compatible with Root interfaces. p136 connectors: Ethernet 10/100 x1, Nurse Call x1, MOC-9 x3, USB 2.0 x2, Iris RS-232/RJ-45 x4, NIBP x1, Temperature x1. p138 electrical: 100-240 VAC 47-63 Hz 180 VA max; fuses 2x2A; 10.8V Li-ion battery ~4h, max charge 4h; operating 10-40C; storage -20-50C. p139 display: 10.1in (25.65cm) diagonal, backlit active-matrix TFT LCD 1280x800, 24-bit RGB, multi-touch P-Cap; Wi-Fi 802.11 a/b/g; Bluetooth 2402-2480 MHz 1.3 dBm; WEP/WPA/WPA2 and 802.1X security. Official brochure plm-11662d p8 lists dimensions 11 x 10.5 x 5.5 in (27.94 x 26.67 x 13.97 cm), weight <8 lb (3.63 kg), power consumption 65W max; these ratings differ from the IFU 180 VA rating and must be kept source/version-specific; German product information separately reports 3.37 kg. No Root-specific clinical outcome evidence is established; module/predicate data are not generalized as Root clinical outcomes.


**PubMed recheck (2026-12-20).** PubMed translates the Masimo Root query as masimo AND plant roots (MeSH), returning Masimo pulse-oximetry/wearable studies; the 36 Masimo AND Root AND monitoring records likewise concern Masimo devices/oximetry, not Root-platform validation. No product-level clinical validation of the Root platform was identified; module data do not equal Root-system clinical outcomes.


---

## Sources and traceability

- The complete source table is in [product dossier sources](../../data/flagship/10-MASIMO-ROOT.json) (8 entries with A-E grades and URLs); see the [research package](../../data/flagship/10-MASIMO-ROOT.research-package-v1.json) and [media index](../../data/flagship/10-MASIMO-ROOT.media-index.json).
- Numbers, evidence types and applicability limits are governed by the research package and dossier sources; this summary is not medical, legal or investment advice.

- 20-minute deep read: [deep-read-20min.md](deep-read-20min.md)
