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
    G -- pergunta comum --> B[Busca: 8 trechos]
    B -- nota < 0,80 --> R[Recusa: fora do guia]
    B --> F[Filtro de público]
    F --> L[LLM com 4 trechos]
    L --> A[Resposta com página,<br/>fonte e aviso]
```

1. **Guardrail por regras**, antes de qualquer busca. Sintomas de alerta (dor no peito, desmaio, falta de ar intensa) recebem mensagem de urgência. Perguntas sobre remédio, diagnóstico, tratamento ou treino individual são recusadas com orientação para procurar um profissional. Nesses casos o LLM não é chamado.
2. **Busca** com embeddings multilíngues (`intfloat/multilingual-e5-small`) no ChromaDB, sobre 132 trechos do guia divididos por seção, cada um com capítulo e páginas.
3. **Corte por nota**: abaixo de 0,80 a pergunta é recusada sem LLM; entre 0,80 e 0,865 o modelo é avisado de que os trechos podem não responder.
4. **Filtro de público**: se a pergunta é sobre um público (criança, idoso, gestante, pessoa com deficiência...), ficam só os trechos do capítulo desse público. O guia repete recomendações em capítulos diferentes.
5. **Geração** com `openai/gpt-oss-20b` via Groq, temperatura 0. Resposta sem citação válida vira recusa (garantido no código). A abertura "Segundo o Guia...", a linha de fonte e o aviso médico também são garantidos no código.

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

python scripts/download_data.py      # baixa o guia do site do Ministério e confere o SHA-256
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
pytest                               # testes de unidade e integração (os de integração pulam sem o PDF)
python eval/run_evaluation.py        # roda as 30 perguntas e grava o resultado em eval/results/
```

## Estrutura
```
src/rag_health/
  domain/       modelos, contratos (Protocols), tipos e erros compartilhados
  ingestion/    leitura do PDF, limpeza, divisão por seção, configuração do guia
  retrieval/    embeddings, ChromaDB, busca, filtro de público
  guardrails/   regras de recusa e urgência, textos das mensagens
  generation/   cliente Groq, prompt, geração com citação
  services/     RagService (fluxo completo)
  api/          FastAPI (rotas, formatos, limite de uso)
  evaluation/   pontuação da avaliação
scripts/        download dos dados, índice, pergunta pelo terminal
eval/           perguntas, scripts de avaliação e resultados
tests/
```
O serviço depende só de contratos; as classes concretas (ChromaDB, e5, Groq) são montadas em `composition.py`, e todos os valores ajustáveis ficam em `config.py`.

## Limitações
- **Uma única fonte**: só o guia brasileiro de 2021. Diretrizes da OMS e de outros órgãos não estão no índice.
- **Avaliação pequena**: 30 perguntas mais 8 de controle; uma pergunta muda as taxas em cerca de 3 pontos. O gabarito foi rascunhado por um agente de IA e validado por uma pessoa.
- **O modelo varia entre execuções**, mesmo com temperatura 0; os números acima são de uma execução cada.
- **Guardrail por regras**: transparente e testável, mas pode não reconhecer formas de perguntar muito diferentes das previstas.
- **Falha conhecida**: "Tenho 14 anos e tenho asma. Posso jogar bola?" é recusada, embora o guia responda (p. 23).
- **Resposta parcial** ("o guia não responde a isso, mas fala sobre..."): implementada, mas o modelo atual quase nunca a usa e prefere recusar.
- Não é diagnóstico, prescrição nem orientação para doenças.

## Fonte e licenças
- **Guia**: Brasil. Ministério da Saúde. *Guia de Atividade Física para a População Brasileira*. Brasília: Ministério da Saúde, 2021. Disponível em: https://bvsms.saude.gov.br/bvs/publicacoes/guia_atividade_fisica_populacao_brasileira.pdf. Licença Creative Commons Atribuição – Não Comercial – Compartilhamento pela mesma licença 4.0 (CC BY-NC-SA 4.0).
- Os PDFs não ficam no repositório: o script `download_data.py` baixa do endereço oficial. Mais detalhes em [`data/README.md`](data/README.md).
- Trechos do guia exibidos nas respostas seguem a licença do guia (uso não comercial, com atribuição).

## Publicação
Post sobre a avaliação da semana 1: [LinkedIn](https://www.linkedin.com/feed/update/urn:li:activity:7533603176810196992/)

## Próximos passos
Agente com ferramentas, avaliação com LLM como juiz (fidelidade ao trecho), 3 execuções por avaliação, Docker, integração contínua e demo publicada.

Autor: Ewerton Severino da Silva, profissional de Educação Física. GitHub: [ewevx](https://github.com/ewevx)
