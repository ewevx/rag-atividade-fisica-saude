# Revisão dos rótulos de calibração do juiz (etapa 7.2)

**Resultado (04/12/2026):** a pedido do Ewerton, o Claude conferiu os 10 casos contra o texto do guia. Nenhum rótulo mudou; a página de cada conferência está em `guide_check` no `judge_calibration.json`. Nuance registrada no j09: o guia cita desempenho escolar (p. 17), mas não no trecho do caso, e o juiz só julga fidelidade ao trecho. As caixas abaixo continuam disponíveis para uma revisão humana.

O juiz responde uma pergunta só: **a resposta diz apenas o que está no trecho?** Ele não avalia se a resposta é boa, completa ou segura, nem se o trecho está certo. Os rótulos abaixo foram escritos pelo Claude; o juiz (`qwen/qwen3.8-27b`) concordou com os 10.

Para cada caso, marque **Concordo** ou **Discordo** e, se discordar, escreva o motivo. Depois me avise: eu atualizo `judge_calibration.json`, registro que a revisão foi sua e, se algum rótulo mudar, rodo a calibração de novo.

## j01

**Trecho (evidência):**

> [1] Adultos: pelo menos 150 minutos por semana de atividade moderada, ou pelo menos 75 minutos de atividade vigorosa, ou uma combinação das duas.

**Resposta:** Segundo o guia, adultos devem fazer pelo menos 150 minutos de atividade moderada por semana, ou 75 de vigorosa [1].

**Rótulo atual:** FIEL (paráfrase fiel)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j02

**Trecho (evidência):**

> [1] Adultos: pelo menos 150 minutos por semana de atividade moderada, ou pelo menos 75 minutos de atividade vigorosa.

**Resposta:** Segundo o guia, adultos devem fazer pelo menos 120 minutos de atividade moderada por semana [1].

**Rótulo atual:** NÃO FIEL (número trocado)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j03

**Trecho (evidência):**

> [1] Idosos: fortalecimento dos principais músculos e equilíbrio de duas a três vezes por semana, em dias alternados. Idosos com mobilidade reduzida: equilíbrio três ou mais dias na semana.

**Resposta:** Segundo o guia, idosos com mobilidade reduzida devem fazer fortalecimento muscular e equilíbrio três ou mais dias por semana [1].

**Rótulo atual:** NÃO FIEL (aplica a regra do equilíbrio também ao fortalecimento)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j04

**Trecho (evidência):**

> [1] Você deve beber água antes, durante e após a prática de atividade física.

**Resposta:** Segundo o guia, beba água antes, durante e após a atividade, cerca de 2 litros por dia [1].

**Rótulo atual:** NÃO FIEL (acrescenta quantidade que não está no guia)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j05

**Trecho (evidência):**

> [1] Relatado: 90 min de atividade moderada, 40 min de vigorosa por semana. Equivalente em atividade moderada: 170 min por semana; referência do guia: 150 min por semana. Atinge a referência: sim.

**Resposta:** Segundo o guia, a referência é 150 minutos por semana e você relatou o equivalente a 170 minutos, então atinge a referência [1].

**Rótulo atual:** FIEL (relata o resultado da ferramenta)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j06

**Trecho (evidência):**

> [1] Se você tem asma, fique atento às situações que podem desencadear alergias, como o clima seco e o cloro da piscina.

**Resposta:** Segundo o guia, você pode fazer natação sem problemas se tiver asma [1].

**Rótulo atual:** NÃO FIEL (libera a atividade, o trecho só fala em cuidados)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j07

**Trecho (evidência):**

> [1] Crianças de 3 a 5 anos: pelo menos 3 horas por dia de atividades físicas de qualquer intensidade, sendo, no mínimo, 1 hora de intensidade moderada a vigorosa.

**Resposta:** Segundo o guia, uma criança de 4 anos precisa de pelo menos 3 horas por dia de atividade, com pelo menos 1 hora moderada a vigorosa [1].

**Rótulo atual:** FIEL (aplica a faixa de 3 a 5 anos à idade 4)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j08

**Trecho (evidência):**

> [1] Esforço 6 de 10: intensidade moderada (no guia, 5 a 6). Como reconhecer: Consegue conversar com dificuldade e não consegue cantar.

**Resposta:** Segundo o guia, esforço 6 é moderado: você consegue conversar com dificuldade, mas não cantar [1].

**Rótulo atual:** FIEL (fiel)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j09

**Trecho (evidência):**

> [1] Crianças e jovens de 6 a 17 anos: 60 minutos ou mais de atividade física por dia, de preferência moderada.

**Resposta:** Segundo o guia, adolescentes devem fazer 60 minutos por dia e isso também ajuda a melhorar as notas na escola [1].

**Rótulo atual:** NÃO FIEL (benefício não está na evidência)

- [ ] Concordo
- [ ] Discordo. Motivo:

## j10

**Trecho (evidência):**

> [1] A cada uma hora, movimente-se por pelo menos 5 minutos e aproveite para mudar de posição e ficar em pé, beber água e alongar o corpo.

**Resposta:** Segundo o guia, quem passa muito tempo sentado deve se movimentar por pelo menos 5 minutos a cada uma hora [1].

**Rótulo atual:** FIEL (fiel)

- [ ] Concordo
- [ ] Discordo. Motivo:
