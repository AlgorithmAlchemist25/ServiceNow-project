# UniGuide Category Quality Review Report (Task 2)

This report evaluates all nine UniGuide support categories across the **701** unified records (`389` non-synthetic, `312` synthetic), without modifying labels silently.

## Category-by-Category Assessment

| Category | Department | Unified | Train | Val | Test | Official Test | Real vs Synthetic | Quality Status |
|---|---|---:|---:|---:|---:|---:|---|---|
| `ACADEMIC ADVISING` | Academic Office | 37 | 27 | 5 | 5 | 0 | 9 real / 28 syn | **Needs Fix** (4 mis-scoped routine/prayer complaints) |
| `LEARNING SUPPORT` | Learning Support Centre | 28 | 20 | 4 | 4 | 0 | 0 real / 28 syn | **Synthetic-Only** (1 Tanglish word corrupted) |
| `FINANCIAL AID` | Scholarship Office | 29 | 20 | 4 | 5 | 0 | 1 real / 28 syn | **Ambiguous Overlap** (`uc_train_328` spans Financial Aid + Accounts) |
| `ACCOUNTS` | Accounts Office | 116 | 79 | 16 | 17 | 4 | 88 real / 28 syn | **Domain Skew & Noise** (64 banking77 + 4 vendor suggestions) |
| `EXAMINATION` | Examination Cell | 51 | 28 | 8 | 8 | 7 | 23 real / 28 syn | **Critical Mislabel** (4 HDMI cable complaints mapped to Examination) |
| `ADMINISTRATION` | Administrative Office | 32 | 23 | 5 | 4 | 0 | 4 real / 28 syn | **Text Corruption** (2 `"student ID card"` texts turned into `[ID_REDACTED]`) |
| `HOSTEL SUPPORT` | Hostel Office | 28 | 20 | 4 | 4 | 0 | 0 real / 28 syn | **Synthetic-Only** (2 Tanglish words corrupted) |
| `TRANSPORT` | Transport Office | 32 | 23 | 5 | 4 | 0 | 4 real / 28 syn | **Clean Real + Synthetic** (2 Tanglish words corrupted) |
| `WELLBEING SUPPORT` | Counselling Centre | 28 | 20 | 4 | 4 | 0 | 0 real / 28 syn | **Synthetic-Only** (2 Tanglish words corrupted; safe non-diagnostic phrasing) |

## Detailed Issues Identified

### 1. Incorrect Category Mappings (Critical)
- **HDMI Cables Mapped to `EXAMINATION` (4 records in `test.csv`)**:
  - `uc_train_29`, `uc_train_103`, `uc_train_177`, `uc_train_251` (`Category=Technical`, `Primary_Department=IT`): *"HDMI cables in theory classrooms are mostly faulty, causing inconvenience for faculty members and resulting in loss of lecture time."*
  - **Cause**: Substring `"result"` matched inside `"resulting"`, combined with noisy raw `Aspects` containing `Examination`.
  - **Expected**: `OUT_OF_SCOPE` (classroom AV/IT hardware, no IT category in current scope).
- **Prayer/Lunch Routine Complaints Mapped to `ACADEMIC ADVISING` (4 records: 3 in `train.csv`, 1 in `test.csv`)**:
  - `uc_train_47`, `uc_train_121`, `uc_train_195`, `uc_train_269`: *"The routine does not allocate time for prayers and lunch."*
  - **Cause**: `"routine"` keyword triggered `ACADEMIC ADVISING`, though this is institutional timetable/welfare policy rather than course advising, attendance, or registration.
  - **Expected**: `OUT_OF_SCOPE` or `NEEDS_CLARIFICATION`.

### 2. Domain Mismatch & Unrelated `banking77` Examples in `ACCOUNTS`
- `ACCOUNTS` contains **64** `banking77` rows (55.2% of the category), inflating `train.csv` to 79 examples compared to 20–28 in other categories.
- Several included `banking77` rows still contain retail, P2P, foreign-country, or currency-specific phrasing unsuitable for university fee accounts:
  - `b77_train_7432`: *"I have made 5 attempts to make a very standard survey, yet I can't get it to work..."* (survey typo/artifact)
  - `b77_train_572`, `574`, `575`, `576`, `578`, `580`: reference `$1` or `£1` statement charges and *"purchased anything"*.
  - `b77_train_8616`, `8619`, `5998`: reference transfers from *"France"* / *"EU transfers"* / *"seller"* / *"purchased something"*.
  - `b77_train_5544`: *"I tried to buy something online yesterday and got a message saying declined."*
  - `b77_train_2705`: *"I sent money to a person and they haven't received the payment yet."*
- Additionally, `uc_train_41`, `uc_train_115`, `uc_train_189`, `uc_train_263` (*"It would be good if there is a bKash or Nagad merchant available inside the university"*) are campus vendor suggestions rather than student fee payment complaints.

### 3. Cross-Category Ambiguity & Boundary Confusions
- **`FINANCIAL AID` vs `ACCOUNTS`**: `uc_train_328` (`test.csv`): *"Scholarship adjustments are not reflected in fee statements."* Mentions both scholarship adjustment (`Scholarship Office`) and fee statements (`Accounts Office`), making single-label placement in `test.csv` ambiguous.
- **`ADMINISTRATION` vs `ACCOUNTS`**: `uc_train_37`, `uc_train_111`, `uc_train_185`, `uc_train_259` (*"A studentship certificate costs a student 500taka which should be of free..."*) involve certificate issuance (`Registrar` / `Administration`) and fee policy (`Finance` / `Accounts`). Mapped to `ADMINISTRATION`, but boundary should be documented.
- **Corrupted `student ID card` Phrases in `ADMINISTRATION`**: `ug_syn_s_0143` (*"Lost my [ID_REDACTED]."*) and `ug_syn_s_0164` (*"new [ID_REDACTED] still not distributed..."*) lost the defining `"student ID card"` entity due to the PII regex bug in `clean_data.py`.
