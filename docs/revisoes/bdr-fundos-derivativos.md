# Revisão de páginas — cadernos CVM de BDR, fundos e derivativos

**Data da revisão:** 27/11/2026  
**Escopo:** somente as três fontes identificadas abaixo. Toda página é indicada pela posição física do PDF, contada a partir de 1.  
**Conclusão operacional:** proponho para ativação futura BDR p. 9–10, 13, 20, 29–30, 34–35 e 39–43; fundos p. 12, 30, 42–43 e 51; derivativos p. 8, 16, 20, 25–29, 62 e 74. Nenhuma ativação foi feita.

## Método, escopo e limites

Extraí o texto de todas as páginas dos três PDFs com `pypdf` em modo de layout, conferi a paginação e o tamanho do texto, procurei caracteres de substituição, e revisei visualmente as páginas propostas para aprovação. Comparei cada trecho conceitual com fontes oficiais atuais quando há regra aplicável. As páginas aprovadas têm texto completo e legível, compatível com a renderização e sem tabela cujo conteúdo necessário esteja ausente da extração. O hash SHA-256 foi calculado sobre os bytes locais originais. Os PDFs foram preservados sem alteração.

Reavaliei a exclusão de exemplos históricos, orientações educacionais gerais e modelos simplificados. A idade da publicação, a presença de um exemplo explicitamente histórico/hipotético ou a simplificação didática, por si sós, não tornam a página inadequada. Aprovei páginas quando o contexto deixa esses limites claros, a aritmética ou a definição foi conferida e o texto não apresenta uma regra antiga como vigente. Excluí páginas ou trechos específicos quando havia regra operacional comprovadamente superada, alegação incorreta, extração incompleta, dependência de termos de um programa específico ou contexto de página necessário que não foi validado. Conceitos recuperáveis em páginas excluídas são indicados separadamente.

A proposta diz respeito somente à curadoria interna para eventual ativação. Não constitui validação geral dos cadernos, atualização do texto-fonte ou aconselhamento de investimento. Orientações genéricas de educação financeira não são aconselhamento individual apenas por sugerirem perguntas de diligência; recomendações personalizadas, construção de carteira e instruções de negociação permanecem fora do produto.

## Identificação das fontes e licença

| Arquivo exato no corpus | Identificação/edição | Páginas PDF | SHA-256 | Fonte oficial e licença |
|---|---|---:|---|---|
| `data/documents/acoes/cvm-caderno-bdr.pdf` | CVM, *Caderno CVM nº 14 — BDR: Brazilian Depositary Receipts*, 1ª edição, 2020 | 49 | `01e4ab7b1fec9160cc47597979d03e7007eeb15dcd31afb4f9199adeba25b4ca` | [PDF oficial da CVM](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/cadernos/cvm-caderno-14.pdf/@@download/file). Créditos, p. PDF 3: CC BY-NC-ND 3.0 Brasil. |
| `data/documents/fundos/cvm-caderno-fundos-investimento.pdf` | CVM, *Cadernos CVM 3 — Fundos de Investimento*, 3ª edição, dezembro de 2016 | 57 | `3424b80a5b885725654fda6f62bbc85af938121c0482b9ff2eb3a58f1d7d7358` | [PDF oficial da CVM](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/cadernos/cvm-caderno-03-3ed.pdf/@@download/file). Créditos, p. PDF 3: CC BY-NC-ND 3.0 Brasil. |
| `data/documents/derivativos/cvm-caderno-derivativos.pdf` | CVM, *Caderno 9 — Mercados de Derivativos*, agosto de 2007 | 80 | `0532df892bda18849c777362728cededb5a4c89790d7bbcd56abefa7735c2c7b` | [PDF oficial da CVM](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/cadernos/cvm-caderno-9.pdf/@@download/file). Não localizei declaração de licença no texto extraído; acesso público não foi tratado como autorização ampla para criar ou redistribuir obra derivada. |

**Correção sobre o acervo legado:** a [lista oficial de publicações legadas da CVM](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/legado) relaciona *Fundos de Investimento* (2016) e *Mercados de Derivativos* (2007), mas não relaciona o Caderno CVM nº 14 de BDR (2020). Portanto, não é correto afirmar que as três obras constam desse acervo. A própria página de legado alerta que publicações podem estar desatualizadas em relação ao quadro regulatório e à estrutura de mercado. A Resolução CVM 182/2023 é posterior ao caderno BDR; suas páginas aprovadas foram conferidas contra a norma e a orientação atual da CVM.

