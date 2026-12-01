# Comparação de modelos de embeddings (etapa 2.3) — 25/11/2026

Dados brutos: `embeddings_comparison_2026-11-25.json`. Script: `eval/compare_embeddings.py`.
Perguntas: `eval/embedding_dev_questions.json` (12 perguntas de desenvolvimento, separadas das 30 da avaliação final).

## Configuração
- 132 chunks do guia (páginas 6 a 51), limite de 1.000 caracteres, texto indexado com capítulo e seção no início.
- Busca por similaridade de cosseno, sem banco vetorial (só para comparar os modelos).
- Acerto: o chunk recuperado é do capítulo esperado e contém o trecho esperado.

## Resultado

| Modelo | Limite (tokens) | Chunks cortados | hit@1 | hit@3 | hit@5 | MRR@5 |
|---|---|---|---|---|---|---|
| all-MiniLM-L6-v2 (base, só inglês) | 256 | 96 de 132 | 0,17 | 0,33 | 0,42 | 0,25 |
| paraphrase-multilingual-MiniLM-L12-v2 | 128 | 112 de 132 | 0,75 | 0,83 | 0,92 | 0,81 |
| multilingual-e5-small | 512 | 0 | 0,83 | 0,83 | 0,92 | 0,85 |
| multilingual-e5-base | 512 | 0 | 0,75 | **1,00** | **1,00** | 0,83 |

Tamanho dos chunks nos modelos multilíngues: mediana de 194 tokens, máximo de 286.

## Leitura
- O modelo usado no contract-rag-assistant (all-MiniLM-L6-v2) não serve para português: acertou 5 de 12 no top-5.
- O paraphrase-multilingual-MiniLM corta 112 dos 132 chunks. Foi bem nestas perguntas porque a maioria das respostas está no começo do chunk; errou a d10, cuja resposta está no fim.
- e5-small e e5-base leem os chunks inteiros. O e5-base colocou o chunk certo entre os 3 primeiros nas 12 perguntas; o e5-small errou a d09 (contraindicações na gestação) e pôs a d03 em 4º.

## Limitações
- São só 12 perguntas: uma pergunta muda as taxas em 0,08. As diferenças entre os três modelos multilíngues não são conclusivas.
- Os modelos 1 a 3 rodaram na máquina local; o e5-base rodou num ambiente na nuvem, porque a máquina local (2 CPUs, 2 GB de memória) não terminou dentro do limite de tempo. Por isso os tempos de indexação não são comparáveis e não estão na tabela. Os acertos não dependem da máquina.

## Decisão (25/11/2026)
Escolhido o **multilingual-e5-small**: resultado próximo ao do e5-base, sem cortar nenhum chunk, com cerca de 470 MB em vez de 1,1 GB, o que cabe na máquina local e facilita a demo. O e5-base será reavaliado na Fase 4 (etapa 4.5) se a avaliação com as 30 perguntas mostrar falhas de recuperação.
