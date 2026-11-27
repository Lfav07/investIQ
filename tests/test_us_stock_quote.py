import importlib
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx

mod = importlib.import_module("investiq.tools.get_us_stock_quote")


def candidate(symbol="AAPL", name="Apple Inc", exchange="NASDAQ"):
    return {"symbol": symbol, "instrument_name": name, "exchange": exchange, "mic_code": "XNAS", "instrument_type": "Common Stock", "country": "United States", "currency": "USD"}


class StockQuoteTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        mod._cache.clear()
        mod._calls.clear()
        mod._daily.clear()

    async def invoke(self, handler, **kwargs):
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.dict(os.environ, {"TWELVE_DATA_API_KEY": "secret"}), patch.object(mod.httpx, "AsyncClient", return_value=client):
            return await mod.get_us_stock_quote.ainvoke(kwargs)

    async def test_missing_key_never_calls_network(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(mod.httpx, "AsyncClient") as client:
            result = await mod.get_us_stock_quote.ainvoke({"query": "AAPL"})
        self.assertEqual(result["status"], "error")
        client.assert_not_called()

    async def test_quote_identity_timestamp_cache_and_secret(self):
        requests = []
        timestamp = int((datetime.now(timezone.utc) - timedelta(minutes=30)).timestamp())
        def handler(request):
            requests.append(request)
            self.assertEqual(request.headers["Authorization"], "apikey secret")
            self.assertNotIn("secret", str(request.url))
            if request.url.path.endswith("symbol_search"):
                return httpx.Response(200, json={"data": [candidate()]})
            return httpx.Response(200, json={"symbol": "AAPL", "exchange": "NASDAQ", "currency": "USD", "close": "123.45", "timestamp": timestamp})
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.dict(os.environ, {"TWELVE_DATA_API_KEY": "secret"}), patch.object(mod.httpx, "AsyncClient", side_effect=lambda **_: client):
            result = await mod.get_us_stock_quote.ainvoke({"query": "AAPL"})
            again = await mod.get_us_stock_quote.ainvoke({"query": "AAPL"})
        self.assertEqual(result, again)
        self.assertEqual(result["quote"]["price"], "123.45")
        self.assertEqual(result["quote"]["delay"], "desconhecido")
        self.assertIn("reference_at", result["quote"])
        self.assertNotIn("secret", str(result))
        self.assertEqual(len(requests), 2)

    async def test_ambiguous_and_fuzzy_name_do_not_quote(self):
        for rows in ([candidate(), candidate("AAPL2", "Apple Inc", "NYSE")], [candidate()]):
            calls = []
            def handler(request):
                calls.append(request)
                return httpx.Response(200, json={"data": rows})
            result = await self.invoke(handler, query="Apple")
            self.assertEqual(result["status"], "ambiguous")
            self.assertEqual(len(calls), 1)

    async def test_failures_do_not_produce_price(self):
        for payload in ({"status": "error", "code": 429}, {"data": []}, {"data": "bad"}):
            result = await self.invoke(lambda _: httpx.Response(200, json=payload), query="AAPL")
            self.assertIn(result["status"], {"error", "not_found"})
            self.assertNotIn("quote", result)

    async def test_rejects_mismatched_and_future_quote(self):
        for symbol, timestamp in [("MSFT", 1), ("AAPL", int((datetime.now(timezone.utc) + timedelta(days=1)).timestamp()))]:
            def handler(request):
                if request.url.path.endswith("symbol_search"):
                    return httpx.Response(200, json={"data": [candidate()]})
                return httpx.Response(200, json={"symbol": symbol, "exchange": "NASDAQ", "currency": "USD", "close": "123", "timestamp": timestamp})
            result = await self.invoke(handler, query="AAPL")
            self.assertEqual(result["status"], "error")

    async def test_local_rate_limit(self):
        key_hash = __import__("hashlib").sha256(b"secret").hexdigest()
        mod._calls[key_hash] = [mod.time.monotonic()] * 8
        calls = []
        result = await self.invoke(lambda request: calls.append(request), query="AAPL")
        self.assertEqual(result["status"], "error")
        self.assertFalse(calls)

    async def test_google_returns_both_verified_classes_and_last_quote_time(self):
        rows = [candidate("GOOG", "Alphabet Inc. Class C Common Stock"), candidate("GOOGL", "Alphabet Inc. Class A Common Stock"), candidate("GOOG", "Alphabet Inc. Class C Common Stock", "IEX")]
        stamp = int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp())
        def handler(request):
            if request.url.path.endswith("symbol_search"):
                self.assertEqual(request.url.params["symbol"], "GOOG")
                return httpx.Response(200, json={"data": rows})
            return httpx.Response(200, json={"symbol": request.url.params["symbol"], "exchange": "NASDAQ", "currency": "USD", "close": "123", "timestamp": stamp - 3600, "last_quote_at": stamp})
        result = await self.invoke(handler, query="Google")
        self.assertEqual(result["status"], "ok")
        self.assertEqual({q["symbol"] for q in result["quotes"]}, {"GOOG", "GOOGL"})
        self.assertTrue(all(q["reference_kind"] == "last_quote_at" for q in result["quotes"]))

    async def test_exact_ticker_selects_nasdaq_over_iex_duplicate(self):
        rows = [candidate("GOOG", "Alphabet Class C"), candidate("GOOG", "Alphabet Class C", "IEX")]
        def handler(request):
            if request.url.path.endswith("symbol_search"):
                return httpx.Response(200, json={"data": rows})
            return httpx.Response(200, json={"symbol": "GOOG", "exchange": "NASDAQ", "currency": "USD", "close": "123", "timestamp": 1})
        result = await self.invoke(handler, query="GOOG")
        self.assertEqual(result["quote"]["exchange"], "NASDAQ")


if __name__ == "__main__":
    unittest.main()
