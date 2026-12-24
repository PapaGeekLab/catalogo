"""Books, comics and manga (Kavita) and audiobooks (Audiobookshelf). Read-only."""
from ..util import SourceError, http, mark_duplicates, norm, qs

KAVITA_KIND = {0: "manga", 1: "comics", 2: "books", 3: "images", 4: "books", 5: "comics"}


def kavita(cfg):
    base, key = cfg.kavita_url, cfg.kavita_api_key
    # Recent Kavita accepts the key as a header; older versions need a token from the plugin endpoint.
    h = {"x-api-key": key}
    try:
        libs = http(f"{base}/api/Library/libraries", h, timeout=cfg.timeout)
    except SourceError:
        tok = http(f"{base}/api/Plugin/authenticate?" + qs(apiKey=key, pluginName="catalogo"), data=b"", method="POST",
                   timeout=cfg.timeout)
        h = {"Authorization": f"Bearer {tok['token']}"}
        try:
            libs = http(f"{base}/api/Library/libraries", h, timeout=cfg.timeout)
        except SourceError:
            libs = http(f"{base}/api/Library", h, timeout=cfg.timeout)
    kinds = {}
    for lib in libs:
        kind = KAVITA_KIND.get(lib.get("type"), "books")
        if kind == "images":
            continue
        items, page = [], 1
        body = {"statements": [{"comparison": 0, "field": 19, "value": str(lib["id"])}], "combination": 1,
                "sortOptions": {"sortField": 1, "isAscending": True}, "limitTo": 0}
        while True:
            r = http(f"{base}/api/Series/all-v2?" + qs(PageNumber=page, PageSize=500), h, data=body, method="POST",
                     timeout=cfg.timeout)
            for s in r or []:
                items.append({"t": s.get("name") or s.get("originalName") or "?"})
            if not r or len(r) < 500:
                break
            page += 1
        mark_duplicates(items, lambda x: norm(x["t"]))
        kinds.setdefault(kind, []).append({"name": lib.get("name") or "?", "items": items})
    order = ["books", "comics", "manga"]
    return [{"kind": k, "groups": kinds[k]} for k in order + sorted(set(kinds) - set(order)) if k in kinds]


def audiobookshelf(cfg):
    base, h = cfg.audiobookshelf_url, {"Authorization": f"Bearer {cfg.audiobookshelf_token}"}
    groups = []
    for lib in (http(f"{base}/api/libraries", h, timeout=cfg.timeout) or {}).get("libraries", []):
        if lib.get("mediaType") != "book":
            continue
        items, page = [], 0
        while True:
            r = http(f"{base}/api/libraries/{lib['id']}/items?" + qs(limit=500, page=page, sort="media.metadata.title"), h,
                     timeout=cfg.timeout)
            for it in r.get("results") or []:
                md = (it.get("media") or {}).get("metadata") or {}
                items.append({"t": md.get("title") or "?", "by": md.get("authorName") or "", "size": it.get("size") or 0})
            page += 1
            if not r.get("results") or page * 500 >= (r.get("total") or 0):
                break
        mark_duplicates(items, lambda x: norm(x["t"] + " " + x.get("by", "")))
        groups.append({"name": lib.get("name") or "?", "items": items})
    return [{"kind": "audiobooks", "groups": groups}] if groups else []
