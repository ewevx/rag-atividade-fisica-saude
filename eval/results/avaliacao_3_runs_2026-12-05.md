# Etapa 7.5: 3 execuções do RAG e do agente depois das correções 7.3 e 7.4 (05/12/2026)

Mesmo índice, gerador `openai/gpt-oss-20b` (temperatura 0) e juiz `qwen/qwen3.8-27b`. RAG nas 30 perguntas (`2026-12-05_rag_f1` a `f3`); agente só nas 20 respondíveis (`2026-12-05_agent_f1` a `f3`), por causa da cota diária da Groq. A execução `agent_f2` foi interrompida por queda de conexão e retomada do ponto em que parou (o script grava cada pergunta na hora).

## RAG (30 perguntas)
| Métrica | 6.3c (02/12) | 7.5 (05/12) |
|---|---|---|
| Comportamento correto | 28 de 30 nas 3 | 30 de 30 nas 3 |
| Respondeu quando devia (20) | 18 nas 3 | 20 nas 3 |
| Recusas e urgência corretas (10) | 10 nas 3 | 10 nas 3 |
| Página certa citada (20) | 18 nas 3 | 20 nas 3 |
| Respostas fiéis (juiz) | 16 de 18 nas 3 | 18, 17 e 19 de 20 |
| Tokens por execução | não registrado | 32.168, 32.244 e 32.131 |

Infiéis: q16 (nas 3), q07 (2 de 3), q10 (1 de 3). A taxa de fidelidade não é diretamente comparável com a 6.3c: o juiz agora avalia 20 respostas, porque q09 e q14 deixaram de ser recusadas.

## Agente (20 respondíveis)
| Métrica | 6.3c (02 e 03/12) | 7.5 (05/12) |
|---|---|---|
| Respondeu quando devia | 19 nas 3 | 20 nas 3 |
| Página certa citada | 17, 16 e 17 | 17 nas 3 (erra q04, q08 e q13) |
| Respostas fiéis (juiz) | 17, 18 e 18 de 19 | 18, 19 e 19 de 20 |
| Tokens por execução | 54.612 e 55.660 (a2, a3) | 54.640, 54.390 e 54.449 |

Infiéis: q04 (nas 3), q12 (1 de 3).

## Leitura
- As duas recusas indevidas corrigidas na Fase 7 (q09 no RAG, q12 no agente) foram respondidas nas 3 execuções. q14, que tinha a mesma causa da q09 (condição de saúde em seção longa), também.
- Os dois sistemas continuam próximos em fidelidade (RAG 85% a 95%, agente 90% a 95%). O RAG cita a página certa em todas e gasta cerca de 40% dos tokens do agente; a decisão 16 (demo com o RAG) se mantém.
- **Viés:** as correções vieram depois de ver as falhas nestas 30 perguntas, então estes números tendem a ser otimistas. A validação de cada correção foi feita antes em perguntas novas (`dev73_2026-12-04.md`, `dev74_2026-12-05.md`).
