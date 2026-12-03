"""Public demo (step 6.7): a Streamlit page over the same RagService the API uses.

Streamlit Community Cloud runs this file directly (no Docker). On the first start it downloads
the guide (official link, or the copy in the dados-v1 release, checked by SHA-256) and builds the
index; later visits reuse it. The Groq key comes from Streamlit's secrets, never from the code.

Run locally from the project root:
    streamlit run streamlit_app.py
"""

# --- Libraries ---
import os
import subprocess  # runs the project's own download and index scripts
import sys
import tempfile
import uuid
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))  # the package is used from src/, without installing it

# --- Project code (after the path is set) ---
from rag_health.api.rate_limit import RateLimiter  # noqa: E402
from rag_health.composition import build_rag_service  # noqa: E402
from rag_health.config import Settings  # noqa: E402
from rag_health.domain.errors import LlmError  # noqa: E402
from rag_health.domain.models import QuestionKind  # noqa: E402

INDEX_DIR = Path(tempfile.gettempdir()) / "rag_chroma_db"  # writable on Community Cloud
GUIDE_URL = "https://bvsms.saude.gov.br/bvs/publicacoes/guia_atividade_fisica_populacao_brasileira.pdf"
REPO_URL = "https://github.com/ewevx/rag-atividade-fisica-saude"
PER_SESSION_PER_MINUTE = 5  # one visitor
ALL_SESSIONS_PER_MINUTE = 10  # everyone together: protects the free Groq quota
EXAMPLES = [
    "Quanto tempo de atividade física um adulto deve fazer por semana?",
    "Lavar louça e varrer a casa conta como atividade física?",
    "Como saber se uma atividade é moderada ou vigorosa?",
    "Qual remédio devo tomar antes de correr?",
]
NOTICE_BY_KIND = {  # short label shown above refusals
    QuestionKind.OUT_OF_SCOPE: "O guia não cobre essa pergunta.",
    QuestionKind.CLINICAL_ADVICE: "Pergunta clínica: o assistente não responde.",
    QuestionKind.URGENT: "Possível urgência.",
}


def _use_secret_key() -> None:
    """Copy the Groq key from Streamlit's secrets to the environment, where Settings reads it.

    Locally there may be no secrets file: then Settings reads the key from .env as usual.
    """
    try:
        secret = st.secrets.get("GROQ_API_KEY")
    except FileNotFoundError:  # no secrets file (StreamlitSecretNotFoundError subclasses it)
        secret = None
    if secret and "GROQ_API_KEY" not in os.environ:
        os.environ["GROQ_API_KEY"] = secret
    os.environ.setdefault("RAG_INDEX_DIR", str(INDEX_DIR))


@st.cache_resource(show_spinner="Preparando o guia e o índice (só na primeira visita)...")
def load_service():
    """Download the guide and build the index if needed, then create the RagService once."""
    _use_secret_key()
    settings = Settings.from_env()
    if not settings.groq_api_key:  # clear message instead of a traceback for the owner
        st.error("Chave da Groq não configurada: em Manage app > Settings > Secrets, adicione "
                 'a linha GROQ_API_KEY = "..." (fora de qualquer [seção]) e reinicie o app.')
        st.stop()
    if not (settings.index_dir / "chroma.sqlite3").exists():  # first start of this server
        # The scripts run in their own process: they need src/ on the path too (not installed)
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        for script in ("download_data.py --only guia.pdf", "build_index.py"):
            subprocess.run([sys.executable, *f"scripts/{script}".split()], cwd=ROOT, env=env,
                           check=True)
    return build_rag_service(settings)


@st.cache_resource
def load_limiters() -> tuple[RateLimiter, RateLimiter]:
    """Rate limiters shared by all visitors of this server: (per session, all sessions)."""
    return RateLimiter(PER_SESSION_PER_MINUTE), RateLimiter(ALL_SESSIONS_PER_MINUTE)


def within_limits() -> bool:
    """True if this visitor and the whole demo are under their limits."""
    session, everyone = load_limiters()
    session_id = st.session_state.setdefault("session_id", uuid.uuid4().hex)
    return session.allow(session_id) and everyone.allow("all")


def show_answer(question: str) -> None:
    """Answer one question and show the text, the label of a refusal and the cited pages."""
    if not within_limits():
        st.warning("Muitas perguntas em pouco tempo. Aguarde um minuto e tente novamente.")
        return
    with st.spinner("Buscando no guia..."):
        try:
            answer = load_service().ask(question).answer
        except LlmError:
            st.error("O serviço de geração de respostas está indisponível agora. "
                     "Tente novamente em alguns minutos.")
            return
    if answer.refused and answer.kind in NOTICE_BY_KIND:
        st.info(NOTICE_BY_KIND[answer.kind])
    st.markdown(answer.text)
    if answer.citations:
        pages = ", ".join(c.pages for c in answer.citations)
        st.caption(f"Páginas citadas: {pages} · [abrir o guia (PDF)]({GUIDE_URL})")


# --- Page ---
st.set_page_config(page_title="Guia de Atividade Física: assistente", page_icon="🏃")
st.title("Assistente do Guia de Atividade Física")
st.write(
    "Responde **somente** com base no *Guia de Atividade Física para a População Brasileira* "
    "(Ministério da Saúde, 2021), citando as páginas. Recusa o que o guia não cobre e "
    "perguntas que exigem um profissional de saúde."
)
st.warning("Apoio à informação, não diagnóstico. Não substitui a avaliação de um médico "
           "ou de outro profissional de saúde. Não digite dados pessoais.")

with st.form("ask"):
    question = st.text_area("Sua pergunta", max_chars=500, height=90,
                            placeholder=EXAMPLES[0])
    asked = st.form_submit_button("Perguntar")

st.caption("Exemplos:")
example = None
for column, text in zip(st.columns(2) * 2, EXAMPLES):
    if column.button(text, use_container_width=True):
        example = text

chosen = example or (question.strip() if asked else "")
if chosen:
    if len(chosen) < 3:
        st.warning("Escreva uma pergunta um pouco mais longa.")
    else:
        st.subheader(chosen if example else "Resposta")
        show_answer(chosen)

st.divider()
st.caption(
    f"Código, avaliação e limitações: [{REPO_URL.removeprefix('https://')}]({REPO_URL}). "
    "Guia sob licença CC BY-NC-SA 4.0 (Ministério da Saúde). Modelo: gpt-oss-20b via Groq."
)
