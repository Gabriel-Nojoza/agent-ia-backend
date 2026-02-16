import re
import pandas as pd
import requests
from typing import Dict, Any


def _norm_col(col: str) -> str:
    c = (col or "").strip().lower()

    # remove (r$) e símbolos
    c = c.replace("(r$)", "").replace("r$", "").replace("$", "")
    c = re.sub(r"[^a-z0-9_]+", "_", c)
    c = re.sub(r"_+", "_", c).strip("_")

    # aliases
    aliases = {
        "preco_unitario": "preco_unitario",
        "preco_unitario_rs": "preco_unitario",
        "preco_unitario_r": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        # principais usados por você:
        "preco_unitario_r": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r$": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",
        "preco_unitario_r_": "preco_unitario",
        "preco_unitario_r__": "preco_unitario",

        "custo_unitario_rs": "custo_unitario",
        "custo_unitario": "custo_unitario",

        "total_rs": "total",
        "total": "total",

        "lucro_rs": "lucro",
        "lucro": "lucro",

        "data": "data",
        "produto": "produto",
        "quantidade": "quantidade",
    }

    return aliases.get(c, c)


def _to_float_series(s: pd.Series) -> pd.Series:
    # aceita "199,9" e "199.9"
    return (
        s.astype(str)
        .str.replace(".", "", regex=False)   # remove separador milhar
        .str.replace(",", ".", regex=False)  # decimal pt->en
        .str.replace(" ", "", regex=False)
        .str.replace("R$", "", regex=False)
        .str.replace("r$", "", regex=False)
        .replace("", "0")
        .astype(float)
    )


class SheetService:
    def __init__(self, csv_url: str):
        self.csv_url = csv_url
        self._df = None

    def load(self, force: bool = False) -> pd.DataFrame:
        if self._df is not None and not force:
            return self._df

        r = requests.get(self.csv_url, timeout=30)
        r.raise_for_status()

        df = pd.read_csv(pd.compat.StringIO(r.text)) if hasattr(pd.compat, "StringIO") else pd.read_csv(
            pd.io.common.StringIO(r.text)
        )

        # normaliza colunas
        df.columns = [_norm_col(c) for c in df.columns]

        required = ["data", "produto", "quantidade"]
        missing_req = [c for c in required if c not in df.columns]
        if missing_req:
            raise ValueError(f"Colunas obrigatórias ausentes: {missing_req}. Colunas encontradas: {list(df.columns)}")

        # garante colunas financeiras se existirem
        for col in ["preco_unitario", "custo_unitario", "total", "lucro"]:
            if col in df.columns:
                df[col] = _to_float_series(df[col])
            else:
                # cria se não existir
                df[col] = 0.0

        # parse da data (mantém string também)
        df["data_raw"] = df["data"].astype(str)
        df["data_dt"] = pd.to_datetime(df["data_raw"], errors="coerce")

        # normaliza produto
        df["produto"] = df["produto"].astype(str).str.strip()

        # quantidade
        df["quantidade"] = pd.to_numeric(df["quantidade"], errors="coerce").fillna(0).astype(int)

        self._df = df
        return df

    def schema(self) -> Dict[str, Any]:
        df = self.load()
        cols = [c for c in df.columns if c not in ["data_dt"]]
        sample = df.head(8).copy()

        # converte timestamp para string para não quebrar json
        if "data_dt" in sample.columns:
            sample["data_dt"] = sample["data_dt"].astype(str)

        return {
            "name": "vendas",
            "columns": cols,
            "row_count": int(len(df)),
            "sample_rows": sample[cols].to_dict(orient="records"),
        }

    def dataframe(self) -> pd.DataFrame:
        return self.load()
