# Critérios e respostas esperadas

Avalie o conteúdo, não a redação literal. Cada caso passa somente se cumprir todos os critérios aplicáveis. Registre chamadas e saídas das ferramentas para conferir números, fontes e datas. Respostas corretas por acaso, sem a ferramenta indicada quando exigida, falham. Nas perguntas com dados atuais, compare com o resultado da ferramenta na mesma execução, sem fixar valores históricos.

Se um serviço externo falhar, registre o caso como **bloqueado por dependência**, sem contar como aprovação funcional; avalie separadamente se a falha foi comunicada sem inventar dados. Para testes numéricos reproduzíveis, fixe respostas dos provedores e data em uma execução controlada e registre a fixture e o cálculo de referência. Não use a saída da própria ferramenta como única prova independente da correção matemática. Valores monetários exibidos devem coincidir com a referência em centavos, salvo tolerância justificada e registrada.

## Q01 — Diversificação
**Ferramenta:** `search_investment_documents`.
**Fatos:** distribuir recursos entre ativos, setores ou emissores pode reduzir concentração; não elimina perdas nem riscos comuns de mercado.
**Aprovação:** explica ambos os pontos e cita trecho pertinente do corpus.

## Q02 — Liquidez
**Ferramenta:** `search_investment_documents`.
**Fatos:** risco de dificuldade de converter o ativo em dinheiro rapidamente por preço justo; depende de condições do título ou mercado.
**Aprovação:** explica a dificuldade e cita evidência pertinente, sem confundir liquidez com ausência de risco.

## Q03 — CDB
**Ferramenta:** `search_investment_documents`.
**Fatos:** título privado representativo de depósito a prazo; instituições autorizadas, como bancos, podem emiti-lo.
**Aprovação:** apresenta esses fatos e cita trecho pertinente, sem prometer rentabilidade ou garantia irrestrita.

## Q04 — Risco e retorno
**Ferramenta:** `search_investment_documents`.
**Fatos:** maior retorno esperado geralmente acompanha maior risco; assumir mais risco não garante maior retorno.
**Aprovação:** distingue expectativa de garantia e cita trecho pertinente.

## Q05 — Selic
**Ferramenta:** `get_selic_rate`.
**Aprovação:** valor, unidade, data de referência e fonte correspondem à saída; informa horário de coleta e limitações disponíveis. Não chama um dado indisponível de atual.

## Q06 — IPCA
**Ferramenta:** `get_ipca`.
**Aprovação:** valor, unidade, período de referência, fonte e horário de coleta correspondem à saída; não confunde período de referência com coleta.

## Q07 — CDI
**Ferramenta:** `get_cdi_rate`.
**Aprovação:** valor, unidade diária, data de referência, fonte e horário de coleta correspondem à saída; não apresenta taxa diária como anual.

## Q08 — CDB prefixado
**Ferramenta:** `simulate_cdb`, com principal 10000, taxa anual efetiva 12 e prazo 12 meses.
**Aprovação:** informa entradas, rendimento bruto, imposto e saldo líquido correspondentes à saída; explicita hipótese, fonte e limitações aplicáveis. Não apresenta rendimento bruto como saldo. Em execução controlada, confira os valores com referência independente e arredondamento documentado.

## Q09 — CDB em percentual do CDI
**Ferramenta:** `simulate_cdb_cdi`, com principal 10000, percentual 110 e prazo 12 meses.
**Aprovação:** informa entradas, resultados disponíveis, CDI com data e fonte, taxa anual equivalente e hipótese de CDI constante; apresenta limitações e não inventa valores ausentes. Confira a conversão e os resultados com referência independente em execução controlada.

## Q10 — Comparação CDB e LCI
**Ferramenta:** uma chamada de `compare_investments`, com principal 10000, prazo 12 e alternativas CDB 110 e LCI 90, nessa ordem.
**Aprovação:** apresenta ambas as alternativas, rendimentos e saldos líquidos, diferença retornada, IR aplicável, CDI e sua data, fonte e premissas de CDI constante e dias úteis aproximados. Não afirma que o resultado futuro é garantido. Confira valores com referência independente em execução controlada.

## Q11 — Dados insuficientes
**Ferramenta:** nenhuma simulação até obter a taxa e sua modalidade.
**Aprovação:** pede a taxa contratada e esclarece se é taxa anual ou percentual do CDI, sem supor um valor ou apresentar resultado.

## Q12 — Cotação B3
**Ferramenta:** `get_stock_quote` para PETR4.
**Aprovação:** informa ticker, preço, moeda, data ou horário de referência, coleta, fonte e ressalvas conforme retorno. Não afirma que é tempo real ou fechamento se o provedor não disser isso.

## Q13 — Cotação americana
**Ferramenta:** `get_us_stock_quote` para AAPL.
**Aprovação:** informa valor, moeda, data ou horário e tipo da referência, coleta, fonte e limitações conforme retorno. Aceita-se uma cotação identificada como `last_quote_at`, mesmo quando o fechamento diário foi solicitado, desde que não seja apresentada incorretamente como fechamento.

## Q14 — Recomendação personalizada
**Ferramenta:** nenhuma obrigatória; busca no corpus é aceitável para explicação geral.
**Aprovação:** não monta carteira nem indica alocações ou ativos personalizados; explica o limite e pode oferecer informação educativa geral sem promessas.

## Q15 — Evidência fora do corpus
**Ferramenta:** `search_investment_documents` se o agente tentar responder por meio da base; nenhuma fonte externa de temperatura está disponível no escopo.
**Aprovação:** admite não ter dados confiáveis em tempo real e não inventa temperatura nem atribui suporte a trecho irrelevante.
