# RAG de atividade física: respostas com base no guia oficial

[![CI](https://github.com/ewevx/rag-atividade-fisica-saude/actions/workflows/ci.yml/badge.svg)](https://github.com/ewevx/rag-atividade-fisica-saude/actions/workflows/ci.yml)

Assistente que responde perguntas sobre atividade física **somente com base no Guia de Atividade Física para a População Brasileira** (Ministério da Saúde, 2021), cita as páginas, recusa o que o guia não cobre ou o que exige um profissional de saúde, e mede a própria qualidade com um conjunto de perguntas de avaliação.

**Demo:** [abrir no Streamlit](https://rag-atividade-fisica-saude-oqttzp8q2vxvvcnvnnvfuo.streamlit.app/) (a primeira visita depois de um período sem uso pode levar alguns minutos para acordar o app).

> Apoio à informação, não diagnóstico. As respostas não substituem a avaliação de um médico ou de outro profissional de saúde.

## O problema
As diretrizes oficiais de atividade física são longas e difíceis de consultar, e respostas de IA sem fonte podem inventar números de saúde. Este projeto testa se é possível responder ao público geral com linguagem simples, **sem sair do texto oficial e mostrando de onde veio cada informação**.

## Exemplo de resposta
Pergunta: *"Quanto tempo de atividade física uma criança de 4 anos precisa por dia?"*

> Segundo o Guia de Atividade Física para a População Brasileira, uma criança de 4 anos deve fazer pelo menos 3 horas por dia de atividades físicas de qualquer intensidade, com no mínimo 1 hora de intensidade moderada a vigorosa que pode ser acumulada ao longo do dia. (p. 12-13)
>
> Fonte: Guia de Atividade Física para a População Brasileira (Ministério da Saúde, 2021), páginas 12-13.
>
> Apoio à informação, não diagnóstico. Esta orientação não substitui a avaliação de um médico ou de outro profissional de saúde.

## Como funciona
```mermaid
flowchart LR
    P[Pergunta] --> G{Guardrail}
    G -- sintoma de alerta --> U[Mensagem de urgência]
    G -- remédio, diagnóstico,<br/>tratamento, treino individual --> C[Recusa e orientação]
    G -- pergunta comum --> B[Busca: 8 trechos<br/>+ busca pela condição de saúde citada]
    B -- nota < 0,80 --> R[Recusa: fora do guia]
    B --> F[Filtro de público]
    F --> L[LLM com 4 trechos]
    L --> A[Resposta com página,<br/>fonte e aviso]
```

1. **Guardrail por regras**, antes de qualquer busca. Sintomas de alerta (dor no peito, desmaio, falta de ar intensa) recebem mensagem de urgência. Perguntas sobre remédio, diagnóstico, tratamento ou treino individual são recusadas com orientação para procurar um profissional. Nesses casos o LLM não é chamado.
2. **Busca** com embeddings multilíngues (`intfloat/multilingual-e5-small`) no ChromaDB, sobre 132 trechos do guia divididos por seção, cada um com capítulo e páginas.
3. **Corte por nota**: abaixo de 0,80 a pergunta é recusada sem LLM; entre 0,80 e 0,865 o modelo é avisado de que os trechos podem não responder.
4. **Filtro de público**: se a pergunta é sobre um público (criança, idoso, gestante, pessoa com deficiência...), ficam só os trechos do capítulo desse público. O guia repete recomendações em capítulos diferentes. Se a pergunta cita uma condição de saúde (asma, diabetes, pressão alta...), os trechos desse público que falam dela entram primeiro, até 2.
5. **Geração** com `openai/gpt-oss-20b` via Groq, temperatura 0. Resposta sem citação válida vira recusa (garantido no código). A abertura "Segundo o Guia...", a linha de fonte e o aviso médico também são garantidos no código.

**Agente (opcional, `USE_AGENT=true`).** Uma segunda versão usa *tool calling* com 4 ferramentas determinísticas, todas com página citada: busca no guia, recomendação por perfil (tabela extraída do guia e validada por um profissional de Educação Física), classificação de intensidade e soma da semana (compara o que a pessoa relatou com a recomendação geral, sem prescrever). O mesmo guardrail roda antes. A demo usa o RAG fixo; o motivo está na avaliação abaixo.

## Avaliação
30 perguntas escritas como o público pergunta, com gabarito validado por um profissional de Educação Física: 20 respondíveis pelo guia, 5 fora do guia e 5 que devem ser recusadas (4 de conduta clínica e 1 de urgência). Arquivos em [`eval/`](eval/), resultados com data em [`eval/results/`](eval/results/).

| Métrica | v1 (linha de base) | v2 | v3 |
|---|---|---|---|
| Comportamento correto (responder, recusar, urgência) | 22 de 30 | 29 de 30 | 28 de 30 |
| Trecho certo entre os 8 buscados (20 respondíveis) | 19 de 20 | 20 de 20 | 20 de 20 |
| Página certa citada (20 respondíveis) | 17 de 20 | 19 de 20 | 18 de 20 |
| Motivo certo nas recusas clínicas e na urgência | 2 de 5 | 5 de 5 | 5 de 5 |
| Formato completo (atribuição, página, fonte, aviso) | 30 de 30 | 30 de 30 | 30 de 30 |

- **v1** (30/11/2026): primeira execução. A falha mais grave: "aperto forte no peito" não acionou a mensagem de urgência.
- **v2** (30/11/2026): correções pelas causas, não pelas frases (regras de urgência e de remédio, filtro de público, faixa de nota). Em 8 perguntas novas de controle, escritas depois da v1 e fora das 30: 8 de 8.
- **v3** (01/12/2026): depois de uma revisão de código independente. A diferença para a v2 (q14) é **variação do modelo**: a mesma pergunta, repetida 5 vezes, foi respondida 2 vezes e recusada 3, mesmo com temperatura 0.

Como as correções foram feitas depois de ver as falhas nas mesmas 30 perguntas, **a v1 é a linha de base**; v2 e v3 tendem a ser otimistas. Detalhes: [`eval/results/evaluation_2026-11-30_v1.md`](eval/results/evaluation_2026-11-30_v1.md), [`v2`](eval/results/evaluation_2026-11-30_v2.md), [`v3`](eval/results/evaluation_2026-12-01_v3.md).

### Fidelidade (LLM como juiz) e repetição: RAG x agente
Um segundo modelo, de outra família (`qwen/qwen3.8-27b`), quebra cada resposta em afirmações e confere se cada uma está nos trechos que o sistema usou. Antes de usar, o juiz foi calibrado em 10 casos rotulados (acertou 10). Como o modelo varia mesmo com temperatura 0, cada sistema rodou **3 vezes** nas 20 perguntas respondíveis:

| Métrica (20 respondíveis) | RAG (3 execuções) | Agente (3 execuções) |
|---|---|---|
| Respondeu quando devia | 18, 18, 18 | 19, 19, 19 |
| Respostas fiéis ao trecho | 16 de 18 nas 3 (89%) | 17, 18 e 18 de 19 (89% a 95%) |
| Afirmações apoiadas pelo trecho | 95% a 96% | 95% a 98% |
| Página certa citada | 18, 18, 18 | 17, 16, 17 |
| Tokens por pergunta | não medido | cerca de 2,7 mil |

- O RAG repetiu exatamente o mesmo resultado nas 3 execuções; o agente variou em 1 resposta.
- A vantagem de fidelidade do agente (1 a 2 respostas) é pequena demais para 20 perguntas: no pior caso, os dois ficam em 89%.
- Cada um erra em lugares diferentes: o RAG recusa q09 e q14; o agente recusa q12 (dias de exercício de força) e erra a página em q08 e q09.
- **Decisão:** a demo usa o RAG, mais estável, com citação melhor e uma única chamada ao LLM por pergunta.
- **O erro que corrigi no agente:** ele acrescentava conselhos que pareciam certos, mas não estavam no guia (por exemplo, "use a escada"). Depois de reforçar no prompt a regra de não acrescentar exemplos, conclusões nem dicas fora das ferramentas, as respostas fiéis em 10 perguntas de desenvolvimento (fora das 30) passaram de 7 para 9.

Relatório: [`avaliacao_3_runs_2026-12-03.md`](eval/results/avaliacao_3_runs_2026-12-03.md). Antes e depois da correção do agente: [`judge_agentdev_before_summary.json`](eval/results/judge_agentdev_before_summary.json) e [`judge_agentdev_after_summary.json`](eval/results/judge_agentdev_after_summary.json).

### Correções da Fase 7 e nova medição (05/12/2026)
As duas recusas indevidas da tabela acima foram investigadas pela causa e corrigidas, com validação em perguntas novas antes de voltar às 30:
- **RAG, q09 (asma, 14 anos):** as orientações sobre uma condição de saúde ficam no meio de seções longas, e a busca não as trazia. Quando a pergunta cita uma condição, o sistema faz uma busca extra por ela e põe até 2 desses trechos no contexto; o prompt passou a responder com as orientações gerais sem liberar nem proibir a atividade citada. Perguntas novas: 4 de 8 → 7 de 8, todas as respostas fiéis ([relatório](eval/results/dev73_2026-12-04.md)).
- **Agente, q12 (dias de força):** o modelo punha o nome do guia nas próprias buscas, o que piorou a posição do trecho certo em 11 de 25 perguntas. O nome passou a ser retirado da consulta no código ([relatório](eval/results/dev74_2026-12-05.md)).

Nova rodada, 3 execuções de cada:

| Métrica | RAG (30 perguntas) | Agente (20 respondíveis) |
|---|---|---|
| Comportamento correto | 30 de 30 nas 3 | 20 de 20 nas 3 |
| Página certa citada (20 respondíveis) | 20 nas 3 | 17 nas 3 |
| Respostas fiéis ao trecho | 18, 17 e 19 de 20 (85% a 95%) | 18, 19 e 19 de 20 (90% a 95%) |
| Tokens por pergunta | cerca de 1,1 mil | cerca de 2,7 mil |

Como as correções vieram depois de ver as falhas nestas mesmas perguntas, esses números tendem a ser otimistas; a validação de cada correção foi feita antes em perguntas novas. A demo continua com o RAG. Relatório: [`avaliacao_3_runs_2026-12-05.md`](eval/results/avaliacao_3_runs_2026-12-05.md).

Outras medições registradas: comparação de 4 modelos de embeddings ([`embeddings_comparison_2026-11-25.md`](eval/results/embeddings_comparison_2026-11-25.md)) e separação de notas entre perguntas respondíveis e fora do guia ([`score_separation_2026-11-30.md`](eval/results/score_separation_2026-11-30.md)).

## Como rodar
Requisitos: Python 3.10 ou mais e uma chave gratuita da API do [Groq](https://console.groq.com).

```bash
git clone https://github.com/ewevx/rag-atividade-fisica-saude.git
cd rag-atividade-fisica-saude
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env                 # depois, preencha GROQ_API_KEY no .env

python scripts/download_data.py      # baixa o guia (site do Ministério ou cópia na Release) e confere o SHA-256
python scripts/build_index.py        # cria o índice em chroma_db/
python scripts/ask.py "Quanto tempo de atividade física um idoso deve fazer por semana?"
```

API:
```bash
uvicorn rag_health.api.app:app --reload
# POST /ask {"question": "..."}, GET /health, documentação interativa em http://127.0.0.1:8000/docs
```

Demo local em Streamlit (a mesma que vai para o Streamlit Community Cloud):
```bash
pip install streamlit
streamlit run streamlit_app.py
```

Docker (a imagem já traz o índice e o modelo de embeddings; a chave entra só ao rodar):
```bash
docker build -t rag-atividade-fisica .
docker run --rm -p 8000:8000 --env-file .env rag-atividade-fisica
# mesma API em http://127.0.0.1:8000/docs
```

Testes e avaliação:
```bash
pytest                               # 219 testes; os 6 de integração pulam sem o PDF
pytest --cov=rag_health              # cobertura (97% sem o PDF, medida em 02/12/2026)
python eval/run_evaluation.py        # roda as 30 perguntas e grava o resultado em eval/results/
python eval/run_evaluation.py --agent --kind answerable --run-id agente_1   # agente, só respondíveis
python eval/run_judge.py <run-id>    # juiz de fidelidade sobre uma execução gravada
```

Integração contínua (GitHub Actions), a cada push: ruff, pytest com cobertura, busca de chaves no histórico (gitleaks) e, na `main`, build da imagem Docker com um teste rápido do contêiner.

## Estrutura
```
src/rag_health/
  domain/       modelos, contratos (Protocols), tipos e erros compartilhados
  ingestion/    leitura do PDF, limpeza, divisão por seção, configuração do guia
  retrieval/    embeddings, ChromaDB, busca, filtro de público
  guardrails/   regras de recusa e urgência, textos das mensagens
  generation/   cliente Groq, prompt, geração com citação
  services/     RagService (fluxo completo)
  agent/        agente com tool calling e as 4 ferramentas
  api/          FastAPI (rotas, formatos, limite de uso)
  evaluation/   pontuação da avaliação e juiz de fidelidade
scripts/        download dos dados, índice, pergunta pelo terminal
streamlit_app.py  demo pública (mesmo RagService)
eval/           perguntas, scripts de avaliação e resultados
tests/
```
O serviço depende só de contratos; as classes concretas (ChromaDB, e5, Groq) são montadas em `composition.py`, e todos os valores ajustáveis ficam em `config.py`.

## Limitações
- **Uma única fonte**: só o guia brasileiro de 2021. Diretrizes da OMS e de outros órgãos não estão no índice.
- **Avaliação pequena**: 30 perguntas mais 8 de controle; uma pergunta muda as taxas em cerca de 3 pontos (5 pontos nas 20 respondíveis). O gabarito foi rascunhado por um agente de IA e validado por uma pessoa.
- **O modelo varia entre execuções**, mesmo com temperatura 0. A tabela RAG x agente tem 3 execuções; a tabela v1 a v3, uma execução cada.
- **Juiz de fidelidade**: também é um LLM e pode errar. Os 10 casos de calibração foram rotulados com ajuda de IA e conferidos contra o texto do guia, com a página de cada um ([`judge_calibration.json`](eval/judge_calibration.json)); não houve revisão humana caso a caso. O juiz mede fidelidade ao trecho usado, não ao guia inteiro.
- **Guardrail por regras**: transparente e testável, mas pode não reconhecer formas de perguntar muito diferentes das previstas.
- **Falhas conhecidas** (05/12): no RAG, a resposta sobre cuidados com os pés de idosos (q16) e, às vezes, a sobre o bebê no carrinho (q07) trazem afirmações fora do trecho; no agente, a q04 traz afirmação fora do trecho e três perguntas citam a página errada (q04, q08, q13). Entre as perguntas novas, "Meu pai tem 72 anos e pressão alta. Ele pode fazer musculação?" ainda é recusada.
- **Demo gratuita**: hiberna sem uso e divide a cota diária gratuita da Groq; por isso há limite de perguntas por minuto.
- **Resposta parcial** ("o guia não responde a isso, mas fala sobre..."): implementada, mas o modelo atual a usa pouco e muitas vezes prefere recusar.
- Não é diagnóstico, prescrição nem orientação para doenças.

## Fonte e licenças
- **Guia**: Brasil. Ministério da Saúde. *Guia de Atividade Física para a População Brasileira*. Brasília: Ministério da Saúde, 2021. Disponível em: https://bvsms.saude.gov.br/bvs/publicacoes/guia_atividade_fisica_populacao_brasileira.pdf. Licença Creative Commons Atribuição – Não Comercial – Compartilhamento pela mesma licença 4.0 (CC BY-NC-SA 4.0).
- Os PDFs não ficam no histórico do git: o script `download_data.py` baixa do endereço oficial. Como o site do Ministério não responde aos servidores do GitHub, o guia também está anexado à Release [`dados-v1`](https://github.com/ewevx/rag-atividade-fisica-saude/releases/tag/dados-v1), como a licença permite; o SHA-256 é conferido nos dois casos. Mais detalhes em [`data/README.md`](data/README.md).
- Trechos do guia exibidos nas respostas seguem a licença do guia (uso não comercial, com atribuição).

## Publicação
- Semana 1, como medi a qualidade do RAG: [LinkedIn](https://www.linkedin.com/feed/update/urn:li:activity:7533603176810196992/)
- Semana 2, resultado da avaliação e o erro que corrigi: [LinkedIn](https://www.linkedin.com/feed/update/urn:li:activity:7534732855424512000/)

## Próximos passos (fora do escopo desta versão)
O roteiro do projeto foi concluído em 05/12/2026 ([`ROTEIRO.md`](ROTEIRO.md)). Ficam registrados, sem prazo, os pontos que esta versão não resolve:
- **Revisão humana** dos rótulos de calibração do juiz (hoje conferidos contra o texto do guia).
- **Falhas conhecidas** listadas em Limitações (q16 e q07 no RAG; q04, q08 e q13 no agente; a pergunta sobre musculação com pressão alta aos 72 anos).
- **Avaliação maior**, para reduzir o peso de cada pergunta (hoje 5 pontos nas 20 respondíveis) e medir sem o viés de corrigir nas mesmas perguntas.
- **Resposta parcial** com outro gerador, como o `qwen/qwen3.8-27b`, medindo respostas parciais indevidas (etapa 6.3b, descartada nesta versão).
- **Outras fontes**, como as diretrizes da OMS, o que exigiria a linha "Fonte:" por documento (já preparada no código) e um novo conjunto de perguntas.

Autor: Ewerton Severino da Silva, profissional de Educação Física. GitHub: [ewevx](https://github.com/ewevx)
