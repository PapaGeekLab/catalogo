"""Small helpers shared by the sources."""
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from . import __version__

UA = f"catalogo/{__version__} (+read-only inventory)"


class SourceError(Exception):
    """A source could not be read. The message never contains a secret."""


def http(url, headers=None, data=None, method=None, timeout=60, raw=False):
    """GET (or POST when data is given) and decode JSON. Errors are turned into SourceError without the URL query
    string, so API keys passed as query parameters never end up in logs or on the status page."""
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    body = None
    if data is not None:
        if isinstance(data, (dict, list)):
            body = json.dumps(data).encode()
            h.setdefault("Content-Type", "application/json")
        elif isinstance(data, str):
            body = data.encode()
        else:
            body = data
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    safe = url.split("?", 1)[0]
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = r.read()
    except urllib.error.HTTPError as e:
        raise SourceError(f"HTTP {e.code} from {safe}") from None
    except urllib.error.URLError as e:
        raise SourceError(f"cannot reach {safe}: {e.reason}") from None
    except TimeoutError:
        raise SourceError(f"timeout reading {safe}") from None
    if raw:
        return payload
    try:
        return json.loads(payload.decode("utf-8") or "null")
    except ValueError:
        raise SourceError(f"{safe} did not answer with JSON (wrong URL?)") from None


def qs(**params):
    return urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})


def norm(text):
    """Lowercase ASCII words only: 'Amélie (2001)!' -> 'amelie 2001'."""
    t = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def title_key(text):
    """Key used to find duplicates: drops (Europe), [!], (Rev 1)… then normalises."""
    return norm(re.sub(r"\[.*?\]|\(.*?\)", " ", str(text or "")))


def mark_duplicates(items, key):
    counts = {}
    for it in items:
        k = key(it)
        if k:
            counts[k] = counts.get(k, 0) + 1
    for it in items:
        n = counts.get(key(it), 0)
        if n > 1:
            it["dup"] = n
    return items


# ISO 639-2 (B and T) and common variants -> ISO 639-1
LANG = {
    "por": "pt", "pob": "pt", "pt-br": "pt", "pt-pt": "pt", "fre": "fr", "fra": "fr", "eng": "en", "jpn": "ja",
    "spa": "es", "ita": "it", "ger": "de", "deu": "de", "kor": "ko", "chi": "zh", "zho": "zh", "rus": "ru",
    "dut": "nl", "nld": "nl", "pol": "pl", "swe": "sv", "nor": "no", "nob": "no", "dan": "da", "fin": "fi",
    "tur": "tr", "ara": "ar", "heb": "he", "hin": "hi", "tha": "th", "vie": "vi", "ind": "id", "gre": "el",
    "ell": "el", "cze": "cs", "ces": "cs", "hun": "hu", "rum": "ro", "ron": "ro", "ukr": "uk", "cat": "ca",
    "glg": "gl", "baq": "eu", "eus": "eu", "ice": "is", "isl": "is", "gle": "ga", "may": "ms", "msa": "ms",
    "tgl": "tl", "fil": "tl", "per": "fa", "fas": "fa", "bul": "bg", "hrv": "hr", "srp": "sr", "slv": "sl",
    "slo": "sk", "slk": "sk", "lit": "lt", "lav": "lv", "est": "et",
}


def lang2(code):
    c = (code or "").lower().strip()
    if not c or c in ("und", "unk", "mis", "zxx", "mul"):
        return None
    if c in LANG:
        return LANG[c]
    if len(c) == 2:
        return c
    if len(c) > 2 and c[2] in "-_":
        return c[:2]
    return None
