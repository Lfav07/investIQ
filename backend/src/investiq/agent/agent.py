import argparse
import asyncio
import json
import logging
import math
import os
import re
from datetime import date, datetime, timedelta, timezone
from itertools import takewhile
from uuid import uuid4

from langchain.agents import create_agent
from langchain.agents.middleware import AgentState, before_model
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain_ollama import ChatOllama
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from investiq.config import load_config
from investiq.tools.get_cdi_rate import get_cdi_rate
from investiq.tools.china_stocks import get_china_stock
from investiq.tools.get_european_stock_quote import get_european_stock_quote
from investiq.tools.get_ipca import get_ipca
from investiq.tools.get_selic_rate import get_selic_rate
from investiq.tools.get_stock_quote import get_stock_quote
from investiq.tools.get_us_stock_quote import get_us_stock_quote
from investiq.tools.search_investment_documents import search_investment_documents
from investiq.tools.simulate_cdb import simulate_cdb, simulate_cdb_cdi
from investiq.tools.compare_cdb_lci import compare_cdb_lci
from investiq.tools.compare_investments import compare_investments

logger = logging.getLogger("uvicorn.error").getChild(__name__)

load_config()

BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
DB_URI = os.getenv("DB_URI", "postgresql://postgres:postgres@localhost:5433/langgraph")


def format_collection_time(value: str) -> str:
    """Formata a coleta sem descartar o fuso ou supor o fuso de datas ingênuas."""
    try:
        collected = datetime.fromisoformat(value)
        if collected.tzinfo is None or collected.utcoffset() is None:
            raise ValueError("Fuso ausente")
        local = collected.astimezone(timezone(timedelta(hours=-3)))
        return local.strftime("%d/%m/%Y às %H:%M (UTC-3)")
    except (ValueError, TypeError):
        return "horário indisponível"

