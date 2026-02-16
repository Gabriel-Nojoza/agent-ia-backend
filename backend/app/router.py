# backend/app/router.py
from __future__ import annotations
import re


def _parse_month_year(text: str):
    # aceita 01/2026, 1/2026, 01-2026, janeiro 2026 etc (aqui só mm/aaaa)
    m = re.search(r"(\d{1,2})\s*[/\-]\s*(\d{4})", text)
    if not m:
        return None
    month = int(m.group(1))
    year = int(m.group(2))
    if month < 1 or month > 12:
        return None
    return month, year


def _parse_top_n(text: str, default: int = 5) -> int:
    m = re.search(r"\btop\s*(\d+)\b", text)
    if m:
        n = int(m.group(1))
        return max(1, min(n, 50))
    return default


def _extract_product_after_keywords(text: str, keywords: list[str]) -> str | None:
    # tenta pegar "preço do garmin", "estoque de camisa", "unidades de calça"
    for kw in keywords:
        idx = text.find(kw)
        if idx >= 0:
            prod = text[idx + len(kw):].strip(" :?!.")
            if prod:
                return prod
    return None


def route_question(message: str) -> dict:
    m = (message or "").strip().lower()

    # ------ estoque baixo ------
    if "estoque" in m and ("baixo" in m or "acabando" in m or "pouco" in m):
        return {"tool": "low_stock", "args": {}}

    # ------ estoque por produto ------
    if "estoque" in m:
        prod = _extract_product_after_keywords(m, ["estoque de ", "estoque do ", "estoque da "])
        if prod:
            return {"tool": "stock_by_product", "args": {"product": prod}}
        # se perguntou estoque mas não citou produto
        return {"tool": "stock_by_product", "args": {"product": ""}}

    # ------ faturamento ------
    if "faturamento" in m or "receita" in m:
        if "total" in m or "geral" in m:
            return {"tool": "revenue_total", "args": {}}
        my = _parse_month_year(m)
        if my:
            month, year = my
            return {"tool": "revenue_by_month", "args": {"month": month, "year": year}}
        # se não tem mês/ano, assume total (pra ficar automático)
        return {"tool": "revenue_total", "args": {}}

    # ------ lucro ------
    if "lucro" in m:
        if "total" in m or "geral" in m:
            return {"tool": "profit_total", "args": {}}
        my = _parse_month_year(m)
        if my:
            month, year = my
            return {"tool": "profit_by_month", "args": {"month": month, "year": year}}
        return {"tool": "profit_total", "args": {}}

    # ------ top vendidos ------
    if ("top" in m and "vend" in m) or ("mais vendidos" in m):
        n = _parse_top_n(m, 5)
        return {"tool": "top_sellers", "args": {"limit": n}}

    # ------ top lucro ------
    if ("top" in m and ("lucro" in m or "lucr" in m)) or ("mais deram lucro" in m) or ("mais lucrativos" in m):
        n = _parse_top_n(m, 5)
        return {"tool": "top_profit_products", "args": {"limit": n}}

    # ------ mais/menos vendido ------
    if "mais vendido" in m or ("produto" in m and "mais" in m and "vend" in m):
        return {"tool": "best_seller", "args": {}}

    if "menos vendido" in m or ("produto" in m and "menos" in m and "vend" in m):
        return {"tool": "worst_seller", "args": {}}

    # ------ produto mais lucrativo ------
    if "mais lucrativo" in m or ("produto" in m and "mais" in m and "lucr" in m):
        return {"tool": "most_profit_product", "args": {}}

    # ------ preço ------
    if "preco" in m or "preço" in m or "valor" in m:
        prod = _extract_product_after_keywords(m, ["preco de ", "preço de ", "valor de ", "preco do ", "preço do ", "valor do "])
        if prod:
            return {"tool": "price_by_product", "args": {"product": prod}}
        return {"tool": "price_by_product", "args": {"product": ""}}

    # ------ unidades vendidas ------
    if "quantas" in m and ("unidade" in m or "unidades" in m) or ("vendi" in m and ("unidade" in m or "unidades" in m)):
        prod = _extract_product_after_keywords(m, ["de ", "do ", "da "])
        # isso pega o resto da frase — bom o suficiente pro "garmin", "camisa masculina" etc
        if prod:
            return {"tool": "units_by_product", "args": {"product": prod}}
        return {"tool": "units_by_product", "args": {"product": ""}}

    return {"tool": "unknown", "args": {"reason": "Não reconheci a intenção."}}
