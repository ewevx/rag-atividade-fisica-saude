# Etapa 6.3c: 3 execuções do RAG e do agente (02 e 03/12/2026)

Objetivo: ver se a diferença de fidelidade entre RAG e agente é real ou variação do modelo, para decidir o sistema da demo.

## Como foi medido
- Mesmo índice, mesmas configurações, gerador `openai/gpt-oss-20b` (temperatura 0), juiz `qwen/qwen3.8-27b`.
- RAG: 3 execuções nas 30 perguntas (`2026-12-02_rag_v4`, `_rag_r2`, `_rag_r3`).
- Agente: 3 execuções só nas 20 perguntas respondíveis (`2026-12-02_agent_a1`, `2026-12-03_agent_a2`, `2026-12-03_agent_a3`), por causa do limite diário de 200 mil tokens do Groq (decisão de 02/12). As 9 primeiras respostas do a1 vieram do `agent_r1` (mesmo prompt e configuração).
- A tabela compara as mesmas 20 perguntas respondíveis.

## Resultado (20 perguntas respondíveis)

| Métrica | RAG (3 runs) | Agente (3 runs) |
|---|---|---|
| Respondeu quando devia | 18, 18, 18 | 19, 19, 19 |
| Recusas indevidas | q09, q14 (nas 3) | q12 (nas 3) |
| Citação correta | 18, 18, 18 | 17, 16, 17 |
| Respostas fiéis (juiz) | 16/18, 16/18, 16/18 (89%) | 17/19, 18/19, 18/19 (89% a 95%) |
| Afirmações apoiadas | 64/67, 63/66, 61/64 (95% a 96%) | 55/58, 58/59, 60/61 (95% a 98%) |
| Respostas infiéis | q07, q16 (nas 3) | q16 (a1, a2), q18 (a1, a3) |
| Tokens por pergunta | não medido (runs anteriores ao registro) | ~2,7 mil (a2: 54.612 em 20; a3: 55.660 em 20) |

Erros de juiz: 0 em todas as execuções.

## Leitura
- O RAG não variou em nada nas 3 execuções: mesmas falhas, mesmos números.
- O agente variou pouco: 1 resposta infiel a mais ou a menos entre execuções.
- A vantagem de fidelidade do agente é de 1 a 2 respostas em 18 a 19. Com 20 perguntas, é pequena demais para afirmar que o agente é mais fiel; as faixas se encostam (89% nos dois no pior caso).
- Onde cada um erra é diferente:
  - RAG recusa q09 (asma, 14 anos) e q14; o agente responde as duas.
  - O agente recusa q12 (dias de exercício de força) nas 3 execuções; o RAG responde.
  - O agente erra a citação em q08 e q09 (e q13 uma vez); o RAG cita certo em todas as que responde.
  - q18 do agente: classificou "bicicleta" como atividade moderada sem trecho que diga isso (problema já conhecido: inferir intensidade sem avisar).
- Custo: o agente faz várias chamadas por pergunta; com ~2,7 mil tokens por pergunta, o limite grátis de 200 mil tokens por dia dá para cerca de 70 perguntas do agente por dia.

## Limitações
- 20 perguntas é pouco: uma resposta muda a taxa em 5 pontos.
- Os rótulos de calibração do juiz ainda não foram revisados pelo Ewerton.
- As recusas clínicas, urgentes e fora do escopo do agente não foram medidas nestas 3 execuções (só no `agent_v1`, com o prompt antigo).
- O consumo de tokens do RAG não foi registrado.

## Decisão
Pendente do Ewerton (ver sugestão na conversa).
