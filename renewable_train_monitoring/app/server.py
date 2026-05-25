# -*- coding: utf-8 -*-
"""Small standard-library HTTP server for the functional dashboard prototype."""

from __future__ import annotations

import argparse
import json
import mimetypes
import time
import traceback
from collections import defaultdict, deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .data import ARCHITECTURE, SCENARIOS, STATIONS
from .ems import build_dashboard_payload
from .forecasting import build_forecast
from .quality import build_forecast_quality_report, build_system_audit


ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = ROOT / "static"
LOG_DIR = ROOT / "logs"
LOG_FILE = LOG_DIR / "server.log"

RATE_LIMIT_WINDOW_SEC = 60
RATE_LIMIT_REQUESTS = 180
RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "connect-src 'self' http://127.0.0.1:* http://localhost:*; "
        "base-uri 'none'; frame-ancestors 'none'"
    ),
}


def _public_station(station: dict) -> dict:
    return {
        "id": station["id"],
        "name": station["name"],
        "lat": station["lat"],
        "lon": station["lon"],
        "pv_panels": station["pv_panels"],
        "wind_turbines": station["wind_turbines"],
        "charger_mw": station["charger_mw"],
        "bess_kwh": station["bess_kwh"],
    }


class MonitoringHandler(BaseHTTPRequestHandler):
    server_version = "Renewable-Train-Monitoring/1.0"

    def do_GET(self) -> None:  # noqa: N802 - stdlib method name
        started_at = time.monotonic()
        status = 500
        if not self._rate_limit_ok():
            status = 429
            self._send_json({"error": "rate limit exceeded", "retry_after_sec": 60}, status=status)
            self._write_log("rate_limited", status=status, elapsed_ms=self._elapsed_ms(started_at))
            return

        try:
            status = self._handle_get()
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            status = 500
            self._write_log(
                "server_error",
                status=status,
                error=str(exc),
                traceback=traceback.format_exc(limit=6),
                elapsed_ms=self._elapsed_ms(started_at),
            )
            self._send_json({"error": "internal server error"}, status=status)
            return

        self._write_log("request", status=status, elapsed_ms=self._elapsed_ms(started_at))

    def _handle_get(self) -> int:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/api/health":
            self._send_json({"status": "ok", "service": "renewable-train-monitoring"})
            return 200

        if path == "/api/ready":
            self._send_json(
                {
                    "status": "ready",
                    "service": "renewable-train-monitoring",
                    "stations": len(STATIONS),
                    "scenarios": len(SCENARIOS),
                    "storage": "design-data-in-memory + jsonl-logs",
                    "rate_limit_requests_per_min": RATE_LIMIT_REQUESTS,
                }
            )
            return 200

        if path == "/api/architecture":
            self._send_json({"architecture": ARCHITECTURE})
            return 200

        if path == "/api/system-audit":
            self._send_json(build_system_audit())
            return 200

        if path == "/api/forecast-metrics":
            self._send_json(build_forecast_quality_report())
            return 200

        if path == "/api/stations":
            self._send_json({"stations": [_public_station(item) for item in STATIONS.values()]})
            return 200

        if path == "/api/scenarios":
            scenarios = [{"id": item["id"], "name": item["name"]} for item in SCENARIOS.values()]
            self._send_json({"scenarios": scenarios})
            return 200

        if path == "/api/dashboard":
            station_id = query.get("station", ["turkestan"])[0]
            scenario_id = query.get("scenario", ["base"])[0]
            station = STATIONS.get(station_id)
            scenario = SCENARIOS.get(scenario_id)
            if station is None or scenario is None:
                self._send_json({"error": "unknown station or scenario"}, status=404)
                return 404
            forecast = build_forecast(station, scenario)
            self._send_json(build_dashboard_payload(station, scenario, forecast))
            return 200

        if path == "/":
            return self._send_static(STATIC_DIR / "index.html")

        return self._send_static(STATIC_DIR / path.lstrip("/"))

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        print(f"{self.address_string()} - {format % args}")

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self._send_common_headers(
            content_type="application/json; charset=utf-8",
            content_length=len(body),
            cache_control="no-store",
        )
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, file_path: Path) -> int:
        try:
            resolved = file_path.resolve()
            resolved.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self.send_error(403)
            return 403

        if not resolved.exists() or not resolved.is_file():
            self.send_error(404)
            return 404

        content_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
        if content_type.startswith("text/"):
            content_type = f"{content_type}; charset=utf-8"
        body = resolved.read_bytes()
        self.send_response(200)
        cache_control = "no-store" if resolved.name == "index.html" else "public, max-age=300"
        self._send_common_headers(
            content_type=content_type,
            content_length=len(body),
            cache_control=cache_control,
        )
        self.end_headers()
        self.wfile.write(body)
        return 200

    def _send_common_headers(self, content_type: str, content_length: int, cache_control: str) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(content_length))
        self.send_header("Cache-Control", cache_control)
        for header, value in SECURITY_HEADERS.items():
            self.send_header(header, value)

        origin = self.headers.get("Origin", "")
        if origin.startswith("http://127.0.0.1:") or origin.startswith("http://localhost:"):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

        client_ip = self._client_ip()
        remaining = max(0, RATE_LIMIT_REQUESTS - len(RATE_BUCKETS.get(client_ip, ())))
        self.send_header("X-RateLimit-Limit", str(RATE_LIMIT_REQUESTS))
        self.send_header("X-RateLimit-Remaining", str(remaining))

    def _client_ip(self) -> str:
        return self.client_address[0] if self.client_address else "unknown"

    def _rate_limit_ok(self) -> bool:
        now = time.monotonic()
        bucket = RATE_BUCKETS[self._client_ip()]
        while bucket and now - bucket[0] > RATE_LIMIT_WINDOW_SEC:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_REQUESTS:
            return False
        bucket.append(now)
        return True

    def _write_log(self, event: str, **fields: object) -> None:
        payload = {
            "ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "event": event,
            "client": self._client_ip(),
            "method": self.command,
            "path": self.path,
            **fields,
        }
        try:
            LOG_DIR.mkdir(exist_ok=True)
            with LOG_FILE.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        except OSError:
            pass

    @staticmethod
    def _elapsed_ms(started_at: float) -> int:
        return int((time.monotonic() - started_at) * 1000)


def run(host: str, port: int) -> None:
    server = ThreadingHTTPServer((host, port), MonitoringHandler)
    print(f"Renewable train monitoring dashboard: http://{host}:{port}/")
    server.serve_forever()


def check() -> None:
    station = STATIONS["turkestan"]
    scenario = SCENARIOS["base"]
    payload = build_dashboard_payload(station, scenario, build_forecast(station, scenario))
    print(json.dumps({"check": "ok", "title": payload["decision"]["title"]}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8010)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        check()
        return
    run(args.host, args.port)


if __name__ == "__main__":
    main()
