"""Music from Navidrome (or any Subsonic-compatible server). Read-only."""
import hashlib
import secrets

from ..util import SourceError, http, mark_duplicates, norm, qs


def navidrome(cfg):
    salt = secrets.token_hex(6)
    auth = dict(u=cfg.navidrome_username, t=hashlib.md5((cfg.navidrome_password + salt).encode()).hexdigest(), s=salt,
                v="1.16.1", c="catalogo", f="json")
    artists, offset = {}, 0
    while True:
        r = http(f"{cfg.navidrome_url}/rest/getAlbumList2?" + qs(type="alphabeticalByArtist", size=500, offset=offset, **auth),
                 timeout=cfg.timeout).get("subsonic-response") or {}
        if r.get("status") != "ok":
            raise SourceError("Navidrome refused the login (" + str((r.get("error") or {}).get("message", "?")) + ")")
        albums = (r.get("albumList2") or {}).get("album") or []
        for a in albums:
            name = a.get("artist") or "?"
            artists.setdefault(name, []).append({"t": a.get("name") or "?", "n": a.get("songCount") or 0,
                                                 **({"a": a["year"]} if a.get("year") else {})})
        offset += len(albums)
        if len(albums) < 500:
            break
    out = [{"t": k, "albums": sorted(v, key=lambda x: norm(x["t"]))} for k, v in artists.items()]
    all_albums = [al for ar in out for al in ar["albums"]]
    mark_duplicates(all_albums, lambda x: norm(x["t"]))
    return sorted(out, key=lambda x: norm(x["t"]))
