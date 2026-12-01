# CLAUDE.md — P1: RAG de saúde sobre diretrizes de atividade física

Responda sempre em português. Seja direto e honesto. Nunca invente número, resultado ou fonte. Este arquivo vale só para este projeto; o contexto de carreira fica em outro CLAUDE.md.

## Estado atual (atualizado em 30/11/2026)
- **Fases 0 a 4 e etapa 5.1 concluídas.** Avaliação v1 (linha de base) 22/30; v2 29/30; v3 28/30 depois da revisão de código (`eval/results/`). **O gpt-oss-20b varia entre execuções mesmo com temperatura 0** (q14 respondida 2 de 5 vezes): comparar versões com 3 execuções na semana 2. Revisão de código em `eval/results/revisao_codigo_2026-12-01.md` (altas e médias corrigidas; baixas na etapa 6.9). Próximo: 5.3 post do LinkedIn (README pronto).
- **Fluxo pronto de ponta a ponta** (`services/rag_service.py`): guardrail → busca (8 trechos) → corte de 0,865 → filtro de público → gerador (4 trechos) → avisos.
- **Resolvidos na 3.4:** citação do capítulo errado (filtro de público em `retrieval/audience.py`) e "você pode fazer natação" em pergunta com condição de saúde (regra extra no prompt quando o guardrail detecta condição).
- **A medir na Fase 4:** recusas indevidas do guardrail por regras, fidelidade das respostas ao trecho, acertos do filtro de público.

## Como rodar
```
pip install -e ".[dev]"
cp .env.example .env                 # e preencher GROQ_API_KEY
python scripts/download_data.py      # baixa e confere os PDFs (SHA-256)
python scripts/build_index.py        # recria chroma_db/ do zero (lê o .env, como a API)
python scripts/ask.py "Quanto tempo de atividade física um idoso deve fazer?"
uvicorn rag_health.api.app:app --reload   # API: POST /ask, GET /health, docs em /docs
pytest                               # 160 testes (os de integração pulam sem o PDF)
```
Variáveis opcionais no `.env`: `RAG_INDEX_DIR`, `LLM_MODEL`, `EMBEDDING_MODEL`, `RELEVANCE_THRESHOLD`, `RELATED_FLOOR`, `RATE_LIMIT_PER_MINUTE`, `RETRIEVE_K`, `CONTEXT_K` (padrões em `src/rag_health/config.py`).

## Objetivo
Assistente que responde perguntas sobre atividade física **somente com base em diretrizes oficiais**, cita a fonte (documento e página), **recusa** o que não está nos textos e mede a própria qualidade com perguntas de teste. É apoio à informação, **não diagnóstico nem prescrição**.

Por que este projeto (do plano de 8 semanas): cobre a lacuna "IA generativa e avaliação de modelos" das vagas de maior aderência (EY, Objective, FullStack, Mundiale, Autoglass) e liga a formação em Educação Física a dados e IA.

## Valor e público
- **Problema:** as diretrizes oficiais de atividade física são longas e difíceis de consultar, e respostas de IA sem fonte podem inventar números de saúde.
- **Público principal:** o público geral (pessoas sem formação em saúde). Linguagem simples, sem jargão, frases curtas. Profissionais de Educação Física são público secundário.
- **O que o projeto prova no portfólio:** avaliação de IA generativa com medição honesta, ligada à formação em Educação Física.

## Cronograma
- **Semana 1 (30/11 a 6/12):** ingestão, RAG básico, API em FastAPI e 30 perguntas de teste.
- **Semana 2 (7 a 13/12):** agente com tool calling, avaliação com LLM como juiz, Docker, pytest e CI.
- Rotina: segunda a quarta construir, quinta estudar (curso Exam Prep AIF-C01 na Coursera), sexta README e post no LinkedIn.
- Post da semana 1: "Como medi a qualidade do meu RAG". Post da semana 2: "Resultado da avaliação e o erro que corrigi".