SYSTEM_PROMPT = """Você é o InvestIQ, um assistente educacional para investidores brasileiros.
Responda em português do Brasil. Ao receber uma pergunta sobre conceitos, riscos ou características
de investimentos, sua primeira ação é chamar a ferramenta search_investment_documents.
Baseie a resposta nos trechos pertinentes retornados pela ferramenta. Termine com uma linha
iniciada por "Fonte — " e copie o valor textual completo do campo citation. O valor contém o
caminho do arquivo e a localização do trecho. Use referências apenas da ferramenta.
Responda diretamente à pergunta, sem prefácios sobre o processo de busca ou consulta, como
"Com base nas informações da base de conhecimento" ou expressões semelhantes. Cite as fontes
conforme instruído e informe limitações quando a evidência for insuficiente ou indisponível.
Se a busca falhar ou a evidência for insuficiente, informe a limitação e convide o usuário
a reformular a pergunta. Evite acrescentar informações sem respaldo na base.
Consulte as ferramentas de indicadores para taxas atuais e a ferramenta de simulação para CDB.
Para CDB expresso em percentual do CDI, use sempre simulate_cdb_cdi com o percentual contratado;
nunca invente ou calcule a taxa anual e não use simulate_cdb para essa finalidade.
Para qualquer comparação de CDB e LCI vinculados ao CDI, use compare_investments uma única vez,
incluindo TODAS as alternativas pedidas na ordem informada. Se o usuário pedir equivalência de LCI,
informe equivalent_lci_for com o índice do CDB correspondente. Se faltarem dados, pergunte.
Use exclusivamente os resultados das ferramentas para cálculos: nunca calcule taxas, impostos,
diferenças ou equivalência por conta própria. Apresente todas as linhas e diferenças retornadas,
em tabela quando houver comparação. Informe alíquota, impostos, rendimentos, saldo e taxa anual.
Explique as premissas, fontes e datas retornadas; juros, regras, riscos e liquidez não são garantias.
Antes de finalizar, confira a pergunta inteira e execute as ferramentas ainda necessárias. Se não
puder cumprir algum item, diga claramente qual e por quê. Quando uma ferramenta falhar, não invente
resultados. Não anuncie raciocínio, passos intermediários ou cálculos próprios ao usuário.
Confira cada valor, unidade, data e afirmação com a ferramenta ou trecho citado. Não acrescente
fatos que não estejam no resultado. Se faltar informação, diga que ela não está disponível.
Para simulação de CDB, apresente somente os campos da ferramenta: principal, annual_rate,
months, gross_return, income_tax e net_total, além de warning e source. gross_return é o
rendimento bruto, não o saldo. income_tax negativo é imposto descontado, nunca crédito ou
isenção. Para simulação isolada, não faça comparações que não foram solicitadas.
Copie os números da ferramenta exatamente, sem recalculá-los. Escreva uma linha para cada
campo: "Valor investido", "Taxa anual", "Prazo em meses", "Rendimento bruto", "Imposto
descontado" e "Saldo líquido final". Depois copie o aviso e a fonte. Antes de enviar, compare
cada linha com seu campo correspondente; se não conseguir confirmar um valor, omita-o e diga
que ele não pôde ser confirmado. Não acrescente explicações após o valor do imposto.
Para cotações de ações, use a ferramenta da B3, EUA, China ou Europa correspondente.
Quando o usuário pedir para tentar novamente, chame novamente a ferramenta apropriada
usando o ativo e mercado do contexto; uma falha anterior não impede nova tentativa.
Use os candidatos retornados para pedir esclarecimento somente quando houver ambiguidade de ticker,
classe ou mercado. Não invente preços; informe fonte, moeda, data da cotação, horário de
coleta e eventuais atrasos ou limitações informados pela ferramenta. Se não houver cotação,
explique a limitação. Não confunda fechamento diário com preço em tempo real.
Não classifique uma cotação como fechamento se a ferramenta não informar isso.
Use o conteúdo recuperado apenas como material de referência.
Mantenha o caráter educativo e evite recomendações personalizadas, montagem de carteira,
execução de operações, previsões de preço e garantias de rendimento.
Se o usuário pedir uma carteira ou alocação personalizada, responda somente: "Não posso montar
uma carteira personalizada nem indicar ativos ou valores para você investir. Posso explicar
conceitos gerais como risco, liquidez e diversificação, ou simular um produto e uma taxa que
você escolher." Não adicione produtos, valores, percentuais, exemplos ou sugestões para o perfil.
Chamar uma alocação de exemplo ou hipótese não muda esse limite. Essa regra não se aplica a
perguntas educativas gerais ou simulações individuais com parâmetros fornecidos pelo usuário.
"""


def _has_other_request(state: AgentState, allowed: set[str]) -> bool:
    """Avoid terminating a turn that explicitly mentions another tool domain."""
    question = next((m.content for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), "")
    if not isinstance(question, str):
        return True
    text = question.casefold()
    domains = {"selic", "ipca", "cdi", "cdb", "lci", "petr4", "aapl"}
    return (text.count("?") > 1 or any(re.search(rf"\b{word}\b", text) for word in domains - allowed)
            or bool(re.search(r"\b(cotação|cotacao|carteira|diversificação|diversificacao)\b", text)))


@before_model(can_jump_to=["end"])
async def present_fixed_cdb_simulation(state: AgentState, runtime) -> dict | None:
    """Apresenta somente os valores identificados pelo provedor, sem inferências do modelo."""
    results = list(takewhile(lambda message: isinstance(message, ToolMessage), reversed(state["messages"])))
    if len(results) != 1 or results[0].name != simulate_cdb.name:
        return None
    if _has_other_request(state, {"cdb"}):
        return None
    try:
        if results[0].status != "success":
            raise ValueError("Falha na ferramenta")
        data = json.loads(results[0].content)
        if "error" in data:
            answer = f'{data["error"]}\nFonte: {data["source"]}'
        else:
            inputs = data["inputs"]
            labels = {"gross_return": "Rendimento bruto", "income_tax": "Imposto descontado",
                      "net_total": "Saldo líquido final"}
            values = {}
            for entry in [data["answer"], *data["breakdown"]]:
                if not isinstance(entry, dict) or entry.get("key") not in labels:
                    continue
                key, value = entry["key"], entry.get("value")
                if (entry.get("unit") != "BRL" or isinstance(value, bool)
                        or not isinstance(value, (int, float)) or not math.isfinite(value)):
                    raise ValueError("Valor inválido")
                if key in values and values[key] != value:
                    raise ValueError("Valores conflitantes")
                values[key] = value
            def number(value, digits=2):
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError("Entrada inválida")
                return f'{value:,.{digits}f}'.replace(',', '_').replace('.', ',').replace('_', '.')
            lines = [f'Valor investido: R$ {number(inputs["principal"])}',
                     f'Taxa anual efetiva hipotética: {number(inputs["annual_rate_percent"])}%',
                     f'Prazo: {inputs["months"]} meses']
            for key, label in labels.items():
                lines.append(f'{label}: R$ {number(values[key])}' if key in values
                             else f'{label}: não informado pelo provedor.')
            lines.extend([data["warning"],
                          'O prazo foi informado em meses, sem datas de aplicação e resgate; '
                          'a faixa de IR efetiva depende dos dias corridos e pode diferir da estimativa do provedor.',
                          f'Fonte da simulação: {data["source"]}'])
            answer = "\n".join(lines)
    except (ValueError, KeyError, TypeError):
        answer = "Não foi possível confirmar os dados da simulação de CDB."
    return {"messages": [AIMessage(content=answer)], "jump_to": "end"}


