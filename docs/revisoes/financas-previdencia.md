# Revisão de fontes: fundamentos e previdência

**Data da revisão:** 27/11/2026  
**Escopo:** curadoria por página dos três PDFs abaixo, para uso educativo no InvestIQ. Os PDFs originais foram mantidos intactos. Página significa página física do arquivo PDF, contada a partir de 1, não a paginação impressa.

## Método e critério de ativação

Li os arquivos locais com `pypdf` 7.1.1, extração `layout`, conferi a numeração e o texto das páginas propostas para seleção e verifiquei exemplos nas fontes oficiais vigentes. A aprovação exige texto extraído legível, conceito útil ao escopo educativo, ausência de recomendação individual e compatibilidade de licença. O pipeline atual armazena texto por página e não tem filtro de trechos por dentro de uma página; por isso, uma página com conteúdo misto ou regra desatualizada foi excluída inteira. A ingestão continua bloqueada para os três PDFs em `backend/scripts/ingest.py`.

## Resultado

O manifesto de ingestão seleciona a página PDF 21 do guia da Susep, com as ressalvas de tributação deste relatório. A página 22, embora conceitualmente aproveitável, contém apenas a continuação de uma lista e não forma um trecho autônomo, então não foi selecionada. Nenhuma página do caderno do BCB está pronta para ativação sem esclarecimento de licença. Nenhuma página do livro da CVM está pronta: além das regras pontuais envelhecidas, a licença da obra é CC BY-NC-ND 3.0 e restringe adaptações e usos comerciais. A publicação gratuita não elimina esses termos.

## 1. Banco Central — Caderno de Educação Financeira