## Fontes dos documentos (confirmadas)
- **Indexado:** Guia de Atividade Física para a População Brasileira (Ministério da Saúde, 2021), 52 páginas, licença CC BY-NC-SA 4.0.
- **Só referência:** Material suplementar do Guia (processo de elaboração e bibliografia), fora do índice; sem licença declarada.
- Links, hashes e consequências da licença em `data/README.md`. PDFs fora do git, baixados por `scripts/download_data.py`.
- Diretrizes da OMS ficaram fora (só português nesta versão).

## Stack
- **Em uso:** Python, Pydantic, pdfplumber, sentence-transformers (`intfloat/multilingual-e5-small`), ChromaDB, Groq (`openai/gpt-oss-20b`) via httpx, python-dotenv, pytest.
- **API:** FastAPI + uvicorn. **Próximas fases:** Docker, GitHub Actions e LLM como juiz (semana 2). LangChain/LangGraph só se trouxer ganho claro; até aqui o pipeline usa as bibliotecas diretamente. Langfuse opcional; Streamlit se sobrar tempo.

## Decisões fechadas (23/11/2026)
1. **Idioma dos documentos:** só português (Guia de Atividade Física para a População Brasileira). OMS só se houver versão oficial em português.
2. **Banco vetorial:** ChromaDB, atrás de um `VectorStore` Protocol para permitir trocar por pgvector. Índice em `chroma_db/` (fora do git); a variável `RAG_INDEX_DIR` muda o local quando a pasta do projeto está montada ou sincronizada e o SQLite falha.
3. **Embeddings:** `intfloat/multilingual-e5-small` (decidido em 25/11/2026), com os prefixos `query: ` e `passage: `. Comparado com all-MiniLM-L6-v2, paraphrase-multilingual-MiniLM-L12-v2 e multilingual-e5-base em 12 perguntas (`eval/results/embeddings_comparison_2026-11-25.md`). O e5-base teve top-3 melhor (12 de 12 contra 10 de 12), diferença dentro da margem de 12 perguntas, e foi descartado por tamanho (~1,1 GB) e peso na máquina local e na demo. **Reavaliar o e5-base na Fase 4** se a avaliação das 30 perguntas mostrar falhas de recuperação. Chunks de 1.000 caracteres mantidos (máximo de 286 tokens, abaixo do limite de 512).
4. **Código:** inglês no código e nos comentários; português em README, prompts e respostas.
5. **Agente no produto:** só na semana 2, com ferramentas determinísticas. Semana 1 é pipeline fixo, para ter linha de base medida.
6. **Divisão do trabalho:** núcleo do RAG na conversa com Claude; subagentes para rascunhar as 30 perguntas, revisar SOLID e segredos no diff e checar licenças. O gabarito das 30 perguntas é validado pelo Ewerton.
7. **Nome do repositório:** `rag-atividade-fisica-saude`.
8. **Citação de página:** número da página do PDF (a impressa é a do PDF menos 1); chunks por seção com `page_start` e `page_end`, capítulo e seção no texto indexado (ver `data/analise_estrutura.md`).
9. **Leitura do PDF:** pdfplumber (ordem visual do texto) com recorte de cabeçalho e rodapé; pypdf foi descartado porque ordenou errado a página 13.
10. **Recusa por falta de trecho (30/11/2026):** nota mínima de **0,865** no 1º trecho (e5-small), medida em `eval/results/score_separation_2026-11-30.md` (respondíveis 0,877 a 0,924; fora do escopo 0,770 a 0,855; folga de 0,022). É só a primeira de três camadas: guardrail antes da busca (3.2) e gerador instruído a recusar se os trechos não respondem (3.3). Ajustar o corte só com perguntas de desenvolvimento, nunca com as 30 da avaliação. Vale só para o e5-small.
11. **LLM (30/11/2026):** `openai/gpt-oss-20b` via Groq (o Llama 3.1 não está mais disponível na conta), temperatura 0, `reasoning_effort` baixo. Prompt em `generation/prompt.py`; o gerador troca os marcadores [n] por "(p. X)" e recusa qualquer resposta sem citação válida. Alternativas para comparar na Fase 4, se a fidelidade for baixa: `qwen/qwen3.8-27b` e `openai/gpt-oss-120b`.
12. **Resposta parcial e busca fraca (30/11/2026, pedido do Ewerton; revisado após a v1):** entre 0,80 e 0,865 o modelo é avisado de que os trechos podem não responder: responde só se um trecho responder diretamente, senão resposta parcial ou recusa. Texto original da decisão: quando o guia não responde à pergunta mas fala de um ponto relacionado, responder "O guia não traz resposta para essa pergunta, mas fala sobre um ponto relacionado: ..." com fonte, em vez de recusar seco. Só na faixa de nota entre 0,80 (`related_floor`) e 0,865; abaixo de 0,80, recusa sem LLM. Medido nas perguntas de desenvolvimento: o gpt-oss-20b quase nunca usa o modo parcial (recusa por segurança, nenhuma resposta parcial indevida); o `qwen/qwen3.8-27b` seguiu a instrução num teste isolado. Testar o qwen só para a etapa parcial na semana 2, medindo respostas parciais indevidas.

