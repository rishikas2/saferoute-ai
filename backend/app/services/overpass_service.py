import asyncio
import time

from collections import OrderedDict
from copy import deepcopy

import httpx

from app.core.config import get_settings


CACHE_TTL_SECONDS = 900
CACHE_MAX_ENTRIES = 64

REQUEST_TIMEOUT_SECONDS = 40
REQUEST_INTERVAL_SECONDS = 1

RATE_LIMIT_COOLDOWN_SECONDS = 60
PROVIDER_FAILURE_COOLDOWN_SECONDS = 120

RETRYABLE_STATUS_CODES = {500, 502, 503, 504}


class OverpassError(RuntimeError):
    pass


class OverpassRateLimitError(OverpassError):
    pass


class OverpassUnavailableError(OverpassError):
    pass


class OverpassService:

    def __init__(self):

        self.cache = OrderedDict()

        self.lock = asyncio.Lock()

        self.last_request = None

        self.cooldown_until = 0.0

        self.provider_cooldowns = {}


    async def _fetch(self, query, url):

        headers = {
            "User-Agent": "SafeRouteAI/0.1 (Academic Project)",
            "Accept": "application/json"
        }

        async with httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT_SECONDS
        ) as client:

            response = await client.post(
                url,
                data={"data": query},
                headers=headers
            )

            if response.status_code == 429:

                retry_after = response.headers.get(
                    "Retry-After", ""
                )

                delay = (
                    int(retry_after)
                    if retry_after.isdigit()
                    else RATE_LIMIT_COOLDOWN_SECONDS
                )

                self.cooldown_until = (
                    time.monotonic()
                    + max(RATE_LIMIT_COOLDOWN_SECONDS, delay)
                )

                raise OverpassRateLimitError(
                    "Overpass provider is rate limited."
                )

            response.raise_for_status()

            try:
                data = response.json()

            except ValueError as exc:

                raise OverpassError(
                    "Invalid Overpass JSON response."
                ) from exc

            return data


    @staticmethod
    def validate_response(data):

        if not isinstance(data, dict):

            raise OverpassError(
                "Invalid Overpass response."
            )

        if data.get("remark"):

            raise OverpassError(
                "Overpass returned an incomplete response."
            )

        if not isinstance(data.get("elements"), list):

            raise OverpassError(
                "Missing geographical elements."
            )

        if len(data["elements"]) > 10000:

            raise OverpassError(
                "Overpass response exceeds application limit."
            )

        return data


    @staticmethod
    def get_providers():

        settings = get_settings()

        providers = [str(settings.overpass_url)]

        if settings.overpass_fallback_url:

            fallback = str(settings.overpass_fallback_url)

            if fallback not in providers:
                providers.append(fallback)

        return providers


    async def wait_for_request_interval(self):

        if self.last_request is not None:

            elapsed = (
                time.monotonic() - self.last_request
            )

            if elapsed < REQUEST_INTERVAL_SECONDS:

                await asyncio.sleep(
                    REQUEST_INTERVAL_SECONDS - elapsed
                )

        self.last_request = time.monotonic()


    def mark_provider_unavailable(self, url):

        self.provider_cooldowns[url] = (
            time.monotonic()
            + PROVIDER_FAILURE_COOLDOWN_SECONDS
        )


    async def query(self, query):

        if not isinstance(query, str) or not query.strip():

            raise ValueError(
                "Overpass query cannot be empty."
            )

        providers = self.get_providers()

        key = (providers[0], query)

        async with self.lock:

            now = time.monotonic()

            # 1. Return a valid cached response.

            if key in self.cache:

                expiry, data = self.cache[key]

                if expiry > now:

                    self.cache.move_to_end(key)

                    return deepcopy(data)

                del self.cache[key]


            # 2. Respect provider rate limiting.

            if now < self.cooldown_until:

                raise OverpassRateLimitError(
                    "Overpass cooldown is active."
                )


            # 3. Try configured providers sequentially.

            for url in providers:

                if (
                    time.monotonic()
                    < self.provider_cooldowns.get(url, 0)
                ):
                    continue

                await self.wait_for_request_interval()

                try:

                    data = await asyncio.wait_for(
                        self._fetch(query, url),
                        timeout=REQUEST_TIMEOUT_SECONDS
                    )

                    data = self.validate_response(data)


                except OverpassRateLimitError:

                    # Never use fallback to bypass a rate limit.

                    self.cooldown_until = max(
                        self.cooldown_until,
                        time.monotonic()
                        + RATE_LIMIT_COOLDOWN_SECONDS
                    )

                    raise


                except httpx.HTTPStatusError as exc:

                    status = exc.response.status_code

                    if status not in RETRYABLE_STATUS_CODES:
                        raise

                    self.mark_provider_unavailable(url)

                    continue


                except (
                    httpx.RequestError,
                    TimeoutError,
                    OverpassError
                ):

                    self.mark_provider_unavailable(url)

                    continue


                # 4. Store successful responses only.

                self.provider_cooldowns.pop(url, None)

                self.cache[key] = (
                    time.monotonic() + CACHE_TTL_SECONDS,
                    deepcopy(data)
                )

                while len(self.cache) > CACHE_MAX_ENTRIES:

                    self.cache.popitem(last=False)

                return data


            # 5. No provider is currently usable.

            raise OverpassUnavailableError(
                "Geographical data provider temporarily unavailable."
            )


overpass_service = OverpassService()
