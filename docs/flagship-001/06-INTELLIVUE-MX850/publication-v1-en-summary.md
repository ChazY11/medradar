# Philips IntelliVue MX850 — English Summary

**Identity and regulatory status.** Philips IntelliVue MX850 (model 866470; UDI-DI 00884838070790; Product Code MHX; 21 CFR 870.1025 Class II) is a 22-inch optically bonded LCD TFT bedside monitor with 1920×1080 projected capacitive touch, MR Unsafe, non-sterile, not single-use, Rx. K210906 (decision October 7, 2021) covers MX750/MX850/FMX-4 as modifications of the marketed MX800/FMS-4: new electronic components, GUI changes, Electronic Strip Recording, and Remote Applications support for HTML5/PDF, with unchanged intended use and no fundamental technology change. Later 510(k)s are K221348 (2023-02-03), K231671 (2023-12-19), and K251702 (2025-11-10).

**System features.** UDI description: 100BaseT LAN, RS232, four USB ports, basic nurse-call relay, analog ECG synchronization output, two MSL connectors for up to two FMX-4 module racks (parallel or serial; up to 8 module slots with two racks), and a front RFID Contactless ID and Communication module. Official-page snippets (grade C): 1920×1080, up to 16 waves, up to 8 module slots, max weight 11 kg, dimensions 544×388×217 mm. Full IFU verification remains pending.

**Safety and postmarket.** Recall Z-0870-2026 (cfres 217184; res 97917; UDI 00884838070790; All Serial No.; initiated 2025-10-31; posted 2025-12-02; Open, Classified) concerns a potential issue where the IntelliVue monitors did not alarm; root cause field: Use error; quantity 1,913,441 units. Philips FSN 2025-094196 (Sweden, November 7, 2025) describes an indefinite alarm-off function: complaints stated monitors did not alarm, alarms had been off for an indefinite period and users may have been unaware, with delayed treatment and reports of serious injury or death; affected products include MX850 PN 866470 / UDI 00884838070790. Separately, FSN 2026-069533 (Sweden, August 25, 2026) covers MX750/MX850 with AD75/AD85 running software R.00.01 or R.00.02: delayed OCSP certificate checks due to blocked servers/network or missing DNS can cause repeated monitor restarts (error H 18112 21016); Philips plans a fix in R.00.03 or later. Brand-level MAUDE: 23 reports (Injury 1, Malfunction 22, Death 0) — report counts, not incidence; these must not be combined with the 1,913,441-unit recall quantity to calculate a rate.

**R&D takeaways.** (1) Alarm-off is recorded as Use error, yet the FSN shows a design/workflow risk around indefinite alarm-off and user awareness; require highly visible status, confirmation, and restrictions on disabling critical alarms. (2) OCSP/network certificate failure is a patient-safety availability risk, not merely IT; verify timeout/fail-safe behavior and software version. (3) MX850 is an evolution of MX800/FMS-4; claims should distinguish hardware maintenance and software workflow from new measurement capability.

**Sources.** openFDA UDI/recall/MAUDE; FDA K210906 PDF pp. 2–3; Philips FSN 2025-094196 and FSN 2026-069533 (Swedish regulator mirror); Philips product page snippets. Full structured package: ../../data/flagship/06-INTELLIVUE-MX850.research-package-v1.json. Gaps: full IFU, all measurement modules, R.00.03 verification, independent clinical/algorithm validation, patents and same-caliber competitor data.

**Official-page verification (2026-12-20).** The original acc.philips.co.uk URL returned a not-found template; the working official page https://acc.philips.no/healthcare/product/HC866470 (HTTP 200) Specifications section lists 22-inch 1920x1080 Full HD pCAP, 16 waves max, up to 8 module rack slots with 2 FMX-4 racks, and 2 independent displays. Philips' official 2-page brochure (4522 991 72911, Apr 2022), pp. 1-2, describes end-to-end encryption with PIC iX, remote connectivity via PIC iX Web/Mobile, XDS, Active Display and Philips Medical Tablet, IntelliBridge/Capsule interoperability, and optional iPC Windows applications; these are grade-C vendor statements, not independent security or clinical validation.


**PubMed recheck (2026-12-20).** The query for IntelliVue MX850 returned 47 records, mainly clinical studies using MX850 as a monitoring/data-collection device (e.g., alarm activation, perioperative hypotension, pulse oximetry); these are not product-level diagnostic/algorithm validation. The query IntelliVue AND MX750 returned 0 records. Conclusion unchanged: no product-level independent clinical/algorithm validation was identified; K210906 is a safety/substantial-equivalence 510(k), not clinical superiority.


---

## Sources and traceability

- The complete source table is in [product dossier sources](../../data/flagship/06-INTELLIVUE-MX850.json) (9 entries with A-E grades and URLs); see the [research package](../../data/flagship/06-INTELLIVUE-MX850.research-package-v1.json) and [media index](../../data/flagship/06-INTELLIVUE-MX850.media-index.json).
- Numbers, evidence types and applicability limits are governed by the research package and dossier sources; this summary is not medical, legal or investment advice.

- 20-minute deep read: [deep-read-20min.md](deep-read-20min.md)
