import asyncio
import time
import unittest
from unittest.mock import patch

import httpx

from investiq.tools import china_stocks, get_european_stock_quote, _alpha_vantage


MATCHES = {"bestMatches": [
    {"1. symbol": "600104.SHH", "2. name": "SAIC Motor", "3. type": "Equity", "8. currency": "CNY"},
    {"1. symbol": "000002.SHZ", "2. name": "Another company", "8. currency": "CNY"},
    {"1. symbol": "BABA", "2. name": "Alibaba", "8. currency": "USD"},
]}
QUOTE = {"Global Quote": {"01. symbol": "600104.SHH", "05. price": "12.34", "07. latest trading day": "2025-01-02"}}
Client = httpx.AsyncClient


class ChinaStocksTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        china_stocks._cache.clear()

    async def test_no_key_no_network(self):
        with patch.dict("os.environ", {}, clear=True), patch.object(china_stocks.httpx, "AsyncClient") as client:
            result = await china_stocks.get_china_stock.ainvoke({"query": "SAIC"})
        self.assertEqual(result["error_code"], "missing_api_key")
        client.assert_not_called()

    async def test_search_returns_candidates_without_quoting(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(200, json=MATCHES)
        with patch.dict("os.environ", {"ALPHA_VANTAGE_API_KEY": "secret"}), patch.object(china_stocks.httpx, "AsyncClient", side_effect=lambda **_: Client(transport=httpx.MockTransport(handler))):
            result = await china_stocks.get_china_stock.ainvoke({"query": "motor"})
        self.assertEqual([c["symbol"] for c in result["candidates"]], ["600104.SHH", "000002.SHZ"])
        self.assertEqual(len(calls), 1)
        self.assertNotIn("secret", str(result))

    async def test_exact_quote_and_cache_preserve_reference(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(200, json=MATCHES if request.url.params["function"] == "SYMBOL_SEARCH" else QUOTE)
        with patch.dict("os.environ", {"ALPHA_VANTAGE_API_KEY": "secret"}), patch.object(china_stocks.httpx, "AsyncClient", side_effect=lambda **_: Client(transport=httpx.MockTransport(handler))):
            first = await china_stocks.get_china_stock.ainvoke({"query": "600104.shh"})
            second = await china_stocks.get_china_stock.ainvoke({"query": "600104.SHH"})
        self.assertEqual((first["price"], first["currency"], first["reference_date"]), ("12.34", "CNY", "2025-01-02"))
        self.assertEqual(first, second)
        self.assertEqual(len(calls), 2)
        self.assertIn("fechamento", first["warning"].lower())

    async def test_bad_results_never_cached(self):
        for quote, expected in [({"Information": "limit"}, "provider_limit_or_access"), ({"Global Quote": {}}, "quote_unavailable"), ({"Global Quote": {**QUOTE["Global Quote"], "05. price": "NaN"}}, "unavailable_or_invalid"), ({"Global Quote": {**QUOTE["Global Quote"], "07. latest trading day": "2999-01-01"}}, "unavailable_or_invalid")]:
            def handler(request):
                return httpx.Response(200, json=MATCHES if request.url.params["function"] == "SYMBOL_SEARCH" else quote)
            with patch.dict("os.environ", {"ALPHA_VANTAGE_API_KEY": "secret"}), patch.object(china_stocks.httpx, "AsyncClient", side_effect=lambda **_: Client(transport=httpx.MockTransport(handler))):
                result = await china_stocks.get_china_stock.ainvoke({"query": "600104.SHH"})
            self.assertEqual(result["error_code"], expected)
            self.assertFalse(china_stocks._cache)

    async def test_unverified_ticker_never_quotes(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(200, json=MATCHES)
        with patch.dict("os.environ", {"ALPHA_VANTAGE_API_KEY": "secret"}), patch.object(china_stocks.httpx, "AsyncClient", side_effect=lambda **_: Client(transport=httpx.MockTransport(handler))):
            result = await china_stocks.get_china_stock.ainvoke({"query": "600999.SHH"})
        self.assertEqual(result["error_code"], "symbol_unverified")
        self.assertEqual(len(calls), 1)

    async def test_z_concurrent_requests_obey_free_tier_spacing(self):
        calls = []
        def handler(request):
            calls.append(time.monotonic())
            return httpx.Response(200, json=MATCHES)
        with patch.dict("os.environ", {"ALPHA_VANTAGE_API_KEY": "secret"}), patch.object(china_stocks.httpx, "AsyncClient", side_effect=lambda **_: Client(transport=httpx.MockTransport(handler))):
            await asyncio.gather(china_stocks.get_china_stock.ainvoke({"query": "motor"}), china_stocks.get_china_stock.ainvoke({"query": "SAIC"}))
        self.assertEqual(len(calls), 2)
        self.assertGreaterEqual(calls[1] - calls[0], 1.0)

    async def test_concurrent_china_and_europe_share_limit(self):
        starts = []
        def handler(request):
            starts.append((request.url.params["keywords"], time.monotonic()))
            return httpx.Response(200, json={"bestMatches": []})
        with patch.dict("os.environ", {"ALPHA_VANTAGE_API_KEY": "secret"}), patch.object(_alpha_vantage, "MIN_REQUEST_INTERVAL", 0.04), patch.object(china_stocks.httpx, "AsyncClient", side_effect=lambda **_: Client(transport=httpx.MockTransport(handler))):
            await asyncio.gather(china_stocks.get_china_stock.ainvoke({"query": "SAIC"}), get_european_stock_quote.get_european_stock_quote.ainvoke({"query": "Lloyd"}))
        self.assertEqual({item[0] for item in starts}, {"SAIC", "Lloyd"})
        self.assertGreaterEqual(starts[1][1] - starts[0][1], 0.035)
