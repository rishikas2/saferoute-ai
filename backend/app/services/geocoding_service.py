import asyncio
import time
from collections import OrderedDict

import httpx

from app.core.config import get_settings


_cache = OrderedDict()
_request_lock = asyncio.Lock()
_last_request = 0.0


async def search_destination(query: str):
    global _last_request

    settings = get_settings()

    query = query.strip()
    cache_key = query.casefold()

    async with _request_lock:

        now = time.monotonic()

        cached = _cache.get(cache_key)

        if cached is not None:
            cached_at, cached_results = cached

            if now - cached_at < settings.geocoding_cache_ttl:
                _cache.move_to_end(cache_key)
                return cached_results

            del _cache[cache_key]

        elapsed = now - _last_request

        if elapsed < settings.geocoding_request_interval:
            await asyncio.sleep(
                settings.geocoding_request_interval - elapsed
            )

        headers = {
            "User-Agent": settings.nominatim_user_agent,
            "Accept": "application/json"
        }

        params = {
            "q": query,
            "format": "jsonv2",
            "limit": settings.geocoding_result_limit,
            "addressdetails": 1,
            "countrycodes": settings.geocoding_country_codes,
            "accept-language": settings.geocoding_language
        }

        try:
            async with httpx.AsyncClient(
                timeout=settings.geocoding_timeout,
                headers=headers
            ) as client:

                response = await client.get(
                    str(settings.nominatim_url),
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

        if settings.geocoding_cache_ttl > 0:

            _cache[cache_key] = (
                time.monotonic(),
                results
            )

            _cache.move_to_end(cache_key)

            while len(_cache) > settings.geocoding_cache_limit:
                _cache.popitem(last=False)

        return results
