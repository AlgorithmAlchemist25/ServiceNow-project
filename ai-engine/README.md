# UniGuide AI Engine – Dataset Preparation Module

This directory contains the dataset collection, inspection, cleaning, conservative mapping, custom synthetic generation, deduplication, and splitting pipeline for **UniGuide – Intelligent Student Support Navigation System**.

> [!NOTE]
> Current Milestone: **Dataset Preparation Only**. No machine learning classifier has been trained yet.

## Folder Structure

- `dataset/raw/`: Raw source datasets (`university_complaints`, `student_help`, `banking77`, `customer_support`) and download metadata.
- `dataset/mappings/`: Configurable category, department, and source mapping definitions (`category_mapping.json`, `department_mapping.json`, `source_mapping.json`).
- `dataset/processed/`: Cleaned unified dataset, stratified splits (`train.csv`, `validation.csv`, `test.csv`), official real-world test split (`official_source_test.csv`), `multi_concern.csv`, `unclear_examples.csv`, and `synthetic_review.csv`.
- `dataset/reports/`: Inspection JSON/CSV/Markdown reports, exclusion audit log, synthetic generation summary, and evaluation plan.
- `src/`: Modular Python scripts (`download_data.py`, `inspect_data.py`, `clean_data.py`, `map_labels.py`, `create_custom_data.py`, `detect_duplicates.py`, `split_data.py`, `run_pipeline.py`).

## Setup & Execution

```powershell
cd ai-engine
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe src\run_pipeline.py
```

To re-run without re-downloading Hugging Face datasets:

```powershell
.\venv\Scripts\python.exe src\run_pipeline.py --skip-download
```

## Manual Step for Kaggle Dataset 4 (`customer_support`)

If `suraj520/customer-support-ticket-dataset` is not present locally:
1. Download `customer_support_tickets.csv` from https://www.kaggle.com/datasets/suraj520/customer-support-ticket-dataset
2. Place the CSV file inside `ai-engine/dataset/raw/customer_support/`
3. Re-run `.\venv\Scripts\python.exe src\run_pipeline.py --skip-download`

All customer PII columns are automatically excluded and inline PII is masked during processing.
