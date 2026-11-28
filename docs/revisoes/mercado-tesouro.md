# Revisão de mercado de capitais, Tesouro Prefixado e derivativos

**Responsável:** agente de revisão de fontes InvestIQ  
**Data da revisão:** 27/11/2026  
**Escopo:** somente os três PDFs designados, mais a localização e verificação da edição oficial de derivativos de 2025.  
**Critério:** páginas listadas como aprovadas foram lidas integralmente no texto extraído com `pypdf` em modo layout. Páginas sem aprovação ficam fora da ativação; o motivo abaixo descreve a exclusão editorial ou a pendência, não afirma que todo o conteúdo seja incorreto. Os números são páginas físicas do PDF, começando em 1.

## Resultado para ativação futura

Proposta de páginas para revisão de ativação após resolver a licença: `mercado-capitais/cvm-mercado-valores-mobiliarios-2024.pdf`, páginas **28 e 32**; `tesouro/tesouro-direto-calculo-prefixado.pdf`, páginas **1 e 2**. São trechos conceituais e matemáticos, mas os exemplos numéricos do Tesouro são históricos. Não ativar regras, taxas ou preços a partir deles.

**Ativação agora: nenhuma das fontes deste relatório.** Os livros da CVM trazem licença BY-NC-ND 3.0 Brasil, que limita os usos permitidos. O PDF do Tesouro não declara licença aberta no próprio arquivo. Os PDFs originais foram mantidos intactos. O PDF oficial de derivativos de 2025 foi localizado e transferido para `data/documents/derivativos/`, mas não foi submetido a revisão página a página e tem uma anomalia de extração na página 162; não ativar até revisar a extração.

## 1. Mercado de Valores Mobiliários Brasileiro, 5ª edição (2024)

- **Arquivo exato:** `data/documents/mercado-capitais/cvm-mercado-valores-mobiliarios-2024.pdf`
- **Identificação:** Comissão de Valores Mobiliários, *Mercado de Valores Mobiliários Brasileiro*, 5ª edição, 2024; 412 páginas no PDF. O metadado registra criação em 10/12/2024.
- **SHA-256:** `08fabf17cab65da43dbabf1bfab1d2a5f4df99611f8417dd58e386f66aff8993`
- **URL oficial:** [PDF oficial da CVM](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/livros-cvm/cvm-livro_top_valores_mobiliarios_br_5ed.pdf/@@download/file) · [página do livro](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/livros-cvm/)
- **Licença impressa no PDF:** Creative Commons Atribuição–Uso não comercial–Vedada a criação de obras derivadas 3.0 Brasil (BY-NC-ND). A descrição da licença aparece nas páginas PDF 5–8. A licença permite compartilhar cópias com atribuição e sem uso comercial, mas proíbe transformar ou criar obras baseadas na publicação. Não presumir que o RAG esteja coberto.

### Páginas aprovadas para ativação futura

| Página PDF | Conteúdo integralmente conferido | Decisão e ressalvas |
| --- | --- | --- |
| 28 | Define agentes superavitários e deficitários, intermediação financeira e Sistema Financeiro. Texto corrido, sem tabela ou figura necessária para interpretar o conceito. | **Aprovada para proposta futura.** Conceitual; não usar como fonte de regra vigente. |
| 32 | Diferencia mercado de crédito e mercado de capitais pela natureza da intermediação e explica a prestação de serviços na colocação de valores mobiliários. | **Aprovada para proposta futura.** Conceitual; a página seguinte tem diagramas não aproveitados, portanto usar apenas as afirmações completas desta página. |

### Páginas excluídas

