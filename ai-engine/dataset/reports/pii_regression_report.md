# UniGuide PII Regression & Recovery Report

## Summary
- **PII Regression Suite (`src/clean_data.py::run_pii_regression_tests`)**: **18 / 18 passed** (`all_passed = True`)
- **Previously Corrupted Synthetic Records**: **25**
- **Recovered to Exact Original Text**: **25 / 25**
- **Unrecoverable Records**: **0**
- **Residual `[ID_REDACTED]`, `[EMAIL]`, `[PHONE]`, `[URL]` Tokens in `uniguide_dataset.csv`**: **0**

## Regex Fixes Applied (`src/clean_data.py`)
1. Replaced overly broad `PERSONAL_ID_RE` (`pan` without separator/digits and `student id` matching `"student ID card"`) with three bounded patterns:
   - `ROLL_OR_STUDENT_ID_RE`: requires a digit-containing token (`(?=[A-Za-z0-9-]*\d)[A-Za-z0-9-]{4,}`) after `roll no`, `reg no`, or `student id`.
   - `AADHAAR_OR_SSN_RE`: requires numeric Aadhaar (12 digits) or SSN (`\d{3}-\d{2}-\d{4}`) format.
   - `PAN_ID_RE`: requires explicit separator with alphanumeric code or strict uppercase Indian PAN format (`[A-Z]{5}\d{4}[A-Z]`).
2. Updated `PHONE_RE` to cover Indian 5-5 mobile spacing (`+91 98765 43210`) alongside standard 3-3-4/3-4-4 formats without matching 4-digit course codes (`CSE 1206`) or comma-formatted fees (`Rs. 12,000`).

## Regression Test Results (18 / 18 Passed)
- **False-Positive Protection (10 / 10 passed)**:
  - Tanglish verbs: `panrathu`, `pannunga`, `panniten`, `pannanum`, `pannalam`, `pannikalam` — all untouched.
  - Legitimate ID phrases: `"student ID card"`, `"ID card application form"`, `"student ID card not received"` — all untouched.
  - Course/fee numbers: `"CSE 1206"`, `"Rs. 12,000"` — untouched.
- **True-Positive Masking (8 / 8 passed)**:
  - Masked email (`[EMAIL]`), phone (`[PHONE]`), student ID (`Student ID: 2024CSE089`), roll number (`Roll No 22BCE1045`), registration number (`Registration No: 2023-ENG-4412`), PAN (`ABCDE1234F`), Aadhaar (`1234 5678 9012`), and URL (`[URL]`).

## All 25 Recovered Record IDs

| Record ID | Corrupted Before | Recovered After |
|---|---|---|
| `ug_syn_m_0008` | `lost my [ID_REDACTED] and my bus pass was inside the same wallet` | `lost my student ID card and my bus pass was inside the same wallet` |
| `ug_syn_m_0019` | `My bus pass has my old route and my [ID_REDACTED] also has a misspelled name.` | `My bus pass has my old route and my student ID card also has a misspelled name.` |
| `ug_syn_m_0022` | `Hostel la room allocation innum kedaikala, plus bus pass cancel [ID_REDACTED].` | `Hostel la room allocation innum kedaikala, plus bus pass cancel pannanum.` |
| `ug_syn_m_0029` | `romba stress ah iruku counsellor kitta pesanum, and assignment eppadi [ID_REDACTED] nu learning support venum.` | `romba stress ah iruku counsellor kitta pesanum, and assignment eppadi panrathu nu learning support venum.` |
| `ug_syn_s_0014` | `Enoda faculty advisor kitta subject change pathi pesanum, eppo meet [ID_REDACTED]?` | `Enoda faculty advisor kitta subject change pathi pesanum, eppo meet pannalam?` |
| `ug_syn_s_0025` | `Course withdrawal form submit [ID_REDACTED], but portal la innum enrolled nu kaatuthu.` | `Course withdrawal form submit panniten, but portal la innum enrolled nu kaatuthu.` |
| `ug_syn_s_0040` | `Enaku assignment report eppadi write [ID_REDACTED] nu konjam guidance venum.` | `Enaku assignment report eppadi write panrathu nu konjam guidance venum.` |
| `ug_syn_s_0056` | `Learning support centre timings eppo nu sollunga, extra class join [ID_REDACTED].` | `Learning support centre timings eppo nu sollunga, extra class join pannanum.` |
| `ug_syn_s_0073` | `Scholarship disbursement list la en peru iruka nu eppadi check [ID_REDACTED]?` | `Scholarship disbursement list la en peru iruka nu eppadi check panrathu?` |
| `ug_syn_s_0089` | `Naan semester fee pay [ID_REDACTED], aana portal la innum unpaid nu kaatuthu.` | `Naan semester fee pay panniten, aana portal la innum unpaid nu kaatuthu.` |
| `ug_syn_s_0106` | `Late fee fine add aayiruku aana naan due date ku munnadiye pay [ID_REDACTED].` | `Late fee fine add aayiruku aana naan due date ku munnadiye pay panniten.` |
| `ug_syn_s_0126` | `Revaluation apply [ID_REDACTED], aana innum updated result varala.` | `Revaluation apply panniten, aana innum updated result varala.` |
| `ug_syn_s_0129` | `Exam cell la photocopy of answer script apply [ID_REDACTED] eppadi?` | `Exam cell la photocopy of answer script apply panrathu eppadi?` |
| `ug_syn_s_0143` | `Lost my [ID_REDACTED].` | `Lost my student ID card.` |
| `ug_syn_s_0145` | `Enaku bank loan ku bonafide certificate venum, eppadi apply [ID_REDACTED]?` | `Enaku bank loan ku bonafide certificate venum, eppadi apply panrathu?` |
| `ug_syn_s_0164` | `new [ID_REDACTED] still not distributed to lateral entry students` | `new student ID card still not distributed to lateral entry students` |
| `ug_syn_s_0168` | `Degree completion certificate eppo collect [ID_REDACTED] admin office la?` | `Degree completion certificate eppo collect pannikalam admin office la?` |
| `ug_syn_s_0190` | `Hostel mess drinking water cooler work aagala, konjam check [ID_REDACTED].` | `Hostel mess drinking water cooler work aagala, konjam check pannunga.` |
| `ug_syn_s_0196` | `Hostel room AC/fan maintenance complaint enga register [ID_REDACTED]?` | `Hostel room AC/fan maintenance complaint enga register panrathu?` |
| `ug_syn_s_0218` | `Bus route change [ID_REDACTED], enaku new boarding point pass venum.` | `Bus route change pannanum, enaku new boarding point pass venum.` |
| `ug_syn_s_0224` | `Intha weekend exam ku college bus irukuma illaya nu confirm [ID_REDACTED].` | `Intha weekend exam ku college bus irukuma illaya nu confirm pannunga.` |
| `ug_syn_s_0229` | `Romba stress ah iruku, campus counsellor kitta konjam pesanum eppadi book [ID_REDACTED]?` | `Romba stress ah iruku, campus counsellor kitta konjam pesanum eppadi book panrathu?` |
| `ug_syn_s_0238` | `Personal ah oru vishayam share [ID_REDACTED], counsellor appointment eppo kedaikum?` | `Personal ah oru vishayam share pannanum, counsellor appointment eppo kedaikum?` |
| `ug_syn_u_0006` | `Sir konjam help [ID_REDACTED] urgent ah.` | `Sir konjam help pannunga urgent ah.` |
| `ug_syn_u_0015` | `Enaku ore confusion ah iruku next enna [ID_REDACTED] nu.` | `Enaku ore confusion ah iruku next enna panrathu nu.` |