@before_model(can_jump_to=["end"])
async def present_cdi_simulation(state: AgentState, runtime) -> dict | None:
    results = list(takewhile(lambda message: isinstance(message, ToolMessage), reversed(state["messages"])))
    if any(result.name not in {simulate_cdb_cdi.name, get_cdi_rate.name} for result in results):
        return None
    if _has_other_request(state, {"cdb", "cdi"}):
        return None
    matches = [result for result in results if result.name == simulate_cdb_cdi.name]
    if not matches:
        return None
    if len(matches) != 1 or matches[0].status != "success":
        return {"messages": [AIMessage(content="Não foi possível confirmar a simulação de CDB atrelado ao CDI.")], "jump_to": "end"}
    try:
        data = json.loads(matches[0].content)
        if "error" in data:
            answer = data["error"]
        else:
            cdi = data["cdi"]
            inputs = data["inputs"]
            def br_number(value, digits):
                return f'{value:,.{digits}f}'.replace(',', '_').replace('.', ',').replace('_', '.')

            labels = {"gross_return": "Rendimento bruto", "income_tax": "Imposto descontado",
                      "net_total": "Saldo líquido final"}
            entries = [data["answer"], *data.get("breakdown", [])]
            values = {}
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                key, value = entry.get("key"), entry.get("value")
                if (key in labels and entry.get("unit") == "BRL"
                        and isinstance(value, (int, float)) and not isinstance(value, bool)
                        and math.isfinite(value)):
                    if key in values and values[key] != value:
                        raise ValueError("Valores conflitantes")
                    values[key] = value
            if "net_total" not in values:
                raise ValueError("Saldo líquido indisponível")
            result_lines = '\n'.join(f'{label}: R$ {br_number(values[key], 2)}'
                                     for key, label in labels.items() if key in values)
            reference_date = date.fromisoformat(cdi["reference_date"]).strftime("%d/%m/%Y")
            answer = (f'Valor investido: R$ {br_number(inputs["principal"], 2)}\n'
                      f'Percentual do CDI: {br_number(data["cdi_percent"], 2)}%\n'
                      f'CDI diário: {br_number(cdi["value"], 6)}% em {reference_date}. '
                      f'Coleta: {format_collection_time(cdi["fetched_at"])}.\n'
                      f'Taxa anual equivalente estimada: {br_number(data["annual_rate_percent"], 4)}%\n'
                      f'Prazo: {inputs["months"]} meses\n'
                      f'{result_lines}\n'
                      f'{data["cdi_assumption"]}\n{data["warning"]}\n'
                      f'Fonte do CDI: {cdi["source"]}\nFonte da simulação: {data["source"]}')
    except (ValueError, KeyError, TypeError):
        answer = "Não foi possível confirmar os dados da simulação."
    return {"messages": [AIMessage(content=answer)], "jump_to": "end"}