| Páginas PDF (1-based) | Motivo da exclusão da ativação |
| --- | --- |
| 1–27 | Capas, páginas em branco, créditos, introdução, sumário, divisória e páginas com figuras/continuação que não oferecem unidade textual autônoma para o recorte escolhido. |
| 29–31 | Continuação ilustrada e descrições operacionais de mercados monetário, cambial e de crédito; a figura da página 29 não está integralmente representada na extração. Não selecionar para esta ativação conceitual. |
| 33–66 | Diagramas sem extração íntegra, história institucional, competências, crimes e estruturas do SFN que exigem cotejo jurídico e/ou atualização. Não selecionadas. |
| 67 | Divisória de capítulo. |
| 68–126 | Definições legais e descrições de ações, títulos e categorias de investimento/fundos. Não aprovar sem cotejo com a legislação e regulamentação vigentes, sobretudo as regras específicas de produtos. |
| 127–134 | Gestão de liquidez, custos, taxas e tributação de fundos: regras sensíveis e sujeitas a mudanças. |
| 135–168 | Direitos de acionistas, divulgação, assembleias e administração societária: conteúdo jurídico que requer validação atualizada. |
| 169–198 | Governança, marcos e referenciais: conteúdo não selecionado para o recorte atual; não revisado para ativação. |
| 199–226 | Relações com investidores, comunicação e procedimentos institucionais; fora do recorte educacional priorizado nesta revisão. |
| 227–252 | Ofertas públicas, prospectos, OPA e direitos associados: regras e procedimentos sujeitos a atualização. |
| 253–286 | Funcionamento da B3, segmentos de listagem, negociação, liquidação e índices: procedimentos e informações operacionais que podem mudar. |
| 287–310 | Participantes, ordens, custos, empréstimo e ressarcimento: regras e detalhes operacionais não validados para uso atual. |
| 311–348 | Capítulo de derivativos. A leitura amostral das páginas 313–319, 322–323 e 348 mostrou riscos de interpretação, tabelas/figuras e afirmações operacionais absolutas ou dependentes do mercado. Nenhuma página deste capítulo foi aprovada. |
| 349 | Divisória de capítulo. |
| 350–378 | Métodos de análise de investimento e análise técnica, fora do escopo de respostas sem previsão de preços ou recomendação individual; inclui descrições de técnicas que poderiam ser interpretadas como prescrição. |
| 379 | Divisória de capítulo. |
| 380–405 | Planejamento financeiro individual, suitability e formulação de estratégias; material prescritivo individual fora do escopo do produto. |
| 406–411 | Referências bibliográficas, sem conteúdo didático autônomo a indexar. |
| 412 | Contracapa/aviso de venda. |

### Amostras verificáveis

- PDF p. 28: “conjunto de instituições e instrumentos que viabilizam o fluxo financeiro entre os poupadores e os tomadores de recursos na economia” — definição geral, sem regra de produto.
- PDF p. 32: descreve o mercado de crédito como captação e empréstimo pelas instituições e o mercado de capitais como financiamento direto aos emissores, com instituições prestando serviços.
- PDF p. 33: a extração organiza legendas de “Figura 3 – Mercado de Crédito” e “Figura 4 – Mercado de Capitais”, mas não fornece diagramas íntegros; por isso não ativada.
- PDF p. 323: exemplo diz que derivativos financeiros podem ser usados para investimento e os caracteriza como ativos de risco; a discussão não neutraliza as especificações históricas do capítulo. Mantida fora da lista aprovada.

## 2. Cálculo da Rentabilidade dos Títulos Públicos — Tesouro Prefixado (LTN)

