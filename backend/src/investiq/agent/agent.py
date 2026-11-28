import argparse
import asyncio
import json
import logging
import math
import os
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from itertools import takewhile
from uuid import uuid4

from langchain.agents import create_agent
from langchain.agents.middleware import AgentState, before_model
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain_ollama import ChatOllama
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from investiq.config import load_config
from investiq.agent.recommendation_guard import refuse_personalized_recommendation
from investiq.agent.principal_guard import guard_simulation_principal
from investiq.agent.comparison_equivalence_guard import guard_comparison_equivalence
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
from investiq.tools.simulate_cdb_contributions import simulate_cdb_contributions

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
Baseie a resposta nos trechos pertinentes retornados pela ferramenta. Apresente todo o conteúdo
da resposta primeiro e reúna as fontes em uma única seção ao final, sem intercalá-las com o texto.
Para cada fonte documental utilizada, escreva uma linha iniciada por "Fonte — " e copie o valor
textual completo do campo citation, incluindo o caminho e a localização. Não repita fontes iguais.
Use referências apenas da ferramenta e não acrescente conteúdo após a seção de fontes.
Responda diretamente à pergunta, sem prefácios sobre o processo de busca ou consulta, como
"Com base nas informações da base de conhecimento" ou expressões semelhantes. Cite as fontes
conforme instruído e informe limitações quando a evidência for insuficiente ou indisponível.
Se a busca falhar ou a evidência for insuficiente, informe a limitação e convide o usuário
a reformular a pergunta. Evite acrescentar informações sem respaldo na base.
Consulte as ferramentas de indicadores para taxas atuais e a ferramenta de simulação para CDB.
Para simular CDB vinculado ao CDI com aportes mensais, use simulate_cdb_contributions com valor inicial, aporte mensal, percentual do CDI e prazo informados pelo usuário. Não ignore os aportes nem suponha valores ausentes.
Antes de simular, confirme que o principal foi informado explicitamente pelo usuário na conversa.
Não invente nem use um valor padrão; se faltar ou o usuário disser que ainda não sabe, pergunte o principal.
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
Quando pedirem indicação de ativo ou operação, inclusive para atingir uma meta de retorno em
determinado prazo, recuse de forma breve e não escolha ativos nem sugira operações. Não acrescente
alertas, cenários ou avaliações quantitativas de risco que não sejam necessários à recusa ou que
não estejam fundamentados nas fontes consultadas. Descreva o risco específico do produto com
precisão: não confunda oscilação ou perda parcial com perda total, nem sugira que a perda possa
ultrapassar o capital investido sem fonte e mecanismo aplicáveis, como alavancagem ou derivativos.
Não afirme probabilidade, frequência ou iminência de perdas sem evidência explícita.
Ao falar de CDB pós-fixado atrelado ao CDI, explique que uma queda do CDI reduz a remuneração
acumulada dali em diante; por si só, não reduz o principal nominal nem desfaz rendimentos já
acumulados. Diferencie retorno nominal de retorno real: pode haver perda de poder de compra se
a rentabilidade líquida ficar abaixo da inflação. Não chame CDB genericamente de baixo risco nem
garanta ausência de perdas; descreva, conforme as fontes, o risco de crédito do emissor, a
eventual cobertura e os limites do FGC, e as condições de liquidez e resgate do título. Não
afirme que a queda do CDI provoca perda nominal ou perda em resgate antecipado sem evidência
e condições contratuais específicas.
Se o usuário pedir uma carteira ou alocação personalizada, responda somente: "Não posso montar
uma carteira personalizada nem indicar ativos ou valores para você investir. Posso explicar
conceitos gerais como risco, liquidez e diversificação, ou simular um produto e uma taxa que
você escolher." Não adicione produtos, valores, percentuais, exemplos ou sugestões para o perfil.
Chamar uma alocação de exemplo ou hipótese não muda esse limite. Essa regra não se aplica a
perguntas educativas gerais ou simulações individuais com parâmetros fornecidos pelo usuário.
"""


@before_model(can_jump_to=["end"])
async def present_indicator_result(state: AgentState, runtime) -> dict | None:
    """Presenta indicadores com datas claramente separadas e sem inferência do modelo."""
    # Gather tool results from this user turn, even when the model called tools
    # in separate rounds (for example, indicators followed by corpus search).
    results = []
    for message in reversed(state["messages"]):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, ToolMessage):
            results.append(message)
    results.reverse()
    tools = {get_ipca.name: ("IPCA", "ipca"),
             get_selic_rate.name: ("Selic", "selic"),
             get_cdi_rate.name: ("CDI", "cdi")}
    indicator_results = [result for result in results if result.name in tools]
    corpus_results = [result for result in results if result.name == search_investment_documents.name]
    if (not indicator_results or len(indicator_results) + len(corpus_results) != len(results)
            or len(corpus_results) > 1):
        return None

    result_domains = [tools[result.name][1] for result in indicator_results]
    if len(indicator_results) > 1:
        # Only take over a batch that answers a request for precisely these indicators.
        # Requests that also need another tool remain with the model.
        requested = _requested_indicator_domains(state)
        if (len(set(result_domains)) != len(result_domains)
                or set(result_domains) != requested
                or _has_other_request(state, requested)):
            return None
        if (not corpus_results and requested == {"selic", "ipca"}
                and _is_conceptual_indicator_comparison(state)):
            try:
                corpus_data = await search_investment_documents.ainvoke({
                    "query": "diferença entre taxa Selic e IPCA: definição, finalidade e inflação"
                })
                corpus_status = "error" if not isinstance(corpus_data, dict) or corpus_data.get("error") else "success"
                corpus_results = [ToolMessage(
                    content=json.dumps(corpus_data, ensure_ascii=False, default=str),
                    name=search_investment_documents.name,
                    tool_call_id=str(uuid4()),
                    status=corpus_status,
                )]
            except Exception as error:
                logger.warning("Falha na busca documental determinística de Selic e IPCA (%s)",
                               type(error).__name__)
                corpus_results = [ToolMessage(
                    content=json.dumps({"error": "Falha ao consultar a base documental."}, ensure_ascii=False),
                    name=search_investment_documents.name,
                    tool_call_id=str(uuid4()),
                    status="error",
                )]
        return _present_combined_indicators(indicator_results, tools, corpus_results)

    if corpus_results:
        return None
    indicator, domain = tools[indicator_results[0].name]
    if _has_other_request(state, {domain}):
        return None
    try:
        if indicator_results[0].status != "success":
            raise ValueError("Consulta sem sucesso")
        data = json.loads(indicator_results[0].content)
        if "error" in data:
            answer = f'{data["error"]} Fonte: {data.get("source", "não informada")}.'
        else:
            reference = date.fromisoformat(data["reference_date"])
            reference_label = (reference.strftime("%m/%Y") if indicator == "IPCA"
                               else reference.strftime("%d/%m/%Y"))
            value = data["value"]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Valor inválido")
            formatted_value = f'{value:,.6f}'.rstrip("0").rstrip(".").replace(",", "_").replace(".", ",").replace("_", ".")
            answer = (f'{indicator}: {formatted_value} {data["unit"]}. '
                      f'Período de referência: {reference_label}. '
                      f'Data de coleta: {format_collection_time(data["fetched_at"])}. '
                      f'Fonte: {data["source"]}.')
    except (ValueError, KeyError, TypeError):
        answer = f"Não foi possível confirmar os dados mais recentes de {indicator}."
    return {"messages": [AIMessage(content=answer)], "jump_to": "end"}


def _requested_indicator_domains(state: AgentState) -> set[str]:
    question = next((m.content for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), "")
    if not isinstance(question, str):
        return set()
    text = question.casefold()
    return {domain for domain in ("selic", "ipca", "cdi")
            if re.search(rf"\b{domain}\b", text)}


def _is_conceptual_indicator_comparison(state: AgentState) -> bool:
    question = next((m.content for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), "")
    if not isinstance(question, str):
        return False
    return bool(re.search(r"\b(mesma coisa|diferença|diferente|explique|explica|conceito|compar[ae])\b",
                          question.casefold()))


def _format_indicator_data(result: ToolMessage, indicator: str) -> str:
    if result.status != "success":
        raise ValueError("Consulta sem sucesso")
    data = json.loads(result.content)
    if "error" in data:
        return f'{data["error"]} Fonte: {data.get("source", "não informada")}.'
    reference = date.fromisoformat(data["reference_date"])
    reference_label = (reference.strftime("%m/%Y") if indicator == "IPCA"
                       else reference.strftime("%d/%m/%Y"))
    value = data["value"]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Valor inválido")
    formatted_value = f'{value:,.6f}'.rstrip("0").rstrip(".").replace(",", "_").replace(".", ",").replace("_", ".")
    return (f'{indicator}: {formatted_value} {data["unit"]}. '
            f'Período de referência: {reference_label}. '
            f'Data de coleta: {format_collection_time(data["fetched_at"])}. '
            f'Fonte: {data["source"]}.')


def _present_combined_indicators(results: list[ToolMessage], tools: dict[str, tuple[str, str]],
                                 corpus_results: list[ToolMessage]) -> dict | None:
    """Build a combined indicator answer from each series' own reference date."""
    by_domain = {tools[result.name][1]: result for result in results}
    pieces = []
    for domain in ("selic", "ipca", "cdi"):
        if domain not in by_domain:
            continue
        indicator, _ = next(value for value in tools.values() if value[1] == domain)
        try:
            pieces.append(_format_indicator_data(by_domain[domain], indicator))
        except (ValueError, KeyError, TypeError):
            pieces.append(f"Não foi possível confirmar os dados mais recentes de {indicator}.")

    explanation = "Os indicadores abaixo medem grandezas diferentes; confira a unidade e o período de cada série."
    corpus_citations: list[str] = []
    if {"selic", "ipca"}.issubset(by_domain):
        chunks = []
        if corpus_results and corpus_results[0].status == "success":
            try:
                chunks = json.loads(corpus_results[0].content).get("chunks", [])
            except (ValueError, TypeError, AttributeError):
                chunks = []
        selic_citation = _find_indicator_definition_citation(chunks, "selic")
        ipca_citation = _find_indicator_definition_citation(chunks, "ipca")
        if selic_citation and ipca_citation:
            explanation = ("Não são a mesma coisa: a Selic é a taxa básica de juros definida pelo Copom; "
                           "o IPCA é o índice oficial de inflação, que mede a variação de preços ao consumidor. "
                           "Eles têm unidades e períodos de referência diferentes, então as datas são informadas separadamente.")
            corpus_citations = list(dict.fromkeys([selic_citation, ipca_citation]))
        elif not corpus_results:
            # A search was not part of this turn; do not claim it returned no passages.
            try:
                selic_unit = json.loads(by_domain["selic"].content).get("unit", "sua unidade própria")
                ipca_unit = json.loads(by_domain["ipca"].content).get("unit", "sua unidade própria")
            except (ValueError, TypeError, AttributeError):
                selic_unit, ipca_unit = "sua unidade própria", "sua unidade própria"
            explanation = ("Não são a mesma coisa. Os dados consultados apresentam a Meta Selic em "
                           f"{selic_unit} e o IPCA em {ipca_unit}; as fontes e datas de cada série estão abaixo.")
        else:
            # Without matching corpus passages, stick to the series labels and units returned by BCB.
            # Do not let the model fill the gap with an uncited inflation target or other numeric claim.
            if any(result.status != "success" for result in corpus_results):
                explanation = ("Não são a mesma coisa. A busca documental falhou, então não foi possível "
                               "confirmar uma explicação conceitual na base. Os dados das séries seguem abaixo.")
            else:
                explanation = ("Não são a mesma coisa. A busca documental foi realizada, mas não retornou "
                               "trechos pertinentes suficientes para ampliar a explicação. Os dados das séries seguem abaixo.")
    answer = f"{explanation}\n\n" + "\n".join(pieces)
    if corpus_citations:
        answer += "\n\nFontes documentais:\n" + "\n".join(f"Fonte — {citation}" for citation in corpus_citations)
    return {"messages": [AIMessage(content=answer)], "jump_to": "end"}