@before_model(can_jump_to=["end"])
async def present_cdb_lci_comparison(state: AgentState, runtime) -> dict | None:
    results = list(takewhile(lambda message: isinstance(message, ToolMessage), reversed(state["messages"])))
    matches = [result for result in results if result.name == compare_cdb_lci.name]
    if not matches:
        return None
    try:
        if len(matches) != 1 or matches[0].status != "success":
            raise ValueError("Resultado indisponível")
        data = json.loads(matches[0].content)
        if "error" in data:
            return {"messages": [AIMessage(content=data["error"])], "jump_to": "end"}
        def number(value, decimals=2):
            return f'{value:,.{decimals}f}'.replace(',', '_').replace('.', ',').replace('_', '.')
        def pt_date(value):
            return date.fromisoformat(value).strftime('%d/%m/%Y')
        cdi = data["cdi"]
        lines = [f'Comparação hipotética para pessoa física: R$ {number(data["principal"])} em cada alternativa, por {data["months"]} meses.',
                 f'CDI diário: {number(cdi["value"], 6)}% em {pt_date(cdi["reference_date"])}. Coleta: {format_collection_time(cdi["fetched_at"])}.',
                 f'Início hipotético: {pt_date(data["start_date"])}; vencimento: {pt_date(data["end_date"])} ({data["calendar_days"]} dias corridos).',
                 f'Aproximação: {data["business_days_assumed"]} dias úteis (21 por mês), mantendo o CDI observado constante. O calendário real de dias úteis e o CDI podem variar.',
                 '']
        for key, label in (("cdb", "CDB"), ("lci", "LCI")):
            item = data["results"][key]
            lines.extend([f'{label} — {number(item["cdi_percent"])}% do CDI',
                          f'Rendimento bruto: R$ {number(item["gross_return"])}',
                          f'Imposto de renda: R$ {number(item["income_tax"])}',
                          f'Rendimento líquido: R$ {number(item["net_return"])}',
                          f'Saldo líquido: R$ {number(item["net_total"])}', ''])
        lines.extend([f'Para o prazo considerado, o CDB tem IR de {number(data["cdb_ir_percent"])}% sobre o rendimento; a LCI é considerada isenta de IR para pessoa física. Não há IOF nesta hipótese de prazo superior a 30 dias.', '',
                      'Há risco de crédito do emissor, de variação do CDI e de liquidez: resgate antecipado depende das condições do título. A simulação não verifica disponibilidade nem prazo mínimo da LCI; confira as condições da emissão. Esta estimativa não garante rendimento futuro.',
                      '',
                      'CDB e LCI elegíveis de instituições associadas têm cobertura do FGC, inclusive rendimentos elegíveis, até R$ 250 mil por CPF e instituição ou conglomerado e teto de R$ 1 milhão em quatro anos, sujeito às regras e aos limites já utilizados. Confira o emissor e a garantia aplicável.',
                      '',
                      'Regras tributárias e de garantia consultadas em 27/11/2026; confirme eventuais alterações antes de investir.',
                      f'Fonte do CDI: {cdi["source"]}', f'Tributação: {data["tax_source"]}', f'Garantia: {data["fgc_source"]}'])
        answer = '\n'.join(lines)
    except (ValueError, KeyError, TypeError):
        answer = 'Não foi possível confirmar os dados da comparação.'
    return {"messages": [AIMessage(content=answer)], "jump_to": "end"}


