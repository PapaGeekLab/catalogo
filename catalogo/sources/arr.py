"""Sonarr (missing episodes), Radarr (incomplete movie collections) and Seerr/Jellyseerr/Overseerr (open requests).
All read-only: only GET requests, nothing is searched, grabbed or changed."""
import collections
import re
import time

from ..util import http, norm, qs


def _get(base, key, path, timeout, **params):
    return http(f"{base}/api/v3{path}" + ("?" + qs(**params) if params else ""), {"X-Api-Key": key}, timeout=timeout)


def sonarr_seasons(cfg):
    """{('tvdb', id) | ('name', norm): {season: [aired_count, [(episode, absolute), ...missing in Sonarr]]}}"""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out = {}
    for s in _get(cfg.sonarr_url, cfg.sonarr_api_key, "/series", cfg.timeout):
        try:
            eps = _get(cfg.sonarr_url, cfg.sonarr_api_key, "/episode", cfg.timeout, seriesId=s["id"])
        except Exception:
            continue
        per = collections.defaultdict(lambda: [0, []])
        for e in eps:
            if (e.get("seasonNumber") or 0) < 1 or not e.get("airDateUtc") or e["airDateUtc"] > now:
                continue
            t = per[e["seasonNumber"]]
            t[0] += 1
            if not e.get("hasFile"):
                t[1].append((e.get("episodeNumber"), e.get("absoluteEpisodeNumber")))
        info = {"seasons": dict(per), "status": s.get("status"), "title": s.get("title")}
        if s.get("tvdbId"):
            out[("tvdb", str(s["tvdbId"]))] = info
        out[("name", norm(s.get("title")))] = info
    return out


def apply_sonarr(shows, sonarr):
    """An episode is missing only if neither Sonarr nor Jellyfin has it (Sonarr often fails to match files)."""
    for s in shows:
        info = sonarr.get(("tvdb", str(s.get("tvdb")))) if s.get("tvdb") else None
        info = info or sonarr.get(("name", norm(s["t"])))
        if not info:
            continue
        have = s.get("codes") or set()
        have_abs = {e for se, e in have if se == 0}
        seasons, miss = [], []
        for sn in sorted(info["seasons"]):
            aired, missing = info["seasons"][sn]
            gone = sorted(e for e, ab in missing if e is not None and (sn, e) not in have and not (ab and ab in have_abs))
            seasons.append({"s": sn, "n": aired, "f": len(gone)})
            if gone:
                miss.append({"s": sn, "all": 1, "n": aired} if len(gone) == aired else {"s": sn, "e": gone})
        s["seasons"], s["miss"], s["sonarr"] = seasons, miss, 1
        if not s.get("status") and info.get("status"):
            s["status"] = info["status"]


def radarr_sagas(cfg, movies):
    """Collections where we have at least one movie and miss at least one already released."""
    have = {}
    for i, m in enumerate(movies):
        if m.get("tmdb"):
            have.setdefault(str(m["tmdb"]), i)
    year = int(time.strftime("%Y"))
    out = []
    for c in _get(cfg.radarr_url, cfg.radarr_api_key, "/collection", cfg.timeout):
        got, missing = [], []
        for m in c.get("movies") or []:
            if m.get("isExcluded"):
                continue
            idx = have.get(str(m.get("tmdbId")))
            if idx is not None or m.get("isExisting"):
                got.append({"t": m.get("title"), "a": m.get("year"), **({"i": idx} if idx is not None else {})})
            elif m.get("status") in (None, "released") and (m.get("year") or 9999) <= year:
                missing.append({"t": m.get("title"), "a": m.get("year"), "tmdb": m.get("tmdbId")})
        if got and missing:
            key = lambda x: x.get("a") or 0
            out.append({"t": re.sub(r"\s*Collection$", "", c.get("title") or "").strip(),
                        "have": sorted(got, key=key), "miss": sorted(missing, key=key)})
    return sorted(out, key=lambda s: (len(s["miss"]), norm(s["t"])))


def seerr_requests(cfg):
    h = {"X-Api-Key": cfg.seerr_api_key}
    lang = cfg.languages[0] if cfg.languages else "en"
    out = []
    for flt, status in (("pending", "pending"), ("processing", "processing")):
        r = http(f"{cfg.seerr_url}/api/v1/request?" + qs(take=200, filter=flt), h, timeout=cfg.timeout)
        for q in r.get("results") or []:
            m = q.get("media") or {}
            kind, tmdb = m.get("mediaType"), m.get("tmdbId")
            if not tmdb:
                continue
            title, year = str(tmdb), ""
            try:
                d = http(f"{cfg.seerr_url}/api/v1/{'movie' if kind == 'movie' else 'tv'}/{tmdb}?" + qs(language=lang), h,
                         timeout=cfg.timeout)
                title = d.get("title") or d.get("name") or title
                year = (d.get("releaseDate") or d.get("firstAirDate") or "")[:4]
            except Exception:
                pass
            out.append({"t": title, "a": year, "type": "movie" if kind == "movie" else "show", "status": status,
                        "by": (q.get("requestedBy") or {}).get("displayName") or "", "d": (q.get("createdAt") or "")[:10]})
    return sorted(out, key=lambda x: x["d"], reverse=True)
