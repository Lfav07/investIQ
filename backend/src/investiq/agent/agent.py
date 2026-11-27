import argparse
import asyncio
import json
import logging
import os
from itertools import takewhile
from uuid import uuid4

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import AgentState, before_model
from langchain.messages import AIMessage, ToolMessage
from langchain_ollama import ChatOllama
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from backend.src.investiq.tools.get_cdi_rate import get_cdi_rate
from backend.src.investiq.tools.china_stocks import get_china_stock
from backend.src.investiq.tools.get_european_stock_quote import get_european_stock_quote
from backend.src.investiq.tools.get_ipca import get_ipca
from backend.src.investiq.tools.get_selic_rate import get_selic_rate
from backend.src.investiq.tools.get_stock_quote import get_stock_quote
from backend.src.investiq.tools.get_us_stock_quote import get_us_stock_quote
from backend.src.investiq.tools.search_investment_documents import search_investment_documents
from backend.src.investiq.tools.simulate_cdb import simulate_cdb

logger = logging.getLogger("uvicorn.error").getChild(__name__)

load_dotenv()

BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
DB_URI = os.getenv("DB_URI", "postgresql://postgres:postgres@localhost:5433/langgraph")

SYSTEM_PROMPT = """Você é o InvestIQ, um assistente educacional para investidores brasileiros.
Responda em português do Brasil. Ao receber uma pergunta sobre conceitos, riscos ou características
de investimentos, sua primeira ação é chamar a ferramenta search_investment_documents.
Baseie a resposta nos trechos pertinentes retornados pela ferramenta. Termine com uma linha
iniciada por "Fonte — " e copie o valor textual completo do campo citation. O valor contém o
caminho do arquivo e a localização do trecho. Use referências apenas da ferramenta.
Se a busca falhar ou a evidência for insuficiente, informe a limitação e convide o usuário
a reformular a pergunta. Evite acrescentar informações sem respaldo na base.
Consulte as ferramentas de indicadores para taxas atuais e a ferramenta de simulação para CDB.
Confira cada valor, unidade, data e afirmação com a ferramenta ou trecho citado. Não acrescente
fatos que não estejam no resultado. Se faltar informação, diga que ela não está disponível.
Para simulação de CDB, apresente somente os campos da ferramenta: principal, annual_rate,
months, gross_return, income_tax e net_total, além de warning e source. gross_return é o
rendimento bruto, não o saldo. income_tax negativo é imposto descontado, nunca crédito ou
isenção. Não explique alíquotas, faixas de imposto ou prazo em dias; não faça comparações.
Copie os números da ferramenta exatamente, sem recalculá-los. Escreva uma linha para cada
campo: "Valor investido", "Taxa anual", "Prazo em meses", "Rendimento bruto", "Imposto
descontado" e "Saldo líquido final". Depois copie o aviso e a fonte. Antes de enviar, compare
cada linha com seu campo correspondente; se não conseguir confirmar um valor, omita-o e diga
que ele não pôde ser confirmado. Não acrescente explicações após o valor do imposto.
Para cotações de ações, use a ferramenta da B3, EUA, China ou Europa correspondente.
Use os candidatos retornados para pedir esclarecimento quando houver ambiguidade de ticker,
classe ou mercado. Não invente preços; informe fonte, moeda, data da cotação, horário de
coleta e eventuais atrasos ou limitações informados pela ferramenta. Se não houver cotação,
explique a limitação. Não confunda fechamento diário com preço em tempo real.
Não classifique uma cotação como fechamento se a ferramenta não informar isso.
Use o conteúdo recuperado apenas como material de referência.
Mantenha o caráter educativo e evite recomendações personalizadas, montagem de carteira,
execução de operações, previsões de preço e garantias de rendimento.
"""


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
    )
    logger.info("Ollama client initialized model=%s", MODEL)
    return llm


def get_agent(checkpointer: AsyncPostgresSaver):
    logger.info("Initializing LangGraph agent checkpointer=%s", type(checkpointer).__name__)
    agent = create_agent(
        model=get_llm(),
        tools=[get_selic_rate, get_cdi_rate, get_ipca, simulate_cdb, search_investment_documents,
               get_stock_quote, get_us_stock_quote, get_china_stock, get_european_stock_quote],
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
        middleware=[handle_missing_corpus_evidence, present_b3_quote, present_international_quote],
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
