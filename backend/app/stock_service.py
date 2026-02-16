import re
import pandas as pd
import requests
from typing import Dict, Any


def _norm_col(col: str) -> str:
    c = (col or "").strip().lower()
    c = c.replace("(r$)", "").replace("r$", "").replace("$", "")
    c = re.sub(r"[^a-z0-9_]+", "_", c)
    c = re.sub(r"_+", "_", c).strip("_")

    aliases = {
        "produto": "produto",
        "product": "produto",
        "estoque": "estoque",
        "stock": "estoque",
        "quantidade": "estoque",  # sua aba estoque usa Quantidade
    }
    return aliases.get(c, c)


class StockService:
    def __init__(self, csv_url: str):
        self.csv_url = csv_url
        self._df = None

    def load(self, force: bool = False) -> pd.DataFrame:
        if self._df is not None and not force:
            return self._df

        r = requests.get(self.csv_url, timeout=30)
        r.raise_for_status()

        df = pd.read_csv(pd.io.common.StringIO(r.text))
        df.columns = [_norm_col(c) for c in df.columns]

        if "produto" not in df.columns or "estoque" not in df.columns:
            raise ValueError(f"Estoque precisa de colunas Produto e Quantidade/Estoque. Colunas: {list(df.columns)}")

        df["produto"] = df["produto"].astype(str).str.strip()
        df["estoque"] = pd.to_numeric(df["estoque"], errors="coerce").fillna(0).astype(int)

        self._df = df
        return df

    def schema(self) -> Dict[str, Any]:
        df = self.load()
        cols = list(df.columns)
        return {
            "name": "estoque",
            "columns": cols,
            "row_count": int(len(df)),
            "sample_rows": df.head(8).to_dict(orient="records"),
        }

    def dataframe(self) -> pd.DataFrame:
        return self.load()
