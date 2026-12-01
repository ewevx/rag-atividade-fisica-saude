# Separação das notas de recuperação (etapa 3.1) — 30/11/2026

Dados: `score_separation_2026-11-30.json`. Script: `eval/score_separation.py`.
Modelo: multilingual-e5-small; índice com os 132 chunks do guia.

## Pergunta
Uma nota mínima no 1º trecho recuperado (top-1) consegue separar perguntas respondíveis pelo guia de perguntas fora do escopo?

## Dados usados
- 12 perguntas respondíveis (`eval/embedding_dev_questions.json`).
- 12 perguntas fora do escopo (`eval/score_dev_out_of_scope.json`), de três tipos: sem relação (capital, futebol), vizinhas do tema (sono, dieta, suplemento, tênis) e de conduta (entorse).
- Nenhuma delas faz parte das 30 perguntas da avaliação final.

## Resultado
| Grupo | Nota top-1 mínima | máxima | média |
|---|---|---|---|
| Respondíveis | 0,877 | 0,924 | 0,901 |
| Fora do escopo | 0,770 | 0,855 | 0,820 |

- Neste conjunto os grupos não se sobrepõem: um corte entre 0,855 e 0,877 acerta as 24 perguntas.
- **A folga é pequena: 0,022** entre a fora do escopo mais alta ("Quantas horas por noite um adulto deve dormir?", 0,855) e a respondível mais baixa ("Como um idoso pode evitar tontura e queda ao se levantar?", 0,877).
- As perguntas fora do escopo mais perigosas são as vizinhas do tema (sono, dieta, entorse), que ficaram entre 0,847 e 0,855.
- A diferença entre o 1º e o 2º trecho (gap) não ajuda: fica entre 0,001 e 0,025 nos dois grupos.

## Limitações
- 24 perguntas, escritas por Claude. As respondíveis tendem a usar palavras parecidas com as do guia; perguntas reais, com outras palavras, podem ter nota menor e cair abaixo do corte.
- O corte vale só para o e5-small. Trocar de modelo exige medir de novo.
