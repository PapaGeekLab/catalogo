"""Builds catalog.json from every configured source.

Rules:
- read-only: sources are only queried, nothing is ever changed on your servers;
- a source that fails keeps the previous list (marked "stale") instead of emptying the app;
- history.json remembers when each item was first seen, for the "New" and "Gone" pages.
"""
import json
import os
import time

from . import __version__
from .sources import arr, folders, games, music, reading
from .sources.jellyfin import Jellyfin
from .util import norm


def count(section):
    if section is None:
        return 0
    if isinstance(section, dict) and "movies" in section:
        return len(section["movies"]) + len(section["shows"])
    if isinstance(section, list):
        n = 0
        for x in section:
            if "consoles" in x:
                n += sum(len(c["games"]) for c in x["consoles"])
            elif "groups" in x:
                n += sum(len(g["items"]) for g in x["groups"])
            elif "albums" in x:
                n += len(x["albums"])
            else:
                n += 1
        return n
    if isinstance(section, dict) and "groups" in section:
        return sum(len(g["items"]) for g in section["groups"])
    return 0


class Builder:
    def __init__(self, cfg):
        self.cfg = cfg
        self.out = os.path.join(cfg.data_dir, "catalog.json")
        self.hist = os.path.join(cfg.data_dir, "history.json")
        self.covers = os.path.join(cfg.data_dir, "covers")

    def load(self, path):
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def build(self):
        os.makedirs(self.covers, exist_ok=True)
        if self.cfg.demo:
            from .demo import demo_catalog
            cat = demo_catalog(self.covers, self.cfg)
        else:
            cat = self.real()
        cat["app"] = {"title": self.cfg.title, "version": __version__, "languages": self.cfg.languages,
                      "demo": self.cfg.demo, "refresh_hours": self.cfg.refresh_hours}
        tmp = self.out + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(cat, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, self.out)
        return cat

    def real(self):
        cfg, old = self.cfg, self.load(self.out)
        on = cfg.enabled()
        cat = {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": 1, "sources": {}}
        src = cat["sources"]

        def run(name, fn, fallback=None, counter=count):
            t0 = time.time()
            try:
                res = fn()
                src[name] = {"ok": True, "items": counter(res), "ms": int((time.time() - t0) * 1000)}
                return res
            except Exception as e:  # one broken source never stops the others
                src[name] = {"ok": False, "error": str(e)[:300], "stale": fallback is not None}
                return fallback

        # ---- movies and shows ----
        video = None
        if on["jellyfin"]:
            video = run("jellyfin", Jellyfin(cfg, self.covers).read, old.get("video"))
            fresh = src["jellyfin"]["ok"]
            if video and fresh and on["sonarr"]:
                run("sonarr", lambda: arr.apply_sonarr(video["shows"], arr.sonarr_seasons(cfg)) or video["shows"],
                    True, lambda shows: sum(1 for s in shows if s.get("sonarr")))
            if video and fresh and on["radarr"]:
                video["sagas"] = run("radarr", lambda: arr.radarr_sagas(cfg, video["movies"]),
                                     (old.get("video") or {}).get("sagas") or [], len)
            for s in (video or {}).get("shows", []):
                s.pop("codes", None)
        cat["video"] = video

        # ---- games ----
        if on["romm"]:
            cat["games"] = run("romm", lambda: games.from_romm(cfg), old.get("games"))
        elif on["roms_dir"]:
            cat["games"] = run("roms_dir", lambda: games.from_folder(cfg.roms_dir), old.get("games"))

        # ---- reading (Kavita + Audiobookshelf), each part tagged with its source so a failure keeps only its own part ----
        books, old_books = [], old.get("books") or []
        for name, fn in (("kavita", reading.kavita), ("audiobookshelf", reading.audiobookshelf)):
            if on[name]:
                part = run(name, lambda fn=fn: fn(cfg), [b for b in old_books if b.get("src") == name])
                for b in part or []:
                    b["src"] = name
                books += part or []
        cat["books"] = books or None

        if on["navidrome"]:
            cat["music"] = run("navidrome", lambda: music.navidrome(cfg), old.get("music"))

        cols = []
        old_cols = {c.get("name"): c for c in old.get("collections") or []}
        for name, path in cfg.folders:
            c = run("folder:" + name, lambda n=name, p=path: folders.collection(n, p), old_cols.get(name))
            if c:
                cols.append(c)
        cat["collections"] = cols or None

        if on["seerr"]:
            cat["requests"] = run("seerr", lambda: arr.seerr_requests(cfg), old.get("requests"), len)

        failed = [n for n, s in src.items() if not s["ok"]]
        try:
            cat["news"], cat["gone"] = self.history(cat, failed)
        except Exception as e:
            src["history"] = {"ok": False, "error": str(e)[:300]}
        return cat

    # ---------- history ----------
    @staticmethod
    def keys(cat):
        """{stable key: (group, title, detail, link)}. Names, not file dates: moving files never makes things 'new'."""
        out = {}
        v = cat.get("video") or {}
        for i, m in enumerate(v.get("movies") or []):
            out["F:%s" % (m.get("tmdb") or f"{norm(m['t'])}:{m.get('a')}")] = ("movies", m["t"], m.get("lib", ""), f"#/movie/{i}")
        for i, s in enumerate(v.get("shows") or []):
            out[f"S:{norm(s['t'])}:{s.get('neps', 0)}"] = ("shows", s["t"], f"{s.get('neps', 0)} ep.", f"#/show/{i}")
        for mk in cat.get("games") or []:
            for c in mk["consoles"]:
                for g in c["games"]:
                    out[f"G:{c['id']}:{norm(g['t'])}"] = ("games", g["t"], c["name"], f"#/games/{mk['maker']}/{c['id']}")
        for b in cat.get("books") or []:
            for g in b["groups"]:
                for it in g["items"]:
                    out[f"B:{b['kind']}:{norm(g['name'])}:{norm(it['t'])}"] = (b["kind"], it["t"], g["name"], f"#/books/{b['kind']}/{g['name']}")
        for i, a in enumerate(cat.get("music") or []):
            for al in a["albums"]:
                out[f"M:{norm(a['t'])}:{norm(al['t'])}"] = ("music", al["t"], a["t"], f"#/music/{i}")
        for c in cat.get("collections") or []:
            for g in c["groups"]:
                for it in g["items"]:
                    out[f"C:{norm(c['name'])}:{norm(g['name'])}:{norm(it['t'])}"] = ("collection", it["t"], g["name"], f"#/collection/{c['name']}/{g['name']}")
        return out

    def history(self, cat, failed):
        today = time.strftime("%Y-%m-%d")
        h = self.load(self.hist)
        first = not h.get("seen")
        seen, gone, info = h.get("seen", {}), h.get("gone", []), h.get("info", {})
        now = self.keys(cat)
        prefixes = {"jellyfin": ("F:", "S:"), "romm": ("G:",), "roms_dir": ("G:",), "kavita": ("B:",),
                    "audiobookshelf": ("B:",), "navidrome": ("M:",)}
        skip = tuple(p for n in failed for p in prefixes.get(n, ("C:",) if n.startswith("folder:") else ()))
        for k in now:
            if k not in seen:
                seen[k] = "2000-01-01" if first else today  # first run: everything was already there
        vanished = [k for k in seen if k not in now and not (skip and k.startswith(skip))]
        # a show whose episode count changed gets a new key: that is "more episodes", not "gone"
        renamed = {k.rsplit(":", 1)[0] for k in now if k.startswith("S:")}
        for k in vanished:
            if not (k.startswith("S:") and k.rsplit(":", 1)[0] in renamed) and k in info:
                gone.append({"d": today, "g": info[k][0], "t": info[k][1], "x": info[k][2]})
            del seen[k]
        if len(vanished) > 2000:  # a missing disk, not a clean-up: keep one warning line instead of thousands
            gone = [g for g in gone if g["d"] != today] + [{"d": today, "g": "warning", "t": str(len(vanished)), "x": "disk"}]
        limit = time.strftime("%Y-%m-%d", time.localtime(time.time() - 60 * 86400))
        gone = [g for g in gone if g["d"] >= limit][-1500:]
        tmp = self.hist + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"seen": seen, "gone": gone, "info": {k: list(v[:3]) for k, v in now.items()}}, fh,
                      ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, self.hist)
        since = time.strftime("%Y-%m-%d", time.localtime(time.time() - 14 * 86400))
        new = sorted(([seen[k], *now[k]] for k in now if seen[k] >= since), key=lambda x: x[0], reverse=True)[:800]
        return [{"d": d, "g": g, "t": t, "x": x, "h": l} for d, g, t, x, l in new], gone
