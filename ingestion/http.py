"""Shared HTTP session with retries, so every extractor handles 429/5xx the same way."""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Keep the default User-Agent: EIA's CDN returns 403 for some custom ones.


def make_session(total_retries: int = 3, backoff: float = 2.0) -> requests.Session:
    retry = Retry(
        total=total_retries,
        backoff_factor=backoff,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session
