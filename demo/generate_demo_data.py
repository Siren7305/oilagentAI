"""Chạy backend thật trên SQLite tạm để sinh toàn bộ payload cho bản demo tĩnh.

Kết quả ghi ra demo-data.json: mọi phản hồi API mà giao diện cần, lấy từ chính
pipeline của dự án (ingest -> replay -> forecast -> workbench train -> chat),
dữ liệu thị trường đầu vào là bộ dữ liệu ABCD.xlsx của dự án.
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(HERE))

import market_dataset as sim  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.replay import run_replay  # noqa: E402

INTERNAL_TOKEN = "demo-internal-token"
LAST_TRADE_DATE = sim.LAST_TRADE_DATE
UPLOAD_MEDIA_TYPES = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
}

CHAT_QUESTIONS = [
    "Đã trích ra những biến nào?",
    "So sánh kết quả 3 mô hình",
    "Đề xuất mô hình để áp dụng",
    (
        "Tôi đang áp dụng chiến lược phòng vệ rủi ro và cần dự báo cho 4 phiên tới (T+4). "
        "Hãy đề xuất mô hình phù hợp nhất và giải thích lý do."
    ),
    (
        "Thị trường đang có sóng, tôi muốn giao dịch chủ động và không muốn lỡ nhịp tăng nào "
        "trong 4 phiên tới (T+4). Chọn mô hình nào?"
    ),
    (
        "Tôi cần viết báo cáo phân tích xu hướng cho 5 phiên tới (T+5) với góc nhìn khách quan nhất. "
        "Hãy tư vấn mô hình."
    ),
    "Giá Brent mới nhất là bao nhiêu?",
    "Dự báo 5 phiên tới thế nào?",
    "Kết quả kiểm tra trên tập test ra sao?",
    "Dữ liệu lấy từ nguồn nào và cập nhật khi nào?",
]


def log(message: str) -> None:
    print(f"[demo] {message}", flush=True)


def internal(client: TestClient, path: str, payload: dict) -> dict:
    response = client.post(path, json=payload, headers={"Authorization": f"Bearer {INTERNAL_TOKEN}"})
    if response.status_code != 200:
        raise SystemExit(f"{path} -> {response.status_code}: {response.text[:400]}")
    return response.json()


def get_json(client: TestClient, path: str) -> dict:
    response = client.get(path)
    if response.status_code != 200:
        raise SystemExit(f"{path} -> {response.status_code}: {response.text[:400]}")
    return response.json()


def seed_prices(client: TestClient, frame) -> None:
    log("nap gia Brent/WTI den truoc moc replay")
    internal(
        client,
        "/internal/v1/ingest",
        {
            "rows": {
                "brent": sim.price_rows(frame, "brent", end=sim.REPLAY_CUTOFF),
                "wti": sim.price_rows(frame, "wti", end=sim.REPLAY_CUTOFF),
            }
        },
    )


def seed_replay(app, frame) -> None:
    """Replay 5 phiên: dự báo -> nạp giá thực -> chấm điểm, đúng như n8n chạy."""

    log(
        "chay replay 5 phien "
        f"{sim.REPLAY_TARGETS[0].strftime('%d/%m')} - {sim.REPLAY_TARGETS[-1].strftime('%d/%m/%Y')}"
    )
    rows = {
        item["trade_date"]: item
        for item in sim.price_rows(frame, "brent", start=sim.REPLAY_TARGETS[0], end=sim.REPLAY_TARGETS[-1])
    }
    points = [
        {
            "benchmark": "brent",
            "trade_date": target,
            "close": rows[target.isoformat()]["close"],
            "source": sim.SOURCE,
        }
        for target in sim.REPLAY_TARGETS
    ]
    with app.state.session_factory() as session:
        run_replay(session, sim.REPLAY_CUTOFF, points)


def seed_live(client: TestClient, frame) -> dict:
    log("nap phan du lieu con lai va chay du bao live 5 phien")
    internal(
        client,
        "/internal/v1/ingest",
        {
            "rows": {
                "brent": sim.price_rows(frame, "brent", start=sim.REPLAY_TARGETS[-1] + timedelta(days=1)),
                "wti": sim.price_rows(frame, "wti", start=sim.REPLAY_TARGETS[0]),
            }
        },
    )
    return internal(
        client,
        "/internal/v1/forecast",
        {"mode": "live", "benchmark": "brent", "as_of_date": LAST_TRADE_DATE.isoformat(), "horizon": 5},
    )


def train_workbench(client: TestClient, upload: tuple[str, bytes]) -> tuple[dict, dict]:
    filename, content = upload
    media_type = UPLOAD_MEDIA_TYPES.get(Path(filename).suffix.lower(), "application/octet-stream")
    log(f"tai tep du lieu len workbench: {filename}")
    response = client.post(
        "/api/v1/workbench/preview",
        files={"file": (filename, content, media_type)},
    )
    if response.status_code != 200:
        raise SystemExit(f"preview -> {response.status_code}: {response.text[:400]}")
    preview = response.json()
    log(f"cot nhan dien duoc: {preview['suggested_mapping']}")

    log("huan luyen 3 mo hinh cho 5 tam du bao (co the mat vai phut)")
    response = client.post(
        "/api/v1/workbench/train",
        json={
            "dataset_id": preview["dataset_id"],
            "mapping": preview["suggested_mapping"],
            "config": {
                "target": "brent",
                "horizons": [1, 2, 3, 4, 5],
                "enabled_features": [
                    "sp500_close",
                    "vix_close",
                    "ovx_close",
                    "dxy_close",
                    "us10y_yield",
                    "gold_close",
                    "brent_wti_spread",
                ],
                "probability_threshold": 0.5,
                "evaluation_window": 40,
                "train_ratio": 0.7,
                "validation_ratio": 0.15,
            },
        },
    )
    if response.status_code != 200:
        raise SystemExit(f"train -> {response.status_code}: {response.text[:600]}")
    run = response.json()
    log(f"run {run['run_id']} - champion: {run.get('champion_model')}")

    activate = client.post(f"/api/v1/workbench/runs/{run['run_id']}/activate", json={})
    if activate.status_code != 200:
        raise SystemExit(f"activate -> {activate.status_code}: {activate.text[:400]}")
    return preview, activate.json()


def collect_exports(client: TestClient, run_id: str) -> dict:
    """Ba định dạng xuất của một run, giữ nguyên nội dung backend sinh ra."""

    log("xuat bao cao CSV/JSON/HTML cua run")
    exports = {}
    for fmt in ("csv", "json", "html"):
        response = client.get(f"/api/v1/workbench/runs/{run_id}/export?format={fmt}")
        if response.status_code != 200:
            raise SystemExit(f"export {fmt} -> {response.status_code}: {response.text[:300]}")
        exports[fmt] = response.text
        log(f"  - {fmt}: {len(response.text) / 1024:.0f} KB")
    return exports


def collect_chat(client: TestClient, run_id: str, live_range: tuple[str, str]) -> dict:
    log("thu thap cau tra loi cua tro ly (bo tra loi noi bo, khong goi nha cung cap ngoai)")
    answers = {}
    for question in CHAT_QUESTIONS:
        response = client.post(
            "/api/v1/chat",
            json={
                "question": question,
                "provider": "google_gemini",
                "mode": "live",
                "benchmark": "brent",
                "from": live_range[0],
                "to": live_range[1],
                "workbench_run_id": run_id,
            },
        )
        answers[question] = response.json() if response.status_code == 200 else {
            "answer": "",
            "error": f"HTTP {response.status_code}",
            "detail": response.text[:300],
        }
        log(f"  - {question[:48]}... -> {response.status_code}")
    return answers


def main() -> None:
    frame = sim.build_market_frame()
    upload = sim.dataset_upload()
    log(
        f"bo du lieu {upload[0]}: {len(frame)} phien "
        f"{sim.FIRST_TRADE_DATE.isoformat()} -> {sim.LAST_TRADE_DATE.isoformat()}"
    )

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        settings = Settings(
            database_url=f"sqlite:///{Path(tmp) / 'demo.db'}",
            internal_api_token=INTERNAL_TOKEN,
            environment="demo",
        )
        app = create_app(settings)
        with TestClient(app) as client:
            seed_prices(client, frame)
            seed_replay(app, frame)
            live_forecast = seed_live(client, frame)
            preview, run = train_workbench(client, upload)

            # Mọi khung ngày neo vào phiên cuối của bộ dữ liệu chứ không vào ngày
            # chạy script, để bản demo luôn mở đúng khoảng thời gian có số liệu.
            live_from = (LAST_TRADE_DATE - timedelta(days=45)).isoformat()
            live_to = (LAST_TRADE_DATE + timedelta(days=12)).isoformat()
            wide_to = live_to
            replay_from = sim.REPLAY_TARGETS[0].isoformat()
            replay_to = sim.REPLAY_TARGETS[-1].isoformat()
            replay_wide_from = (sim.REPLAY_TARGETS[0] - timedelta(days=180)).isoformat()
            live_wide_from = (LAST_TRADE_DATE - timedelta(days=450)).isoformat()
            wti_from = (LAST_TRADE_DATE - timedelta(days=17)).isoformat()

            log("doc dashboard cho ca hai che do")
            payload = {
                "generatedAt": None,
                "note": (
                    f"Dữ liệu thị trường trong tệp này lấy từ bộ dữ liệu {sim.DATASET_PATH.name} "
                    f"({len(frame)} phiên, {sim.FIRST_TRADE_DATE.isoformat()} → "
                    f"{sim.LAST_TRADE_DATE.isoformat()}); mọi kết quả mô hình, thống kê và câu "
                    "trả lời đều do backend thật của dự án tính ra từ dữ liệu đó."
                ),
                "dashboard": {
                    "replay": get_json(
                        client,
                        f"/api/v1/dashboard?mode=replay&benchmark=brent&from={replay_from}&to={replay_to}",
                    ),
                    "replayWide": get_json(
                        client,
                        "/api/v1/dashboard?mode=replay&benchmark=brent"
                        f"&from={replay_wide_from}&to={replay_to}",
                    ),
                    "live": get_json(
                        client,
                        f"/api/v1/dashboard?mode=live&benchmark=brent&from={live_from}&to={live_to}",
                    ),
                    "liveWide": get_json(
                        client,
                        f"/api/v1/dashboard?mode=live&benchmark=brent&from={live_wide_from}&to={wide_to}",
                    ),
                    "emptyWti": get_json(
                        client,
                        f"/api/v1/dashboard?mode=live&benchmark=wti&from={wti_from}"
                        f"&to={LAST_TRADE_DATE.isoformat()}",
                    ),
                },
                "workbench": {
                    "preview": preview,
                    "active": run,
                    "exports": collect_exports(client, run["run_id"]),
                },
                "liveForecast": live_forecast,
                "integrations": {
                    "ai": get_json(client, "/api/v1/integrations/ai"),
                    "gemini": get_json(client, "/api/v1/integrations/gemini"),
                    "direct": get_json(client, "/api/v1/integrations/direct"),
                },
                "chat": collect_chat(client, run["run_id"], (live_from, live_to)),
            }
        # Windows giữ tệp SQLite mở cho tới khi engine bị đóng.
        app.state.engine.dispose()

    payload["generatedAt"] = payload["dashboard"]["live"]["meta"].get("updated_at")
    out = HERE / "demo-data.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"da ghi {out} ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