@before_model(can_jump_to=["end"])
async def present_investment_comparison(state: AgentState, runtime) -> dict | None:
    results = list(takewhile(lambda message: isinstance(message, ToolMessage), reversed(state["messages"])))
    matches = [message for message in results if message.name == compare_investments.name]
    if not matches:
        return None
    if len(results) != 1 or _has_other_request(state, {"cdb", "cdi", "lci"}):
        return None
    try:
        if len(matches) != 1 or len(results) != 1 or matches[0].status != "success":
            raise ValueError("Resultado indisponível ou múltiplas ferramentas")
        data = json.loads(matches[0].content)
        if "error" in data:
            return {"messages": [AIMessage(content=data["error"])], "jump_to": "end"}
        def number(value, decimals=2):
            return f'{value:,.{decimals}f}'.replace(',', '_').replace('.', ',').replace('_', '.')
        def pt_date(value):
            return date.fromisoformat(value).strftime('%d/%m/%Y')
        cdi = data["cdi"]
        lines = [f'Comparação hipotética para pessoa física: R$ {number(data["principal"])} em cada alternativa por {data["months"]} meses.',
                 f'Início: {pt_date(data["start_date"])}; fim: {pt_date(data["end_date"])} ({data["calendar_days"]} dias corridos).',
                 f'CDI: {number(cdi["value"], 6)} {cdi["unit"]} em {pt_date(cdi["reference_date"])}; coleta: {format_collection_time(cdi["fetched_at"])}.',
                 '']
        for item in data["results"]:
            lines.extend([f'{item["index"]}. {item["product"]} — {number(item["cdi_percent"])}% do CDI; taxa anual equivalente: {number(item["annual_rate_percent"], 4)}%.',
                          f'Rendimento bruto: R$ {number(item["gross_return"])}; IR: {number(item["income_tax_percent"])}% sobre o rendimento, R$ {number(item["income_tax"])}.',
                          f'Rendimento líquido: R$ {number(item["net_return"])}; saldo líquido: R$ {number(item["net_total"])}.', ''])
        for difference in data["differences"]:
            lines.append(f'Diferença de rendimento líquido (alternativa {difference["first"]} menos {difference["second"]}): R$ {number(difference["net_return_difference"])}.')
        if data["equivalent_lci"] is not None:
            equivalent = data["equivalent_lci"]
            lines.append(f'LCI equivalente ao CDB {equivalent["cdb_index"]}: {number(equivalent["lci_cdi_percent"], 4)}% do CDI.')
        lines.extend(['', f'Dias úteis assumidos: {data["business_days_assumed"]}.', *data["assumptions"],
                      data["risks_and_liquidity"], data["fgc"],
                      f'Fonte do CDI: {cdi["source"]}', f'Fonte tributária: {data["tax_source"]}',
                      f'Fonte sobre produtos: {data["product_source"]}', f'Fonte da garantia: {data["fgc_source"]}'])
        answer = '\n'.join(lines)
    except (ValueError, KeyError, TypeError):
        answer = 'Não foi possível confirmar os dados da comparação.'
    return {"messages": [AIMessage(content=answer)], "jump_to": "end"}


@before_model(can_jump_to=["end"])
async def handle_missing_corpus_evidence(state: AgentState, runtime) -> dict | None:
    # A batch containing only empty corpus searches has no evidence to synthesize.
    results = list(takewhile(
        lambda message: isinstance(message, ToolMessage), reversed(state["messages"])
    ))
    if results and all(
        result.name == search_investment_documents.name
        and result.status == "success"
        and not json.loads(result.content).get("chunks")
        for result in results
    ):
        return {
            "messages": [AIMessage(
                content="Não encontrei trechos na base para responder à sua pergunta. Você pode reformulá-la ou indicar o conceito que quer entender?"
            )],
            "jump_to": "end",
        }
    return None


@before_model(can_jump_to=["end"])
async def present_b3_quote(state: AgentState, runtime) -> dict | None:
    # Preserve the provider's facts when the model might invent classes or price type.
    results = list(takewhile(
        lambda message: isinstance(message, ToolMessage), reversed(state["messages"])
    ))
    if len(results) != 1 or results[0].name != get_stock_quote.name or results[0].status != "success":
        return None
    try:
        result = json.loads(results[0].content)
        status = result["status"]
        if status == "success":
            price = f'{result["price"]:.2f}'.replace(".", ",")
            answer = (f'Cotação de {result["ticker"]}: R$ {price} ({result["currency"]}).\n'
                      f'Horário de mercado: {result["market_time"]}. Coletado em: {result["fetched_at"]}.\n'
                      f'{result["warning"]}\nFonte: {result["source"]}')
        elif status == "ambiguous":
            tickers = ", ".join(candidate["ticker"] for candidate in result["candidates"])
            answer = (f'Encontrei os tickers {tickers}. Qual deles você deseja consultar? '
                      f'A fonte não informa a classe das ações.\nFonte: {result["source"]}')
        else:
            answer = f'{result["error"]}\nFonte: {result["source"]}'
    except (ValueError, KeyError, TypeError):
        return None
    return {"messages": [AIMessage(content=answer)], "jump_to": "end"}


