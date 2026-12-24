"""Jellyfin: movies and shows (read-only). Needs an API key (Dashboard > API Keys)."""
import collections
import os

from ..util import SourceError, http, lang2, mark_duplicates, norm, qs


class Jellyfin:
    def __init__(self, cfg, covers_dir):
        self.cfg = cfg
        self.base = cfg.jellyfin_url
        self.h = {"Authorization": f'MediaBrowser Token="{cfg.jellyfin_api_key}"', "X-Emby-Token": cfg.jellyfin_api_key}
        self.covers_dir = covers_dir

    def get(self, path, **params):
        return http(f"{self.base}{path}" + ("?" + qs(**params) if params else ""), self.h, timeout=self.cfg.timeout)

    # ---------- quality ----------
    def quality(self, sources, q=None):
        q = q if q is not None else {"w": 0, "hdr": False, "au": set(), "le": set()}
        for src in sources or []:
            for s in src.get("MediaStreams") or []:
                t = s.get("Type")
                if t == "Video" and not s.get("IsExternal"):
                    q["w"] = max(q["w"], s.get("Width") or 0)
                    rng = (s.get("VideoRange") or "").upper() + (s.get("VideoRangeType") or "").upper()
                    if "HDR" in rng or "DOVI" in rng:
                        q["hdr"] = True
                elif t == "Audio":
                    lang = lang2(s.get("Language"))
                    if lang:
                        q["au"].add(lang)
                elif t == "Subtitle":
                    lang = lang2(s.get("Language"))
                    if lang:
                        q["le"].add(lang)
            break  # first version only
        return q

    def summary(self, q):
        w = q["w"]
        out = {"r": "4K" if w >= 3200 else "1080p" if w >= 1800 else "720p" if w >= 1200 else "SD" if w else None,
               "au": sorted(q["au"]), "le": sorted(q["le"])}
        if q["hdr"]:
            out["hdr"] = 1
        mine = set(self.cfg.languages)
        if out["au"] and not (mine & set(out["au"])) and (mine & set(out["le"])):
            out["sub"] = 1  # original audio + subtitles in one of my languages
        return out

    @staticmethod
    def size(sources):
        for src in sources or []:
            return src.get("Size") or 0
        return 0

    # ---------- covers ----------
    def cover(self, iid, tag):
        """Small poster kept in DATA_DIR/covers; downloaded again only when Jellyfin changes it."""
        if not tag:
            return None
        name = f"jf-{iid}.jpg"
        path, tagfile = os.path.join(self.covers_dir, name), os.path.join(self.covers_dir, f"jf-{iid}.tag")
        try:
            if os.path.exists(path) and os.path.exists(tagfile):
                with open(tagfile, encoding="utf-8") as fh:
                    if fh.read() == tag:
                        return name
            data = http(f"{self.base}/Items/{iid}/Images/Primary?" + qs(maxWidth=240, quality=80, tag=tag), self.h,
                        timeout=self.cfg.timeout, raw=True)
            with open(path + ".tmp", "wb") as fh:
                fh.write(data)
            os.replace(path + ".tmp", path)
            with open(tagfile, "w", encoding="utf-8") as fh:
                fh.write(tag)
            return name
        except (SourceError, OSError):
            return name if os.path.exists(path) else None

    # ---------- main ----------
    def read(self):
        users = [u for u in self.get("/Users") if not (u.get("Policy") or {}).get("IsDisabled")]
        if not users:
            raise SourceError("Jellyfin has no active user")
        uid = users[0]["Id"]
        folders = [f for f in self.get("/Library/VirtualFolders") if f.get("CollectionType") in ("movies", "tvshows")]
        if self.cfg.jellyfin_libraries:
            wanted = {norm(x) for x in self.cfg.jellyfin_libraries}
            folders = [f for f in folders if norm(f["Name"]) in wanted]
        os.makedirs(self.covers_dir, exist_ok=True)
        movies, shows, libs, ids = [], [], [], {}
        for f in folders:
            kind = "movies" if f["CollectionType"] == "movies" else "shows"
            typ = "Movie" if kind == "movies" else "Series"
            fields = "ProviderIds,ProductionYear,OfficialRating" + (",MediaSources" if typ == "Movie" else ",Status")
            items = self.get("/Items", userId=uid, ParentId=f.get("ItemId"), Recursive="true", IncludeItemTypes=typ,
                             CollapseBoxSetItems="false", EnableUserData="false", Fields=fields)["Items"]
            libs.append({"name": f["Name"], "type": kind, "count": len(items)})
            for it in items:
                prov = it.get("ProviderIds") or {}
                base = {"t": it.get("Name") or "?", "a": it.get("ProductionYear"), "lib": f["Name"], "id": it["Id"],
                        "cover": self.cover(it["Id"], (it.get("ImageTags") or {}).get("Primary"))}
                if it.get("OfficialRating"):
                    base["rating"] = it["OfficialRating"]
                if typ == "Movie":
                    base.update(tmdb=prov.get("Tmdb"), size=self.size(it.get("MediaSources")),
                                q=self.summary(self.quality(it.get("MediaSources"))))
                    movies.append(base)
                else:
                    base.update(tvdb=prov.get("Tvdb"), status=(it.get("Status") or "").lower() or None)
                    ids[it["Id"]] = base
                    shows.append(base)
        self.episodes(uid, ids)
        mark_duplicates(movies, lambda m: m.get("tmdb") or f"{norm(m['t'])}:{m.get('a')}")
        profiles = []
        if self.cfg.jellyfin_watched:
            profiles = self.watched(users, movies, ids)
        info = self.get("/System/Info")
        self.cleanup({x.get("cover") for x in movies + shows})
        return {
            "libraries": libs,
            "movies": sorted(movies, key=lambda m: norm(m["t"])),
            "shows": sorted(shows, key=lambda s: norm(s["t"])),
            "profiles": profiles,
            "jellyfin": {"url": self.cfg.jellyfin_public_url, "server": info.get("Id")} if self.cfg.jellyfin_public_url else None,
        }

    def episodes(self, uid, shows):
        """Counts episodes per show (SxxEyy codes kept for the missing-episodes check), size and quality."""
        q, start = collections.defaultdict(lambda: None), 0
        for s in shows.values():
            s["codes"], s["size"], s["neps"] = set(), 0, 0
        while True:
            r = self.get("/Items", userId=uid, Recursive="true", IncludeItemTypes="Episode", Fields="MediaSources",
                         EnableImages="false", EnableUserData="false", StartIndex=start, Limit=1000)
            for e in r.get("Items") or []:
                s = shows.get(e.get("SeriesId"))
                if not s or e.get("LocationType") == "Virtual":
                    continue
                s["neps"] += 1
                s["size"] += self.size(e.get("MediaSources"))
                if e.get("ParentIndexNumber") is not None and e.get("IndexNumber") is not None:
                    for n in range(e["IndexNumber"], (e.get("IndexNumberEnd") or e["IndexNumber"]) + 1):
                        s["codes"].add((e["ParentIndexNumber"], n))
                q[e["SeriesId"]] = self.quality(e.get("MediaSources"), q[e["SeriesId"]])
            start += 1000
            if start >= (r.get("TotalRecordCount") or 0) or not r.get("Items"):
                break
        for sid, s in shows.items():
            if q[sid]:
                s["q"] = self.summary(q[sid])
            per = collections.Counter(se for se, _ in s["codes"] if se > 0)
            s["seasons"] = [{"s": se, "have": n} for se, n in sorted(per.items())]

    def watched(self, users, movies, shows):
        by_id = {m["id"]: m for m in movies}
        names = []
        for n, u in enumerate(users):
            names.append(u["Name"])
            for it in self.get("/Items", userId=u["Id"], Recursive="true", IncludeItemTypes="Movie", IsPlayed="true",
                               EnableImages="false")["Items"]:
                m = by_id.get(it["Id"])
                if m is not None:
                    m.setdefault("v", []).append(n)
            for it in self.get("/Items", userId=u["Id"], Recursive="true", IncludeItemTypes="Series",
                               EnableImages="false")["Items"]:
                s = shows.get(it["Id"])
                if not s or not s.get("neps"):
                    continue
                ud = it.get("UserData") or {}
                seen = s["neps"] if ud.get("Played") else max(0, s["neps"] - (ud.get("UnplayedItemCount") or 0))
                if seen:
                    s.setdefault("v", {})[str(n)] = seen
        return names

    def cleanup(self, keep):
        try:
            for f in os.listdir(self.covers_dir):
                if f.startswith("jf-") and f.endswith(".jpg") and f not in keep:
                    for e in (f, f[:-4] + ".tag"):
                        try:
                            os.remove(os.path.join(self.covers_dir, e))
                        except OSError:
                            pass
        except OSError:
            pass
