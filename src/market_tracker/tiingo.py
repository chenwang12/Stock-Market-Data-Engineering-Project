"""Fetch end-of-day prices from Tiingo and return the response exactly as received."""

import json
import os
import time
from collections.abc import Callable
from datetime import date

import requests

DEFAULT_BASE_URL = "https://api.tiingo.com"
TIMEOUT_SECONDS = 30
RETRY_WAITS = (2, 5)


class TiingoError(Exception):
    """This ticker failed; others may still work."""


class RequestsBlocked(TiingoError):
    """Every further request would fail too, so stop asking."""


class RateLimited(RequestsBlocked):
    """The hourly or daily request limit is used up."""


class AccessDenied(RequestsBlocked):
    """The API key is missing or rejected. Retrying cannot fix this."""


class TiingoClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._api_key = api_key if api_key is not None else os.environ.get("TIINGO_API_KEY", "")
        self._base_url = base_url or os.environ.get("TIINGO_BASE_URL") or DEFAULT_BASE_URL
        self._sleep = sleep
        if not self._api_key:
            raise AccessDenied("TIINGO_API_KEY is not set")

    def fetch_prices(self, ticker: str, start: date, end: date) -> bytes:
        """Return the raw response, after checking that it includes a price for `end`.

        Without that check, a run before Tiingo publishes would seal a batch that is missing
        the very day it is named after.
        """
        response = self._get(
            f"{self._base_url}/tiingo/daily/{ticker}/prices",
            {"startDate": start.isoformat(), "endDate": end.isoformat()},
        )
        try:
            dates = [bar["date"][:10] for bar in json.loads(response.content)]
        except (ValueError, KeyError, TypeError) as error:
            raise TiingoError("the response is not a list of dated prices") from error
        if end.isoformat() not in dates:
            raise TiingoError(f"no price for {end} yet")
        return response.content

    def _get(self, url: str, params: dict[str, str]) -> requests.Response:
        problem = ""
        for wait in (*RETRY_WAITS, None):
            try:
                # The key goes in a header because URLs end up in logs and error messages.
                response = requests.get(
                    url,
                    params=params,
                    headers={"Authorization": f"Token {self._api_key}"},
                    timeout=TIMEOUT_SECONDS,
                )
            except (requests.ConnectionError, requests.Timeout) as error:
                problem = f"network problem ({type(error).__name__})"
            else:
                if response.status_code == 200:
                    return response
                if response.status_code == 429:
                    raise RateLimited("Tiingo request limit reached (HTTP 429)")
                if response.status_code in (401, 403):
                    raise AccessDenied(f"Tiingo rejected the key (HTTP {response.status_code})")
                problem = f"HTTP {response.status_code}"
                if response.status_code < 500:
                    break
            if wait is not None:
                self._sleep(wait)
        raise TiingoError(problem)
