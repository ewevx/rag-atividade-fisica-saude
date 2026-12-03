# Fontes

| Arquivo | Origem | Uso |
|---|---|---|
| `guia.pdf` | https://bvsms.saude.gov.br/bvs/publicacoes/guia_atividade_fisica_populacao_brasileira.pdf | Documento principal, indexado no RAG |
| `guia_material_suplementar.pdf` | https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/guias-e-manuais/2021/guia-de-atividade-fisica-para-a-populacao-brasileira.pdf | Só referência (processo de elaboração e bibliografia); fora do índice na versão 1 |

Baixados em 23/11/2026.

## Licença (conferida em 25/11/2026)

**Guia principal.** A ficha catalográfica (página 4 do PDF) diz que a obra é disponibilizada sob a licença Creative Commons Atribuição – Não Comercial – Compartilhamento pela mesma licença 4.0 Internacional (CC BY-NC-SA 4.0), e que é permitida a reprodução parcial ou total desde que citada a fonte.

Consequências para o projeto:
- **Atribuição:** citar Ministério da Saúde, *Guia de Atividade Física para a População Brasileira*, 2021, com o link, no README e na demo.
- **Uso não comercial:** o portfólio e a demo estão dentro da licença. Usar o conteúdo em produto pago exigiria outra autorização.
- **Compartilhamento pela mesma licença:** trechos, chunks e o índice derivados do Guia, se distribuídos, saem sob a mesma licença. O código do projeto pode ter licença própria.

**Material suplementar.** Nenhuma menção a licença foi encontrada no texto do PDF. Até confirmar, não é redistribuído.

## Decisão (aprovada em 25/11/2026)
Não versionar os PDFs. O repositório guarda este README com os links e um script de download (`scripts/download_data.py`), que confere o SHA-256 de cada arquivo contra a versão usada no projeto:

- `guia.pdf`: `944f5ece2d1a82857f430c5e846ed0cc1798ce18b20218206b9068fa12e1c90e`
- `guia_material_suplementar.pdf`: `e8a9ac2e3e856153a2138ee4f7da6e86851957bdbde3facf9542b4a7587f61d5`

Se o Ministério publicar outra versão, o script para com erro: as páginas citadas e a avaliação precisam ser revistas antes de aceitar o arquivo novo. Os PDFs continuam fora do git (`data/*.pdf` no `.gitignore`).

## Cópia do guia em uma Release (aprovada em 03/12/2026)
O site do Ministério não responde aos servidores do GitHub Actions (e provavelmente a outros servidores de nuvem), o que impedia o build do Docker no CI e na demo. Por isso o `guia.pdf` também fica anexado à Release [`dados-v1`](https://github.com/ewevx/rag-atividade-fisica-saude/releases/tag/dados-v1) deste repositório, como permite a CC BY-NC-SA 4.0 (com atribuição, sem uso comercial e sob a mesma licença).

- O script tenta sempre o link oficial primeiro e só usa a cópia se ele falhar.
- A cópia passa pela mesma conferência de SHA-256: só é aceita se for idêntica à versão usada no projeto.
- O material suplementar não tem licença clara e **não** tem cópia.
- Os PDFs continuam fora do histórico do git.
