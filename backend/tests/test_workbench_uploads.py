"""What the upload endpoint accepts, rejects and recognises."""

from __future__ import annotations

from io import BytesIO

import numpy as np
import pandas as pd

from workbench_client import make_client, market_csv


def test_workbench_public_auth_file_limits_and_mapping_validation(tmp_path):
    with make_client(
        tmp_path,
        basic_auth_user="viewer",
        basic_auth_password="secret",
        workbench_max_upload_bytes=1024,
    ) as client:
        assert client.get("/api/v1/workbench/schema").status_code == 401
        auth = ("viewer", "secret")
        oversized = client.post(
            "/api/v1/workbench/preview",
            auth=auth,
            files={"file": ("large.csv", b"x" * 1025, "text/csv")},
        )
        assert oversized.status_code == 413
        unsupported = client.post(
            "/api/v1/workbench/preview",
            auth=auth,
            files={"file": ("market.txt", b"date,brent\n2026-01-01,70", "text/plain")},
        )
        assert unsupported.status_code == 422

        uploaded = client.post(
            "/api/v1/workbench/preview",
            auth=auth,
            files={"file": ("market.csv", market_csv(), "text/csv")},
        )
        # This valid fixture is over the deliberately tiny cap.
        assert uploaded.status_code == 413


def test_workbench_accepts_xlsx_and_rejects_unknown_source_column(tmp_path):
    frame = pd.read_csv(BytesIO(market_csv(140)))
    workbook = BytesIO()
    frame.to_excel(workbook, index=False, engine="openpyxl")
    with make_client(tmp_path) as client:
        preview = client.post(
            "/api/v1/workbench/preview",
            files={
                "file": (
                    "market.xlsx",
                    workbook.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert preview.status_code == 200, preview.text
        body = preview.json()
        assert body["filename"] == "market.xlsx"
        assert body["row_count"] == 140

        invalid_mapping = client.post(
            "/api/v1/workbench/train",
            json={
                "dataset_id": body["dataset_id"],
                "mapping": {"date": "Date", "brent_close": "not-a-column"},
                "config": {"target": "brent", "horizons": [1]},
            },
        )
        assert invalid_mapping.status_code == 422
        assert "Cột nguồn không tồn tại" in invalid_mapping.json()["detail"]

        malformed = client.post(
            "/api/v1/workbench/preview",
            files={"file": ("broken.xlsx", b"not-a-zip", "application/octet-stream")},
        )
        assert malformed.status_code == 422


def test_ovx_column_is_recognised_and_becomes_a_feature(tmp_path):
    """OVX must be auto-mapped from the upload and produce OVX_lret."""

    rows = 260
    dates = pd.bdate_range("2024-01-02", periods=rows)
    index = np.arange(rows, dtype=float)
    brent = 78.0 + 0.012 * index + 3.2 * np.sin(index / 5.5) + 0.8 * np.cos(index / 2.7)
    frame = pd.DataFrame({
        "Date": dates.strftime("%Y-%m-%d"),
        "Brent Price": brent,
        # Header spelled the way FRED exports it, to exercise the alias table.
        "OVXCLS": 32.0 + 6.0 * np.sin(index / 9.0) + 0.5 * np.cos(index / 3.0),
    })
    content = frame.to_csv(index=False).encode("utf-8")

    with make_client(tmp_path) as client:
        assert "ovx_close" in {
            item["name"] for item in client.get("/api/v1/workbench/schema").json()["canonical_fields"]
        }
        preview = client.post(
            "/api/v1/workbench/preview", files={"file": ("m.csv", content, "text/csv")}
        ).json()
        assert preview["suggested_mapping"]["ovx_close"] == "OVXCLS"

        trained = client.post("/api/v1/workbench/train", json={
            "dataset_id": preview["dataset_id"],
            "mapping": preview["suggested_mapping"],
            "config": {"target": "brent", "horizons": [1], "enabled_features": ["ovx_close"]},
        })
        assert trained.status_code == 200, trained.text
        result = trained.json()
        assert "OVX_lret" in result["feature_columns"]
        definition = next(
            item for item in result["feature_manifest"]["feature_definitions"]
            if item["name"] == "OVX_lret"
        )
        assert definition["group"] == "cross_market"
        assert definition["source_fields"] == ["ovx_close"]
        assert definition["formula"] == "ln(ovx_close_t / ovx_close_(t-1))"
