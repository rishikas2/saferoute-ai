import asyncio
import time

import httpx

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"

HEADERS = {
    "User-Agent": "SafeRouteAI/0.1 (Academic Project Prototype)",
    "Accept": "application/json"
}

_cache = {}
_cache_ttl = 86400
_cache_limit = 500
_request_lock = asyncio.Lock()
_last_request = 0.0


async def search_destination(query: str):
    global _last_request

    query = query.strip()
    cache_key = query.casefold()

    async with _request_lock:
        now = time.monotonic()
        cached = _cache.get(cache_key)

        if cached and now - cached[0] < _cache_ttl:
            return cached[1]

        elapsed = now - _last_request

        if elapsed < 1.1:
            await asyncio.sleep(1.1 - elapsed)

        params = {
            "q": query,
            "format": "jsonv2",
            "limit": 5,
            "addressdetails": 1,
            "countrycodes": "in",
            "accept-language": "en"
        }

        try:
            async with httpx.AsyncClient(
                timeout=15.0,
                headers=HEADERS
            ) as client:
                response = await client.get(
                    NOMINATIM_URL,
                    params=params
                )

                response.raise_for_status()
                data = response.json()

        finally:
            _last_request = time.monotonic()

        results = [
            {
                "id": item["place_id"],
                "name": item.get("name") or item["display_name"],
                "display_name": item["display_name"],
                "latitude": float(item["lat"]),
                "longitude": float(item["lon"]),
                "type": item.get("type", "unknown")
            }
            for item in data
        ]

        if len(_cache) >= _cache_limit:
            _cache.pop(next(iter(_cache)))

        _cache[cache_key] = (
            time.monotonic(),
            results
        )

        return results



