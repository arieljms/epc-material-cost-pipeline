"""Shared HTTP session with retries, so every extractor handles 429/5xx the same way."""
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Note: keep the default python-requests User-Agent. EIA's CDN answers 403
# to some custom User-Agent strings (seen in testing).


def make_session(total_retries: int = 3, backoff: float = 2.0) -> requests.Session:
    retry = Retry(
        total=total_retries,
        backoff_factor=backoff,  # 2s, 4s, 8s, ...
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session
