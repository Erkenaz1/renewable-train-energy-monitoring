# -*- coding: utf-8 -*-
"""Forecast and digital-twin calculations for the functional prototype."""

from __future__ import annotations

import math


HOURS = list(range(24))


def _normalise(profile: list[float], target_total: float) -> list[float]:
    total = sum(profile)
    if total <= 0:
        return [0.0 for _ in profile]
    return [value / total * target_total for value in profile]


def _solar_shape() -> list[float]:
    profile = []
    for hour in HOURS:
        if hour < 6 or hour > 19:
            profile.append(0.0)
            continue
        x = (hour - 6) / 13
        profile.append(math.sin(math.pi * x) ** 1.65)
    return profile


def _wind_shape() -> list[float]:
    profile = []
    for hour in HOURS:
        daily = 0.75 + 0.23 * math.sin((hour + 3) / 24 * math.pi * 2)
        pulse = 0.08 * math.sin(hour / 24 * math.pi * 6)
        profile.append(max(0.05, daily + pulse))
    return profile


def _charging_load(total_mwh: float, scenario_id: str) -> list[float]:
    load = [0.0 for _ in HOURS]
    if scenario_id == "two_trips":
        load[10] = total_mwh * 0.48
        load[20] = total_mwh * 0.52
    elif scenario_id == "high_speed":
        load[13] = total_mwh * 0.68
        load[16] = total_mwh * 0.32
    else:
        load[13] = total_mwh
    return load


def build_forecast(station: dict, scenario: dict) -> dict:
    """Build a 24-hour forecast from station design data and scenario factors."""

    pv_total = station["pv_daily_mwh"] * scenario["pv_factor"]
    wind_total = station["wind_daily_mwh"] * scenario["wind_factor"]
    load_total = station["charge_daily_mwh"] * scenario["load_factor"]

    pv = _normalise(_solar_shape(), pv_total)
    wind = _normalise(_wind_shape(), wind_total)
    load = _charging_load(load_total, scenario["id"])

    bess_mwh = station["bess_kwh"] / 1000
    soc_start = max(20.0, min(95.0, station["soc_start_pct"] + scenario["soc_offset_pct"]))
    soc = []
    level = soc_start
    for hour in HOURS:
        balance = pv[hour] + wind[hour] - load[hour]
        level = max(15.0, min(98.0, level + balance / bess_mwh * 1.8))
        soc.append(level)

    series = []
    for hour in HOURS:
        series.append(
            {
                "hour": hour,
                "pv_mwh": round(pv[hour], 4),
                "wind_mwh": round(wind[hour], 4),
                "charge_mwh": round(load[hour], 4),
                "bess_soc_pct": round(soc[hour], 2),
                "res_mwh": round(pv[hour] + wind[hour], 4),
                "balance_mwh": round(pv[hour] + wind[hour] - load[hour], 4),
            }
        )

    return {
        "totals": {
            "pv_mwh": round(pv_total, 3),
            "wind_mwh": round(wind_total, 3),
            "res_mwh": round(pv_total + wind_total, 3),
            "charge_mwh": round(load_total, 3),
            "balance_mwh": round(pv_total + wind_total - load_total, 3),
            "final_bess_soc_pct": round(soc[-1], 1),
            "min_bess_soc_pct": round(min(soc), 1),
        },
        "series": series,
    }