## Páginas aprovadas para eventual ativação

| Fonte | Páginas PDF aprovadas | Uso conceitual e limites | Verificação |
|---|---|---|---|
| BDR, edição 2020 | **9–10** | p. 9 explica lastro/custódia e dá proporção de 4 BDRs para 1 ação da 3M como exemplo daquele programa na época do lançamento; a proporção é histórica, nunca uma relação geral ou atual. p. 10 traz definições de custodiante e depositária. | Extração e render legíveis. Definições de p. 10 conferidas com Res. CVM 182, art. 2º, V–VI. O caráter de exemplo histórico da proporção está explícito no contexto da página. |
| BDR, edição 2020 | **13** | Panorama educativo dos níveis e modalidades de programa; usar somente conceitos compatíveis com os níveis e condições atuais. | Texto e render íntegros; conferido com Res. CVM 182, especialmente arts. 5º, 7º–8º e 17. Não indexar páginas vizinhas de requisitos antigos. |
| BDR, edição 2020 | **20** | Conceito de programa não patrocinado nível I e informação ao mercado. | Texto e render íntegros; conferido com Res. CVM 182, arts. 5º, 7º–8º. Não estender a aprovação aos códigos/tickers da p. 21. |
| BDR, edição 2020 | **29–30** | Negociação por intermediário e registro escritural/central depositária em nível introdutório. Prazos e custos concretos devem ser obtidos em fonte atual. | Texto e render íntegros; conceitos conferidos com a [orientação atual da CVM para BDR](https://www.gov.br/investidor/pt-br/investir/tipos-de-investimentos/brazilian-depositary-receipts-bdrs), que descreve intermediário, negociação e custódia. |
| BDR, edição 2020 | **34–35** | Perguntas gerais de adequação/conhecimento como educação financeira; não são ordem para comprar/vender, nem substituem avaliação individual pelo intermediário. | Texto e render íntegros. Conferido com Res. CVM 30 (dever de suitability na recomendação) e Res. CVM 182, art. 14. A orientação genérica não foi excluída apenas por convidar o leitor a considerar seu perfil. |
| BDR, edição 2020 | **39–43** | Riscos de mercado, crédito, liquidez, câmbio e informação; p. 41–42 contêm exemplo hipotético de câmbio; p. 43 descreve diferenças de informação/contabilidade de emissores estrangeiros. Exemplos e cotações não são atuais; afirmação sobre lei do país de origem não significa que o programa de BDR esteja fora da regulação brasileira. | Texto e render íntegros. Na amostra cambial, US$ 10 × R$ 5 = R$ 50; US$ 11 × R$ 5 = R$ 55; US$ 11 × R$ 4 = R$ 44. Risco cambial e diferenças informacionais conferidos na orientação atual da CVM; programas seguem sujeitos às regras brasileiras pertinentes. |
| Fundos, edição 2016 | **12** | Fundos reúnem recursos e podem permitir acesso coletivo a ativos e condições de custo; a página diz “pode”, sem garantia de vantagem ou retorno. A ausência de cobertura do FGC para cotas de fundos continua válida. | Render e texto íntegros. Afirmação sobre FGC confirmada pela [CVM](https://www.gov.br/investidor/pt-br/investir/tipos-de-investimentos/fundos-de-investimentos) e pelo [Banco Central](https://www.bcb.gov.br/meubc/faqs/s/fundos-garantidores-de-credito). Benefícios são possibilidades, não promessas. |
| Fundos, edição 2016 | **30** | Lembrete educacional genérico de que fundos estão sujeitos à tributação e que o investidor deve considerar efeitos tributários; não extrair alíquotas ou prazos desta página. | Render e texto íntegros; a página não apresenta uma tabela de alíquotas ou prazo operacional a validar. Regras fiscais concretas devem vir de fonte oficial vigente, como Receita Federal. |
| Fundos, edição 2016 | **42–43** | Perguntas gerais de diligência sobre fundo, prestadores, regulamento, riscos, objetivos e compatibilidade; são material educativo para formar perguntas, não recomendação individual nem critério automático de investimento. | Texto e render íntegros. p. 42 começa como continuação, mas a frase e o checklist permanecem inteligíveis na página. Orientação de suitability individual deve seguir Res. CVM 30 e regras aplicáveis; o caráter geral do checklist não basta para excluí-lo. |
| Fundos, edição 2016 | **51** | Descrição institucional da CVM e de sua função pública. | Texto e render íntegros; conferido com [“Sobre a CVM”](https://www.gov.br/cvm/pt-br/acesso-a-informacao-cvm/institucional/sobre-a-cvm) e relatório institucional atual da autarquia. |
| Derivativos, edição 2007 | **8** | Definição geral de derivativo e introdução didática a termo, futuro e opções. | Texto extraído e render legíveis, sem tabela. Usar como definição introdutória, não para regras de negociação, garantias ou infraestrutura atual. |
| Derivativos, edição 2007 | **16** | Exemplos de hedge de commodities explicitamente históricos/hipotéticos demonstram como o preço futuro pode compensar uma variação do preço à vista; não são estratégia recomendada nem condição atual. | Texto e tabela conferidos visualmente; operações aritméticas conferidas. No exemplo de compra futura a R$ 55, combinações de preço à vista/resultado futuro mantêm custo total de R$ 55. A própria página ressalva custos de transação. |
| Derivativos, edição 2007 | **20** | Exemplo didático de proteção com opção de venda, strike US$ 140 e prêmio US$ 5 por saca, explicitamente ilustrativo. Ensina que o prêmio reduz o resultado líquido; não é recomendação nem cotação. | Texto e render íntegros; conferência: 1.000 sacas a US$ 130, exercendo, geram US$ 140 mil menos US$ 5 mil de prêmio = US$ 135 mil; a US$ 160, sem exercício, US$ 160 mil menos US$ 5 mil = US$ 155 mil. Custos adicionais não incluídos. |
| Derivativos, edição 2007 | **25–29** | Modelos teóricos simplificados de custo de carregamento, convergência entre futuro e à vista, base e mercado invertido. São ferramentas conceituais, não lei universal, preço observado, previsão, nem regra operacional. Referências a BM&F são contexto histórico. | Texto e diagramas renderizados e coerentes. A simplificação é identificada e útil para explicar relações teóricas. Não se aprovou a p. 30: valores sazonais aparecem em gráfico/figura sem extração textual íntegra. |
| Derivativos, edição 2007 | **62** | Conceito de alavancagem e relação entre exposição e capital empregado; não usar exemplo ou afirmação quantitativa como regra geral. | Texto e render legíveis; o conceito foi separado de números antigos e da página seguinte, que contém exemplo com erro aritmético. |
| Derivativos, edição 2007 | **74** | Verbetes conceituais de ajuste diário, alavancagem, arbitragem, ativo e ativo-objeto. | Render e extração legíveis; verbetes desta página não dependem de definição específica de plataforma ou participante extinto. Não validar verbetes das páginas adjacentes. |

**Lista consolidada de páginas aprovadas para ativação futura:** BDR `9–10, 13, 20, 29–30, 34–35, 39–43`; fundos `12, 30, 42–43, 51`; derivativos `8, 16, 20, 25–29, 62, 74`. A proposta é por página inteira, conforme a granularidade de ingestão descrita no projeto; antes de ativar, observar as ressalvas desta revisão e a licença.

## Páginas excluídas e motivos

As listas seguintes são exaustivas: as páginas aprovadas são as únicas exceções. Intervalos são inclusivos e referem-se à página física do PDF.

### `acoes/cvm-caderno-bdr.pdf` — excluídas

| Páginas PDF | Motivo específico |
|---|---|
| 1, 5, 49 | Capa/folha sem conteúdo ou contracapa; menos de 30 caracteres extraíveis. |
| 2–4, 6–8 | Rosto, créditos/licença, sumário e requisitos de elegibilidade/lastro descritos sob contexto regulatório anterior. p. 9 foi aprovada porque seu exemplo é explicitamente histórico e conceitualmente útil. |
| 11–12, 14–19 | Registros, condições de oferta, divulgação, acesso e limiares dependentes de norma; p. 19 é quadro gráfico sem extração integral. |
| 21–28 | Tickers ou requisitos/estrutura de BDR-ETF não revalidados integralmente contra o regime atual; p. 20 foi aprovada somente para o conceito conferido de nível I não patrocinado. |
| 31–33 | Custos, liquidação e prazos operacionais que variam e não foram todos conferidos como vigentes; conceitos gerais de negociação foram aprovados apenas em p. 29–30. |
| 36–38 | Voto, proventos, eventos societários e tarifas dependem dos termos do programa e dos procedimentos atuais; não generalizar como dever uniforme. |
| 44–46 | Cobertura/encerramento de programa, alertas e opções do investidor trazem contexto individual ou procedimentos dependentes de norma e contrato; risco informacional já está coberto em p. 39–43 sem importar esses procedimentos. |
| 47–48 | Endereços, nomes e contatos sujeitos a mudança. |

### `fundos/cvm-caderno-fundos-investimento.pdf` — excluídas

| Páginas PDF | Motivo específico |
|---|---|
| 1–11 | Capa, rosto, créditos, sumário e páginas sobre definição/estrutura, registro, classificação, atribuições e responsabilidades que misturam conceito com o regime anterior. Definição coletiva útil da p. 6 pode ser recuperada em excerto após ajuste à Res. 175; não se exclui o conceito por ser simplificado. |
| 13–29 | Categorias e subclasses, percentuais, limites, enquadramento, taxas, performance e exemplos de cobrança dependentes das regras/regulamentos aplicáveis; os limites históricos não foram revalidados. |
| 31–41 | Documentos obrigatórios, lâminas, prazos, atribuições, cálculo/divulgação de cotas, aplicação/resgate e procedimentos normativos antigos. Conceito de cota/resultado pode ser aproveitado em fonte atual ou excerto revisado, não com a página operacional completa. |
| 44–50 | Frequências e prazos de divulgação, fatos relevantes, assembleias, convocação, votação e quóruns descritos segundo regras antigas; exigir fonte atual antes de usar qualquer prazo ou procedimento. |
| 52–57 | Canais, ferramentas, contatos e contracapa sujeitos a mudança ou sem conteúdo conceitual. p. 51, descrição institucional geral, foi aprovada após conferência atual. |

### `derivativos/cvm-caderno-derivativos.pdf` — excluídas

| Páginas PDF | Motivo específico |
|---|---|
| 1–7 | Sumário, apresentação, história e estrutura de BM&F, serviços e mercados de 2007; contexto institucional/operacional não vigente. |
| 9–15 | Mecânica, participantes, garantias, margem e estratégias associadas ao antigo mercado; p. 14–15 contêm explicações gerais de hedge que podem ser recuperadas em excerto, mas as páginas completas vinculam o conceito a procedimentos e exemplos antigos. |
| 17–19 | Ajustes, preço de exercício, garantias e mecânica operacional de 2007, dependentes de contrato e regras atuais. |
| 21–24 | Exemplos de posição/estoque, day trade e spreads com referências antigas e linguagem de operação; não são orientação de estratégia atual. |
| 30 | Dados/curvas sazonais apresentados em gráfico sem extração íntegra dos valores; texto resumido ao redor não permite verificar os dados que compõem a página. |
| 31–39 | Intermediação, liquidação, clearing, margem, salvaguardas e limites de BM&F/Cetip/CBLC no arranjo de 2007. |
| 40–47 | Especificações e listas de contratos/mercadorias com dados datados; tabelas das p. 44–46 não têm extração íntegra (p. 45 tem menos de 30 caracteres e somente número de página) e a fonte é datada de 30/01/2007. |
| 48–54 | Cadastro, WTr, tipos de ordem, custos e procedimentos da antiga infraestrutura; p. 53 também tem quadro sem extração integral. |
| 55–56 | Exemplo de hedge cambial de pessoa física com valores, margem e abordagem prescritiva para operação; cifras e procedimento desatualizados. O fato de ser educativo não corrige regras operacionais antigas. |
| 57–61 | Riscos pertinentes, mas misturados a mecanismos de margem/limite antigos e fórmulas/exemplos históricos; material gráfico e operacional não permite aprovar cada página inteira. O risco pode ser explicado com fonte atual. |
| 63 | Exemplo de alavancagem com resultado aritmeticamente incorreto: 500 mil opções com valor intrínseco de US$ 0,05 equivalem a US$ 25 mil brutos; contra prêmio pago de US$ 100 mil, o resultado é perda líquida de US$ 75 mil, não retorno positivo de 25%. |
| 64–65 | Reclamação, Fundo de Garantia, prazos, endereços e procedimentos de 2007. |
| 66–73 | Resumo repete dados, rankings e estruturas de mercado antigas; p. 71–73 contêm séries até 2006 sem utilidade para condições atuais. |
| 75–79 | Glossário mistura conceitos com sistemas, participantes, procedimentos e definições da BM&F antiga; p. 74 foi aprovada apenas por seus verbetes conceituais verificados. |
| 80 | Página em branco; zero texto extraível. |

## Conceitos úteis em páginas excluídas

- **Fundos, p. 6:** a noção de comunhão de recursos para investimento coletivo pode ser aproveitada. A formulação vigente deve refletir a definição do art. 4º da Res. CVM 175 (condomínio de natureza especial) e a organização atual; não carregar a afirmação de autorização prévia em sua forma antiga. A própria norma prevê registro concedido automaticamente mediante envio das informações, art. 8º.
- **Fundos, p. 8 e 36:** relação entre ativos, valor da cota e resultado do cotista é conceito recuperável, mas separar das descrições antigas de atribuições, assembleias e procedimentos. Conferir redação contra a Res. 175 consolidada antes de criar excerto.
- **Derivativos, p. 14–15 e 57–61:** hedge e riscos de mercado/liquidez/crédito são temas educacionais válidos. Recuperar conceitos por fonte atual ou excerto revisado, sem mecanismos antigos de margem, fórmulas não validadas ou instrução de operação.

## Amostras e fontes de conferência

1. **BDR p. 9–10:** p. 9 identifica a relação 4:1 como exemplo de um programa específico no lançamento; o relatório mantém esse caráter temporal. p. 10 define custodiante e depositária, compatível com art. 2º, V–VI, da [Resolução CVM 182/2023](https://conteudo.cvm.gov.br/legislacao/resolucoes/resol182.html).
2. **BDR p. 34–35:** o checklist geral pode ensinar o investidor a refletir sem fazer uma indicação individual. A [Resolução CVM 30](https://conteudo.cvm.gov.br/legislacao/resolucoes/resol030.html) disciplina suitability em recomendações individualizadas; a Res. 182 também traz requisitos pertinentes. A aprovação limita-se à educação geral da página.
3. **BDR p. 41–43:** a aritmética do exemplo cambial foi verificada acima. A CVM atualmente alerta para risco cambial, diferenças de informação e contabilidade, liquidez e descontinuidade de programa. A menção do caderno a leis do país de origem descreve aspectos do emissor/lastro e não afasta a regulação brasileira do programa de BDR.
4. **Fundos p. 12:** a ausência de garantia do FGC para cotas de fundos é confirmada pela orientação atual da CVM e pelas perguntas frequentes do Banco Central. “Pode permitir acesso” e “pode haver condições” são benefícios possíveis, não promessas.
5. **Fundos p. 42–43:** exemplos são perguntas de diligência gerais. Não há recomendação de ativo específico; suitability individual e recomendação permanecem sujeitos à norma atual.
6. **Fundos p. 51 e definição p. 6:** a [Res. 175 consolidada](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/resolucoes/anexos/100/resol175consolid_Atualizacao247.pdf) está atualizada até a Res. 247/2026; arts. 4º, 7º e 8º sustentam as ressalvas sobre definição, constituição e registro. A descrição da função institucional da CVM na p. 51 foi cotejada com a página institucional e o relatório de gestão da autarquia.
7. **Derivativos p. 16 e 20:** exemplos explicitamente didáticos/históricos foram mantidos após checagem aritmética, mas não viram preço de mercado, promessa de proteção líquida sem custos, ou recomendação. O prêmio de opção reduz o valor líquido protegido.
8. **Derivativos p. 25–29:** fórmulas/diagramas são modelos teóricos simplificados de relação entre preços, prazo e carregamento. Aprovar a explicação conceitual não torna a aproximação universal nem recomenda operação. A p. 30 fica excluída porque os valores do gráfico não foram integralmente extraídos.
9. **Derivativos p. 62–63:** p. 62 permite explicar alavancagem em termos qualitativos; p. 63 foi rejeitada após conferência do cálculo (perda líquida de US$ 75 mil no exemplo, não ganho de 25%).

Na extração completa, páginas com menos de 30 caracteres foram BDR `1, 5, 49`, fundos `4`, derivativos `45, 80`. Não encontrei `U+FFFD`. A ausência de erro de codificação não demonstra integridade de tabela/figura: BDR p. 19 e derivativos p. 30, 44–46 e 53 foram mantidas excluídas por esse motivo.

## Ressalvas de licença e uso

Os créditos dos PDFs de BDR e fundos indicam CC BY-NC-ND 3.0 Brasil (atribuição, uso não comercial, sem obras derivadas). Os originais foram preservados; este relatório não altera nem republica PDFs. A extração, indexação e exposição de excertos ou respostas transformadas podem suscitar questão de compatibilidade com a condição ND. Antes de ativar o material em um fluxo que exponha texto transformado, confirmar o uso permitido ou obter autorização da CVM. Para o caderno de derivativos, não localizei declaração de licença no próprio arquivo; download público não significa licença ampla. As páginas propostas para ele também dependem de validação de direitos antes de disponibilização externa.

## Fontes oficiais consultadas em 27/11/2026

- [Acervo legado da CVM](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/legado) — lista fundos 2016 e derivativos 2007; não lista o caderno BDR.
- [Resolução CVM 182/2023 — BDR](https://conteudo.cvm.gov.br/legislacao/resolucoes/resol182.html).
- [Resolução CVM 30/2021 — suitability](https://conteudo.cvm.gov.br/legislacao/resolucoes/resol030.html).
- [Resolução CVM 175/2022 — página e alterações](https://conteudo.cvm.gov.br/legislacao/resolucoes/resol175.html) e [texto consolidado até a Res. 247/2026](https://conteudo.cvm.gov.br/export/sites/cvm/legislacao/resolucoes/anexos/100/resol175consolid_Atualizacao247.pdf).
- [Orientação atual da CVM sobre BDR](https://www.gov.br/investidor/pt-br/investir/tipos-de-investimentos/brazilian-depositary-receipts-bdrs).
- [Orientação atual da CVM sobre fundos](https://www.gov.br/investidor/pt-br/investir/tipos-de-investimentos/fundos-de-investimentos) e [FAQ do Banco Central sobre fundos garantidores](https://www.bcb.gov.br/meubc/faqs/s/fundos-garantidores-de-credito).
- [Sobre a CVM](https://www.gov.br/cvm/pt-br/acesso-a-informacao-cvm/institucional/sobre-a-cvm) e [Relatório de Gestão CVM 2025](https://www.gov.br/cvm/pt-br/centrais-de-conteudo/publicacoes/relatorios/relatorio-de-gestao-da-cvm/relatorio-gestao-2025.pdf/%40%40download/file).
- [Anúncio da CVM: atualização da coleção TOP de derivativos](https://www.gov.br/investidor/pt-br/colecao-top-recebe-nova-atualizacao) — referência para buscar material educativo mais atual; não usada para validar regras específicas dos cadernos de 2007.
- PDFs oficiais de origem listados na tabela de identificação.

## Referências por página para o manifesto

As âncoras abaixo remetem às verificações e ressalvas específicas na tabela “Páginas aprovadas para eventual ativação”.

<a id="bdr-page-9"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 9: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-10"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 10: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-13"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 13: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-20"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 20: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-29"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 29: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-30"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 30: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-34"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 34: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-35"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 35: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-39"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 39: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-40"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 40: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-41"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 41: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-42"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 42: ver a linha correspondente na tabela de páginas aprovadas.
<a id="bdr-page-43"></a>
- `acoes/cvm-caderno-bdr.pdf`, página 43: ver a linha correspondente na tabela de páginas aprovadas.
<a id="fundos-page-12"></a>
- `fundos/cvm-caderno-fundos-investimento.pdf`, página 12: ver a linha correspondente na tabela de páginas aprovadas.
<a id="fundos-page-30"></a>
- `fundos/cvm-caderno-fundos-investimento.pdf`, página 30: ver a linha correspondente na tabela de páginas aprovadas.
<a id="fundos-page-42"></a>
- `fundos/cvm-caderno-fundos-investimento.pdf`, página 42: ver a linha correspondente na tabela de páginas aprovadas.
<a id="fundos-page-43"></a>
- `fundos/cvm-caderno-fundos-investimento.pdf`, página 43: ver a linha correspondente na tabela de páginas aprovadas.
<a id="fundos-page-51"></a>
- `fundos/cvm-caderno-fundos-investimento.pdf`, página 51: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-8"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 8: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-16"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 16: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-20"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 20: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-25"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 25: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-26"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 26: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-27"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 27: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-28"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 28: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-29"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 29: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-62"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 62: ver a linha correspondente na tabela de páginas aprovadas.
<a id="derivativos-page-74"></a>
- `derivativos/cvm-caderno-derivativos.pdf`, página 74: ver a linha correspondente na tabela de páginas aprovadas.
