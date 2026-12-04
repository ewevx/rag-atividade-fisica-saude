"""Settings specific to the "Guia de Atividade Física para a População Brasileira" (PDF).

Everything that is known only because we looked at this document lives here, so the loader and
the chunker stay generic. Values come from data/analise_estrutura.md.
"""

# --- Libraries ---
import re  # re: audience word patterns

from rag_health.domain.audience import Audience

# --- Project models and helpers ---
from rag_health.ingestion.chunker import Chapter

GUIDE_DOCUMENT = "Guia de Atividade Física para a População Brasileira"
# Full reference used in the "Fonte:" line of every answer
GUIDE_REFERENCE = f"{GUIDE_DOCUMENT} (Ministério da Saúde, 2021)"
# Reference by document name (citations carry the name; a second document would add a line)
GUIDE_REFERENCES = {GUIDE_DOCUMENT: GUIDE_REFERENCE}

# Pages 1-5 are covers, credits and table of contents; page 52 is blank
GUIDE_FIRST_PAGE = 6
GUIDE_LAST_PAGE = 51

# Running header ("Ministério da Saúde") and page number sit outside these bands (PDF points)
GUIDE_HEADER_HEIGHT = 24.0
GUIDE_FOOTER_HEIGHT = 47.0

# Capital-letter lines that are labels of a figure, not headings
GUIDE_IGNORED_HEADINGS = frozenset({"LEVE MODERADA VIGOROSA"})

# Chapters by the PDF page where they start (see the table of contents, shifted by +1 page)
GUIDE_CHAPTERS = (
    Chapter(6, "Apresentação", "APRESENTAÇÃO"),
    Chapter(8, "Capítulo 1 - Entendendo a atividade física", "ENTENDENDO A ATIVIDADE FÍSICA"),
    Chapter(
        12,
        "Capítulo 2 - Atividade física para crianças até 5 anos",
        "ATIVIDADE FÍSICA PARA CRIANÇAS DE ATÉ 5 ANOS",
    ),
    Chapter(
        17,
        "Capítulo 3 - Atividade física para crianças e jovens de 6 a 17 anos",
        "ATIVIDADE FÍSICA PARA CRIANÇAS E JOVENS DE 6 A 17 ANOS",
    ),
    Chapter(24, "Capítulo 4 - Atividade física para adultos", "ATIVIDADE FÍSICA PARA ADULTOS"),
    Chapter(29, "Capítulo 5 - Atividade física para idosos", "ATIVIDADE FÍSICA PARA IDOSOS"),
    Chapter(35, "Capítulo 6 - Educação física escolar", "EDUCAÇÃO FÍSICA ESCOLAR"),
    Chapter(
        39,
        "Capítulo 7 - Atividade física para gestantes e mulheres no pós-parto",
        "ATIVIDADE FÍSICA PARA GESTANTES E MULHERES NO PÓS-PARTO",
    ),
    Chapter(
        45,
        "Capítulo 8 - Atividade física para pessoas com deficiência",
        "ATIVIDADE FÍSICA PARA PESSOAS COM DEFICIÊNCIA",
    ),
)

# Audiences and the chapter that covers each one (patterns run on lowercase text without accents)
GUIDE_AUDIENCES = (
    Audience("Capítulo 2", re.compile(r"\bbebes?\b|\bcriancas? pequenas?\b|\brecem-nascid"),
             min_age=0, max_age=5),
    Audience("Capítulo 3", re.compile(r"\badolescen|\bjove(m|ns)\b"), min_age=6, max_age=17),
    Audience("Capítulo 4", re.compile(r"\badultos?\b"), min_age=18, max_age=59),
    Audience("Capítulo 5", re.compile(r"\bidos[oa]s?\b|terceira idade"), min_age=60),
    Audience("Capítulo 6",
             re.compile(r"educacao fisica escolar|aulas? de educacao fisica|\bescola")),
    Audience("Capítulo 7", re.compile(r"gestan|gravid|gestacao|pos-?parto|amament"),
             overrides_age=True),
    Audience("Capítulo 8", re.compile(
        r"deficien|cadeira de rodas|cadeirante|\bpcd\b|paraplegi|tetraplegi|amputad|"
        r"\bcego|baixa visao|\bsurd|autis|sindrome de down|mobilidade reduzida"),
             overrides_age=True),
)

# Chapters that apply to every audience (concepts, intensity, sedentary behaviour)
GUIDE_GENERAL_CHAPTERS = ("Apresentação", "Capítulo 1")
