"""Intelligence events: schema, extraction, and the vocabulary shared with the analysis agent.

Why this package exists (founder directive 001, round 111)
----------------------------------------------------------
The radar could tell you what a registry contained; it could not tell you that Boston Scientific signed an agreement to acquire Jiangsu TingSN
Technology. The audit that followed found the reason in layers, and only one of them was "the source is missing":

* `medradar/intelligence/sources/sec_financials.py` fetches **XBRL numeric facts** (`Revenues`, `PaymentsToAcquireBusinessesNetOfCashAcquired`, …).
  Numbers, with no acquirer and no target name;
* nothing in the codebase fetches an EDGAR **filing document**, so the sentence "On September 11, 2026, we entered into a definitive agreement to
  acquire 100 percent of Jiangsu TingSN Technology Co." was never read;
* there was no event concept at all - the ledger models *observations changing*, not *deals happening*;
* and no Chinese↔English company mapping, so 霆升科技 and Jiangsu TingSN Technology had no way to meet.

The sentence above is a real quote from Boston Scientific's 2026 Q3 10-Q (`0000885725-26-000070`), and it is the acceptance case: a generic
extractor over filing text must find it without knowing anything about that company or that deal in advance.
"""