- **Arquivo:** `data/documents/fundamentos/bcb-caderno-educacao-financeira-2026.pdf`
- **Identificação:** *Caderno de Educação Financeira: conteúdo básico*, Departamento de Promoção da Cidadania Financeira, 2ª edição revisada, versão 2026; 98 páginas PDF. A ficha catalográfica local também identifica a edição de 2013 como primeira edição.
- **SHA-256:** `e42aa64c16d7e35ccaba4c73b28f604873e442fa1b093f13cfc2ec056db90cc3`
- **Tamanho:** 8.160.797 bytes.
- **Origem oficial:** [PDF do Banco Central](https://www.bcb.gov.br/content/cidadaniafinanceira/documentos_cidadania/cuidando_do_seu_dinheiro_gestao_de_Financas_Pessoais/caderno_cidadania_financeira.pdf); [biblioteca de cidadania financeira](https://www.bcb.gov.br/cidadaniafinanceira/cidadania_biblioteca).
- **Data da fonte:** edição 2026; metadados do arquivo indicam criação em 03/07/2026. Consultado em 27/11/2026.
- **Licença:** página de créditos traz “© Banco Central do Brasil”, sem licença aberta ou autorização explícita de reutilização no PDF/página oficial consultada. Tratar como direitos reservados até obter autorização ou validação jurídica do uso específico; hospedagem pública não é, por si só, licença de reprodução.

### Páginas e decisão

- **Aprovadas para ativação:** nenhuma.
- **Excluídas:** páginas PDF **1–98**, todas bloqueadas para ativação pela falta de licença de reutilização explícita. Abaixo registro a triagem temática e as páginas que merecem nova avaliação após resolver os direitos; isso não equivale a aprovação.
- **Candidatas de conteúdo para reavaliação após liberação de direitos:** **59, 61 e 66** (poupança versus investimento, liquidez/risco/rentabilidade, limites da rentabilidade passada e diversificação); **75** (visão geral dos regimes previdenciários, sujeita à atualização das denominações e regras). O texto integral dessas páginas foi lido. A página 59 menciona cobertura de FGC/FGCoop sem valores; a página 61 inclui recomendação genérica para reserva de emergência; a 66 inclui recomendações de acompanhamento e diversificação. Mesmo após liberação de direitos, respostas devem manter linguagem educativa e não converter esses trechos em recomendação individual.
- **Não candidatas:** p. 64 registra expressamente “Em junho/2025” o limite de R$ 250 mil por CPF e instituição, sem o teto agregado de R$ 1 milhão em quatro anos. O valor unitário coincide com a regra atual, mas a passagem é incompleta para explicar a cobertura atual; consultar sempre a [página vigente do FGC](https://www.fgc.org.br/pt-br/sobre-garantia-fgc), que descreve R$ 250 mil por instituição/conglomerado e teto de R$ 1 milhão por CPF/CNPJ a cada período de quatro anos. P. 62–63 associam perfis a modalidades/produtos e descrevem adequação individual; p. 65 contém a generalização de que imóvel é “em geral” seguro e caracterização de ativos virtuais sem delimitação temporal; p. 77 compara autoadministração de carteira com previdência e sugere escolhas de produto. Excluir essas páginas inteiras por prescrição ou risco de generalização.
- **Demais exclusões de conteúdo:** p. 1, 10, 22, 31, 47, 58 e 68 são divisórias; p. 4–5 são sumário; p. 80–95 são exercícios e gabarito; p. 96–97 são referências/leitura complementar; p. 98 está em branco. P. 2–3, 6–9, 11–57, 60, 67 e 69–79 são introdução, orientação de comportamento, orçamento, crédito, consumo, seguros ou planejamento individual e não foram selecionadas para este escopo de fundamentos de investimento e previdência. A barreira de licença, contudo, aplica-se a todas as páginas.

### Amostras verificáveis

- **p. 59:** define investimento como aplicação de recursos poupados com expectativa de remuneração e distingue poupança de caderneta de poupança. No mesmo trecho relaciona produtos à proteção de FGC/FGCoop sem detalhar limites.
- **p. 61:** define liquidez, risco e rentabilidade e avisa que rentabilidade passada não garante resultado futuro; no fim recomenda liquidez alta e baixo risco para reserva de emergência.
- **p. 64:** ancora a cifra de R$ 250 mil em junho de 2025, mas não explica o limite agregado quadrienal atual. A página não deve ser usada para responder sobre limites de cobertura do FGC.

## 2. CVM e Planejar — TOP Planejamento Financeiro Pessoal

- **Arquivo:** `data/documents/fundamentos/cvm-planejamento-financeiro-pessoal-2025.pdf`
- **Identificação:** *TOP Planejamento Financeiro Pessoal*, 2ª edição, 2025, CVM/Comitê Consultivo de Educação e Planejar; 314 páginas PDF.
- **SHA-256:** `b16cc906f24a72dbbe1ed72f13eeb6d2130c392880d26b2698a0871003600c28`
- **Tamanho:** 13.793.210 bytes.
- **Origem oficial:** [página oficial do livro e download](https://www.gov.br/investidor/pt-br/educacional/publicacoes-educacionais/livros-cvm/livro-top-planejamento-financeiro-pessoal).
- **Data da fonte:** 2ª edição, 2025; página oficial criada em 27/02/2025 e modificada em 28/03/2025. Consultada em 27/11/2026.
- **Licença:** p. 7 do PDF identifica Creative Commons Atribuição–Uso Não Comercial–Sem Derivações (CC BY-NC-ND 3.0). A página de publicação também registra a licença. A restrição NC não é compatível com ativação em produto comercial, e ND impede tratar a segmentação/transformação do texto como autorizada sem uma análise específica; não encontrei autorização que resolva ambos os pontos.

### Páginas e decisão

- **Aprovadas para ativação:** nenhuma.
- **Excluídas:** páginas PDF **1–314**, bloqueadas pela licença indicada na própria obra. Além disso, p. 1 e 314 são avisos “VENDA PROIBIDA”; p. 2 tem extração vazia; p. 239–240 e 284 são páginas sem conteúdo substancial; p. 23 e 241, entre outras, são divisórias de capítulo.
- **Revisão específica de páginas relevantes, todas excluídas por licença:**
  - **p. 67:** conceitos de rentabilidade passada/esperada/bruta/líquida e início da definição de risco de crédito. A amostra extraída é legível e conceitualmente útil, mas a licença impede ativação.
  - **p. 85:** riscos de crédito, mercado, liquidez, reinvestimento e perda real em renda fixa; útil em conteúdo, porém não ativável pela licença.
  - **p. 106:** descreve limite de R$ 250 mil, soma por conglomerado, contas conjuntas e limite agregado de R$ 1 milhão a cada quatro anos. Esses valores foram conferidos contra a [página atual do FGC](https://www.fgc.org.br/pt-br/sobre-garantia-fgc) e permanecem compatíveis na data da revisão; ainda assim, a página não pode ser ativada pela licença.
  - **p. 89:** extração em ordem de leitura intercalada entre colunas, fórmulas e texto; não aprovar por risco de associação errada de tabela e explicação, mesmo abstraindo a licença.
  - **p. 161:** exemplo tributário de 2024/2023 trata dividendos de ações como rendimentos isentos sem ressalva de mudanças posteriores. Esse enunciado não é completo para 2026: a [Lei 15.270/2025](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm) introduziu, a partir de janeiro de 2026, IRRF de 10% sobre o valor total de lucros/dividendos pagos por uma mesma pessoa jurídica à mesma pessoa física residente quando o montante mensal superar R$ 50 mil, com regras específicas e tributação mínima anual. Ver também as [orientações da Receita Federal](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/dirf/perguntas-e-respostas-sobre-tributacao-de-altas-rendas_consideracoes-sobre-lucros-e-dividendos2025.pdf). Não usar p. 161 para tributação vigente.
  - **p. 167:** menciona a Lei 14.803/2024 e a mudança do momento de opção por regime; é uma amostra útil, mas não basta como explicação atual. A regra primária está na [Lei 14.803/2024](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14803.htm): a opção pode ocorrer até obtenção do benefício ou requisição do primeiro resgate, e é irretratável. Não ativar a página isolada, tanto pela licença quanto pelo contexto tributário misto.

O restante do PDF permanece explicitamente excluído pelo bloqueio de licença (**p. 1–314**), sem aprovação implícita de páginas não listadas. O sumário aponta outros tópicos úteis, mas nenhum trecho adicional foi aprovado para ativação.

## 3. Susep — Previdência Complementar para Todos

- **Arquivo:** `data/documents/previdencia/susep-previdencia-complementar.pdf`
- **Identificação:** *Previdência Complementar para Todos: Guia para a população brasileira se preparar melhor para a aposentadoria*, 1ª edição, Ministério da Economia/Secretaria Especial de Previdência e Trabalho/Secretaria de Previdência, Brasília, novembro de 2020; 52 páginas PDF.
- **SHA-256:** `7586e5c10af3bd3c2d3d7d3208e571cf53251457381977e4b216a7a7a39395ad`
- **Tamanho:** 5.040.388 bytes.
- **Origem oficial:** [PDF no portal da Susep](https://www.gov.br/susep/pt-br/assuntos/meu-futuro-seguro/guia-previdencia-complementar-para-todos/guia_prev_compl_p_todos_v_final.pdf/@@download/file).
- **Data da fonte:** novembro de 2020; consultado em 27/11/2026.
- **Licença:** p. 2 informa: “É permitida a reprodução parcial ou total desta obra desde que citada a fonte (distribuição gratuita).” A aprovação abaixo é para o uso gratuito educativo com atribuição da fonte; não autoriza uso comercial.

### Páginas e decisão

- **Aprovadas para ativação futura:** páginas PDF **21–22**, exclusivamente como conceitos de base: dedução de contribuições PGBL, tributação sobre o saldo total de PGBL versus rendimentos de VGBL, condicionantes previdenciárias à dedução e nomes das coberturas de risco previdenciárias ali definidas. A extração integral dessas páginas está legível e não depende de tabela numérica mal extraída. Incluir metadado `source` e `page` e atribuir Susep/Secretaria de Previdência.
- **Ressalva tributária obrigatória:** estas páginas não explicam o momento atual de escolha do regime. Para esse ponto, substituir qualquer regra histórica pela [Lei 14.803/2024](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14803.htm) e pela [orientação da Receita Federal sobre a opção pelo regime](https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2024/agosto/receita-federal-regulamenta-a-opcao-pelo-regime-de-tributacao-de-beneficio-de-previdencia-complementar). A página 21 não deve ser usada para recomendar PGBL/VGBL a uma pessoa; apenas para explicar a diferença, citando a [página atual da Susep sobre PGBL e VGBL](https://www.gov.br/susep/pt-br/assuntos/meu-futuro-seguro/seguros-previdencia-e-capitalizacao/providencia-complementar-aberta/pgbl-vgbl) e as [condições de dedução da Receita Federal](https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/preenchimento/manual-mir/pagamentos-ou-doacoes/despesas-dedutiveis).
- **Excluídas:** páginas PDF **1–20 e 23–52**, pelos motivos individualizados:
  - **1:** em branco. **2:** créditos e licença; não é conteúdo educativo. **3:** sumário. **4:** apresentação institucional.
  - **5–7:** argumento prescritivo para poupar/aderir a previdência e projeções demográficas antigas; p. 6 traz teto do INSS de 2020 (R$ 6.101,06) e recomendação explícita para contratar previdência complementar.
  - **8–18:** explicações de RGPS/RPPS e regras da “Nova Previdência” baseadas no contexto de 2019–2020, com tabelas de idades, contribuições e transições sujeitas a mudança. Não servem como referência atual sem nova validação página a página.
  - **19–20:** modalidades e comparação de planos misturadas a classificações de produto e recomendações individuais; p. 20 diz qual plano seria indicado conforme a situação tributária do leitor. A recomendação não entra no escopo, embora conceitos fiscais possam ser explicados a partir das fontes atuais citadas acima.
  - **23–26:** tabela progressiva explicitamente “2020” e valores de maio de 2020; p. 24 afirma prazo de escolha no mês seguinte à adesão e irreversibilidade da tabela regressiva, regra superada pela Lei 14.803/2024. P. 26 contém exemplo de cálculo com valores de 2020. Excluir integralmente.
  - **27–29:** regras de taxas, resgate, portabilidade e institutos sem validação contra o marco regulatório atual; p. 29 inclui orientação sobre consequência de resgate. Não indexar como regras vigentes.
  - **30–35:** perfis de risco, adequação de plano ao caso individual, recomendações de contratação e simuladores, com orientação prescritiva fora do escopo.
  - **36–37:** formas de benefício e fatores atuariais, com condições contratuais que dependem do plano; material antigo e não necessário para conceito básico.
  - **38–40:** instruções de monitoramento e incentivo a elevar contribuições/aportes, com ferramentas e orientações de 2020; prescritivo e potencialmente desatualizado.
  - **41–42:** glossário não necessário para o trecho aprovado; p. 42 registra limites máximos de taxa de carregamento ligados a norma então vigente, portanto regra sensível e não aprovada.
  - **43–51:** anexo com transições e regras da reforma previdenciária de 2019, sujeito a alterações posteriores; não usar como regra vigente.
  - **52:** em branco.

### Amostras verificáveis

<a id="susep-page-21"></a>
- **p. 21:** explica que contribuições PGBL podem ser deduzidas até 12% dos rendimentos tributáveis sob condições aplicáveis; contribuições VGBL não são dedutíveis e a base de tributação é o rendimento. A Receita mantém essas condições e limite em material atualizado, inclusive a exigência de contribuição ao RGPS/RPPS quando aplicável. A página explica conceitos, não deve selecionar um produto para o usuário.
<a id="susep-page-22"></a>
- **p. 22:** apresenta diferenças de cobertura e definições gerais de planos, sem as tabelas tributárias históricas excluídas da página 23 em diante.
- **p. 24:** registra valores da tabela de IRPF 2020 e afirma que a escolha se dá no mês subsequente à entrada no plano. O segundo ponto foi alterado pela Lei 14.803/2024; a tabela também está desatualizada. Página excluída.
- **p. 6:** cita teto do INSS de 2020 como R$ 6.101,06 e recomenda previdência privada. Excluída por dado antigo e recomendação prescritiva.

## Fontes oficiais para as verificações sensíveis

- **FGC:** [limites e funcionamento atuais](https://www.fgc.org.br/pt-br/sobre-garantia-fgc) — R$ 250 mil por CPF/CNPJ e instituição/conglomerado; teto total de R$ 1 milhão em período de quatro anos. Não reutilizar páginas antigas que mencionem apenas o limite por instituição como descrição completa.
- **PGBL/VGBL:** [Susep](https://www.gov.br/susep/pt-br/assuntos/meu-futuro-seguro/seguros-previdencia-e-capitalizacao/providencia-complementar-aberta/pgbl-vgbl) e [Receita Federal: condições de dedução](https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/preenchimento/manual-mir/pagamentos-ou-doacoes/despesas-dedutiveis).
- **Opção do regime previdenciário:** [Lei 14.803/2024](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14803.htm) e [Receita Federal](https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2024/agosto/receita-federal-regulamenta-a-opcao-pelo-regime-de-tributacao-de-beneficio-de-previdencia-complementar).
- **IR sobre dividendos em 2026:** [Lei 15.270/2025](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm) e [Perguntas e Respostas da Receita Federal](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/dirf/perguntas-e-respostas-sobre-tributacao-de-altas-rendas_consideracoes-sobre-lucros-e-dividendos2025.pdf).
