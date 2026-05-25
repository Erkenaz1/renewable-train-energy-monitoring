# -*- coding: utf-8 -*-
"""Проверка качества расчетного прогноза и IT-архитектуры прототипа."""

from __future__ import annotations

from datetime import datetime, timezone

from .data import SCENARIOS, STATIONS
from .ems import build_dashboard_payload
from .forecasting import build_forecast


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _status(ok: bool) -> str:
    return "ok" if ok else "warning"


def build_forecast_quality_report() -> dict:
    """Run deterministic checks for all stations and all forecast scenarios."""

    scenario_rows = []
    checks_total = 0
    checks_passed = 0
    warnings = []
    risk_counts = {"green": 0, "amber": 0, "red": 0}

    min_route_soc = 100.0
    min_bess_soc = 100.0
    max_balance = -10**9
    min_balance = 10**9

    for station in STATIONS.values():
        for scenario in SCENARIOS.values():
            forecast = build_forecast(station, scenario)
            payload = build_dashboard_payload(station, scenario, forecast)
            totals = forecast["totals"]
            decision = payload["decision"]
            route_soc = float(decision["route_soc_min_pct"])
            bess_min = float(totals["min_bess_soc_pct"])
            balance = float(totals["balance_mwh"])

            checks = []
            energy_balance_ok = abs(
                totals["res_mwh"] - totals["pv_mwh"] - totals["wind_mwh"]
            ) <= 0.02
            checks.append(("energy_balance", energy_balance_ok))
            checks.append(("non_negative_energy", totals["pv_mwh"] >= 0 and totals["wind_mwh"] >= 0 and totals["charge_mwh"] >= 0))
            checks.append(("bess_soc_range", 15 <= bess_min <= 98 and 15 <= totals["final_bess_soc_pct"] <= 98))
            checks.append(("route_soc_present", 0 <= route_soc <= 100))
            checks.append(("red_when_route_soc_low", route_soc >= 20 or decision["risk"] == "red"))
            checks.append(("decision_text_present", bool(decision["decision"] and decision["ems_action"] and decision["decision_support_explain"])))

            row_ok = all(item[1] for item in checks)
            for check_name, ok in checks:
                checks_total += 1
                if ok:
                    checks_passed += 1
                else:
                    warnings.append(f"{station['name']} / {scenario['name']}: {check_name}")

            risk_counts[decision["risk"]] += 1
            min_route_soc = min(min_route_soc, route_soc)
            min_bess_soc = min(min_bess_soc, bess_min)
            max_balance = max(max_balance, balance)
            min_balance = min(min_balance, balance)

            scenario_rows.append(
                {
                    "station": station["name"],
                    "scenario": scenario["name"],
                    "risk": decision["risk"],
                    "verdict": "Проверено" if row_ok else "Нужна проверка",
                    "pv_mwh": totals["pv_mwh"],
                    "wind_mwh": totals["wind_mwh"],
                    "res_mwh": totals["res_mwh"],
                    "charge_mwh": totals["charge_mwh"],
                    "balance_mwh": totals["balance_mwh"],
                    "min_bess_soc_pct": totals["min_bess_soc_pct"],
                    "route_soc_min_pct": route_soc,
                    "decision": decision["title"],
                }
            )

    coverage = len(STATIONS) * len(SCENARIOS)
    pass_rate = round(checks_passed / checks_total * 100, 1) if checks_total else 0

    metrics = [
        {
            "name": "Покрытие сценариев",
            "value": f"{coverage}/{coverage}",
            "status": "ok",
            "note": "Проверены все станции и сценарии прогнозирования.",
        },
        {
            "name": "Энергетический баланс",
            "value": f"{pass_rate}%",
            "status": _status(pass_rate >= 95),
            "note": "Контроль равенства: ЖЭК = КЭС + ЖелЭС; зарядка и баланс не уходят в невозможные значения.",
        },
        {
            "name": "Минимальный SOC BESS",
            "value": f"{min_bess_soc:.1f}%",
            "status": _status(min_bess_soc >= 15),
            "note": "Накопитель не выходит за допустимые пределы модели 15-98%.",
        },
        {
            "name": "Минимальный SOC маршрута",
            "value": f"{min_route_soc:.1f}%",
            "status": "warning" if min_route_soc < 20 else "ok",
            "note": "Если SOC ниже 20%, EMS обязана выдать сценарий вынужденной зарядки.",
        },
        {
            "name": "Диапазон баланса ЖЭК",
            "value": f"{min_balance:.1f}...{max_balance:.1f} МВт·ч",
            "status": "ok",
            "note": "Положительный баланс означает запас для BESS или ближайших инфраструктурных нужд.",
        },
        {
            "name": "Решения EMS",
            "value": f"{risk_counts['green']} норма / {risk_counts['amber']} контроль / {risk_counts['red']} риск",
            "status": "ok",
            "note": "Для каждого прогноза сформированы риск, объяснение и действие диспетчера.",
        },
    ]

    return {
        "generated_at": _utc_now(),
        "summary": {
            "status": "ok" if not warnings else "warning",
            "stations": len(STATIONS),
            "scenarios": len(SCENARIOS),
            "combinations": coverage,
            "checks_total": checks_total,
            "checks_passed": checks_passed,
            "pass_rate_pct": pass_rate,
            "warnings": warnings,
        },
        "metrics": metrics,
        "scenarios": scenario_rows,
    }


