"""Asks a web service for JSON."""

import http.client
import json
import queue
import threading
import urllib.error
import urllib.request

from snow_watch import Stop

SECONDS = 30


class NoAnswer(Stop):
    """The service gave no answer, or one that is not JSON."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Without this, urllib sends the token to the new address, and turns a POST into a GET."""

    def redirect_request(self, *args, **kwargs):
        return None


def ask(service: str, url: str, method: str = "GET", body: object = None,
        headers: dict[str, str] | None = None, seconds: float = SECONDS) -> object:
    """Sends one request. `service` is the name for the error text.

    The timeout of urllib counts from the last byte, so a slow service could hold the run for
    hours. That is why another thread does the work, and this one waits only `seconds`.
    """
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, {"User-Agent": "snow-watch", **(headers or {})}, method=method)
    result: queue.SimpleQueue = queue.SimpleQueue()

    def work():
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=seconds) as answer:
                result.put((json.loads(answer.read()), None))
        except urllib.error.HTTPError as error:
            result.put((None, f"HTTP {error.code} {reason(error)}"))
        except Exception as error:  # The other thread must hear of each end.
            result.put((None, f"{type(error).__name__}: {error}"))

    threading.Thread(target=work, daemon=True).start()
    try:
        found, problem = result.get(timeout=seconds)
    except queue.Empty:
        found, problem = None, f"no full answer after {seconds} seconds"
    if problem:
        raise NoAnswer(f"{service} did not answer: {problem.strip()}")
    return found


def reason(error: urllib.error.HTTPError) -> str:
    """Reads why the service refused: Open-Meteo calls it "reason", and GitHub "message"."""
    with error:
        try:
            text = json.loads(error.read())
            return str(text.get("reason") or text.get("message") or "")[:300]
        except (OSError, http.client.HTTPException, ValueError, AttributeError):
            return ""
