import unittest
import asyncio
import time
from datetime import date, timedelta
from unittest.mock import patch

import httpx

from investiq.tools import get_european_stock_quote as module
from investiq.tools import _alpha_vantage


def match(symbol="LLOY.LON", name="Lloyds Banking Group", region="United Kingdom", currency="GBX", kind="Equity"):
    return {"1. symbol": symbol, "2. name": name, "3. type": kind, "4. region": region, "8. currency": currency}


class EuropeanStockQuoteTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        module._cache.clear()

    async def invoke(self, handler, query="LLOY.LON", market=None):
        client = httpx.AsyncClient
        with patch.dict("os.environ", {"ALPHA_VANTAGE_API_KEY": "secret"}), patch.object(_alpha_vantage, "MIN_REQUEST_INTERVAL", 0), patch.object(module, "BURST_RETRY_DELAY_SECONDS", 0), patch.object(
            module.httpx, "AsyncClient", side_effect=lambda **_: client(transport=httpx.MockTransport(handler))
        ):
            return await module.get_european_stock_quote.ainvoke({"query": query, "market": market})

    async def test_missing_key_never_calls_network(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(module.httpx, "AsyncClient") as client:
            result = await module.get_european_stock_quote.ainvoke({"query": "LLOY.LON"})
        self.assertEqual(result["status"], "error")
        client.assert_not_called()

    async def test_quote_and_cache_keep_original_fetch_time_and_gbx(self):
        calls = []
        def handler(request):
            calls.append(request.url.params["function"])
            if calls[-1] == "SYMBOL_SEARCH":
                return httpx.Response(200, json={"bestMatches": [match()]})
            return httpx.Response(200, json={"Global Quote": {"01. symbol": "LLOY.LON", "05. price": "52.3400", "07. latest trading day": "2026-01-02"}})
        first = await self.invoke(handler)
        second = await self.invoke(handler)
        self.assertEqual((first["status"], first["price"], first["currency"], first["reference_date"]), ("ok", "52.3400", "GBX", "2026-01-02"))
        self.assertIsNone(first["quote_time"])
        self.assertEqual(first["fetched_at"], second["fetched_at"])
        self.assertEqual(calls, ["SYMBOL_SEARCH", "GLOBAL_QUOTE", "SYMBOL_SEARCH"])
        self.assertNotIn("secret", str(first))

    async def test_ambiguous_names_return_candidates_without_quote(self):
        calls = []
        def handler(request):
            calls.append(request.url.params["function"])
            return httpx.Response(200, json={"bestMatches": [match(), match("LLD.DEX", region="XETRA", currency="EUR"), match("LYG", region="United States", currency="USD")]})
        result = await self.invoke(handler, query="Lloyds Banking Group")
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual([c["symbol"] for c in result["candidates"]], ["LLOY.LON", "LLD.DEX"])
        self.assertEqual(calls, ["SYMBOL_SEARCH"])

    async def test_market_and_exact_symbol_select_specific_listing(self):
        def handler(request):
            if request.url.params["function"] == "SYMBOL_SEARCH":
                return httpx.Response(200, json={"bestMatches": [match(), match("LLD.DEX", region="XETRA", currency="EUR")]})
            return httpx.Response(200, json={"Global Quote": {"01. symbol": "LLD.DEX", "05. price": "1.2", "07. latest trading day": "2026-01-02"}})
        result = await self.invoke(handler, query="LLD.DEX", market="XETRA")
        self.assertEqual((result["symbol"], result["market"], result["currency"]), ("LLD.DEX", "XETRA", "EUR"))

    async def test_invalid_provider_responses_and_future_date(self):
        future = (date.today() + timedelta(days=2)).isoformat()
        for payload in [{"Note": "limit secret"}, {"Global Quote": {}}, {"Global Quote": {"01. symbol": "LLOY.LON", "05. price": "NaN", "07. latest trading day": "2026-01-02"}}, {"Global Quote": {"01. symbol": "LLOY.LON", "05. price": "1", "07. latest trading day": future}}]:
            def handler(request):
                return httpx.Response(200, json={"bestMatches": [match()]} if request.url.params["function"] == "SYMBOL_SEARCH" else payload)
            result = await self.invoke(handler)
            self.assertEqual(result["status"], "error")
            self.assertNotIn("secret", str(result))
            self.assertFalse(module._cache)

    async def test_partial_search_and_transport_error_are_safe(self):
        partial = await self.invoke(lambda _: httpx.Response(200, json={"bestMatches": [match()]}), query="Lloyd")
        self.assertEqual(partial["status"], "ambiguous")
        def fail(request):
            raise httpx.ReadTimeout("secret", request=request)
        result = await self.invoke(fail)
        self.assertEqual(result["status"], "error")
        self.assertNotIn("secret", str(result))

    async def test_rate_limit_message_is_identified_without_leaking_response(self):
        result = await self.invoke(lambda _: httpx.Response(200, json={"Information": "1 request per second secret"}))
        self.assertIn("limite de frequência ou de cota", result["error"])
        self.assertNotIn("secret", str(result))

    async def test_concurrent_requests_are_spaced(self):
        starts = []
        def handler(request):
            starts.append(time.monotonic())
            return httpx.Response(200, json={"bestMatches": []})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with patch.object(_alpha_vantage, "MIN_REQUEST_INTERVAL", 0.04):
                await asyncio.gather(*(module._request(client, {"function": "SYMBOL_SEARCH"}) for _ in range(3)))
        self.assertTrue(all(b - a >= 0.035 for a, b in zip(starts, starts[1:])))

    async def test_burst_limit_retries_once_and_can_succeed(self):
        calls = []
        def handler(request):
            calls.append(request.url.params["function"])
            if len(calls) == 1:
                return httpx.Response(200, json={"Information": "Please consider spreading out your free API requests more sparingly (1 request per second). Premium lifts the free key rate limit (25 requests per day)."})
            if request.url.params["function"] == "SYMBOL_SEARCH":
                return httpx.Response(200, json={"bestMatches": [match()]})
            return httpx.Response(200, json={"Global Quote": {"01. symbol": "LLOY.LON", "05. price": "52", "07. latest trading day": "2026-01-02"}})
        result = await self.invoke(handler)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(calls, ["SYMBOL_SEARCH", "SYMBOL_SEARCH", "GLOBAL_QUOTE"])

    async def test_daily_limit_is_never_retried_and_burst_retry_is_bounded(self):
        for message, expected_calls in [
            ("Our standard API rate limit is 25 requests per day.", 1),
            ("Your daily quota has been reached; 1 request per second also applies.", 1),
            ("Please consider spreading out requests (1 request per second); limit 25 requests per day.", 2),
        ]:
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(200, json={"Information": message})
            result = await self.invoke(handler)
            self.assertEqual(result["status"], "error")
            self.assertEqual(len(calls), expected_calls)


if __name__ == "__main__":
    unittest.main()
