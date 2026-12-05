# Roteiro do projeto (marque [x] ao concluir cada etapa)

Regra: só avance para a etapa seguinte quando a atual estiver marcada.
Quem faz: **C** = Claude, **E** = Ewerton, **S** = subagente (Claude coordena).

## Fase 0 — Preparação (concluída)
- [x] 0.1 Decisões fechadas e CLAUDE.md atualizado (C)
- [x] 0.2 Esqueleto de pastas, pyproject, .gitignore, Protocols (C)
- [x] 0.3 Guia principal e material suplementar baixados em `data/` (C)

## Fase 1 — Entender o documento (seg 30/11)
- [x] 1.1 Analisar a estrutura do guia: títulos, tabelas, faixas etárias, páginas sem conteúdo útil (C). Pronto quando: `data/analise_estrutura.md` existe.
- [x] 1.2 Conferir a licença do Guia (S). Pronto quando: decisão registrada em `data/README.md` (PDF no repositório ou só link e script de download).
- [x] 1.3 Aprovar a estratégia de chunking (E). Pronto quando: você disse "ok" sobre a proposta da 1.1.

## Fase 2 — Ingestão e índice (seg 30/11 a ter 1/12)
- [x] 2.1 Loader de PDF que preserva o número da página, com teste (C)
- [x] 2.2 Chunker conforme a estratégia aprovada, com teste (C)
- [x] 2.3 Escolher o modelo de embeddings comparando 2 ou 3 opções em ~10 perguntas, registrando o resultado (C). Decidido: multilingual-e5-small
- [x] 2.4 Indexar no ChromaDB atrás do `VectorStore` (C). Pronto quando: uma busca de teste devolve o trecho e a página certos.
- [x] 2.5 Script `scripts/download_data.py` que baixa os PDFs dos links oficiais (C), conforme a decisão da licença

## Fase 3 — Consulta e API (ter 1/12 a qua 2/12)
- [x] 3.1 Retriever com top-k e score (C)
- [x] 3.2 Guardrail que classifica a pergunta: respondível, fora do escopo, conduta clínica (C)
- [x] 3.3 Generator com Groq: prompt com citação obrigatória e linguagem simples (C)
- [x] 3.4 `RagService` e `composition.py` ligando as peças (C)
- [x] 3.5 API FastAPI com rota de pergunta e resposta (C). Pronto quando: uma pergunta devolve texto, documento e página; uma pergunta clínica devolve recusa sem chamar o LLM.

## Fase 4 — Avaliação (qua 2/12)
- [x] 4.1 Rascunhar 30 perguntas com resposta esperada e página, em três grupos (S)
- [x] 4.2 Validar o gabarito das 30 perguntas (E). Pronto quando: você revisou e corrigiu o que estava errado.
- [x] 4.3 Script de avaliação: trecho correto recuperado e recusas corretas (C)
- [x] 4.4 Rodar a avaliação e registrar o resultado com data (C). Pronto quando: existe um arquivo de resultado em `eval/`.
- [x] 4.5 Se houver falhas de recuperação, reavaliar o multilingual-e5-base com as 30 perguntas (C)

## Fechamento da semana 1 (qui 3/12 estudo, sex 4/12 entrega)
- [x] 5.1 Revisão independente de SOLID, legibilidade e segredos no diff (S)
- [x] 5.2 README da semana 1 com números só do resultado registrado (C + E)
- [x] 5.3 Post "Como medi a qualidade do meu RAG" publicado no LinkedIn (E)

## Semana 2 (7 a 13/12)
- [x] 6.1 Definir as ferramentas do agente (E + C). Decidido em 02/12: buscar_no_guia, recomendacao_por_perfil, classificar_intensidade, somar_semana (ver CLAUDE.md, decisão 13)
- [x] 6.2a Extrair a tabela de recomendações do guia, com páginas (C)
- [x] 6.2b Validar a tabela de recomendações (E)
- [x] 6.2 Agente com tool calling (C)
- [x] 6.3 Avaliação com LLM como juiz (C)
- [x] 6.3b ~~Testar o qwen3.8-27b só na resposta parcial e medir respostas parciais indevidas (C)~~ **Descartada em 04/12/2026, não executada:** a demo ficou com o RAG e o gpt-oss-20b (decisões 16 e 18); trocar o gerador exigiria refazer as 3 execuções e dividir a cota da Groq com a demo. Movida para os próximos passos do README.
- [x] 6.3c Rodar a avaliação 3 vezes e reportar o intervalo de cada métrica (o LLM varia entre execuções) (C)
- [x] 6.4 Testes com pytest (C)
- [x] 6.5 Dockerfile (C)
- [x] 6.6 CI com GitHub Actions (C)
- [x] 6.7 Escolher onde publicar a demo e publicar (E + C)
- [x] 6.8 README final e post "Resultado da avaliação e o erro que corrigi" (C + E)
- [x] 6.9 Corrigir os achados de prioridade baixa da revisão de código (`eval/results/revisao_codigo_2026-12-01.md`) (C)
  - Incluir: quebrar as 56 linhas com mais de 100 caracteres e tirar o `ignore = ["E501"]` do pyproject.toml.

## Fase 7 — Fechamento total (a partir de 04/12)
Itens que o README lista como limitação ou próximo passo. Mesma regra: uma etapa por vez.
- [x] 7.1 Conferir a demo depois da refatoração da 6.9 (C)
- [x] 7.2 Revisar os 10 rótulos de calibração do juiz. Feito por C a pedido do E (04/12): conferidos contra o texto do guia, nenhum rótulo mudou; sem revisão humana caso a caso (registrado no README)
- [x] 7.3 Investigar e corrigir a recusa indevida da q09 no RAG ("asma, 14 anos"), validando em perguntas novas de desenvolvimento, nunca nas 30 (C)
- [x] 7.4 Investigar e corrigir a recusa indevida da q12 no agente ("dias de exercício de força"), mesma regra (C)
- [x] 7.5 Rodar de novo as 3 execuções (RAG e agente) e atualizar README e CLAUDE.md só com os números registrados (C)
- [ ] 7.6 Limitações e próximos passos finais no README; o que ficar de fora é registrado como fora do escopo (C + E). Feito por C em 05/12: seção "Próximos passos (fora do escopo desta versão)"; aguarda o ok do E

