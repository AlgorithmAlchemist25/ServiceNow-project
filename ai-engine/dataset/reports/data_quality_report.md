# UniGuide Raw Dataset Inspection & Data Quality Report

This report summarizes actual downloaded counts, schemas, missing values, duplicates, PII scans, paraphrase group checks, and licence verification across all four configured sources.

## Source Overview

| Source Key | Dataset Name | Status | Reported | Actual | Splits | Empty Text | Text Duplicates | Reuse Status |
|---|---|---|---:|---:|---|---:|---:|---|
| `university_complaints` | University Students Complaints Dataset | `downloaded` | 332 | 332 | `{"test": 59, "train": 273}` | 0 | 5 | `approved_cc_by_4_0_with_attribution` |
| `student_help` | Help Classifier Dataset (v2) | `downloaded` | 1000 | 1000 | `{"test": 150, "train": 700, "validation": 150}` | 0 | 67 | `restricted_unclear_license_inspection_only` |
| `banking77` | BANKING77 | `downloaded` | 13083 | 13083 | `{"test": 3080, "train": 10003}` | 0 | 12 | `approved_cc_by_4_0_with_attribution_selective_domain` |
| `customer_support` | Customer Support Ticket Dataset | `missing_manual_download_required` | 8469 | 0 | `{}` | 0 | 0 | `pending_kaggle_license_verification` |

## University Students Complaints Dataset (`university_complaints`)

- **URL**: https://huggingface.co/datasets/alaminxpro/university-students-complaints
- **Identifier**: `alaminxpro/university-students-complaints`
- **Files**: test.csv, train.csv
- **Licence (Reported / Detected)**: CC BY 4.0 / cc-by-4.0
- **Reuse Decision**: `approved_cc_by_4_0_with_attribution` — CC BY 4.0 permits reuse with attribution; preserve original splits and group IDs.
- **Actual Records**: 332 (Reported: 332)
- **Columns (12)**: ID, Timestamp, Gender, Semester, Student_Dept, Complaint_Description, Category, Responsible_Departments, Primary_Department, Aspects, Severity, Complaint_Group_ID
- **Missing Values**: `{"ID": 0, "Timestamp": 0, "Gender": 0, "Semester": 0, "Student_Dept": 0, "Complaint_Description": 0, "Category": 0, "Responsible_Departments": 0, "Primary_Department": 0, "Aspects": 0, "Severity": 0, "Complaint_Group_ID": 0}`
- **Full Row Duplicates**: 0 | **Normalized Text Duplicates**: 5 | **Empty Texts**: 0
- **Text Length Stats**: `{"count": 332, "char_len": {"min": 17, "median": 85.0, "mean": 111.82, "p95": 308.0499999999999, "max": 520}, "word_count": {"min": 2, "median": 14.0, "mean": 18.23, "p95": 49.0, "max": 94}}`
- **PII Scan**: `{"potential_pii_columns": ["Gender"], "text_email_matches": 0, "text_phone_matches": 0, "text_url_matches": 0, "text_id_pattern_matches": 0}`
- **Paraphrase Groups**: `{"group_column": "Complaint_Group_ID", "unique_groups": 186, "multi_record_groups": 58, "cross_split_groups": 0}`
- **Potential Irrelevant Records**: `{"estimated_count": 65, "notes": "University Technical complaints require text review (no separate IT category in UniGuide 9-category scope)."}`
- **Unique Labels (5)**: Academic, Administrative, Finance, Infrastructure, Technical

## Help Classifier Dataset (v2) (`student_help`)

- **URL**: https://huggingface.co/datasets/King-8/help-request-messages-v2
- **Identifier**: `King-8/help-request-messages-v2`
- **Files**: test.csv, train.csv, validation.csv
- **Licence (Reported / Detected)**: UNKNOWN - verify dataset card / None
- **Reuse Decision**: `restricted_unclear_license_inspection_only` — No clear open reuse license detected in dataset card; keep raw inspection separate and do not silently redistribute. README snippet length: 3000 chars.
- **Actual Records**: 1000 (Reported: 1000)
- **Columns (2)**: text, label
- **Missing Values**: `{"text": 0, "label": 0}`
- **Full Row Duplicates**: 65 | **Normalized Text Duplicates**: 67 | **Empty Texts**: 0
- **Text Length Stats**: `{"count": 1000, "char_len": {"min": 29, "median": 69.0, "mean": 70.73, "p95": 99.0, "max": 143}, "word_count": {"min": 5, "median": 13.0, "mean": 13.74, "p95": 20.0, "max": 31}}`
- **PII Scan**: `{"potential_pii_columns": [], "text_email_matches": 0, "text_phone_matches": 0, "text_url_matches": 0, "text_id_pattern_matches": 0}`
- **Paraphrase Groups**: `{"group_column": null, "unique_groups": 933, "multi_record_groups": 67, "cross_split_groups": 0}`
- **Potential Irrelevant Records**: `{"estimated_count": 0, "notes": "Collaborative learning environment data; technical_issue and non-university collaboration queries may be out of scope."}`
- **Unique Labels (5)**: 0, 1, 2, 3, 4

## BANKING77 (`banking77`)

- **URL**: https://huggingface.co/datasets/PolyAI/banking77
- **Identifier**: `PolyAI/banking77`
- **Files**: test.csv, train.csv
- **Licence (Reported / Detected)**: CC BY 4.0 / ['cc-by-4.0']
- **Reuse Decision**: `approved_cc_by_4_0_with_attribution_selective_domain` — CC BY 4.0 permits reuse with attribution; use only financial-service language patterns relevant to university support.
- **Actual Records**: 13083 (Reported: 13083)
- **Columns (3)**: text, label, label_name
- **Missing Values**: `{"text": 0, "label": 0, "label_name": 0}`
- **Full Row Duplicates**: 0 | **Normalized Text Duplicates**: 12 | **Empty Texts**: 0
- **Text Length Stats**: `{"count": 13083, "char_len": {"min": 13, "median": 46.0, "mean": 58.24, "p95": 145.0, "max": 433}, "word_count": {"min": 2, "median": 10.0, "mean": 11.71, "p95": 28.0, "max": 79}}`
- **PII Scan**: `{"potential_pii_columns": ["label_name"], "text_email_matches": 0, "text_phone_matches": 0, "text_url_matches": 0, "text_id_pattern_matches": 1}`
- **Paraphrase Groups**: `{"group_column": null, "unique_groups": 13071, "multi_record_groups": 12, "cross_split_groups": 0}`
- **Potential Irrelevant Records**: `{"estimated_count": 11117, "notes": "Banking-specific card/PIN/ATM/KYC/exchange intents outside university finance patterns."}`
- **Unique Labels (77)**: Refund_not_showing_up, activate_my_card, age_limit, apple_pay_or_google_pay, atm_support, automatic_top_up, balance_not_updated_after_bank_transfer, balance_not_updated_after_cheque_or_cash_deposit, beneficiary_not_allowed, cancel_transfer, card_about_to_expire, card_acceptance, card_arrival, card_delivery_estimate, card_linking, card_not_working, card_payment_fee_charged, card_payment_not_recognised, card_payment_wrong_exchange_rate, card_swallowed ...

## Customer Support Ticket Dataset (`customer_support`)

- **URL**: https://www.kaggle.com/datasets/suraj520/customer-support-ticket-dataset
- **Identifier**: `suraj520/customer-support-ticket-dataset`
- **Files**: None (not present locally)
- **Licence (Reported / Detected)**: UNKNOWN - check Kaggle page / None
- **Reuse Decision**: `pending_kaggle_license_verification` — Kaggle availability does not imply unrestricted redistribution; verify dataset license on Kaggle before redistributing.
- **Actual Records**: 0 (Reported: 8469)
- **Action Required**: Dataset is unavailable locally. No records were fabricated or substituted.
