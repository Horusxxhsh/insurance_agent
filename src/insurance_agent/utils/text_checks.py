from __future__ import annotations

import re
from collections import Counter


NUMBER_PATTERN = re.compile(r"\d+(?:\.\d+)?")
NUMBER_WITH_UNIT_PATTERN = re.compile(
    r"\d+(?:\.\d+)?\s*(?:万亿元|亿元|万元|元|年|个月|月|天|次|%|％|人)"
)
DATE_PATTERN = re.compile(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?")


def extract_numbers(text: str) -> list[str]:
    return NUMBER_PATTERN.findall(text or "")


def extract_number_units(text: str) -> list[str]:
    return [item.replace(" ", "") for item in NUMBER_WITH_UNIT_PATTERN.findall(text or "")]


def strip_number_unit(value: str) -> str:
    match = NUMBER_PATTERN.search(value or "")
    return match.group(0) if match else ""


def extract_dates(text: str) -> list[str]:
    normalized_dates: list[str] = []
    for year, month, day in DATE_PATTERN.findall(text or ""):
        normalized_dates.append(f"{int(year):04d}-{int(month):02d}-{int(day):02d}")
    return normalized_dates


def jaccard_similarity(items_a: list[str], items_b: list[str]) -> float:
    set_a = {item.strip().lower() for item in items_a if item.strip()}
    set_b = {item.strip().lower() for item in items_b if item.strip()}
    if not set_a and not set_b:
        return 1.0
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def numeric_consistency(query_text: str, context_text: str, answer_text: str) -> dict:
    query_dates = Counter(extract_dates(query_text))
    context_dates = Counter(extract_dates(context_text))
    answer_dates = Counter(extract_dates(answer_text))
    if answer_dates:
        unsupported_dates = sorted((answer_dates - context_dates).elements())
        return {
            "passed": not unsupported_dates,
            "query_numbers": list(query_dates.elements()),
            "context_numbers": list(context_dates.elements()),
            "answer_numbers": list(answer_dates.elements()),
            "unsupported_numbers": unsupported_dates,
            "query_context_gap": sorted((query_dates - context_dates).elements()),
            "mode": "date",
        }

    query_number_units = Counter(extract_number_units(query_text))
    context_number_units = Counter(extract_number_units(context_text))
    answer_number_units = Counter(extract_number_units(answer_text))

    if answer_number_units:
        context_plain_numbers = Counter(extract_numbers(context_text))
        unsupported_number_units: list[str] = []
        for item in answer_number_units.elements():
            if context_number_units[item] > 0:
                context_number_units[item] -= 1
                continue
            plain_number = strip_number_unit(item)
            if plain_number and context_plain_numbers[plain_number] > 0:
                context_plain_numbers[plain_number] -= 1
                continue
            unsupported_number_units.append(item)
        passed = not unsupported_number_units
        return {
            "passed": passed,
            "query_numbers": list(query_number_units.elements()),
            "context_numbers": list(context_number_units.elements()),
            "answer_numbers": list(answer_number_units.elements()),
            "unsupported_numbers": unsupported_number_units,
            "query_context_gap": sorted((query_number_units - context_number_units).elements()),
            "mode": "number_with_unit",
        }

    query_numbers = Counter(extract_numbers(query_text))
    context_numbers = Counter(extract_numbers(context_text))
    answer_numbers = Counter(extract_numbers(answer_text))
    unsupported = sorted((answer_numbers - context_numbers).elements())
    conflicting = sorted((query_numbers - context_numbers).elements())
    passed = not unsupported
    return {
        "passed": passed,
        "query_numbers": list(query_numbers.elements()),
        "context_numbers": list(context_numbers.elements()),
        "answer_numbers": list(answer_numbers.elements()),
        "unsupported_numbers": unsupported,
        "query_context_gap": conflicting,
        "mode": "number_only",
    }
