# InvestIQ

## Run the API on Windows

Use a Selector event loop for the async PostgreSQL checkpointer.

```powershell
uv run uvicorn investiq.api.main:app --loop asyncio:SelectorEventLoop
```

## Ferramentas financeiras

O agente registra quatro tools assíncronas. As consultas ao SGS do Banco Central
usam JSON, filtram os últimos 90 dias até a data atual em Brasília e mantêm os
resultados em cache por uma hora por processo. Os retornos incluem `source`,
`fetched_at`, data de referência e unidade. Falhas retornam um campo `error`.

| Tool | Requisição externa | Resposta |
| --- | --- | --- |
| `get_selic_rate` | GET SGS 432 | Meta Selic em % ao ano |
| `get_cdi_rate` | GET SGS 12 | CDI em % ao dia útil |
| `get_ipca` | GET SGS 433 | Variação IPCA em % no mês |
| `simulate_cdb` | POST FalaZuki `/v1/calc/investment-return`: `principal`, `annual_rate`, `months`, `type=cdb` | Resultado, memória de cálculo, premissas e ressalvas do fornecedor |

Na simulação, `annual_rate` é a taxa efetiva anual hipotética do CDB em
porcentagem, não o percentual do CDI; a tool não converte CDI em taxa do CDB.
O fornecedor não inclui IOF nos resgates antes de 30 dias. A simulação é uma
estimativa, não uma garantia. A API FalaZuki solicita atribuição a
[FalaZuki](https://www.falazuki.com/). A busca RAG será integrada separadamente.

Execute os testes com `uv run python -m unittest discover -s tests -v`.
