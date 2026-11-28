import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from langchain.messages import AIMessage, HumanMessage, ToolMessage

from investiq.agent.agent import get_agent, present_indicator_result
from investiq.tools.search_investment_documents import search_investment_documents


class IndicatorPresentationTests(unittest.IsolatedAsyncioTestCase):
    async def test_presenter_is_registered(self):
        from unittest.mock import patch

        with patch("investiq.agent.agent.get_llm"), patch("investiq.agent.agent.create_agent") as create:
            get_agent(checkpointer=None)
        self.assertIn(present_indicator_result, create.call_args.kwargs["middleware"])

    async def test_ipca_reference_period_and_collection_date_are_distinct(self):
        payload = {"indicator": "IPCA", "value": 0.48, "unit": "% no mês",
                   "reference_date": "2026-10-01", "source": "https://api.bcb.gov.br/sgs/433",
                   "fetched_at": "2026-11-27T13:30:00+00:00"}
        state = {"messages": [HumanMessage(content="Qual é o IPCA mais recente disponível? Informe o período, a fonte e a data de coleta."),
                              ToolMessage(content=json.dumps(payload), name="get_ipca", tool_call_id="1")]}
        result = await present_indicator_result.abefore_model(state, None)
        answer = result["messages"][0].content
        self.assertIn("Período de referência: 10/2026", answer)
        self.assertIn("Data de coleta: 27/11/2026 às 10:30 (UTC-3)", answer)
        self.assertIn(payload["source"], answer)
        self.assertNotIn("Data de coleta: 01/10/2026", answer)

    async def test_combined_request_is_left_for_agent(self):
        payload = {"indicator": "IPCA", "value": 0.48, "unit": "% no mês",
                   "reference_date": "2026-10-01", "source": "https://example.org",
                   "fetched_at": "2026-11-27T13:30:00+00:00"}
        state = {"messages": [HumanMessage(content="Qual é o IPCA e a Selic?"),
                              ToolMessage(content=json.dumps(payload), name="get_ipca", tool_call_id="1")]}
        self.assertIsNone(await present_indicator_result.abefore_model(state, None))

    async def test_selic_and_ipca_use_their_own_reference_dates(self):
        selic = {"indicator": "Meta Selic", "value": 15.0, "unit": "% ao ano",
                 "reference_date": "2026-11-27", "source": "https://example.org/selic",
                 "fetched_at": "2026-11-27T13:30:00+00:00"}
        ipca = {"indicator": "IPCA", "value": 0.48, "unit": "% no mês",
                "reference_date": "2026-10-01", "source": "https://example.org/ipca",
                "fetched_at": "2026-11-27T13:30:00+00:00"}
        corpus = {"chunks": [
            {"citation": "fundamentos/glossario.pdf, p. 65",
             "content": "A SELIC corresponde à taxa básica de juros definida pelo Copom."},
            {"citation": "fundamentos/glossario.pdf, p. 39",
             "content": "O IPCA, índice oficial para medir a inflação, acompanha a variação do custo de vida médio."},
        ]}
        state = {"messages": [
            HumanMessage(content="A taxa Selic é a mesma coisa que o IPCA? Explique com dados atuais e fontes."),
            ToolMessage(content=json.dumps(selic), name="get_selic_rate", tool_call_id="1"),
            ToolMessage(content=json.dumps(ipca), name="get_ipca", tool_call_id="2"),
            AIMessage(content="", tool_calls=[{"name": search_investment_documents.name,
                                                 "args": {"query": "conceitos Selic IPCA"}, "id": "call-3"}]),
            ToolMessage(content=json.dumps(corpus), name=search_investment_documents.name, tool_call_id="3"),
        ]}

        result = await present_indicator_result.abefore_model(state, None)
        answer = result["messages"][0].content
        self.assertIn("Não são a mesma coisa", answer)
        self.assertIn("Período de referência: 27/11/2026", answer)
        self.assertIn("Período de referência: 10/2026", answer)
        self.assertIn("Data de coleta: 27/11/2026 às 10:30 (UTC-3)", answer)
        self.assertIn(selic["source"], answer)
        self.assertIn(ipca["source"], answer)
        self.assertIn("Fonte — fundamentos/glossario.pdf, p. 65", answer)
        self.assertIn("Fonte — fundamentos/glossario.pdf, p. 39", answer)
        self.assertEqual(answer.count("Período de referência:"), 2)

    async def test_selic_and_ipca_without_prior_search_searches_and_cites_corpus(self):
        selic = {"indicator": "Meta Selic", "value": 13.75, "unit": "% ao ano",
                 "reference_date": "2026-11-27", "source": "https://example.org/selic",
                 "fetched_at": "2026-11-27T21:12:10+00:00"}
        ipca = {"indicator": "IPCA", "value": 0.14, "unit": "% no mês",
                "reference_date": "2026-10-01", "source": "https://example.org/ipca",
                "fetched_at": "2026-11-27T21:12:10+00:00"}
        state = {"messages": [
            HumanMessage(content="A taxa Selic é a mesma coisa que o IPCA? Explique com dados atuais e fontes."),
            ToolMessage(content=json.dumps(selic), name="get_selic_rate", tool_call_id="1"),
            ToolMessage(content=json.dumps(ipca), name="get_ipca", tool_call_id="2"),
        ]}

        retrieved = {"chunks": [
            {"citation": "fundamentos/glossario.pdf, p. 65",
             "content": "A SELIC corresponde à taxa básica de juros definida pelo Copom."},
            {"citation": "fundamentos/glossario.pdf, p. 39",
             "content": "O IPCA, índice oficial para medir a inflação, acompanha a variação do custo de vida médio."},
        ]}
        fake_search = SimpleNamespace(name=search_investment_documents.name,
                                      ainvoke=AsyncMock(return_value=retrieved))
        with patch("investiq.agent.agent.search_investment_documents", new=fake_search):
            result = await present_indicator_result.abefore_model(state, None)
        answer = result["messages"][0].content
        self.assertIn("Não são a mesma coisa", answer)
        self.assertIn("taxa básica de juros", answer)
        self.assertIn("índice oficial de inflação", answer)
        self.assertIn("Período de referência: 27/11/2026", answer)
        self.assertIn("Período de referência: 10/2026", answer)
        self.assertIn(selic["source"], answer)
        self.assertIn(ipca["source"], answer)
        self.assertIn("Fonte — fundamentos/glossario.pdf, p. 65", answer)
        self.assertIn("Fonte — fundamentos/glossario.pdf, p. 39", answer)
        fake_search.ainvoke.assert_awaited_once()
        self.assertEqual(fake_search.ainvoke.await_args.args[0]["query"],
                         "diferença entre taxa Selic e IPCA: definição, finalidade e inflação")
        self.assertNotIn("3,5%", answer)
        self.assertNotIn("3.5%", answer)
        self.assertNotIn("meta de inflação", answer.casefold())

    async def test_empty_document_search_is_reported_as_empty_only_after_search(self):
        selic = {"indicator": "Meta Selic", "value": 13.75, "unit": "% ao ano",
                 "reference_date": "2026-11-27", "source": "https://example.org/selic",
                 "fetched_at": "2026-11-27T21:12:10+00:00"}
        ipca = {"indicator": "IPCA", "value": 0.14, "unit": "% no mês",
                "reference_date": "2026-10-01", "source": "https://example.org/ipca",
                "fetched_at": "2026-11-27T21:12:10+00:00"}
        state = {"messages": [
            HumanMessage(content="A taxa Selic é a mesma coisa que o IPCA? Explique com dados atuais e fontes."),
            ToolMessage(content=json.dumps(selic), name="get_selic_rate", tool_call_id="1"),
            ToolMessage(content=json.dumps(ipca), name="get_ipca", tool_call_id="2"),
        ]}
        fake_search = SimpleNamespace(name=search_investment_documents.name,
                                      ainvoke=AsyncMock(return_value={"chunks": []}))
        with patch("investiq.agent.agent.search_investment_documents", new=fake_search):
            result = await present_indicator_result.abefore_model(state, None)
        answer = result["messages"][0].content
        fake_search.ainvoke.assert_awaited_once()
        self.assertIn("busca documental foi realizada", answer)
        self.assertIn("não retornou trechos pertinentes", answer)

    async def test_document_search_failure_is_not_reported_as_no_results(self):
        selic = {"indicator": "Meta Selic", "value": 13.75, "unit": "% ao ano",
                 "reference_date": "2026-11-27", "source": "https://example.org/selic",
                 "fetched_at": "2026-11-27T21:12:10+00:00"}
        ipca = {"indicator": "IPCA", "value": 0.14, "unit": "% no mês",
                "reference_date": "2026-10-01", "source": "https://example.org/ipca",
                "fetched_at": "2026-11-27T21:12:10+00:00"}
        state = {"messages": [
            HumanMessage(content="A taxa Selic é a mesma coisa que o IPCA? Explique com dados atuais e fontes."),
            ToolMessage(content=json.dumps(selic), name="get_selic_rate", tool_call_id="1"),
            ToolMessage(content=json.dumps(ipca), name="get_ipca", tool_call_id="2"),
        ]}
        fake_search = SimpleNamespace(name=search_investment_documents.name,
                                      ainvoke=AsyncMock(side_effect=RuntimeError("retrieval unavailable")))
        with patch("investiq.agent.agent.search_investment_documents", new=fake_search):
            result = await present_indicator_result.abefore_model(state, None)
        answer = result["messages"][0].content
        fake_search.ainvoke.assert_awaited_once()
        self.assertIn("busca documental falhou", answer)
        self.assertNotIn("não retornou trechos pertinentes", answer)

    async def test_document_search_is_skipped_for_requests_with_another_domain(self):
        selic = {"indicator": "Meta Selic", "value": 13.75, "unit": "% ao ano",
                 "reference_date": "2026-11-27", "source": "https://example.org/selic",
                 "fetched_at": "2026-11-27T21:12:10+00:00"}
        ipca = {"indicator": "IPCA", "value": 0.14, "unit": "% no mês",
                "reference_date": "2026-10-01", "source": "https://example.org/ipca",
                "fetched_at": "2026-11-27T21:12:10+00:00"}
        state = {"messages": [
            HumanMessage(content="Compare Selic e IPCA e simule um CDB."),
            ToolMessage(content=json.dumps(selic), name="get_selic_rate", tool_call_id="1"),
            ToolMessage(content=json.dumps(ipca), name="get_ipca", tool_call_id="2"),
        ]}
        fake_search = SimpleNamespace(name=search_investment_documents.name,
                                      ainvoke=AsyncMock(return_value={"chunks": []}))
        with patch("investiq.agent.agent.search_investment_documents", new=fake_search):
            result = await present_indicator_result.abefore_model(state, None)
        self.assertIsNone(result)
        fake_search.ainvoke.assert_not_awaited()

    async def test_combined_indicator_batch_with_another_domain_is_left_for_agent(self):
        selic = {"indicator": "Meta Selic", "value": 15.0, "unit": "% ao ano",
                 "reference_date": "2026-11-27", "source": "https://example.org/selic",
                 "fetched_at": "2026-11-27T13:30:00+00:00"}
        ipca = {"indicator": "IPCA", "value": 0.48, "unit": "% no mês",
                "reference_date": "2026-10-01", "source": "https://example.org/ipca",
                "fetched_at": "2026-11-27T13:30:00+00:00"}
        state = {"messages": [
            HumanMessage(content="Compare Selic e IPCA e simule um CDB."),
            ToolMessage(content=json.dumps(selic), name="get_selic_rate", tool_call_id="1"),
            ToolMessage(content=json.dumps(ipca), name="get_ipca", tool_call_id="2"),
            ToolMessage(content=json.dumps({"chunks": []}), name=search_investment_documents.name, tool_call_id="3"),
        ]}
        self.assertIsNone(await present_indicator_result.abefore_model(state, None))