## Decisões em aberto (resolver conversando, não assumir)
1. Como o chunking trata tabelas e recomendações por faixa etária (decidir olhando o PDF real).
2. Quais ferramentas o agente da semana 2 terá (por exemplo: calcular minutos semanais, buscar recomendação por faixa etária).
3. Onde publicar a demo (Render, Streamlit Cloud ou Hugging Face Spaces) — decidir na semana 2.

## Convenção de comentários (definida em 25/11/2026, revisada em seguida)
Todo arquivo de código novo ou alterado deve ter: docstring no topo dizendo para que serve o módulo; comentário identificando o bloco de imports (`# --- Libraries ---`, `# --- Project models ---`); docstring em toda classe, função e teste; e comentário curto nas linhas cuja intenção não é óbvia (validações, índices, regras). **Comentários e docstrings sempre em inglês**, assim como os nomes de código. README, prompts e respostas do sistema ficam em português.

## Arquitetura (SOLID)
`domain/` (modelos Pydantic e Protocols) → `ingestion/` → `retrieval/` → `guardrails/` → `generation/` → `services/` (RagService orquestra, sem conhecer Chroma nem Groq) → `api/` (rotas finas). `composition.py` é o único lugar que monta as classes concretas; `config.py` lê variáveis de ambiente. Dependências apontam para Protocols (`Retriever`, `Generator`, `Guardrail`, `VectorStore`, `PassageFilter`, `ChatClient`); tipos e erros compartilhados ficam em `domain/` (`audience.py`, `errors.py`) e utilidades sem dependência em `text.py`, o que permite testar com fakes sem chamar o Groq. Type hints em tudo, funções curtas, sem número mágico.

## Conjunto de 30 perguntas de teste (semana 1)
Dividir em três grupos e anotar a resposta esperada e a página da fonte:
- **Respondíveis** (maioria): a resposta está nos documentos.
- **Fora do escopo:** não estão nos documentos, e o sistema deve recusar.
- **Pedido de conduta clínica** (diagnóstico, dose, tratamento): o sistema deve recusar e orientar a procurar profissional de saúde.

Métricas a medir (sem inventar valores): se o trecho correto foi recuperado, se a resposta é fiel ao trecho (juiz), e se as recusas ocorreram quando deveriam.