def build_system_audit() -> dict:
    """Architecture checklist for diploma demonstration and future production rollout."""

    items = [
        {
            "area": "Frontend",
            "status": "ok",
            "implemented": "Русский dashboard, адаптивная сетка, графики SVG, выбор станции и сценария.",
            "evidence": "renewable_train_monitoring/static/index.html",
            "production_next": "Разделить на компоненты React/Vue и добавить e2e-тесты интерфейса.",
        },
        {
            "area": "APIs & Backend Logic",
            "status": "ok",
            "implemented": "REST endpoints для health, readiness, stations, scenarios, dashboard, forecast metrics и system audit.",
            "evidence": "renewable_train_monitoring/app/server.py",
            "production_next": "Перейти на FastAPI/OpenAPI для автодокументации и typed schemas.",
        },
        {
            "area": "Database & Storage",
            "status": "prototype",
            "implemented": "Расчетные данные хранятся в Python-слое, логи пишутся в JSONL.",
            "evidence": "renewable_train_monitoring/app/data.py; renewable_train_monitoring/logs/server.log",
            "production_next": "PostgreSQL/TimescaleDB: telemetry, forecast_runs, decisions, users, audit_log.",
        },
        {
            "area": "Backend",
            "status": "ok",
            "implemented": "Прогноз 24 часа, EMS-решение, проверки качества прогноза и обработка ошибок.",
            "evidence": "forecasting.py; ems.py; quality.py",
            "production_next": "Добавить очередь задач для долгих расчетов и версионирование расчетных параметров.",
        },
        {
            "area": "Auth & Permissions",
            "status": "prototype",
            "implemented": "Локальный прототип работает в read-only режиме без изменения данных пользователем.",
            "evidence": "Только GET endpoints, нет destructive API.",
            "production_next": "JWT/OAuth2, роли dispatcher/engineer/admin, права по станции и типу действия.",
        },
        {
            "area": "Hosting & Deployment",
            "status": "prototype",
            "implemented": "Локальный запуск одной командой на 127.0.0.1:8010.",
            "evidence": "python -m renewable_train_monitoring.app.server",
            "production_next": "Dockerfile, docker-compose, staging/prod окружения.",
        },
        {
            "area": "Cloud & Compute",
            "status": "planned",
            "implemented": "Архитектура отделяет frontend, API, forecast engine и хранилище.",
            "evidence": "API boundaries and architecture endpoint.",
            "production_next": "VM/Kubernetes, managed PostgreSQL, object storage for scenario reports.",
        },
        {
            "area": "CI/CD & Version Control",
            "status": "ok",
            "implemented": "GitHub Actions запускает unit-тесты расчетов и smoke-check backend.",
            "evidence": ".github/workflows/ci.yml; tests/test_monitoring.py",
            "production_next": "Добавить lint, release artifact и deployment approval.",
        },
        {
            "area": "Security & RLS",
            "status": "prototype",
            "implemented": "Security headers, path traversal protection, read-only API.",
            "evidence": "server.py security headers and static path validation.",
            "production_next": "RLS policies in PostgreSQL by station_id and user role, secrets manager.",
        },
        {
            "area": "Rate Limiting",
            "status": "ok",
            "implemented": "In-memory limit by client IP for local prototype.",
            "evidence": "server.py RATE_LIMIT settings.",
            "production_next": "Nginx/API Gateway/Redis rate limit per user and token.",
        },
        {
            "area": "Caching & CDN",
            "status": "prototype",
            "implemented": "API is no-store, static files have short cache policy.",
            "evidence": "Cache-Control headers in server.py.",
            "production_next": "CDN for static assets, ETag/immutable bundles, API cache only for safe reference data.",
        },
        {
            "area": "Load Balancing & Scaling",
            "status": "planned",
            "implemented": "Backend is stateless for read endpoints, so can be replicated.",
            "evidence": "No server-side session dependency.",
            "production_next": "Load balancer, horizontal API replicas, separate forecast workers.",
        },
        {
            "area": "Error Tracking & Logs",
            "status": "ok",
            "implemented": "Structured JSONL logs for requests, rate-limit events and server errors.",
            "evidence": "renewable_train_monitoring/logs/server.log",
            "production_next": "Sentry/OpenTelemetry + centralized log storage.",
        },
        {
            "area": "Availability & Recovery",
            "status": "prototype",
            "implemented": "Health/readiness endpoints and deterministic fallback data in frontend.",
            "evidence": "/api/health, /api/ready, frontend fallback mode.",
            "production_next": "Backups, restore test, RPO/RTO targets, multi-instance deployment.",
        },
    ]

    counts = {}
    for item in items:
        counts[item["status"]] = counts.get(item["status"], 0) + 1

    return {
        "generated_at": _utc_now(),
        "summary": {
            "total": len(items),
            "ok": counts.get("ok", 0),
            "prototype": counts.get("prototype", 0),
            "planned": counts.get("planned", 0),
            "note": "Для дипломного прототипа реализованы рабочие части мониторинга и проверки; cloud/CI/CD/RLS описаны как следующий production-уровень.",
        },
        "items": items,
    }
