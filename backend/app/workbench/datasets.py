"""Upload parsing, column mapping and dataset preview."""

from __future__ import annotations

import json
import pandas as pd
import unicodedata

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from sqlalchemy.orm import Session
from ..models import WorkbenchDataset
from ..schemas import WorkbenchConfig

from .constants import ALIASES, CANONICAL_FIELDS, DEFAULT_DISPLAY_MODEL, MAX_PREVIEW_ROWS, MODEL_NAMES

def schema_contract(max_upload_bytes: int, max_rows: int) -> dict:
    return {
        "canonical_fields": [
            {"name": name, **definition} for name, definition in CANONICAL_FIELDS.items()
        ],
        "required_by_target": {
            "brent": ["date", "brent_close"],
            "wti": ["date", "wti_close"],
        },
        "derived_fields": [
            {
                "name": "brent_wti_spread",
                "description": "Tự tính bằng brent_close - wti_close khi có đủ hai cột.",
            }
        ],
        "accepted_files": [".csv", ".xlsx"],
        "constraints": {"max_upload_bytes": max_upload_bytes, "max_rows": max_rows},
        "config_defaults": WorkbenchConfig().model_dump(mode="json"),
        "models": list(MODEL_NAMES),
        # The three models are reported side by side; none is ranked above another.
        "model_ranking": None,
        "default_display_model": DEFAULT_DISPLAY_MODEL,
        "security": {"remote_urls_accepted": False},
    }


