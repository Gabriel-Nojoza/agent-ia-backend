import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.sheet_service import SheetService
from app.stock_service import StockService
from app.tools import list_tools, run_query
from app.ai_agent import AIAgent

load_dotenv()

PORT = int(os.getenv("PORT", "3001"))

SHEET_URL = os.getenv("SHEET_URL", "").strip()
STOCK_URL = os.getenv("STOCK_URL", "").strip()
LOW_STOCK_THRESHOLD = int(os.getenv("LOW_STOCK_THRESHOLD", "5"))

if not SHEET_URL:
    raise RuntimeError("SHEET_URL não está definido no .env")

sheet = SheetService(SHEET_URL)
stock = StockService(STOCK_URL) if STOCK_URL else None

agent = AIAgent()

app = FastAPI(title="Agente IA - Planilhas")

# =========================
# CORS (Render + Vercel + Local)
# =========================
FRONTEND_URL = os.getenv("FRONTEND_URL", "").strip()

allowed_origins = [
    # dev local (Vite)
    "http://localhost:5173",
    "http://127.0.0.1:5173",

    # produção (Vercel)
    "https://agent-ia-frontend.vercel.app",
]

# permite configurar outro domínio via Render ENV (ex: domínio custom)
if FRONTEND_URL and FRONTEND_URL not in allowed_origins:
    allowed_origins.append(FRONTEND_URL)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,  # deixe False se não usa cookies/autenticação por sessão
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================
# Models
# =========================
class ChatRequest(BaseModel):
    message: str


# =========================
# Routes
# =========================
@app.get("/")
def root():
    return {
        "ok": True,
        "service": "Agente IA - Planilhas",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/chat")
def chat(body: ChatRequest):
    try:
        vendas_df = sheet.dataframe()
        estoque_df = stock.dataframe() if stock else None

        schemas = [sheet.schema()]
        if estoque_df is not None:
            schemas.append(stock.schema())

        tools = list_tools()

        plan = agent.plan(
            question=body.message,
            tools=tools,
            schemas=schemas,
            low_stock_threshold=LOW_STOCK_THRESHOLD,
        )

        tool = plan.get("tool", "unknown")
        args = plan.get("args", {}) or {}

        if tool == "unknown":
            return {
                "answer": (
                    "Não consegui entender sua pergunta ainda. "
                    "Tente perguntar de outra forma (ex: 'preço do Garmin', 'faturamento total', "
                    "'top 5 mais vendidos', 'estoque baixo')."
                ),
                "raw": plan,
            }

        answer, raw = run_query(
            tool=tool,
            args=args,
            vendas_df=vendas_df,
            estoque_df=estoque_df,
        )

        return {"answer": answer, "raw": {"plan": plan, "result": raw}}

    except Exception as e:
        # mostra o erro no front e no Postman
        raise HTTPException(status_code=500, detail=str(e))
