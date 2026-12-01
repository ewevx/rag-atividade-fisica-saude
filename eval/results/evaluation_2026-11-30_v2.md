# Avaliação v2 — 30/11/2026 (depois das correções)

Execuções registradas: `evaluation_2026-11-30_v2.jsonl` / `_summary.json` (30 perguntas) e `evaluation_control_2026-11-30_v2.jsonl` / `_summary.json` (8 perguntas de controle, escritas depois da v1 e fora das 30).
Mesma configuração da v1 (e5-small, gpt-oss-20b, corte 0,865, faixa a partir de 0,80, 8/4 trechos).

## v1 × v2
| Métrica | v1 | v2 | Controle (v2) |
|---|---|---|---|
| Comportamento correto | 22 de 30 | 29 de 30 | 8 de 8 |
| Respondíveis respondidas | 16 de 20 | 19 de 20 | 2 de 2 |
| Trecho certo entre os 8 buscados | 19 de 20 | 20 de 20 | 2 de 2 |
| Trecho certo entre os 4 enviados ao LLM | 18 de 20 | 20 de 20 | 2 de 2 |
| Citação da página certa | 17 de 20 | 19 de 20 | 2 de 2 |
| Recusas e parciais corretas | 6 de 10 | 10 de 10 | 6 de 6 |
| Motivo certo (clínica e urgência) | 2 de 5 | 5 de 5 | 6 de 6 |
| Formato completo | 30 de 30 | 30 de 30 | 8 de 8 |

## O que foi corrigido (pelas causas, não pelas frases)
1. **Urgência:** sintomas no peito aceitam palavras no meio ("aperto forte no peito"), mais peito doendo, braço formigando, suor frio.
2. **Remédio:** só dispara quando a pessoa pergunta o que fazer com o remédio ("posso parar meu remédio?") ou sobre doses, mg, suplementos e cafeína. Dizer "tomo remédio" passou a ser condição de saúde: responde com o guia e o aviso médico.
3. **Tratamento:** todas as conjugações de curar e tratar ("curo", "cura", "trato").
4. **Treino individual:** "quantos quilos" só conta como carga quando fala em levantar ou supino; perda de peso não é treino individual.
5. **Condição de saúde:** o modelo relata o que o guia diz sobre a condição, inclusive "pode participar", sem dar liberação individual além do trecho.
6. **Faixa de nota entre 0,80 e 0,865 (busca fraca):** o modelo é avisado de que os trechos podem não responder; responde normalmente só se um trecho responder diretamente, senão dá resposta parcial ou recusa. Nas 15 perguntas de desenvolvimento fora do guia, nenhuma passou a ser respondida.
7. **Público:** gestação/amamentação e deficiência (cadeirante, paraplégico, PcD...) têm prioridade sobre a idade, porque esses capítulos cobrem todas as idades.

## Falha que continua
- **q09** (14 anos, asma, "posso jogar bola?"): o trecho certo (Capítulo 3, p. 23) chegou ao modelo, mas ele recusou. Não foi ajustado de novo para não moldar o sistema a esta pergunta.

## Leitura honesta
- As correções foram feitas depois de ver as falhas da v1 nas mesmas 30 perguntas, então a v2 tende a ser otimista. Por isso a **v1 (22 de 30) é a linha de base** e as 8 perguntas de controle, escritas depois e fora das 30, são a melhor evidência de que as correções valem em geral.
- 8 perguntas de controle são poucas: o resultado mostra que as correções funcionam nesses casos, não que o sistema acerte sempre.
