from typing import Any, Dict, List, Optional, Tuple
import pandas as pd


def list_tools() -> List[Dict[str, Any]]:
    """
    Ferramentas que o LLM pode escolher.
    Ele SEMPRE deve devolver um JSON:
    {
      "tool": "<nome>",
      "args": {...}
    }
    """
    return [
        {
            "name": "price_by_product",
            "description": "Buscar preço unitário do produto (em vendas).",
            "args": {"product": "string"},
        },
        {
            "name": "units_sold_by_product",
            "description": "Somar unidades vendidas de um produto (em vendas).",
            "args": {"product": "string", "start": "YYYY-MM-DD|optional", "end": "YYYY-MM-DD|optional"},
        },
        {
            "name": "revenue_total",
            "description": "Somar faturamento total (coluna total em vendas).",
            "args": {"month": "MM|optional", "year": "YYYY|optional"},
        },
        {
            "name": "profit_total",
            "description": "Somar lucro total (coluna lucro em vendas).",
            "args": {"month": "MM|optional", "year": "YYYY|optional"},
        },
        {
            "name": "best_seller",
            "description": "Produto mais vendido (por unidades) em vendas.",
            "args": {"month": "MM|optional", "year": "YYYY|optional"},
        },
        {
            "name": "worst_seller",
            "description": "Produto menos vendido (por unidades) em vendas.",
            "args": {"month": "MM|optional", "year": "YYYY|optional"},
        },
        {
            "name": "top_sellers",
            "description": "Top N produtos mais vendidos (por unidades) em vendas.",
            "args": {"limit": "int"},
        },
        {
            "name": "top_profit_products",
            "description": "Top N produtos que mais deram lucro (soma do lucro por produto) em vendas.",
            "args": {"limit": "int"},
        },
        {
            "name": "stock_by_product",
            "description": "Consultar estoque disponível de um produto (aba estoque).",
            "args": {"product": "string"},
        },
        {
            "name": "low_stock",
            "description": "Listar produtos com estoque <= threshold (aba estoque).",
            "args": {"threshold": "int"},
        },
    ]


def _filter_month_year(df: pd.DataFrame, month: Optional[int], year: Optional[int]) -> pd.DataFrame:
    if month is None and year is None:
        return df

    d = df.copy()
    if "data_dt" in d.columns:
        if year is not None:
            d = d[d["data_dt"].dt.year == int(year)]
        if month is not None:
            d = d[d["data_dt"].dt.month == int(month)]
    return d


def _filter_date_range(df: pd.DataFrame, start: Optional[str], end: Optional[str]) -> pd.DataFrame:
    d = df.copy()
    if "data_dt" not in d.columns:
        return d
    if start:
        d = d[d["data_dt"] >= pd.to_datetime(start, errors="coerce")]
    if end:
        d = d[d["data_dt"] <= pd.to_datetime(end, errors="coerce")]
    return d


def _best_or_worst(df: pd.DataFrame, best: bool = True) -> Dict[str, Any]:
    g = df.groupby("produto", as_index=False)["quantidade"].sum()
    if g.empty:
        return {"ok": True, "product": None, "units": 0}
    row = g.sort_values("quantidade", ascending=not best).iloc[0]
    return {"ok": True, "product": str(row["produto"]), "units": int(row["quantidade"])}


