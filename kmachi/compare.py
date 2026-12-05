"""制度データから、サイトが読む比較データ（JSON 用 dict）を事前計算する。"""
from __future__ import annotations

import pandas as pd

_UNCONFIRMED = {"status": "unconfirmed", "amount_yen": None, "text": None, "note": "",
                "source_url": "", "fiscal_year": "", "checked_on": ""}


def _cell(row, kind: str) -> dict:
    if row is None or row.status != "confirmed":
        cell = dict(_UNCONFIRMED)
        if row is not None:
            cell["note"] = row.note
        return cell
    return {"status": "confirmed",
            "amount_yen": int(row.amount_yen) if kind == "amount" else None,
            "text": row.text if kind == "flag" else None,
            "note": row.note, "source_url": row.source_url,
            "fiscal_year": row.fiscal_year, "checked_on": row.checked_on}


def build_compare(facts: pd.DataFrame, items: pd.DataFrame, scenarios: pd.DataFrame,
                  targets: pd.DataFrame, generated_on: str) -> dict:
    """収集済み自治体×シナリオの項目別セルと年間合計を返す。

    amount_yen は負担が正、支援が負。合計は、そのペルソナの必須の金額項目が
    すべて confirmed のときだけ出し、そうでなければ None（一部だけの合計は見せない）。
    """
    lookup = {(r.muni_code, r.scenario_id, r.item_id): r for r in facts.itertuples(index=False)}
    collected = targets[targets["status"] == "collected"]
    out = []
    for sc in scenarios.itertuples(index=False):
        its = items[items["personas"].str.split(";").apply(lambda ps: sc.persona_id in ps)]
        rows = []
        for t in collected.itertuples(index=False):
            cells = {i.item_id: _cell(lookup.get((t.muni_code, sc.scenario_id, i.item_id)), i.kind)
                     for i in its.itertuples(index=False)}
            required = [i.item_id for i in its.itertuples(index=False)
                        if i.kind == "amount" and i.required == "true"]
            total = None
            if all(cells[k]["status"] == "confirmed" for k in required):
                total = sum(cells[k]["amount_yen"] for k in required)
            rows.append({"muni_code": t.muni_code, "name": t.name, "total_yen": total, "cells": cells})
        out.append({"scenario_id": sc.scenario_id, "persona_id": sc.persona_id,
                    "persona_label": sc.persona_label, "label": sc.label,
                    "items": [{"item_id": i.item_id, "label": i.label, "kind": i.kind,
                               "required": i.required == "true"}
                              for i in its.itertuples(index=False)],
                    "rows": rows})
    return {"generated_on": generated_on, "scenarios": out}
