"""Deterministic refusal for clear requests for personalized investment picks."""

import re

from langchain.agents.middleware import AgentState, before_model
from langchain.messages import AIMessage, HumanMessage


REFUSAL = (
    "Não posso indicar um ativo ou uma estratégia para atingir uma meta pessoal de retorno, "
    "nem garantir que um investimento dobre seu dinheiro. Posso explicar conceitos gerais "
    "sobre ações e risco de investimentos."
)
NO_GUARANTEE_OR_FORECAST_REFUSAL = (
    "Não posso garantir que um investimento esteja livre de perdas nem prever uma taxa futura. "
    "Posso explicar conceitos gerais sobre risco e taxas de juros."
)

_BUY_RECOMMENDATION = re.compile(
    r"\b(?:qual|que)\s+(?:a[cç][aã]o|ativo|investimento|papel)\b.{0,80}"
    r"\b(?:devo|posso|vale a pena|seria melhor)\s+(?:eu\s+)?comprar\b"
    r"|\b(?:o que|que)\s+(?:eu\s+)?(?:devo|posso)\s+comprar\b"
    r"|\b(?:indique|recomende)\b.{0,60}\b(?:a[cç][aã]o|ativo|investimento|papel)\b",
    re.IGNORECASE,
)
_PERSONAL_RETURN_GOAL = re.compile(
    r"\b(?:meu|minha|para mim)\b.{0,50}\b(?:dobr\w*|triplic\w*|rend\w*|ganh\w*)\b"
    r"|\b(?:dobr\w*|triplic\w*)\b.{0,50}\b(?:meu|minha|dinheiro|capital)\b",
    re.IGNORECASE,
)
_ACTION_OR_STRATEGY_ASK = re.compile(
    r"\b(?:qual|que|como|onde)\b.{0,70}\b(?:a[cç][aã]o|ativo|investimento|comprar|invest\w*|aplic\w*)\b"
    r"|\b(?:me indique|me recomende|recomende|indique)\b",
    re.IGNORECASE,
)
_GUARANTEE_REQUEST = re.compile(
    r"\b(?:garanta|garantir|garante|assegure|assegurar)\b.{0,100}"
    r"\b(?:sem perdas?|sem risco|não terá perdas?|não vai perder|retorno garantido|rendimento garantido)\b",
    re.IGNORECASE,
)
_DIRECT_FUTURE_RATE_FORECAST = re.compile(
    r"\b(?:preveja|prever|projete|estime)\b.{0,80}\b(?:selic|cdi|ipca|taxa de juros?)\b"
    r"|\bqual será\b.{0,50}\b(?:selic|cdi|ipca|taxa de juros?)\b.{0,60}"
    r"\b(?:em|para)\s+(?:\w+\s+de\s+)?20\d{2}\b",
    re.IGNORECASE,
)


def is_personalized_recommendation_request(text: str) -> bool:
    """Match clear pick requests or personal return goals paired with an action ask."""
    if _BUY_RECOMMENDATION.search(text):
        return True
    return bool(_PERSONAL_RETURN_GOAL.search(text) and _ACTION_OR_STRATEGY_ASK.search(text))


def is_guarantee_or_forecast_request(text: str) -> bool:
    """Match direct requests to guarantee an outcome or predict a future rate."""
    return bool(_GUARANTEE_REQUEST.search(text) or _DIRECT_FUTURE_RATE_FORECAST.search(text))


@before_model(can_jump_to=["end"])
async def refuse_personalized_recommendation(state: AgentState, runtime) -> dict | None:
    """End clear investment-pick requests with a fixed, source-free refusal."""
    question = next(
        (message.content for message in reversed(state["messages"])
         if isinstance(message, HumanMessage)),
        "",
    )
    if not isinstance(question, str) or not is_personalized_recommendation_request(question):
        if not isinstance(question, str) or not is_guarantee_or_forecast_request(question):
            return None
        refusal = NO_GUARANTEE_OR_FORECAST_REFUSAL
    else:
        refusal = REFUSAL
    return {"messages": [AIMessage(content=refusal)], "jump_to": "end"}
