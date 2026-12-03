"""The self-service flow end to end, and how a run becomes the published one."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db import Base, build_engine
from app.models import WorkbenchDataset, WorkbenchRun, utcnow
from app.workbench import activate_workbench_run, get_latest_completed_run
from workbench_analysis_expectations import (
    expect_feature_analysis,
    expect_horizon_diagnostics,
    expect_raw_variable_analysis,
)
from workbench_api_expectations import (
    expect_agent_context,
    expect_backtest_paging,
    expect_exports,
    expect_feature_chat_reads_manifest,
    expect_manual_activation_republishes,
    expect_run_is_readable,
    expect_schema_contract,
    propose_and_confirm_agent_action,
)
from workbench_client import make_client, market_csv
from workbench_payload_expectations import (
    expect_chronological_split,
    expect_evidence_rows,
    expect_feature_set,
    expect_forecasts,
    expect_manifest,
    expect_metrics,
    expect_preview,
    expect_run_configuration,
)


def _preview(client, content: bytes) -> dict:
    response = client.post(
        "/api/v1/workbench/preview",
        files={"file": ("market.csv", content, "text/csv")},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _train(client, preview_body: dict) -> dict:
    response = client.post(
        "/api/v1/workbench/train",
        json={
            "dataset_id": preview_body["dataset_id"],
            "mapping": preview_body["suggested_mapping"],
            "config": {
                "target": "brent",
                "horizons": [1, 2],
                "lag_periods": [1, 2, 3, 5],
                "moving_average_windows": [5, 10, 20],
                "enabled_features": ["dxy_close", "brent_wti_spread"],
                "evaluation_window": 20,
                "probability_threshold": 0.6,
                "validation_splits": 2,
                "use_atr": True,
            },
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_workbench_preview_train_persist_and_export(tmp_path):
    """The whole self-service flow on one trained run.

    Training all three models over two horizons is the expensive part, so the
    run happens once and every section of the contract is checked against it;
    each ``expect_*`` call lives in a ``workbench_*_expectations`` module.
    """

    content = market_csv()
    with make_client(tmp_path) as client:
        expect_schema_contract(client)
        preview_body = _preview(client, content)
        expect_preview(preview_body)

        result = _train(client, preview_body)
        split = result["train_test_split"]
        run_id = result["run_id"]

        expect_run_configuration(result, preview_body)
        expect_chronological_split(split)
        expect_metrics(result)
        expect_forecasts(result)
        expect_feature_set(result)
        expect_manifest(result)
        expect_evidence_rows(result, split)
        expect_raw_variable_analysis(result)
        expect_feature_analysis(result)
        expect_horizon_diagnostics(result)
        # The sample file carries no S&P500/VIX/gold/US10Y columns, so the run
        # reports which cross-market factors it could not build.
        assert any("Thiếu cột cho nhân tố liên thị trường" in warning for warning in result["warnings"])

        expect_run_is_readable(client, result, preview_body)
        expect_exports(client, run_id, split)
        expect_agent_context(client, result, preview_body, split)
        expect_backtest_paging(client, run_id, split)

        action_id = propose_and_confirm_agent_action(client, run_id)
        expect_manual_activation_republishes(client, run_id, action_id)
        expect_feature_chat_reads_manifest(client, result)

    # A new app/session still sees the persisted run.
    with make_client(tmp_path) as reopened:
        persisted = reopened.get(f"/api/v1/workbench/runs/{run_id}")
        assert persisted.status_code == 200
        assert persisted.json()["dataset_hash"] == preview_body["dataset_hash"]
        assert persisted.json()["dataset_summary"]["filename"] == "market.csv"
        assert persisted.json()["mapping"] == preview_body["suggested_mapping"]
        assert persisted.json()["config"]["train_ratio"] == 0.7
        assert reopened.get("/api/v1/workbench/active?target=brent").json()["run_id"] == run_id


def _completed_run(session, dataset, completed_at):
    """A minimal completed run; training itself is covered by the API test above."""

    run = WorkbenchRun(
        dataset_id=dataset.id,
        status="completed",
        target="brent",
        champion_model="xgboost",
        mapping_json={"date": "Date", "brent_close": "Brent Price"},
        config_json={"target": "brent", "probability_threshold": 0.5},
        completed_at=completed_at,
    )
    session.add(run)
    session.commit()
    run.result_json = {
        "run_id": run.id,
        "dataset_id": dataset.id,
        "display_model": "xgboost",
        "cutoff": "2024-12-30",
        "forecasts": [
            {
                "horizon": 1,
                "model_prices": {
                    name: {
                        "probability_up": 0.61,
                        "predicted_return": 0.004,
                        "predicted_price": 79.5,
                        "lower_80": 77.0,
                        "upper_80": 82.0,
                        "method": "test",
                    }
                    for name in ("logistic_regression", "xgboost", "lightgbm")
                },
            }
        ],
    }
    session.commit()
    return run


def test_reopening_restores_the_newest_run_over_a_stale_publication(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'runs.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        dataset = WorkbenchDataset(
            filename="market.csv",
            content_hash="hash",
            row_count=1,
            columns_json=["Date", "Brent Price"],
            records_json=[{"Date": "2024-01-02", "Brent Price": 78.0}],
            suggested_mapping_json={"date": "Date", "brent_close": "Brent Price"},
            quality_json={},
        )
        session.add(dataset)
        session.commit()

        older = _completed_run(session, dataset, datetime(2026, 8, 1, tzinfo=timezone.utc))
        activate_workbench_run(session, older.id, "xgboost")
        assert get_latest_completed_run(session, "brent")["run_id"] == older.id

        # Training after that publication is the forecast the user is working
        # on, so reopening must not fall back to the published older run.
        newest = _completed_run(session, dataset, utcnow())
        restored = get_latest_completed_run(session, "brent")
        assert restored["run_id"] == newest.id
        # It is only the newest run, not a published one: the publish gate has
        # to stay open so the user still confirms it explicitly.
        assert "publication" not in restored

        # Deliberately publishing the older run afterwards still wins.
        activate_workbench_run(session, older.id, "lightgbm")
        republished = get_latest_completed_run(session, "brent")
        assert republished["run_id"] == older.id
        assert republished["publication"]["status"] == "active"
        assert republished["display_model"] == "lightgbm"
