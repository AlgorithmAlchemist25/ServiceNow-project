"""Download and verify raw datasets for the UniGuide AI dataset pipeline.

Handles the three Hugging Face datasets using their exact IDs and checks
for a locally placed Kaggle Customer Support Ticket Dataset CSV/Excel file.
Preserves original splits and records dataset card / licence metadata.
"""

from __future__ import annotations

import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from datasets import ClassLabel, DatasetDict, load_dataset
from huggingface_hub import HfApi, hf_hub_download

AI_ENGINE_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = AI_ENGINE_ROOT / "dataset" / "raw"
MAPPINGS_DIR = AI_ENGINE_ROOT / "dataset" / "mappings"


def load_source_config() -> Dict[str, Any]:
    """Load source configuration from dataset/mappings/source_mapping.json."""
    config_path = MAPPINGS_DIR / "source_mapping.json"
    with config_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def fetch_hf_metadata(repo_id: str) -> Dict[str, Any]:
    """Fetch dataset card and licence metadata from Hugging Face Hub."""
    api = HfApi()
    metadata: Dict[str, Any] = {
        "repo_id": repo_id,
        "card_license": None,
        "tags": [],
        "readme_snippet": None,
        "card_error": None,
    }
    try:
        info = api.dataset_info(repo_id=repo_id)
        tags = list(getattr(info, "tags", []) or [])
        card_data = getattr(info, "card_data", None)
        license_val = None
        if card_data is not None:
            license_val = getattr(card_data, "license", None)
        if not license_val:
            license_tags = [t.split(":", 1)[1] for t in tags if t.startswith("license:")]
            license_val = license_tags if license_tags else None
        metadata["card_license"] = license_val
        metadata["tags"] = tags
    except Exception as exc:
        metadata["card_error"] = f"dataset_info failed: {exc}"

    try:
        readme_path = hf_hub_download(repo_id=repo_id, filename="README.md", repo_type="dataset")
        readme_text = Path(readme_path).read_text(encoding="utf-8", errors="replace")
        metadata["readme_snippet"] = readme_text[:3000]
        metadata["readme_full_length"] = len(readme_text)
    except Exception as exc:
        metadata["readme_error"] = f"README download failed: {exc}"

    return metadata


def _resolve_class_labels(df: pd.DataFrame, features: Any) -> pd.DataFrame:
    """Add human-readable label_text columns for ClassLabel features if present."""
    if not features:
        return df
    for col, feat in features.items():
        if isinstance(feat, ClassLabel) and col in df.columns:
            name_col = f"{col}_name"
            if name_col not in df.columns:
                df[name_col] = df[col].apply(
                    lambda idx: feat.int2str(int(idx)) if pd.notna(idx) else None
                )
    return df