def _normalized_name(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return "_".join(part for part in "".join(ch.lower() if ch.isalnum() else " " for ch in plain).split())


def suggest_mapping(columns: list[str]) -> dict[str, str]:
    normalized = {_normalized_name(column): column for column in columns}
    suggestions: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        for alias in aliases:
            if alias in normalized:
                suggestions[canonical] = normalized[alias]
                break
    return suggestions


def _safe_records(frame: pd.DataFrame) -> list[dict]:
    # pandas' JSON encoder consistently converts NaN/NaT to JSON null.
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def _read_tabular(content: bytes, filename: str, max_rows: int) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise ValueError("Chỉ hỗ trợ tệp CSV hoặc XLSX")
    try:
        if suffix == ".xlsx":
            frame = pd.read_excel(BytesIO(content), engine="openpyxl")
        else:
            last_error: Exception | None = None
            frame = None
            for encoding in ("utf-8-sig", "utf-8", "cp1252"):
                try:
                    frame = pd.read_csv(BytesIO(content), encoding=encoding, sep=None, engine="python")
                    break
                except UnicodeDecodeError as exc:
                    last_error = exc
            if frame is None:
                raise last_error or ValueError("Không đọc được CSV")
    except Exception as exc:
        raise ValueError(f"Không đọc được tệp dữ liệu: {exc}") from exc
    if frame.empty:
        raise ValueError("Tệp dữ liệu không có dòng nào")
    if len(frame) > max_rows:
        raise ValueError(f"Tệp vượt quá giới hạn {max_rows:,} dòng")
    if frame.columns.empty or len(frame.columns) > 200:
        raise ValueError("Tệp phải có từ 1 đến 200 cột")
    frame.columns = [str(column).strip() for column in frame.columns]
    if any(not column for column in frame.columns):
        raise ValueError("Tên cột không được để trống")
    if len(set(frame.columns)) != len(frame.columns):
        raise ValueError("Tên cột phải là duy nhất")
    return frame


def _preview_quality(frame: pd.DataFrame, mapping: dict[str, str]) -> tuple[dict, dict | None]:
    missing = {column: int(frame[column].isna().sum()) for column in frame.columns}
    warnings: list[str] = []
    errors: list[str] = []
    date_range = None
    duplicates = 0
    date_column = mapping.get("date")
    if date_column:
        parsed = pd.to_datetime(frame[date_column], errors="coerce")
        invalid = int(parsed.isna().sum())
        duplicates = int(parsed.dropna().duplicated().sum())
        if invalid:
            warnings.append(f"Có {invalid} giá trị ngày không đọc được")
        if duplicates:
            warnings.append(f"Có {duplicates} ngày bị trùng")
        valid = parsed.dropna()
        if not valid.empty:
            date_range = {"from": valid.min().date().isoformat(), "to": valid.max().date().isoformat()}
    else:
        warnings.append("Chưa tự nhận diện được cột ngày; hãy ánh xạ thủ công")
    if not {"brent_close", "wti_close"}.intersection(mapping):
        warnings.append("Chưa tự nhận diện được giá Brent hoặc WTI")
    entirely_empty = [column for column, count in missing.items() if count == len(frame)]
    if entirely_empty:
        warnings.append("Cột rỗng hoàn toàn: " + ", ".join(entirely_empty[:10]))
    return {
        "status": "error" if errors else "warning" if warnings else "ready",
        "missing_by_column": missing,
        "duplicate_dates": duplicates,
        "warnings": warnings,
        "errors": errors,
    }, date_range


def store_preview(
    session: Session,
    content: bytes,
    filename: str,
    max_rows: int,
) -> dict:
    frame = _read_tabular(content, filename, max_rows)
    mapping = suggest_mapping(list(frame.columns))
    quality, date_range = _preview_quality(frame, mapping)
    dataset = WorkbenchDataset(
        filename=Path(filename).name[:255],
        content_hash=sha256(content).hexdigest(),
        row_count=len(frame),
        columns_json=list(frame.columns),
        records_json=_safe_records(frame),
        suggested_mapping_json=mapping,
        quality_json={**quality, "date_range": date_range},
    )
    session.add(dataset)
    session.commit()
    return {
        "dataset_id": dataset.id,
        "filename": dataset.filename,
        "row_count": dataset.row_count,
        "columns": dataset.columns_json,
        "suggested_mapping": mapping,
        "preview": _safe_records(frame.head(MAX_PREVIEW_ROWS)),
        "quality": quality,
        "date_range": date_range,
        "dataset_hash": dataset.content_hash,
    }


def _dataset_summary(dataset: WorkbenchDataset) -> dict:
    """Return enough persisted upload state to restore the import UI safely."""

    stored_quality = deepcopy(dataset.quality_json or {})
    date_range = stored_quality.pop("date_range", None)
    return {
        "dataset_id": dataset.id,
        "filename": dataset.filename,
        "row_count": dataset.row_count,
        "columns": list(dataset.columns_json or []),
        "suggested_mapping": dict(dataset.suggested_mapping_json or {}),
        "preview": list((dataset.records_json or [])[:MAX_PREVIEW_ROWS]),
        "quality": stored_quality,
        "date_range": date_range,
        "dataset_hash": dataset.content_hash,
        "created_at": dataset.created_at.isoformat(),
    }


def get_dataset_summary(session: Session, dataset_id: str) -> dict:
    dataset = session.get(WorkbenchDataset, dataset_id)
    if dataset is None:
        raise LookupError("Không tìm thấy dataset")
    return _dataset_summary(dataset)


def _validate_mapping(dataset: WorkbenchDataset, mapping: dict[str, str], target: str) -> None:
    unknown = sorted(set(mapping) - set(CANONICAL_FIELDS))
    if unknown:
        raise ValueError("Trường ánh xạ không hỗ trợ: " + ", ".join(unknown))
    missing_sources = sorted(set(mapping.values()) - set(dataset.columns_json))
    if missing_sources:
        raise ValueError("Cột nguồn không tồn tại: " + ", ".join(missing_sources))
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("Mỗi cột nguồn chỉ được ánh xạ vào một trường chuẩn")
    required = {"date", f"{target}_close"}
    missing_required = sorted(required - set(mapping))
    if missing_required:
        raise ValueError("Thiếu ánh xạ bắt buộc: " + ", ".join(missing_required))
