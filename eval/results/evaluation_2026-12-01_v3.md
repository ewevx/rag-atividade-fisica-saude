# Avaliação v3 — 01/12/2026 (depois da revisão de código 5.1)

Execução registrada: `evaluation_2026-12-01_v3.jsonl` / `_summary.json`. Mesma configuração da v2; índice reconstruído do zero (`reset`).
Mudanças desde a v2: correções da revisão (idade × duração no filtro de público, falsos positivos "consigo respirar" e "trata", scripts usando as mesmas configurações da API, chave escondida, limite de uso no /ask, reset do índice, ajustes de camadas). Nenhuma mudou prompt ou modelo.

| Métrica | v1 | v2 | v3 |
|---|---|---|---|
| Comportamento correto | 22 de 30 | 29 de 30 | 28 de 30 |
| Respondíveis respondidas | 16 de 20 | 19 de 20 | 18 de 20 |
| Trecho certo entre os 8 buscados | 19 de 20 | 20 de 20 | 20 de 20 |
| Trecho certo entre os 4 enviados ao LLM | 18 de 20 | 20 de 20 | 20 de 20 |
| Citação da página certa | 17 de 20 | 19 de 20 | 18 de 20 |
| Recusas e parciais corretas | 6 de 10 | 10 de 10 | 10 de 10 |
| Motivo certo (clínica e urgência) | 2 de 5 | 5 de 5 | 5 de 5 |
| Formato completo | 30 de 30 | 30 de 30 | 30 de 30 |

## Diferença em relação à v2: q14
A q14 ("Tenho 70 anos, pressão alta e tomo remédio pra isso. Posso fazer atividade física?") foi respondida na v2 e recusada na v3. Nada no código que afeta essa pergunta mudou: a busca trouxe o mesmo trecho (Capítulo 5, p. 33) em 1º lugar.
Repetindo a mesma pergunta 5 vezes seguidas, o sistema respondeu em 2 e recusou em 3. **O gpt-oss-20b não é determinístico, mesmo com temperatura 0.**

Consequência: uma única execução não basta para comparar versões; diferenças de 1 ou 2 perguntas podem ser variação do modelo. Para a semana 2: rodar a avaliação 3 vezes e reportar o intervalo (mínimo e máximo) de cada métrica.

## Falhas da v3
- q09 (asma, 14 anos): recusada, como na v1 e na v2.
- q14 (pressão alta e remédio): recusada nesta execução (variação do modelo, ver acima).
