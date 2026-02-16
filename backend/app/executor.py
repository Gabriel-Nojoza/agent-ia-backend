from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd


def _contains_series(s: pd.Series, needle: str) -> pd.Series:
    needle = (needle or "").lower()
    return s.astype(str).str.lower().str.contains(needle, na=False)


def execute(plan: Dict[str, Any], vendas_df: pd.DataFrame, estoque_df: pd.DataFrame) -> Dict[str, Any]:
    dataset = plan.get("dataset", "vendas")
    op = plan.get("operation")
    params = plan.get("params", {}) or {}

    df = vendas_df if dataset == "vendas" else estoque_df

    if op == "cannot_answer":
        return {"ok": False, "answer": params.get("reason", "Não consegui responder com os dados."), "raw": plan}

    def col_exists(c: str):
        if c not in df.columns:
            raise ValueError(f"Coluna '{c}' não existe no dataset '{dataset}'. Colunas: {list(df.columns)}")

    # 1) lookup (ex: "preço do garmin")
    if op == "value_lookup":
        where_col = params["where_col"]
        where_contains = params["where_contains"]
        target_col = params["target_col"]
        pick = params.get("pick", "last")

        col_exists(where_col)
        col_exists(target_col)

        sub = df[_contains_series(df[where_col], where_contains)]
        if sub.empty:
            return {"ok": False, "answer": "Não encontrei resultado para esse item.", "raw": plan}

        series = sub[target_col]
        if pick == "first":
            val = series.iloc[0]
        elif pick == "max":
            val = series.max()
        elif pick == "min":
            val = series.min()
        else:
            val = series.iloc[-1]

        return {"ok": True, "answer": str(val), "raw": {"plan": plan, "value": val}}

    # 2) aggregate
    if op == "aggregate":
        metric_col = params["metric_col"]
        agg = params["agg"]
        col_exists(metric_col)

        s = df[metric_col]
        if agg == "sum":
            v = s.sum()
        elif agg == "mean":
            v = s.mean()
        elif agg == "min":
            v = s.min()
        elif agg == "max":
            v = s.max()
        elif agg == "count":
            v = s.count()
        else:
            raise ValueError(f"Agg inválido: {agg}")

        return {"ok": True, "answer": str(v), "raw": {"plan": plan, "value": v}}

    # 3) aggregate_by_month (vendas)
    if op == "aggregate_by_month":
        if "data" not in df.columns:
            raise ValueError("Dataset vendas precisa ter coluna 'data' datetime.")
        metric_col = params["metric_col"]
        month = int(params["month"])
        year = int(params["year"])
        col_exists(metric_col)

        mask = df["data"].dt.month.eq(month) & df["data"].dt.year.eq(year)
        v = df.loc[mask, metric_col].sum()
        return {"ok": True, "answer": str(v), "raw": {"plan": plan, "value": v}}

    # 4) groupby_agg (top/bottom, mais vendido etc)
    if op == "groupby_agg":
        group_col = params["group_col"]
        metric_col = params["metric_col"]
        agg = params["agg"]
        order = params.get("order", "desc")
        limit = int(params.get("limit", 10))

        col_exists(group_col)
        col_exists(metric_col)

        g = df.groupby(group_col)[metric_col]
        if agg == "sum":
            out = g.sum()
        elif agg == "mean":
            out = g.mean()
        elif agg == "min":
            out = g.min()
        elif agg == "max":
            out = g.max()
        elif agg == "count":
            out = g.count()
        else:
            raise ValueError(f"Agg inválido: {agg}")

        out = out.sort_values(ascending=(order == "asc")).head(max(1, min(limit, 50)))

        items: List[Dict[str, Any]] = []
        for k, v in out.items():
            items.append({"key": str(k), "value": float(v) if isinstance(v, (int, float)) else str(v)})

        return {"ok": True, "answer": items, "raw": {"plan": plan, "items": items}}

    # 5) filter_rows
    if op == "filter_rows":
        filters = params.get("filters", [])
        limit = int(params.get("limit", 20))
        sub = df.copy()

        for f in filters:
            c = f["col"]
            op2 = f["op"]
            val = f["value"]
            col_exists(c)

            if op2 == "contains":
                sub = sub[_contains_series(sub[c], str(val))]
            elif op2 == "=":
                sub = sub[sub[c] == val]
            elif op2 == ">":
                sub = sub[sub[c] > val]
            elif op2 == ">=":
                sub = sub[sub[c] >= val]
            elif op2 == "<":
                sub = sub[sub[c] < val]
            elif op2 == "<=":
                sub = sub[sub[c] <= val]
            else:
                raise ValueError(f"Operador inválido: {op2}")

        rows = sub.head(max(1, min(limit, 50))).fillna("").to_dict(orient="records")
        return {"ok": True, "answer": rows, "raw": {"plan": plan, "rows": rows}}

    return {"ok": False, "answer": "Operação não suportada.", "raw": plan}
