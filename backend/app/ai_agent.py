import os
import json
import re
from typing import Any, Dict, List, Optional
from openai import OpenAI


def _extract_json(text: str) -> Dict[str, Any]:
    """
    Tenta ler JSON do texto. Aceita:
    - JSON puro
    - JSON dentro de ```json ... ```
    """
    if not text:
        return {}

    # bloco ```json
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.S)
    if m:
        text = m.group(1)

    # primeira { ... } do texto
    m2 = re.search(r"(\{.*\})", text, flags=re.S)
    if m2:
        text = m2.group(1)

    try:
        return json.loads(text)
    except Exception:
        return {}


class AIAgent:
    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY não definido no .env")

        self.client = OpenAI(api_key=api_key)
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        self.max_output_tokens = int(os.getenv("OPENAI_MAX_TOKENS", "250"))

    def plan(self, question: str, tools: List[Dict[str, Any]], schemas: List[Dict[str, Any]], low_stock_threshold: int) -> Dict[str, Any]:
        """
        Retorna algo como:
        { "tool": "price_by_product", "args": {"product": "Garmin"} }
        """
        payload = {
            "question": question,
            "tools": tools,
            "schemas": schemas,
            "low_stock_threshold_default": low_stock_threshold,
        }

        system = (
            "Você é um planejador de consultas de planilhas. "
            "Responda SOMENTE em JSON (use a palavra JSON). "
            "Escolha exatamente UMA ferramenta em tools e gere args corretos. "
            "Se não der para responder, use tool='unknown' e args={}. "
            "Regras: "
            "- Para preço, tool=price_by_product e args.product deve ser o nome do produto citado. "
            "- Para faturamento total ou por mês, tool=revenue_total com args.month e args.year quando houver. "
            "- Para lucro total ou por mês, tool=profit_total com args.month e args.year quando houver. "
            "- Para top vendidos: tool=top_sellers com args.limit. "
            "- Para top lucro: tool=top_profit_products com args.limit. "
            "- Para estoque de um produto: tool=stock_by_product com args.product. "
            "- Para estoque baixo: tool=low_stock com args.threshold (se não falar threshold, use o default). "
            "- Para mais vendido: tool=best_seller. Para menos vendido: tool=worst_seller. "
        )

        user = (
            "Aqui está o pedido e metadados. Retorne JSON no formato:\n"
            "{\n"
            '  "tool": "nome_da_tool",\n'
            '  "args": { ... }\n'
            "}\n\n"
            f"DADOS:\n{json.dumps(payload, ensure_ascii=False)}"
        )

        resp = self.client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_output_tokens=self.max_output_tokens,
        )

        # pega texto final
        text_out = ""
        try:
            text_out = resp.output_text
        except Exception:
            # fallback
            text_out = str(resp)

        plan = _extract_json(text_out)

        # normaliza
        tool = (plan.get("tool") or "unknown").strip()
        args = plan.get("args") or {}
        if not isinstance(args, dict):
            args = {}

        return {"tool": tool, "args": args, "llm_raw": plan}
