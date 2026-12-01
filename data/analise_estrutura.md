# Análise da estrutura do guia principal (etapa 1.1)

Arquivo: `data/guia.pdf` (52 páginas do PDF, 95 mil caracteres de texto). Análise feita em 25/11/2026.

## O que o PDF tem
- O texto é extraível sem OCR (pypdf e pdftotext funcionam). Só a página 52 está em branco.
- **Não há tabelas reais.** As recomendações por faixa etária são texto corrido e listas com marcadores, sob títulos em MAIÚSCULAS.
- Há um quadro visual de intensidades (leve, moderada, vigorosa) na página 9; o texto dele é extraído normalmente.
- Páginas 1 a 5 são capas, ficha catalográfica (ISBN, créditos) e sumário. Não têm conteúdo de recomendação.

## Capítulos (páginas do PDF)
| Cap. | Tema | Páginas do PDF |
|---|---|---|
| Apresentação | Introdução | 6-7 |
| 1 | Entendendo a atividade física | 8-11 |
| 2 | Crianças até 5 anos | 12-16 |
| 3 | Crianças e jovens de 6 a 17 anos | 17-23 |
| 4 | Adultos | 24-28 |
| 5 | Idosos | 29-34 |
| 6 | Educação física escolar | 35-38 |
| 7 | Gestantes e pós-parto | 39-44 |
| 8 | Pessoas com deficiência | 45-51 |

## Numeração de páginas
A página impressa é a do PDF menos 1 (o Capítulo 2 começa na página impressa 11 e na página 12 do PDF). Isso vale do Capítulo 1 em diante, conforme o sumário. É preciso decidir qual numeração citar (ver proposta).

## Problemas encontrados
1. **Ruído em toda página:** cabeçalhos alternados ("Ministério da Saúde" e "Guia de Atividade Física para a População Brasileira"), o número da página impressa solto no meio do texto e a etiqueta "CAPÍTULO" com o número do capítulo.
2. **Seções atravessam páginas.** Exemplo: a lista "Quanto tempo de atividade física as crianças devem fazer?" começa no fim da página 12 e continua na 13. Um chunk por página cortaria essa lista no meio.
3. **Conteúdo repetido entre capítulos.** Frases como "Cada minuto conta!" e "Você pode dividir a sua prática em pequenos blocos" aparecem em vários capítulos. O Capítulo 8 (página 46) repete em um bloco as recomendações por faixa etária dos Capítulos 2 a 5. Sem o contexto do capítulo, a recuperação pode trazer o trecho errado.
4. **Trechos com condições de saúde** (página 44, gestantes: condições em que se deve ou não fazer exercício). O próprio guia manda procurar profissional de saúde. Perguntas pessoais sobre isso devem cair no guardrail de conduta clínica, mesmo havendo texto no documento.

## Proposta de chunking (para aprovação na etapa 1.3)
1. **Indexar as páginas 6 a 51.** Excluir as páginas 1 a 5 e a 52.
2. **Limpar o ruído** (cabeçalhos, números de página soltos, etiqueta de capítulo) antes de dividir.
3. **Dividir por seção**, usando os títulos em MAIÚSCULAS. Seções longas (acima de uns 1.200 caracteres) são divididas por parágrafo ou item de lista, com pequena sobreposição.
4. **Cada chunk guarda:** capítulo, título da seção, página inicial e página final, e começa com o capítulo e a seção no texto embutido. Assim "150 minutos por semana" para adultos não se confunde com o mesmo trecho do Capítulo 8.
5. **Citação:** mostrar o intervalo de páginas do chunk (por exemplo, "páginas 12-13"). Proposta: citar a página do PDF, que é a que o leitor vê no visualizador, e registrar no README que a página impressa é a do PDF menos 1.
6. **Tamanho esperado do índice:** entre 50 e 80 chunks. É um corpus pequeno, então começar com top-k de 3 a 4.

## Impacto no código
O modelo `Chunk` hoje tem uma só `page`. Para cumprir o item 4, ele passa a ter `chapter`, `section`, `page_start` e `page_end`, e `Citation` passa a aceitar intervalo.

## Resultado da implementação (etapa 2.2, 25/11/2026)
- **Leitor de PDF:** trocado de pypdf para pdfplumber. O pypdf segue a ordem do arquivo e colocou a lista de tempo das crianças (página 13) sob o título errado; o pdfplumber lê na ordem visual da página. Os modos de layout do pypdf corrigiam a ordem, mas colavam palavras em 14 pontos do texto.
- **Ruído removido por recorte da página:** faixa do topo de 24 pontos (cabeçalho e etiqueta "CAPÍTULO") e faixa de 47 pontos no rodapé (número da página). O número do capítulo no canto sai pela regra de linhas só com dígitos.
- **Chunker por seção:** 132 chunks nas páginas 6 a 51 (limite de 1.000 caracteres; mediana de 799; nenhum acima do limite). 30 chunks atravessam páginas.
- **Lista das crianças:** um único chunk, Capítulo 2, páginas 12-13, com as três faixas de idade.
- **Mesma lista no Capítulo 8:** fica em outro chunk (página 46) e o texto indexado traz o capítulo, então as duas cópias são distinguíveis.
- A estimativa inicial de 50 a 80 chunks estava baixa; com limite de 1.000 caracteres saíram 132.
