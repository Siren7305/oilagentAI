"""Sections a, b and c of the run: raw variables, features, per-horizon models."""

from __future__ import annotations

from workbench_payload_expectations import MODEL_NAMES


def expect_raw_variable_analysis(result: dict) -> None:
    """a. Descriptive statistics, histograms and normality tests of the raw
    inputs, computed before feature engineering."""

    raw = result["raw_variable_analysis"]
    symbols = {item["symbol"] for item in raw["variables"]}
    assert {"brent_close", "dxy_close", "brent_wti_spread"} <= symbols
    # WTI chỉ dùng để tính spread, không phải một biến gốc của nghiên cứu.
    assert "wti_close" not in symbols
    assert raw["kurtosis_definition"] == "fisher_excess"
    assert raw["normality_hypothesis"]["h0"].startswith("Dữ liệu tuân theo")
    brent = next(item for item in raw["variables"] if item["symbol"] == "brent_close")
    assert brent["is_target"] is True
    assert brent["count"] == 260
    assert brent["min"] <= brent["median"] <= brent["max"]
    assert brent["std"] > 0
    assert brent["skewness"] is not None and brent["kurtosis"] is not None
    assert sum(brent["histogram"]["counts"]) == brent["count"]
    assert len(brent["histogram"]["bin_edges"]) == len(brent["histogram"]["counts"]) + 1
    for test_name in ("kolmogorov_smirnov", "shapiro_wilk"):
        entry = brent["normality"][test_name]
        assert 0.0 <= entry["p_value"] <= 1.0
        assert entry["statistic"] is not None
        assert entry["df"] > 0


def expect_feature_analysis(result: dict) -> None:
    """b. Descriptive statistics, KDE, correlation and VIF of the features."""

    analysis = result["feature_analysis"]
    assert analysis["computed_on"] == "features_before_winsorization_and_scaling"
    names = {item["name"] for item in analysis["variables"]}
    assert names == set(result["feature_columns"])
    groups = {item["group"] for item in analysis["variables"]}
    assert groups <= {"log_return_ma", "momentum_volatility_technical", "macro"}
    ret_stat = next(item for item in analysis["variables"] if item["name"] == "ret")
    assert ret_stat["group"] == "log_return_ma"
    assert ret_stat["min"] <= ret_stat["mean"] <= ret_stat["max"]
    assert ret_stat["kde"] is not None
    assert len(ret_stat["kde"]["x"]) == len(ret_stat["kde"]["y"]) > 0
    # Đặc trưng cũng được kiểm định chuẩn như biến gốc (mục b.3).
    assert analysis["normality_hypothesis"]["h0"].startswith("Biến đặc trưng tuân theo")
    for test_name in ("kolmogorov_smirnov", "shapiro_wilk"):
        entry = ret_stat["normality"][test_name]
        assert 0.0 <= entry["p_value"] <= 1.0
        assert entry["statistic"] is not None
        assert entry["df"] > 0
    assert all(item.get("normality") for item in analysis["variables"])
    # A price level against its own moving average is collinear by design,
    # so VIF must be well past the severe threshold.
    p_over_ma5 = next(item for item in analysis["variables"] if item["name"] == "p_over_ma5")
    assert p_over_ma5["vif"] is not None and p_over_ma5["vif"] >= 10.0
    correlation = analysis["correlation"]
    assert correlation["labels"] == list(result["feature_columns"])
    assert len(correlation["values"]) == len(correlation["labels"])
    # The diagonal of a correlation matrix is exactly 1.
    assert all(abs(correlation["values"][i][i] - 1.0) < 1e-9 for i in range(len(correlation["labels"])))
    assert set(analysis["collinear_features"]) <= names
    assert all(
        next(item for item in analysis["variables"] if item["name"] == name)["vif"] >= 5.0
        for name in analysis["collinear_features"]
    )


def expect_horizon_diagnostics(result: dict) -> None:
    """c. Per-horizon diagnostics: metrics, class balance, logistic
    coefficients, tuning grid and ROC curves."""

    horizons = result["diagnostics"]["horizons"]
    assert [item["horizon"] for item in horizons] == [1, 2]
    first = horizons[0]
    assert first["target_name"] == "y(t) — T+1"
    balance = {item["label"]: item["value"] for item in first["class_balance"]}
    assert balance["up"] + balance["down"] == first["rows"]

    by_model = {item["model_name"]: item for item in first["models"]}
    assert set(by_model) == MODEL_NAMES
    for record in by_model.values():
        # Eight performance metrics required by the report.
        for field in (
            "directional_accuracy", "f1_score", "roc_auc", "accuracy",
            "precision", "recall", "balanced_accuracy", "specificity",
        ):
            assert field in record
        assert record["kappa"] is not None
        report = record["classification_report"]
        assert [item["name"] for item in report["classes"]] == ["0 (không tăng)", "1 (tăng)"]
        assert sum(item["support"] for item in report["classes"]) == record["observations"]
        assert report["macro_avg"]["support"] == record["observations"]
        assert len(record["roc_curve"]) > 0

    logistic = by_model["logistic_regression"]
    assert logistic["coefficient_scale"] == "standardized_train_partition_units"
    coefficients = logistic["coefficients"]
    assert coefficients[0]["feature"] == "(Hệ số chặn)"
    assert len(coefficients) == len(result["feature_columns"]) + 1
    for row in coefficients:
        assert 0.0 <= row["p_value"] <= 1.0
        assert row["std_error"] >= 0.0
        assert row["odds_ratio"] > 0.0
    # Tree models carry no logistic coefficient table.
    assert by_model["xgboost"]["coefficients"] == []

    expect_tuning_grid(first)


def expect_tuning_grid(horizon: dict) -> None:
    tuning = horizon["tuning"]
    # All three models are tuned now, each over the grid that fits it.
    assert set(tuning) == MODEL_NAMES
    expected_grid_size = {"logistic_regression": 4, "xgboost": 18, "lightgbm": 36}
    for name, entry in tuning.items():
        assert entry["scored_on"] == "validation"
        assert entry["metric"] == "roc_auc"
        assert len(entry["grid"]) == expected_grid_size[name]

    # Each model carries the operating point searched on validation.
    for name, item in horizon["thresholds"].items():
        assert name in tuning
        assert 0.30 <= item["threshold"] <= 0.70
        assert item["criterion"] == "balanced_accuracy"
        assert item["scored_on"] == "validation"
        assert {item["n_estimators"] for item in entry["grid"]} == {50, 100, 200}
        assert {item["max_depth"] for item in entry["grid"]} == {2, 3, 5}
        assert entry["best"]["roc_auc"] == max(item["roc_auc"] for item in entry["grid"])