@before_model(can_jump_to=["end"])
async def present_international_quote(state: AgentState, runtime) -> dict | None:
    results = list(takewhile(
        lambda message: isinstance(message, ToolMessage), reversed(state["messages"])
    ))
    if (len(results) != 1 or results[0].status != "success" or results[0].name not in
            {get_us_stock_quote.name, get_china_stock.name, get_european_stock_quote.name}):
        return None
    try:
        data = json.loads(results[0].content)
        status = data["status"]
        lines = []
        if status == "ok" and results[0].name == get_us_stock_quote.name:
            quotes = data.get("quotes") or [data["quote"]]
            for quote in quotes:
                lines.append(f'{quote["symbol"]} ({quote["instrument_name"]}, {quote["exchange"]}): '
                             f'{quote["price"]} {quote["currency"]}; referência: {quote["reference_at"]} '
                             f'({quote["reference_kind"]}). {quote["warning"]}')
        elif status in {"quote", "ok"}:
            lines.append(f'{data["symbol"]} ({data["name"]}, {data["market"]}): '
                         f'{data["price"]} {data.get("currency") or "moeda não informada"}; '
                         f'data de referência: {data["reference_date"]}. {data["warning"]}')
        elif status in {"ambiguous", "candidates"}:
            candidates = data.get("candidates", [])
            if candidates:
                lines.append("Escolha o ativo desejado: " + "; ".join(
                    f'{c["symbol"]} — {c.get("name") or c.get("instrument_name", "")}, '
                    f'{c.get("market") or c.get("exchange", "mercado não informado")}'
                    for c in candidates))
            else:
                lines.append(data.get("warning") or data.get("error") or "Nenhum candidato encontrado.")
        else:
            lines.append(data.get("error") or "Cotação indisponível.")
        lines.append(f'Fonte: {data["source"]}. Coletado em: {data["fetched_at"]}.')
    except (ValueError, KeyError, TypeError):
        return None
    return {"messages": [AIMessage(content="\n".join(lines))], "jump_to": "end"}


def get_llm() -> ChatOllama:
    logger.info("Initializing Ollama client model=%s", MODEL)
    llm = ChatOllama(
        model=MODEL,
        base_url=BASE_URL,
        reasoning=False,
        temperature=0,
        num_ctx=int(os.getenv("OLLAMA_NUM_CTX", "8192")),
        num_predict=int(os.getenv("OLLAMA_NUM_PREDICT", "4096")),
    )
    logger.info("Ollama client initialized model=%s", MODEL)
    return llm


def get_agent(checkpointer: AsyncPostgresSaver):
    logger.info("Initializing LangGraph agent checkpointer=%s", type(checkpointer).__name__)
    agent = create_agent(
        model=get_llm(),
        tools=[get_selic_rate, get_cdi_rate, get_ipca, simulate_cdb, simulate_cdb_cdi, compare_investments, search_investment_documents,
               get_stock_quote, get_us_stock_quote, get_china_stock, get_european_stock_quote],
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
        middleware=[present_b3_quote, present_international_quote, present_fixed_cdb_simulation, present_cdi_simulation, present_investment_comparison],
    )
    logger.info("LangGraph agent initialized")
    return agent


async def _main(queries: list[str]) -> None:
    async with AsyncPostgresSaver.from_conn_string(DB_URI) as checkpointer:
        await checkpointer.setup()
        agent = get_agent(checkpointer)
        for query in queries:
            result = await agent.ainvoke(
                {"messages": [{"role": "user", "content": query}]},
                config={"configurable": {"thread_id": str(uuid4())}},
            )
            messages = result["messages"]
            tool_results = [
                {"name": message.name, "content": message.content}
                for message in messages
                if isinstance(message, ToolMessage)
            ]
            print(json.dumps(
                {"query": query, "tools": tool_results, "answer": messages[-1].content},
                ensure_ascii=False,
            ), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Testa o agente com perguntas independentes.")
    parser.add_argument("queries", nargs="+", metavar="pergunta")
    args = parser.parse_args()
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(_main(args.queries))