- **Arquivo exato:** `data/documents/tesouro/tesouro-direto-calculo-prefixado.pdf`
- **Identificação/edição:** documento técnico do Tesouro Direto, sem número de edição visível; metadado de criação em 17/02/2023. Seis páginas. O exemplo usa o título “Tesouro Prefixado 2015” e preços de 2012–2013.
- **SHA-256:** `b97b08c9c795c4da6cf91498834846550648146b722c63d5e499f86550d028c6`
- **URL oficial do documento correspondente:** [Tesouro Prefixado — cálculo da rentabilidade](https://www.tesourodireto.com.br/documents/d/guest/tesouro_prefixado) · [regras e regulamento atuais](https://www.tesourodireto.com.br/sobre-o-tesouro/regras-e-regulamento)
- **Licença:** o arquivo não declara licença aberta no próprio PDF; não presumir autorização para redistribuição ou criação de obra derivada. O relatório cita amostras curtas e mantém o original sem alterações.

### Páginas aprovadas para ativação futura

| Página PDF | Conteúdo integralmente conferido | Decisão e ressalvas |
| --- | --- | --- |
| 1 | Explica o fluxo de pagamento único no vencimento e que o exemplo é um título já vencido (“2015”), com compra em 2012. | **Aprovada para proposta futura**, somente como conceito histórico e junto à página 2. Não reutilizar datas, preço ou taxa como atuais. |
| 2 | Demonstra retorno bruto por preço de venda/preço de compra e equivalência anual pela base de 252 dias úteis, no caso histórico de carregamento até o vencimento. | **Aprovada para proposta futura**, como fórmula didática. A aplicação numérica é histórica; qualquer cálculo InvestIQ deve ser determinístico e usar datas e preços da fonte atual. |

### Páginas excluídas

| Páginas PDF (1-based) | Motivo da exclusão da ativação |
| --- | --- |
| 3–4 | Exemplo de venda antecipada com datas de 2012–2013 inconsistente com o período informado. O PDF calcula retorno de 19,18% e anualiza como se o investidor tivesse permanecido 420 dias úteis, embora a compra tenha sido liquidada em 04/01/2012 e a venda em 08/05/2013. Os 420 dias correspondem plausivelmente ao prazo remanescente até o vencimento em 01/01/2015, não ao período detido. Não corrigir por inferência nem indexar o exemplo. |
| 5–6 | Interface, nomenclatura institucional, horário, limite mínimo, taxas e procedimentos históricos; não usar como regras atuais. |

### Amostras verificáveis e checagem do exemplo

- PDF p. 1: “Data da compra: 03/01/2012 (liquidação em 04/01/2012)”; p. 3: “Data da Venda: 07/05/2013 (liquidação em 08/05/2013)”.
- PDF p. 4 usa “420 dias úteis” como período mantido para anualizar o retorno. Entre 04/01/2012 e 08/05/2013 há 350 dias de semana (antes de descontar feriados brasileiros), logo 420 não pode ser o prazo detido. As datas indicam que a venda ocorreu antes do vencimento em 01/01/2015; a contagem de 420 é compatível com prazo restante, não com a duração da posição.
- O [Tesouro Direto informa que a venda antecipada ocorre a preço de mercado](https://www.tesourodireto.com.br/sobre-o-tesouro/regras-e-regulamento) e que preços e condições podem variar. O [Tesouro Nacional descreve o padrão DU/252 para apreçamento de títulos](https://www.gov.br/tesouronacional/pt-br/divida-publica-federal/mercado-interno/mercado-secundario). Essas fontes apoiam a fórmula conceitual, mas não validam o erro de período do exemplo.

## 3. Arquivo cadastrado como derivativos-2025 — na realidade, edição de 2015

- **Arquivo original preservado:** `data/documents/derivativos/cvm-mercado-derivativos-2025.pdf`
- **Identificação exata:** *Mercado de Derivativos no Brasil: Conceitos, Produtos e Operações*, BM&FBOVESPA/CVM, 1ª edição, janeiro de 2015, 118 páginas. A capa e a ficha catalográfica dizem “1ª edição”/“2015” e a última atualização é janeiro de 2015. Metadado PDF: criação em 23/02/2015.
- **SHA-256:** `703869d2bdfc7a4928d9dd800fcf0a9fed8cc1f27c334ced27f9319715fb9636`
- **URL que constava no inventário:** [Livro TOP Derivativos no Portal do Investidor](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/livros-cvm/livro-topderivativos.pdf/@@download/file). O conteúdo baixado nesta revisão é a edição de 2015, não a de 2025.
- **Licença impressa nas páginas PDF 5–7:** Creative Commons BY-NC-ND 3.0 Brasil; observar as mesmas restrições de uso derivado indicadas acima.

### Páginas excluídas

| Páginas PDF (1-based) | Motivo da exclusão da ativação |
| --- | --- |
| 1 | Capa/aviso de venda, sem conteúdo. |
| 2–7 | Capa, identificação, créditos, licença e avisos editoriais. |
| 8–113 | Texto da edição de 2015 com referências à BM&FBOVESPA, contratos, normas, procedimentos e especificações de produto daquele período. O texto contém conceitos úteis, mas o livro foi substituído pela 2ª edição de 2025; não selecionar páginas isoladas desta edição como fonte atual. Nas páginas 109–113, a leitura confirmou que há especificações históricas e exercícios de mercado; também há conteúdo de risco que merece reavaliação na nova edição. |
| 114 | Página sem texto extraível. |
| 115 | Divisória “Comentários finais”. |
| 116–117 | Considerações finais e referências antigas, sem conteúdo atual para ativar. |
| 118 | Contracapa/aviso de venda. |

### Amostras verificáveis

- PDF p. 3: “1ª edição”, Rio de Janeiro, BM&FBOVESPA–CVM, 2015; p. 4: “Data da última atualização: Janeiro/2015”.
- PDF p. 317 compara balcão e bolsa e imprime tabela sobre liquidação, garantias, risco e liquidez baseada em fonte histórica da BM&F. A tabela não foi considerada regra atual.
- PDF p. 313 afirma que o arbitrador “praticamente não assume riscos”; formulação absoluta e inadequada para uma explicação geral de risco. Página excluída.

## 4. Edição oficial verdadeira de 2025 localizada e salva

- **Novo arquivo, sem substituir o original:** `data/documents/derivativos/cvm-top-mercado-derivativos-2ed-2025.pdf`
- **Fonte oficial de download:** [2ª edição do Livro TOP Mercado de Derivativos, CVM/B3](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/livros-cvm/top-mercado-de-derivativos-no-brasil-conceitos-produtos-e-operacoes.pdf/@@display-file/file). A [notícia da CVM de 31/12/2025](https://www.gov.br/cvm/pt-br/assuntos/noticias/2025/cvm-lanca-2a-edicao-do-livro-top-mercado-de-derivativos-no-brasil-conceitos-produtos-e-operacoes) confirma a 2ª edição e as atualizações regulatórias/operacionais.
- **Identificação verificada no próprio PDF:** 2ª edição, dezembro de 2025, CVM/B3; ficha bibliográfica declara 161 páginas impressas. O arquivo tem 162 páginas físicas (capa e folha em branco iniciais incluídas).
- **SHA-256 do arquivo salvo:** `b80194b064be6514d33a799aaa859abf0581b8251708496bbd2e78494a8054f7`
- **Licença impressa:** BY-NC-ND 3.0 Brasil, página PDF 5–7.
- **Estado da revisão de páginas:** nenhuma página aprovada para ativação. Páginas 1–8 foram conferidas como capa, folha em branco e expediente/licença/avisos; páginas 9–161 não foram revisadas página a página e ficam excluídas até revisão. A extração da página física 162 contém texto de “Governança Corporativa” que aparenta não pertencer à obra de derivativos; não tratar esse resultado como conteúdo válido sem inspeção da renderização e da estrutura do PDF.
- **Como usar:** os arquivos originais de 2015 e de 2025 estão preservados no corpus. O manifesto de páginas aprovadas mantém a edição de 2025 fora da ingestão até a revisão de páginas, da anomalia de extração e das condições de uso aplicáveis. Não confundir a edição de 2015 com a de 2025 por causa do nome do arquivo antigo.

## Fontes oficiais para as decisões

- [CVM — coleção Livros CVM](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/livros-cvm/): identifica a 5ª edição do livro de valores mobiliários como 2024 e a 2ª edição do livro de derivativos como 2025.
- [CVM — notícia de lançamento da 2ª edição de derivativos](https://www.gov.br/cvm/pt-br/assuntos/noticias/2025/cvm-lanca-2a-edicao-do-livro-top-mercado-de-derivativos-no-brasil-conceitos-produtos-e-operacoes): data, edição, parceria CVM/B3 e resumo das atualizações em relação à primeira edição de 2015.
- [Tesouro Direto — regras e regulamento](https://www.tesourodireto.com.br/sobre-o-tesouro/regras-e-regulamento): venda antecipada a preço de mercado e condições atuais de operação.
- [Tesouro Nacional — mercado secundário](https://www.gov.br/tesouronacional/pt-br/divida-publica-federal/mercado-interno/mercado-secundario): formação de preços e padrão de contagem de dias úteis DU/252.
- [Creative Commons BY-NC-ND 3.0 Brasil — texto da licença](https://creativecommons.org/licenses/by-nc-nd/3.0/br/legalcode): limites de compartilhamento, uso não comercial e proibição de obras derivadas.