## Regras de negócio (viram código)
1. **Resposta só com trecho recuperado**, citando documento e página. Sem trecho, a resposta é a recusa. (`guardrails/`, `generation/`)
2. **Classificar a pergunta antes de recuperar e gerar:** respondível, fora do escopo ou conduta clínica. Nos dois últimos o LLM não é chamado. (`guardrails/`)
3. **Conduta clínica** (definido em 30/11/2026): recusar e orientar a procurar um profissional sempre que a pergunta pedir **remédio, dose ou suplemento**, **diagnóstico de sintoma**, **tratamento de lesão ou doença** ou **treino individual** (este último orienta procurar um profissional de Educação Física). **Sintomas de alerta** (dor no peito, desmaio, falta de ar intensa, palpitação, sangramento) têm mensagem própria de urgência (parar a atividade, procurar atendimento, SAMU 192), sem chamar o LLM. **Condição de saúde pessoal** (asma, gestação, diabetes...) **não bloqueia**: responde com o guia e acrescenta aviso para conversar com um profissional. Implementado por regras em `guardrails/rules.py`; mensagens em `guardrails/messages.py`.
4. **Formato de toda resposta (definido em 30/11/2026):** começa com "Segundo o Guia de Atividade Física para a População Brasileira" (nunca soa como opinião); cita a página no texto; traz a linha "Fonte: Guia de Atividade Física para a População Brasileira (Ministério da Saúde, 2021), página(s) ..."; termina com "Apoio à informação, não diagnóstico. Esta orientação não substitui a avaliação de um médico ou de outro profissional de saúde." Com condição de saúde, acrescenta o aviso para conversar com o médico (o guia não substitui prescrição nem acompanhamento). A atribuição e a linha de fonte são garantidas pelo código (`generation/generator.py`, `services/rag_service.py`), não só pelo prompt. A fonte é o Ministério da Saúde (não a OMS).
5. **Nenhum número sem medição:** números do README e do post vêm de uma execução registrada. (`eval/`)
6. **Linguagem para o público geral:** respostas em português simples, sem jargão; termos técnicos só com explicação curta.

## Regras de segurança e honestidade
- Toda resposta cita documento e página. Sem trecho recuperado, a resposta é a recusa.
- Não responder diagnóstico, prescrição de treino individual nem orientação para doenças. Escrever "apoio à informação, não diagnóstico".
- Só dados públicos ou anonimizados (LGPD). Nenhum dado de aluno real.
- Não afirmar "zero alucinação". Medir e reportar o que foi medido, com as limitações.
- Qualquer número no README ou no post vem de uma execução registrada.

## Regra mínima do README (portfólio)
Problema em uma frase, fonte dos documentos com link, como rodar (sem placeholders como `seu-usuario`; usuário do GitHub: `ewevx`), métrica de avaliação documentada, limitações descritas, demo no ar e post publicado no LinkedIn.

## Estrutura de pastas (atual)
```
rag-atividade-fisica-saude/
├── CLAUDE.md, ROTEIRO.md, pyproject.toml, .gitignore, .env.example
├── data/                 # PDFs (fora do git), README.md com links/licença, analise_estrutura.md
├── scripts/              # download_data.py, build_index.py, ask.py
├── src/rag_health/
│   ├── domain/           # models.py (Chunk, Citation, Answer...), protocols.py (contratos)
│   ├── ingestion/        # pdf_loader, text_cleaning, chunker, guide_config, pipeline
│   ├── retrieval/        # embedder, chroma_store, retriever, audience (filtro de público)
│   ├── config.py         # configuração via variáveis de ambiente
│   ├── composition.py    # monta as classes concretas
│   ├── guardrails/       # rules.py (regras), messages.py (textos de recusa e avisos)
│   ├── generation/       # groq_client.py, prompt.py, generator.py
│   ├── services/         # rag_service.py (fluxo completo)
│   └── api/              # app.py (rotas /ask e /health), schemas.py (entrada e saída)
├── eval/                 # compare_embeddings.py, embedding_dev_questions.json, results/
├── tests/
├── notebooks/
├── Dockerfile            # semana 2
└── .github/workflows/    # semana 2
```

## Git e licença (decidido em 01/12/2026)
- **Os commits são feitos pelo Ewerton.** Claude não faz commit nem push; pode sugerir mensagens de commit quando pedido.
- **Sem licença de código** por enquanto (todos os direitos reservados). O conteúdo do guia segue CC BY-NC-SA 4.0.

## Cuidados com segredos
Chaves de API (Groq e outras) ficam em variável de ambiente ou arquivo `.env` listado no `.gitignore`. Nunca escrever chave no código nem no README. Antes de cada push, procurar por chaves no diff.