def download_hf_dataset(source_key: str, source_cfg: Dict[str, Any], force: bool = False) -> Dict[str, Any]:
    """Download a Hugging Face dataset using its exact ID and preserve splits."""
    repo_id = source_cfg["identifier"]
    target_dir = AI_ENGINE_ROOT / source_cfg["raw_dir"]
    target_dir.mkdir(parents=True, exist_ok=True)
    meta_path = target_dir / "download_metadata.json"

    print(f"\n[DOWNLOAD] Fetching Hugging Face dataset: {repo_id} -> {target_dir.relative_to(AI_ENGINE_ROOT)}")

    hf_meta = fetch_hf_metadata(repo_id)
    result: Dict[str, Any] = {
        "source_key": source_key,
        "display_name": source_cfg["display_name"],
        "platform": "Hugging Face",
        "identifier": repo_id,
        "url": source_cfg["url"],
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "pending",
        "splits": {},
        "total_records": 0,
        "files": [],
        "hf_metadata": hf_meta,
        "error": None,
    }

    # Check if already downloaded and non-empty unless force=True
    existing_csvs = sorted(target_dir.glob("*.csv"))
    if existing_csvs and not force and meta_path.exists():
        try:
            prev_meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if prev_meta.get("status") == "downloaded" and prev_meta.get("total_records", 0) > 0:
                print(f"  -> Found existing downloaded CSV files ({prev_meta['total_records']} records). Skipping re-download.")
                return prev_meta
        except Exception:
            pass

    try:
        ds = load_dataset(repo_id)
        if not isinstance(ds, DatasetDict):
            ds = DatasetDict({"train": ds})

        total_rows = 0
        for split_name, split_ds in ds.items():
            df = split_ds.to_pandas()
            df = _resolve_class_labels(df, getattr(split_ds, "features", None))
            out_file = target_dir / f"{split_name}.csv"
            df.to_csv(out_file, index=False, encoding="utf-8")
            row_count = int(len(df))
            total_rows += row_count
            result["splits"][split_name] = row_count
            result["files"].append(out_file.name)
            print(f"  -> Saved split '{split_name}': {row_count} records to {out_file.name}")

        result["total_records"] = total_rows
        result["status"] = "downloaded"
    except Exception as exc:
        result["status"] = "download_failed"
        result["error"] = str(exc)
        print(f"  [ERROR] Failed to download {repo_id}: {exc}")

    meta_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def check_kaggle_dataset(source_key: str, source_cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Check for an existing local Kaggle dataset file in dataset/raw/customer_support/."""
    target_dir = AI_ENGINE_ROOT / source_cfg["raw_dir"]
    target_dir.mkdir(parents=True, exist_ok=True)
    meta_path = target_dir / "download_metadata.json"

    print(f"\n[CHECK] Checking Kaggle dataset: {source_cfg['identifier']} in {target_dir.relative_to(AI_ENGINE_ROOT)}")

    result: Dict[str, Any] = {
        "source_key": source_key,
        "display_name": source_cfg["display_name"],
        "platform": "Kaggle",
        "identifier": source_cfg["identifier"],
        "url": source_cfg["url"],
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "missing_manual_download_required",
        "splits": {},
        "total_records": 0,
        "files": [],
        "error": None,
        "manual_instructions": (
            "Please download 'customer_support_tickets.csv' (or the dataset archive) from "
            f"{source_cfg['url']} and place the CSV/Excel file inside "
            f"{target_dir.relative_to(AI_ENGINE_ROOT)}."
        ),
    }

    # Extract zip if user placed a zip archive
    for zip_file in sorted(target_dir.glob("*.zip")):
        try:
            with zipfile.ZipFile(zip_file, "r") as zf:
                zf.extractall(target_dir)
            print(f"  -> Extracted archive: {zip_file.name}")
        except Exception as exc:
            print(f"  [WARNING] Could not extract {zip_file.name}: {exc}")

    candidate_files: List[Path] = []
    for ext in ("*.csv", "*.xlsx", "*.xls", "*.parquet"):
        candidate_files.extend(sorted(target_dir.glob(ext)))

    if candidate_files:
        total_rows = 0
        for file_path in candidate_files:
            try:
                if file_path.suffix.lower() == ".csv":
                    df = pd.read_csv(file_path)
                elif file_path.suffix.lower() in (".xlsx", ".xls"):
                    df = pd.read_excel(file_path)
                else:
                    df = pd.read_parquet(file_path)
                row_count = int(len(df))
                total_rows += row_count
                result["files"].append(file_path.name)
                result["splits"]["full"] = result["splits"].get("full", 0) + row_count
                print(f"  -> Found local file '{file_path.name}': {row_count} records")
            except Exception as exc:
                result["error"] = f"Failed reading {file_path.name}: {exc}"
                print(f"  [ERROR] Could not read {file_path.name}: {exc}")
        if total_rows > 0:
            result["total_records"] = total_rows
            result["status"] = "available_local"
    else:
        print("  [MANUAL ACTION REQUIRED] Kaggle dataset not found locally.")
        print(f"  -> Download from: {source_cfg['url']}")
        print(f"  -> Place CSV file in: {target_dir}")
        print("  -> Continuing pipeline with available datasets.")

    meta_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def run_download(force: bool = False) -> Dict[str, Any]:
    """Run download/verification for all four configured external sources."""
    config = load_source_config()
    sources = config["sources"]
    summary: Dict[str, Any] = {}

    for key in ("university_complaints", "student_help", "banking77"):
        summary[key] = download_hf_dataset(key, sources[key], force=force)

    summary["customer_support"] = check_kaggle_dataset("customer_support", sources["customer_support"])

    summary_path = RAW_DIR / "download_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[DOWNLOAD] Summary saved to {summary_path.relative_to(AI_ENGINE_ROOT)}")
    return summary


if __name__ == "__main__":
    run_download()
