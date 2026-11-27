"""Controle compartilhado de frequência para as ferramentas Alpha Vantage."""

import asyncio
import time
from weakref import WeakKeyDictionary

MIN_REQUEST_INTERVAL = 1.1
_rate_states: WeakKeyDictionary = WeakKeyDictionary()


async def pace_request() -> None:
    """Espaça inícios das chamadas no mesmo processo e event loop."""
    loop = asyncio.get_running_loop()
    if loop not in _rate_states:
        _rate_states[loop] = [asyncio.Lock(), 0.0]
    state = _rate_states[loop]
    async with state[0]:
        remaining = state[1] + MIN_REQUEST_INTERVAL - time.monotonic()
        if remaining > 0:
            await asyncio.sleep(remaining)
        state[1] = time.monotonic()
