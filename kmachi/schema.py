"""制度データ（CSV）の読込と検証。"""
from __future__ import annotations

import re
from datetime import date

import pandas as pd

_INT = re.compile(r"^-?\d+$")


def load_table(path: str) -> pd.DataFrame:
    """CSV を全列文字列で読む（コードの先頭ゼロを守り、空欄は空文字にする）。"""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _is_iso_date(s: str) -> bool:
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", s))


def validate_facts(facts: pd.DataFrame, items: pd.DataFrame,
                   scenarios: pd.DataFrame, targets: pd.DataFrame) -> list[str]:
    """facts の誤りをすべて集めて返す。空リストなら正常。"""
    kinds = dict(zip(items["item_id"], items["kind"]))
    scenario_ids = set(scenarios["scenario_id"])
    muni_codes = set(targets["muni_code"])
    errors: list[str] = []
    for i, row in facts.iterrows():
        where = f"facts {i + 2}行目 muni_code={row['muni_code']} item_id={row['item_id']}"
        if row["muni_code"] not in muni_codes:
            errors.append(f"{where}: targets にない muni_code")
        if row["scenario_id"] not in scenario_ids:
            errors.append(f"{where}: scenarios にない scenario_id={row['scenario_id']}")
        kind = kinds.get(row["item_id"])
        if kind is None:
            errors.append(f"{where}: items にない item_id")
        if row["status"] != "confirmed":
            continue
        if kind == "amount" and not _INT.match(row["amount_yen"]):
            errors.append(f"{where}: amount_yen が整数でない（{row['amount_yen']!r}）")
        if kind == "flag" and not row["text"]:
            errors.append(f"{where}: text が空")
        if not row["source_url"]:
            errors.append(f"{where}: source_url が空（confirmed には出典が必須）")
        if not row["fiscal_year"]:
            errors.append(f"{where}: fiscal_year が空")
        if not _is_iso_date(row["checked_on"]):
            errors.append(f"{where}: checked_on が ISO 日付でない（{row['checked_on']!r}）")
    return errors


def validate_items(items: pd.DataFrame) -> list[str]:
    """items.csv の kind と required の値を確認する（誤った値が合計0円になるのを防ぐ）。"""
    errors = []
    for n, r in enumerate(items.itertuples(index=False), start=2):
        if r.kind not in ("amount", "flag"):
            errors.append(f"items {n}行目 item_id={r.item_id} kind は amount か flag（現在: {r.kind!r}）")
        if r.required not in ("true", "false"):
            errors.append(f"items {n}行目 item_id={r.item_id} required は true か false（現在: {r.required!r}）")
    return errors
