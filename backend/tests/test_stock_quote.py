import importlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx

stock = importlib.import_module("investiq.tools.get_stock_quote")
AsyncClient = httpx.AsyncClient


def client_for(handler):
    return AsyncClient(transport=httpx.MockTransport(handler))


def quote(**changes):
    payload = {"symbol": "PETR4", "longName": "Petrobras PN", "currency": "BRL",
               "regularMarketPrice": 40.5, "regularMarketTime": datetime.now(timezone.utc).isoformat()}
    payload.update(changes)
    symbol = payload.pop("symbol")
    return {"results": [{"requestedSymbol": "PETR4", "symbol": symbol, "changed": False, "data": payload}]}


class StockQuoteTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        stock._cache.clear()
        self.env = patch.dict("os.environ", {"BRAPI_TOKEN": ""})
        self.env.start()
        self.addCleanup(self.env.stop)

    async def call(self, handler, asset="PETR4"):
        with patch.object(stock.httpx, "AsyncClient", side_effect=lambda **_: client_for(handler)):
            return await stock.get_stock_quote.ainvoke({"asset": asset})

    async def test_quote_cache_timestamp_and_anonymous(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(200, json=quote())

        first = await self.call(handler)
        second = await self.call(handler)
        self.assertEqual(first["status"], "success")
        self.assertEqual((first["ticker"], first["price"], first["currency"]), ("PETR4", 40.5, "BRL"))
        self.assertEqual(first["fetched_at"], second["fetched_at"])
        self.assertEqual(len(requests), 1)
        self.assertNotIn("authorization", requests[0].headers)

    async def test_name_search_returns_candidates_without_selecting(self):
        def handler(request):
            self.assertEqual(request.url.params["search"], "Petrobrás")
            return httpx.Response(200, json={"stocks": [
                {"stock": "PETR3", "name": "PETROLEO BRASILEIRO S.A. PETROBRAS", "type": "stock", "subType": "stock"},
                {"stock": "PETR4", "name": "PETROLEO BRASILEIRO S.A. PETROBRAS", "type": "stock", "subType": "stock"},
                {"stock": "OTHER11", "name": "Outro", "type": "fund"},
            ]})

        result = await self.call(handler, "Petrobrás")
        self.assertEqual(result["status"], "ambiguous")
        self.assertEqual([c["ticker"] for c in result["candidates"]], ["PETR3", "PETR4"])
        self.assertEqual(result["candidates"], [{"ticker": "PETR3"}, {"ticker": "PETR4"}])
        self.assertIn("não informa a classe", result["error"])
        self.assertIn("não atribua classes", result["error"])
        self.assertNotIn("price", result)

    async def test_search_never_repeats_unverified_class_in_provider_fields(self):
        result = await self.call(lambda _: httpx.Response(200, json={"stocks": [
            {"stock": "PETR3", "name": "Petrobras PN", "type": "stock", "subType": "PN"},
            {"stock": "PETR4", "name": "Petrobras ON", "type": "stock", "subType": "ON"},
        ]}), "Petrobras")
        self.assertEqual(result["candidates"], [{"ticker": "PETR3"}, {"ticker": "PETR4"}])

    async def test_single_search_result_queries_v2_with_token(self):
        requests = []
        def handler(request):
            requests.append(request)
            self.assertEqual(request.headers["authorization"], "Bearer secret")
            if request.url.path.endswith("/quote/list"):
                return httpx.Response(200, json={"stocks": [{"stock": "BBAS3", "type": "stock"}, {"stock": "BBAS3F", "type": "stock"}], "totalCount": 2, "hasNextPage": False})
            self.assertEqual(request.url.path, "/api/v2/stocks/quote")
            self.assertEqual(request.url.params["symbols"], "BBAS3")
            return httpx.Response(200, json={"results": [{"requestedSymbol": "BBAS3", "symbol": "BBAS3", "changed": False, "data": {"currency": "BRL", "regularMarketPrice": 25.0, "regularMarketTime": datetime.now(timezone.utc).isoformat()}}]})
        with patch.dict("os.environ", {"BRAPI_TOKEN": "secret"}):
            result = await self.call(handler, "Banco do Brasil")
        self.assertEqual((result["status"], result["ticker"]), ("success", "BBAS3"))
        self.assertEqual(len(requests), 2)

    async def test_single_result_with_more_pages_remains_ambiguous(self):
        result = await self.call(lambda _: httpx.Response(200, json={"stocks": [{"stock": "BBAS3", "type": "stock"}], "hasNextPage": True}), "Banco")
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("refine", result["error"])

    async def test_errors_and_credential_do_not_leak(self):
        for status, expected in [(401, "unavailable"), (403, "unavailable"), (404, "not_found"), (429, "unavailable"), (503, "unavailable")]:
            with self.subTest(status=status), patch.dict("os.environ", {"BRAPI_TOKEN": "secret"}):
                def handler(request):
                    self.assertEqual(request.headers["authorization"], "Bearer secret")
                    return httpx.Response(status)
                result = await self.call(handler)
                self.assertEqual(result["status"], expected)
                self.assertNotIn("secret", str(result))
        self.assertFalse(stock._cache)

    async def test_rejects_bad_or_future_quotes_and_handles_timeout(self):
        future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        for payload in [quote(regularMarketPrice=-1), quote(regularMarketPrice="NaN"),
                        quote(regularMarketTime=future), quote(regularMarketTime="2026-01-01T00:00:00"),
                        quote(symbol="VALE3"), {"results": []}]:
            with self.subTest(payload=payload):
                result = await self.call(lambda _: httpx.Response(200, json=payload))
                self.assertEqual(result["status"], "unavailable")
        def timeout(request):
            raise httpx.ReadTimeout("timeout", request=request)
        self.assertEqual((await self.call(timeout))["status"], "unavailable")
        self.assertFalse(stock._cache)

    async def test_stale_and_missing_names(self):
        old = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
        result = await self.call(lambda _: httpx.Response(200, json=quote(regularMarketTime=old)))
        self.assertTrue(result["stale"])
        self.assertIn("24 horas", result["warning"])
        result = await self.call(lambda _: httpx.Response(200, json={"stocks": []}), "Inexistente")
        self.assertEqual(result["status"], "not_found")


if __name__ == "__main__":
    unittest.main()