def run_query(
    tool: str,
    args: Dict[str, Any],
    vendas_df: pd.DataFrame,
    estoque_df: Optional[pd.DataFrame],
) -> Tuple[str, Dict[str, Any]]:
    """
    Executa uma tool e devolve:
      (answer_humana, raw_json)
    """
    args = args or {}

    if tool == "price_by_product":
        product = str(args.get("product", "")).strip()
        if not product:
            return "Qual produto você quer o preço?", {"ok": False, "error": "missing_product"}

        # procura pelo nome contendo (case-insensitive)
        d = vendas_df.copy()
        d = d[d["produto"].str.contains(product, case=False, na=False)]
        if d.empty:
            return f"Não encontrei '{product}' na planilha de vendas.", {"ok": True, "product": product, "price": 0}

        # pega o maior preço_unitario encontrado (pra evitar pegar 0)
        price = float(d["preco_unitario"].max())
        prod_name = str(d.iloc[0]["produto"])
        return f"O preço de {prod_name} é R$ {price:.2f}.", {"ok": True, "product": prod_name, "price": price}

    if tool == "units_sold_by_product":
        product = str(args.get("product", "")).strip()
        start = args.get("start")
        end = args.get("end")
        if not product:
            return "Qual produto você quer somar as unidades vendidas?", {"ok": False, "error": "missing_product"}

        d = vendas_df.copy()
        d = _filter_date_range(d, start, end)
        d = d[d["produto"].str.contains(product, case=False, na=False)]
        units = int(d["quantidade"].sum()) if not d.empty else 0
        prod_name = str(d.iloc[0]["produto"]) if not d.empty else product
        return f"Você vendeu {units} unidades de {prod_name}.", {"ok": True, "product": prod_name, "units": units}

    if tool == "revenue_total":
        month = args.get("month")
        year = args.get("year")
        d = _filter_month_year(vendas_df, int(month) if month else None, int(year) if year else None)
        rev = float(d["total"].sum())
        if month and year:
            return f"O faturamento de {int(month):02d}/{int(year)} foi R$ {rev:.2f}.", {"ok": True, "month": int(month), "year": int(year), "revenue": rev}
        return f"O faturamento total foi R$ {rev:.2f}.", {"ok": True, "revenue": rev}

    if tool == "profit_total":
        month = args.get("month")
        year = args.get("year")
        d = _filter_month_year(vendas_df, int(month) if month else None, int(year) if year else None)
        prof = float(d["lucro"].sum())
        if month and year:
            return f"O lucro de {int(month):02d}/{int(year)} foi R$ {prof:.2f}.", {"ok": True, "month": int(month), "year": int(year), "profit": prof}
        return f"O lucro total foi R$ {prof:.2f}.", {"ok": True, "profit": prof}

    if tool == "best_seller":
        month = args.get("month")
        year = args.get("year")
        d = _filter_month_year(vendas_df, int(month) if month else None, int(year) if year else None)
        r = _best_or_worst(d, best=True)
        if not r["product"]:
            return "Não encontrei vendas para calcular o mais vendido.", r
        return f"O produto mais vendido foi {r['product']} com {r['units']} unidades.", r

    if tool == "worst_seller":
        month = args.get("month")
        year = args.get("year")
        d = _filter_month_year(vendas_df, int(month) if month else None, int(year) if year else None)
        r = _best_or_worst(d, best=False)
        if not r["product"]:
            return "Não encontrei vendas para calcular o menos vendido.", r
        return f"O produto menos vendido foi {r['product']} com {r['units']} unidades.", r

    if tool == "top_sellers":
        limit = int(args.get("limit", 5))
        g = vendas_df.groupby("produto", as_index=False)["quantidade"].sum()
        g = g.sort_values("quantidade", ascending=False).head(limit)
        items = [{"product": str(r["produto"]), "units": int(r["quantidade"])} for _, r in g.iterrows()]
        if not items:
            return "Não encontrei dados para montar o top vendidos.", {"ok": True, "limit": limit, "items": []}
        lines = "\n".join([f"{i+1}. {it['product']} — {it['units']} un" for i, it in enumerate(items)])
        return f"Top {limit} produtos mais vendidos:\n{lines}", {"ok": True, "limit": limit, "items": items}

    if tool == "top_profit_products":
        limit = int(args.get("limit", 5))
        g = vendas_df.groupby("produto", as_index=False)["lucro"].sum()
        g = g.sort_values("lucro", ascending=False).head(limit)
        items = [{"product": str(r["produto"]), "profit": float(r["lucro"])} for _, r in g.iterrows()]
        if not items:
            return "Não encontrei dados para montar o top lucro.", {"ok": True, "limit": limit, "items": []}
        lines = "\n".join([f"{i+1}. {it['product']} — R$ {it['profit']:.2f}" for i, it in enumerate(items)])
        return f"Top {limit} produtos que mais deram lucro:\n{lines}", {"ok": True, "limit": limit, "items": items}

    # ---- estoque ----
    if tool == "stock_by_product":
        if estoque_df is None:
            return "STOCK_URL não está configurado no .env.", {"ok": False, "error": "no_stock_url"}

        product = str(args.get("product", "")).strip()
        if not product:
            return "Qual produto você quer ver o estoque?", {"ok": False, "error": "missing_product"}

        d = estoque_df.copy()
        d = d[d["produto"].str.contains(product, case=False, na=False)]
        if d.empty:
            return f"Não encontrei '{product}' na aba de estoque.", {"ok": True, "product": product, "stock": 0}

        # soma caso tenha produto repetido
        stock = int(d["estoque"].sum())
        prod_name = str(d.iloc[0]["produto"])
        return f"O estoque de {prod_name} é {stock} unidades.", {"ok": True, "product": prod_name, "stock": stock}

    if tool == "low_stock":
        if estoque_df is None:
            return "STOCK_URL não está configurado no .env.", {"ok": False, "error": "no_stock_url"}

        threshold = int(args.get("threshold", 5))
        d = estoque_df.copy()
        low = d[d["estoque"] <= threshold].sort_values("estoque", ascending=True)
        items = [{"product": str(r["produto"]), "stock": int(r["estoque"])} for _, r in low.iterrows()]
        if not items:
            return f"Nenhum produto com estoque <= {threshold}.", {"ok": True, "threshold": threshold, "count": 0, "items": []}
        lines = "\n".join([f"{i+1}. {it['product']} — {it['stock']} un" for i, it in enumerate(items)])
        return f"Produtos com estoque baixo (<= {threshold}):\n{lines}", {"ok": True, "threshold": threshold, "count": len(items), "items": items}

    return "Operação não suportada.", {"ok": False, "error": "unknown_tool", "tool": tool}


def pretty_rows(df: pd.DataFrame, limit: int = 10) -> List[Dict[str, Any]]:
    # util: retorna linhas de um df sem timestamp quebrar json
    d = df.head(limit).copy()
    for c in d.columns:
        if "datetime" in str(d[c].dtype):
            d[c] = d[c].astype(str)
    return d.to_dict(orient="records")
