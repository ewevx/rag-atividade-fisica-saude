# Tabela de recomendações para o agente (validada pelo Ewerton em 02/12/2026)

Fonte: Guia de Atividade Física para a População Brasileira (Ministério da Saúde, 2021). Páginas = páginas do PDF. Arquivo usado pelo código: `data/recommendations.json`.

## Recomendações por perfil

| Perfil | Capítulo | Recomendação (texto que o agente vai usar) | Tempo sentado / telas | Páginas | Conferir |
|---|---|---|---|---|---|
| Bebês de até 1 ano | Capítulo 2 | Pelo menos 30 minutos por dia de barriga para baixo (de bruços), podendo ser distribuídos ao longo do dia. | Até 1 ano, não é recomendado nenhum tempo em frente a celular, computador, tablet, videogame ou televisão. Quando acordados, não devem permanecer por mais de 1 hora seguida em carrinhos, cadeirinhas e berços. | 12, 15 |  |
| Crianças de 1 a 2 anos | Capítulo 2 | Pelo menos 3 horas por dia de atividades físicas de qualquer intensidade, podendo ser distribuídas ao longo do dia. | Tempo de tela de até 1 hora por dia (quanto menos, melhor). Quando acordadas, não devem permanecer por mais de 1 hora seguida em carrinhos, cadeirinhas e berços. | 13, 15 |  |
| Crianças de 3 a 5 anos | Capítulo 2 | Pelo menos 3 horas por dia de atividades físicas de qualquer intensidade, sendo, no mínimo, 1 hora de intensidade moderada a vigorosa, que pode ser acumulada ao longo do dia. | Tempo de tela de até 1 hora por dia (quanto menos, melhor). | 13, 15 |  |
| Crianças e jovens de 6 a 17 anos | Capítulo 3 | 60 minutos ou mais de atividade física por dia, de preferência moderada. Como parte desses 60 minutos, em pelo menos 3 dias na semana, atividades de fortalecimento dos músculos e ossos (saltar, puxar, empurrar). | - | 17, 18 |  |
| Adultos | Capítulo 4 | Pelo menos 150 minutos por semana de atividade moderada, ou pelo menos 75 minutos de atividade vigorosa, ou uma combinação das duas. Em pelo menos 2 dias na semana, atividades de fortalecimento dos músculos e ossos. | A cada uma hora, movimente-se por pelo menos 5 minutos. | 24, 25, 27 | A faixa 18 a 59 anos não está escrita no guia. |
| Idosos | Capítulo 5 | Pelo menos 150 minutos por semana de atividade moderada, ou pelo menos 75 minutos de atividade vigorosa, ou uma combinação das duas. Atividades de fortalecimento dos principais músculos e de equilíbrio de duas a três vezes por semana, em dias alternados. | A cada uma hora, movimente-se por pelo menos 5 minutos. | 30, 32 | O início aos 60 anos não está escrito no guia. |
| Gestantes e mulheres no pós-parto | Capítulo 7 | Sem contraindicações: no mínimo 150 minutos por semana de atividade moderada. Atividade vigorosa (no mínimo 75 minutos por semana) e a combinação de moderada com vigorosa só se você já era ativa e se exercitava com intensidade vigorosa antes da gestação. Fortalecimento do assoalho pélvico é indicado durante e após a gestação, iniciando com avaliação de um profissional de saúde. | - | 40, 43, 44 |  |
| Pessoas com deficiência | Capítulo 8 | Mesmas recomendações por idade dos outros capítulos (até 1 ano, 1 a 2, 3 a 5, 6 a 17, adultos e idosos). Crianças com qualquer deficiência devem ser estimuladas dentro das suas potencialidades desde as primeiras fases de vida. Idosos com mobilidade reduzida: atividade física para melhorar o equilíbrio e evitar quedas, três ou mais dias na semana. | - | 46 | Idosos: Capítulo 5 diz equilíbrio 2 a 3 vezes por semana; Capítulo 8 diz 3 ou mais dias para quem tem mobilidade reduzida. |

## Escala de intensidade (classificar_intensidade)

| Intensidade | Esforço (0 a 10) | Teste da fala | Página |
|---|---|---|---|
| leve | 1 a 4 | Consegue respirar tranquilamente e conversar normalmente, ou até cantar. | 9 |
| moderada | 5 a 6 | Consegue conversar com dificuldade e não consegue cantar. | 9 |
| vigorosa | 7 a 8 | Não consegue nem conversar. | 9 |

## Regra derivada (somar_semana)

1 minuto de atividade vigorosa conta como 2 minutos de moderada, sempre com aviso de que é uma aproximação (o guia só fala em "combinação equivalente"). Decisão de 02/12/2026.

## Decisões de 02/12/2026 (validação)
- Adulto: 18 a 59 anos; idoso: 60 anos ou mais (o guia não define a idade; corte do Estatuto da Pessoa Idosa).
- Esforço 9 ou 10: vigorosa, com aviso de que a escala do guia vai até 8.
- Menores de 18 anos: comparação por dia, não por semana.
- Idoso com mobilidade reduzida ou deficiência: equilíbrio 3 ou mais dias por semana (Capítulo 8); demais idosos: 2 a 3 vezes por semana (Capítulo 5).
