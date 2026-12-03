"""FastAPI application: thin HTTP layer over RagService.

The routes only translate HTTP <-> domain; every rule lives in the service. The service is built
once at startup and reached through a dependency, so tests can replace it with a fake.

Run from the project root:
    uvicorn rag_health.api.app:app --reload
Interactive docs: http://127.0.0.1:8000/docs
"""

# --- Libraries ---
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager  # builds the startup/shutdown hook

from fastapi import Depends, FastAPI, HTTPException, Request

# --- Project code ---
from rag_health.api.rate_limit import RateLimiter
from rag_health.api.schemas import AskRequest, AskResponse, HealthResponse
from rag_health.composition import build_answerer
from rag_health.config import Settings
from rag_health.domain.errors import LlmError
from rag_health.domain.protocols import QuestionAnswerer

TOO_MANY_REQUESTS = (
    "Você fez muitas perguntas em pouco tempo. Aguarde um minuto e tente novamente."
)

LLM_UNAVAILABLE = (
    "O serviço de geração de respostas está indisponível no momento. Tente novamente em alguns "
    "minutos."
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Build the RagService and the rate limiter once when the server starts."""
    if not hasattr(app.state, "rag_service"):  # tests set fakes before starting
        settings = Settings.from_env()
        app.state.rag_service = build_answerer(settings)  # RAG or agent (USE_AGENT)
        app.state.rate_limiter = RateLimiter(settings.rate_limit_per_minute)
    if not hasattr(app.state, "rate_limiter"):
        app.state.rate_limiter = RateLimiter(limit=0)  # disabled unless a test sets one
    yield


app = FastAPI(
    title="RAG de atividade física",
    description=(
        "Responde perguntas com base no Guia de Atividade Física para a População Brasileira "
        "(Ministério da Saúde, 2021), citando as páginas. Apoio à informação, não diagnóstico."
    ),
    version="0.1.0",
    lifespan=lifespan,
)


def get_service(request: Request) -> QuestionAnswerer:
    """Dependency: the service created at startup."""
    return request.app.state.rag_service


def check_rate_limit(request: Request) -> None:
    """Dependency: reject the request with 429 when the client asked too often."""
    client = request.client.host if request.client else "unknown"
    if not request.app.state.rate_limiter.allow(client):
        raise HTTPException(status_code=429, detail=TOO_MANY_REQUESTS)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness check: the server is up and the service was built."""
    return HealthResponse(status="ok")


@app.post("/ask", response_model=AskResponse, dependencies=[Depends(check_rate_limit)])
def ask(body: AskRequest, service: QuestionAnswerer = Depends(get_service)) -> AskResponse:
    """Answer one question about the guide, or explain why it was refused."""
    try:
        result = service.ask(body.question)
    except LlmError as error:
        # The LLM provider failed (timeout, rate limit...): 503 tells the client to retry later
        raise HTTPException(status_code=503, detail=LLM_UNAVAILABLE) from error
    return AskResponse.from_answer(result.answer)