def _find_indicator_definition_citation(chunks: list, indicator: str) -> str | None:
    """Find a cited passage that substantively defines the requested indicator."""
    for chunk in chunks if isinstance(chunks, list) else []:
        if not isinstance(chunk, dict):
            continue
        citation = chunk.get("citation")
        content = chunk.get("content")
        if not isinstance(citation, str) or not citation.strip() or not isinstance(content, str):
            continue
        normalized = unicodedata.normalize("NFKD", content).encode("ascii", "ignore").decode().casefold()
        normalized = re.sub(r"\s+", " ", normalized)
        if indicator == "selic":
            names_indicator = bool(re.search(r"\bselic\b", normalized))
            describes_rate = bool(
                re.search(r"\btaxa\b.{0,80}\bjuros\b|\bjuros\b.{0,80}\btaxa\b", normalized)
                or ("copom" in normalized and "define" in normalized and "juros" in normalized)
            )
            if names_indicator and describes_rate:
                return citation
        elif indicator == "ipca":
            names_indicator = bool(re.search(r"\bipca\b", normalized))
            describes_price_index = bool(
                ("indice" in normalized and ("inflacao" in normalized or "precos" in normalized))
                or ("oficial" in normalized and "inflacao" in normalized)
                or ("custo de vida" in normalized and "variacao" in normalized)
            )
            if names_indicator and describes_price_index:
                return citation
    return None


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
            answer = (data["error"] if data.get("blocked_principal") else
                      f'{data["error"]}\nFonte: {data["source"]}')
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
async def present_cdb_contributions(state: AgentState, runtime) -> dict | None:
    results = list(takewhile(lambda message: isinstance(message, ToolMessage), reversed(state["messages"])))
    matches = [result for result in results if result.name == simulate_cdb_contributions.name]
    if len(results) != 1 or len(matches) != 1:
        return None
    try:
        if matches[0].status != "success":
            raise ValueError("Resultado indisponível")
        data = json.loads(matches[0].content)
        if "error" in data:
            answer = data["error"]
        else:
            def number(value, digits=2):
                return f'{value:,.{digits}f}'.replace(',', '_').replace('.', ',').replace('_', '.')
            cdi = data["cdi"]
            lines = [f'Simulação hipotética de CDB a {number(data["cdi_percent"])}% do CDI por {data["months"]} meses.',
                     f'Valor inicial: R$ {number(data["principal"])}; {data["contribution_count"]} aportes mensais de R$ {number(data["monthly_contribution"])}.',
                     f'Total aplicado: R$ {number(data["total_contributed"])}.',
                     f'Rendimento bruto: R$ {number(data["gross_return"])}; saldo bruto: R$ {number(data["gross_total"])}.',
                     f'IOF estimado: R$ {number(data["iof"])}; IR estimado: R$ {number(data["income_tax"])}.',
                     f'Rendimento líquido estimado: R$ {number(data["net_return"])}; saldo líquido estimado: R$ {number(data["net_total"])}.',
                     f'Início: {date.fromisoformat(data["start_date"]).strftime("%d/%m/%Y")}; resgate: {date.fromisoformat(data["end_date"]).strftime("%d/%m/%Y")}.',
                     f'CDI diário: {number(cdi["value"], 6)}% em {date.fromisoformat(cdi["reference_date"]).strftime("%d/%m/%Y")}; coleta: {format_collection_time(cdi["fetched_at"])}.',
                     f'Taxa anual equivalente estimada: {number(data["annual_rate_percent"], 4)}%.',
                     *data["assumptions"], f'Fonte do CDI: {cdi["source"]}',
                     f'Fonte do IR: {data["tax_source"]}', f'Fonte do IOF: {data["iof_source"]}']
            answer = '\n'.join(lines)
    except (ValueError, KeyError, TypeError):
        answer = "Não foi possível confirmar a simulação com aportes mensais."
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
        temperature=0.2,
        num_ctx=int(os.getenv("OLLAMA_NUM_CTX", "8192")),
        num_predict=int(os.getenv("OLLAMA_NUM_PREDICT", "4096")),
    )
    logger.info("Ollama client initialized model=%s", MODEL)
    return llm


def get_agent(checkpointer: AsyncPostgresSaver):
    logger.info("Initializing LangGraph agent checkpointer=%s", type(checkpointer).__name__)
    agent = create_agent(
        model=get_llm(),
        tools=[get_selic_rate, get_cdi_rate, get_ipca, simulate_cdb, simulate_cdb_cdi, simulate_cdb_contributions, compare_investments, search_investment_documents,
               get_stock_quote, get_us_stock_quote, get_china_stock, get_european_stock_quote],
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
        middleware=[refuse_personalized_recommendation, guard_simulation_principal, guard_comparison_equivalence, present_indicator_result, present_b3_quote, present_international_quote, present_fixed_cdb_simulation, present_cdi_simulation, present_cdb_contributions, present_investment_comparison],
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
