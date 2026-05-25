# -*- coding: utf-8 -*-
"""Логика принятия решений EMS для функционального прототипа."""

from __future__ import annotations


def make_decision(station: dict, scenario: dict, forecast: dict) -> dict:
    totals = forecast["totals"]
    route_soc_min = scenario.get("route_soc_min_pct") or station["route_soc_min_pct"]
    res = totals["res_mwh"]
    charge = totals["charge_mwh"]
    min_bess_soc = totals["min_bess_soc_pct"]
    balance = totals["balance_mwh"]

    if route_soc_min < 20:
        forced_km = scenario.get("forced_charge_km", 259.1)
        return {
            "risk": "red",
            "badge": "Риск SOC",
            "title": "Нужна вынужденная зарядка",
            "decision": (
                f"По маршруту SOC аккумулятора снижается до {route_soc_min:.1f}%. "
                f"Дополнительную зарядку нужно запланировать примерно на {forced_km:.1f} км от Арыс-2."
            ),
            "forecast_explain": (
                "Повышенная скорость увеличивает расход энергии, поэтому запас аккумулятора "
                "падает ниже безопасного порога 20%."
            ),
            "ems_action": (
                "Заранее забронировать зарядное окно, подготовить резерв BESS и пересчитать график движения."
            ),
            "decision_support_explain": (
                "Модуль поддержки решений объясняет диспетчеру причину риска и предлагает точку дополнительной зарядки."
            ),
            "route_soc_min_pct": route_soc_min,
        }

    if min_bess_soc < 55 or scenario["id"] in {"low_wind", "two_trips"}:
        if scenario["id"] == "two_trips":
            title = "Зарядку нужно разделить на два окна"
            decision = (
                "При двух рейсах суточный спрос на зарядку возрастает. EMS делит зарядку "
                "на два временных окна, чтобы не перегружать BESS."
            )
            action = (
                "Первое окно зарядки около 10:00, второе около 20:00; BESS работает в режиме сглаживания пиков."
            )
        else:
            title = "Нужно контролировать резерв BESS"
            decision = (
                "При слабом ветре зарядку желательно сместить ближе к максимуму солнечной генерации."
            )
            action = (
                "Перенести зарядку на интервал 11:00-16:00 и удерживать SOC BESS выше 60%."
            )
        return {
            "risk": "amber",
            "badge": "Требуется контроль",
            "title": title,
            "decision": decision,
            "forecast_explain": (
                f"Прогноз ЖЭК: {res:.1f} МВт·ч, спрос на зарядку: {charge:.2f} МВт·ч."
            ),
            "ems_action": action,
            "decision_support_explain": (
                "Модуль поддержки решений показывает диспетчеру, какой параметр ограничивает режим: ветер, спрос или SOC BESS."
            ),
            "route_soc_min_pct": route_soc_min,
        }

    if balance >= 0:
        return {
            "risk": "green",
            "badge": "Риск низкий",
            "title": "ЖЭК достаточно",
            "decision": (
                "Зарядку можно выполнить по плану. Излишек энергии сохраняется в BESS "
                "или передается на ближайшие вспомогательные нужды."
            ),
            "forecast_explain": (
                f"Генерация КЭС+ЖелЭС: {res:.1f} МВт·ч, спрос: {charge:.2f} МВт·ч."
            ),
            "ems_action": "Выполнить зарядку по графику, BESS оставить в резервном режиме.",
            "decision_support_explain": (
                "Модуль поддержки решений поясняет, что генерации достаточно и внешний сетевой резерв не требуется."
            ),
            "route_soc_min_pct": route_soc_min,
        }

    return {
        "risk": "red",
        "badge": "Дефицит энергии",
        "title": "Нужен резерв внешней сети",
        "decision": (
            "Генерация ЖЭК не покрывает зарядный спрос. Нужно подключить внешний сетевой резерв "
            "и скорректировать расписание зарядки."
        ),
        "forecast_explain": f"Дефицит энергии составляет {abs(balance):.2f} МВт·ч.",
        "ems_action": "Использовать BESS, подключить внешний резерв и пересчитать зарядное окно.",
        "decision_support_explain": (
            "Модуль поддержки решений объясняет причину дефицита и показывает рекомендуемое резервное действие."
        ),
        "route_soc_min_pct": route_soc_min,
    }


def build_dashboard_payload(station: dict, scenario: dict, forecast: dict) -> dict:
    decision = make_decision(station, scenario, forecast)
    return {
        "station": station,
        "scenario": {
            "id": scenario["id"],
            "name": scenario["name"],
            "pv_factor": scenario["pv_factor"],
            "wind_factor": scenario["wind_factor"],
            "load_factor": scenario["load_factor"],
        },
        "forecast": forecast,
        "decision": decision,
    }
