# -*- coding: utf-8 -*-
"""Исходные данные для функционального прототипа мониторинга.

Значения взяты из расчетного пакета диплома. В реальной системе этот слой
может быть заменен на PostgreSQL/TimescaleDB или другой источник телеметрии.
"""

STATIONS = {
    "turkestan": {
        "id": "turkestan",
        "name": "Туркестан",
        "lat": 43.286,
        "lon": 68.213,
        "pv_daily_mwh": 13.13,
        "wind_daily_mwh": 26.52,
        "charge_daily_mwh": 0.9347,
        "bess_kwh": 1200,
        "pv_panels": 5455,
        "wind_turbines": 1,
        "charger_mw": 5,
        "soc_start_pct": 78,
        "route_soc_min_pct": 30.5,
        "route_marker_pct": 40,
        "capex_mln_kzt": 4634.3,
    },
    "shieli": {
        "id": "shieli",
        "name": "Шиели",
        "lat": 44.172,
        "lon": 66.735,
        "pv_daily_mwh": 13.16,
        "wind_daily_mwh": 30.79,
        "charge_daily_mwh": 1.3305,
        "bess_kwh": 1600,
        "pv_panels": 5455,
        "wind_turbines": 1,
        "charger_mw": 5,
        "soc_start_pct": 74,
        "route_soc_min_pct": 30.5,
        "route_marker_pct": 68,
        "capex_mln_kzt": 4710.2,
    },
}


SCENARIOS = {
    "base": {
        "id": "base",
        "name": "Базовый режим",
        "pv_factor": 1.0,
        "wind_factor": 1.0,
        "load_factor": 1.0,
        "soc_offset_pct": 0,
        "route_soc_min_pct": None,
    },
    "cloudy": {
        "id": "cloudy",
        "name": "Облачный день",
        "pv_factor": 0.55,
        "wind_factor": 1.0,
        "load_factor": 1.0,
        "soc_offset_pct": -5,
        "route_soc_min_pct": None,
    },
    "low_wind": {
        "id": "low_wind",
        "name": "Слабый ветер",
        "pv_factor": 1.0,
        "wind_factor": 0.55,
        "load_factor": 1.0,
        "soc_offset_pct": -9,
        "route_soc_min_pct": None,
    },
    "two_trips": {
        "id": "two_trips",
        "name": "Два рейса",
        "pv_factor": 0.75,
        "wind_factor": 0.75,
        "load_factor": 2.0,
        "soc_offset_pct": -14,
        "route_soc_min_pct": None,
    },
    "high_speed": {
        "id": "high_speed",
        "name": "Скорость 80 км/ч",
        "pv_factor": 0.9,
        "wind_factor": 0.8,
        "load_factor": 1.35,
        "soc_offset_pct": -28,
        "route_soc_min_pct": 14.7,
        "forced_charge_km": 259.1,
    },
}


ARCHITECTURE = [
    {
        "layer": "Frontend dashboard",
        "module": "static/index.html",
        "purpose": "Показывает станцию, сценарий, графики, состояние ЖЭК, BESS и решение EMS.",
    },
    {
        "layer": "API gateway",
        "module": "app/server.py",
        "purpose": "Принимает запросы frontend и возвращает данные в формате JSON.",
    },
    {
        "layer": "Data repository",
        "module": "app/data.py",
        "purpose": "Хранит расчетные параметры станций, КЭС, ЖелЭС, BESS, зарядки и сценариев.",
    },
    {
        "layer": "Forecast engine",
        "module": "app/forecasting.py",
        "purpose": "Формирует 24-часовой прогноз КЭС, ЖелЭС, зарядной нагрузки и SOC накопителя.",
    },
    {
        "layer": "EMS decision",
        "module": "app/ems.py",
        "purpose": "Определяет, хватает ли ЖЭК, нужен ли резерв BESS или вынужденная зарядка.",
    },
]
