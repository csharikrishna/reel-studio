"""Talking to online services: retries, waiting for quotas, and errors a person can act on."""
import json
import queue
import re
import threading
import time
import urllib.error
import urllib.request

from .common import RUNTIME, Cancelled, StudioError, web


class ServiceError(StudioError):
    """An online service said no. `kind` tells the caller whether another service or model can help:
    key, denied, quota, model, refused, busy (overloaded), slow (no answer in time), network or other."""

    def __init__(self, message, kind="other"):
        super().__init__(message)
        self.kind = kind


_next_call, _lock = {}, threading.Lock()


def _never():
    return False


def pause(seconds, cancelled=_never):
    if cancelled():
        raise Cancelled()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cancelled():
            raise Cancelled()
        time.sleep(min(0.25, max(end - time.monotonic(), 0.01)))


def call(url, payload=None, headers=None, service="The service", timeout=120, gap=0.0, attempts=4, cancelled=_never, raw=False, repeat=True, patient=True):
    """Send JSON, get JSON. `gap` is the least time between two calls to the same service.

    With repeat=False a request is not sent again after a lost connection, because it may already have been paid for.
    With patient=False a used-up limit or a busy service is reported early, because another model can take over."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    send = {"User-Agent": "ReelStudio/2.2", "Accept": "application/json", **({"Content-Type": "application/json"} if data else {}), **(headers or {})}
    problem = None
    for attempt in range(attempts):
        with _lock:  # several pictures may be asked for at the same time: each call books its own moment
            moment = max(_next_call.get(service, 0), time.monotonic())
            _next_call[service] = moment + gap
        pause(moment - time.monotonic(), cancelled)
        try:
            body = _fetch(urllib.request.Request(url, data=data, headers=send), timeout, cancelled)
            return body if raw else json.loads(body or b"{}")
        except urllib.error.HTTPError as exc:
            text = exc.words
            problem = _explain(service, exc.code, text)
            _note(service, url, exc.code, text, send)
            delay = _delay(exc, text)
            again = exc.code in (408, 425, 500, 502, 503, 504) or (exc.code == 429 and delay is not None and delay <= 65)
            if not again or attempt == attempts - 1 or (not patient and (exc.code == 429 or attempt > 0)):
                raise problem from exc
            pause(min(delay if delay is not None else 2 * 2 ** attempt, 65), cancelled)
        except OSError as exc:  # everything the network can do wrong
            if isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError):
                problem = ServiceError(f"{service} did not answer within {timeout} seconds.", "slow")
                if timeout > 60 or attempt == attempts - 1 or not repeat:
                    raise problem from exc
                continue
            problem = ServiceError(f"{service} could not be reached ({getattr(exc, 'reason', exc)}). Check the internet connection.", "network")
            if attempt == attempts - 1 or not repeat:
                raise problem from exc
            pause(1.5 * 2 ** attempt, cancelled)
        except ValueError as exc:
            raise ServiceError(f"{service} sent an answer that could not be read.") from exc
    raise problem


def _note(service, url, code, text, headers):
    """Keep what a service said, for finding a fault. Keys are never written."""
    for name, value in headers.items():
        if name.lower() in ("authorization", "x-goog-api-key", "api-subscription-key") and value:
            text = text.replace(value.removeprefix("Bearer "), "[key]")
    try:
        RUNTIME.mkdir(exist_ok=True)
        file = RUNTIME / "services.log"
        if file.is_file() and file.stat().st_size > 1_000_000:
            file.unlink()
        with open(file, "a", encoding="utf-8") as log:
            log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {service} {url.split('?')[0]} {code} {' '.join(text.split())[:900]}\n")
    except OSError:
        pass


def _fetch(request, timeout, cancelled):
    """Load an address in the background, so that Stop works at once and not after the service has answered."""
    result = queue.Queue()

    def work():
        try:
            with web(request, timeout) as reply:
                result.put((reply.read(), None))
        except urllib.error.HTTPError as exc:
            try:
                exc.words = exc.read().decode("utf-8", "replace")
            except OSError:
                exc.words = ""
            result.put((None, exc))
        except Exception as exc:
            result.put((None, exc if isinstance(exc, OSError) else ConnectionError(str(exc) or type(exc).__name__)))

    threading.Thread(target=work, daemon=True).start()
    while True:
        try:
            body, problem = result.get(timeout=0.25)
        except queue.Empty:
            if cancelled():
                raise Cancelled() from None
            continue
        if problem:
            raise problem
        return body


DAILY = re.compile(r"PerDay|per day|limit: 0\b")


def _delay(exc, text):
    """How long the service asks us to wait. None when it does not say, or when a daily limit is used up."""
    if DAILY.search(text):
        return None
    header = exc.headers.get("Retry-After") or ""
    if header.isdigit():
        return int(header) + 0.5
    found = re.search(r'"retryDelay"\s*:\s*"([\d.]+)s"', text) or re.search(r"retry in ([\d.]+)\s*s", text)
    return float(found[1]) + 0.5 if found else 20.0 if exc.code == 429 else None


def _explain(service, code, text):
    try:
        detail = json.loads(text)
        detail = detail[0] if isinstance(detail, list) else detail
        error = detail.get("error", detail)
        message = error if isinstance(error, str) else error.get("message") or detail.get("detail") or ""
    except (ValueError, AttributeError, IndexError):
        message = ""
    message = " ".join(str(message).split())[:220]
    extra = f" It said: {message}" if message else ""
    if code == 403 and "API key" not in message:
        return ServiceError(f"{service} did not allow this. The key may be wrong, or may not include this model.{extra}", "denied")
    if code in (401, 403) or "API key not valid" in text or "API_KEY_INVALID" in text:
        return ServiceError(f"{service} did not accept the key. Check it in Settings.{extra}", "key")
    if code == 402:
        return ServiceError(f"{service} needs payment for this.{extra}", "quota")
    if code == 429:
        problem = ServiceError(f"The free limit of {service} is used up for now.{extra}", "quota")
        problem.daily = bool(DAILY.search(text))    # a limit per minute is over soon
        return problem
    if code == 404 or (code == 400 and re.search(r"model", message, re.I) and re.search(r"not found|not supported|does not exist|unknown|invalid", message, re.I)):
        return ServiceError(f"{service} does not offer this model.{extra}", "model")
    if code in (400, 422) and re.search(r"safety|policy|blocked|prohibited|filter", text, re.I):
        return ServiceError(f"{service} refused this request.{extra}", "refused")
    return ServiceError(f"{service} answered with error {code}.{extra}", "network" if code == 504 else "busy" if code >= 500 or code in (408, 425) else "other")
