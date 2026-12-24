"""Demo mode (DEMO=true): an invented catalogue, so you can try the app without any server.
Every title, name and poster here is made up and drawn by this file."""
import hashlib
import os
import random
import time
from xml.sax.saxutils import escape

A = ["Silent", "Paper", "Copper", "Hollow", "Velvet", "Northern", "Glass", "Little", "Crimson", "Wandering", "Lost",
     "Midnight", "Seventh", "Painted", "Quiet", "Electric", "Hidden", "Last", "Golden", "Distant", "Broken", "Clockwork"]
B = ["Harbor", "Orchard", "Lantern", "Comet", "Garden", "Signal", "Kingdom", "Fox", "River", "Engine", "Island",
     "Meadow", "Tower", "Voyage", "Owl", "Atlas", "Moth", "Canyon", "Parade", "Workshop", "Whale", "Lighthouse"]
C = ["of the Sun", "Returns", "in Winter", "and the Sea", "Forever", "at Dawn", "Rising", "Below", "Unbound", "of Tomorrow"]
GAME_A = ["Turbo", "Pixel", "Mega", "Cosmic", "Ninja", "Rocket", "Dungeon", "Super", "Hyper", "Retro", "Dragon", "Neon"]
GAME_B = ["Badger", "Raccoon", "Kart", "Quest", "Racer", "Knights", "Golf", "Islands", "Blaster", "Puzzle", "Soccer", "Tactics"]
GAME_C = ["", " II", " 3", " Deluxe", " Adventure", " Rally", " World", " Legends", " Party", " Zero"]
REGIONS = ["(Europe)", "(USA)", "(Japan)", "(World)", "(Portugal)", "(Europe) (Rev 1)", "(USA) (Beta)"]
PALETTES = [("#1d3b6e", "#e8b04a"), ("#3c1d4f", "#f07a5a"), ("#0f4c45", "#9fe0a8"), ("#4a2511", "#f2c879"),
            ("#132a4a", "#8cc7ff"), ("#40102a", "#ff9ec4"), ("#1e3d1e", "#e6e07a"), ("#2b2b44", "#c2b7ff")]


def poster(path, title, seed):
    """An invented poster: gradient sky, a moon, hills and the title. Pure SVG, nothing borrowed."""
    r = random.Random(seed)
    bg, fg = r.choice(PALETTES)
    words = title.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) > 11 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    cx, cy, rad = r.randint(60, 180), r.randint(70, 130), r.randint(18, 34)
    hills = "".join(
        f'<path d="M0 {260 + i * 25} Q {r.randint(40, 200)} {200 + i * 25} 240 {250 + i * 25} L240 360 L0 360Z" fill="{fg}" opacity="{0.18 + i * 0.16:.2f}"/>'
        for i in range(3))
    text = "".join(f'<text x="120" y="{215 + i * 26 - len(lines) * 12}" text-anchor="middle">{escape(l)}</text>'
                   for i, l in enumerate(lines[:3]))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 360"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="{bg}"/><stop offset="1" stop-color="#05070f"/></linearGradient></defs>'
           f'<rect width="240" height="360" fill="url(#g)"/><circle cx="{cx}" cy="{cy}" r="{rad}" fill="{fg}" opacity=".9"/>'
           f'{hills}<g font-family="Georgia,serif" font-size="22" font-weight="700" fill="#fff">{text}</g></svg>')
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)


def demo_catalog(covers_dir, cfg):
    r = random.Random(42)
    os.makedirs(covers_dir, exist_ok=True)
    used = set()

    def title(extra=True):
        while True:
            t = f"The {r.choice(A)} {r.choice(B)}" + (f" {r.choice(C)}" if extra and r.random() < .35 else "")
            if r.random() < .3:
                t = f"{r.choice(A)} {r.choice(B)}"
            if t not in used:
                used.add(t)
                return t

    def cover(t):
        name = "demo-" + hashlib.md5(t.encode()).hexdigest()[:10] + ".svg"
        p = os.path.join(covers_dir, name)
        if not os.path.exists(p):
            poster(p, t, t)
        return name

    def quality():
        res = r.choices(["4K", "1080p", "720p", "SD"], [2, 6, 2, 1])[0]
        au = sorted(set(r.choices(["en", "pt", "fr", "ja", "es"], [6, 3, 2, 2, 1], k=r.randint(1, 2))))
        le = sorted(set(r.choices(["en", "pt", "fr", "es"], k=r.randint(0, 3))))
        q = {"r": res, "au": au, "le": le}
        if res == "4K" and r.random() < .6:
            q["hdr"] = 1
        mine = set(cfg.languages)
        if not (mine & set(au)) and (mine & set(le)):
            q["sub"] = 1
        return q

    profiles = ["Alex", "Sam", "Robin"]
    libs = {"Movies": "movies", "Kids Movies": "movies", "Anime Movies": "movies", "TV Shows": "shows", "Anime": "shows", "Cartoons": "shows"}
    movies, shows = [], []
    for i in range(140):
        t = title()
        lib = r.choices(["Movies", "Kids Movies", "Anime Movies"], [6, 3, 1])[0]
        m = {"t": t, "a": r.randint(1975, 2026), "lib": lib, "id": f"m{i}", "tmdb": str(900000 + i), "cover": cover(t),
             "size": r.randint(700, 60000) * 2 ** 20, "q": quality()}
        seen = [p for p in range(3) if r.random() < .25]
        if seen:
            m["v"] = seen
        movies.append(m)
    for t in r.sample([m for m in movies if m["lib"] == "Movies"], 4):  # a few duplicates, on purpose
        movies.append({**t, "id": t["id"] + "b", "q": {**t["q"], "r": "720p"}, "size": t["size"] // 3})
    for i in range(36):
        t = title(False)
        lib = r.choices(["TV Shows", "Anime", "Cartoons"], [5, 3, 2])[0]
        seasons, miss, neps = [], [], 0
        for sn in range(1, r.randint(2, 7)):
            n = r.randint(6, 24)
            f = 0 if r.random() < .7 else r.choice([1, 2, r.randint(1, n), n])
            seasons.append({"s": sn, "n": n, "f": f})
            neps += n - f
            if f:
                miss.append({"s": sn, "all": 1, "n": n} if f == n else {"s": sn, "e": sorted(r.sample(range(1, n + 1), f))})
        s = {"t": t, "a": r.randint(1990, 2026), "lib": lib, "id": f"s{i}", "cover": cover(t), "neps": neps,
             "size": neps * r.randint(200, 1500) * 2 ** 20, "q": quality(), "seasons": seasons, "miss": miss, "sonarr": 1,
             "status": r.choice(["ended", "continuing"])}
        v = {str(p): r.randint(1, neps) for p in range(3) if r.random() < .3 and neps}
        if v:
            s["v"] = v
        shows.append(s)
    for m in movies:
        k = m["tmdb"]
        m.pop("dup", None)
        n = sum(1 for x in movies if x["tmdb"] == k)
        if n > 1:
            m["dup"] = n
    movies.sort(key=lambda m: m["t"].lower())
    shows.sort(key=lambda s: s["t"].lower())
    idx = {m["tmdb"]: i for i, m in enumerate(movies)}
    sagas = []
    for i in range(9):
        base = f"{r.choice(A)} {r.choice(B)}"
        have = [movies[idx[m["tmdb"]]] for m in r.sample(movies, r.randint(1, 3))]
        sagas.append({"t": base, "have": [{"t": h["t"], "a": h["a"], "i": idx[h["tmdb"]]} for h in have],
                      "miss": [{"t": f"{base} {n}", "a": 2000 + n * 3, "tmdb": 990000 + i * 10 + n} for n in range(2, 2 + r.randint(1, 3))]})
    video = {"libraries": [{"name": k, "type": v, "count": sum(1 for x in (movies if v == "movies" else shows) if x["lib"] == k)}
                           for k, v in libs.items()],
             "movies": movies, "shows": shows, "sagas": sorted(sagas, key=lambda s: len(s["miss"])), "profiles": profiles,
             "jellyfin": None}

    consoles = {"snes": 140, "genesis": 110, "gba": 90, "psx": 60, "n64": 45, "nes": 120, "gamegear": 30, "ps2": 0,
                "neogeoaes": 25, "dos": 35, "arcade": 80, "atari2600": 40}
    from .sources.games import CONSOLES, group
    per = []
    for slug, n in consoles.items():
        names = set()
        while len(names) < n:
            names.add(f"{r.choice(GAME_A)} {r.choice(GAME_B)}{r.choice(GAME_C)}")
        lst = []
        for g in sorted(names):
            for reg in (r.sample(REGIONS, 2) if r.random() < .12 else [r.choice(REGIONS[:5])]):
                lst.append({"t": f"{g} {reg}", "size": r.randint(64, 8192) * 1024, **({"nocover": 1} if r.random() < .08 else {})})
        per.append({"id": slug, "name": CONSOLES[slug][1], "games": lst})
    games = group(per)

    def books(n, langs):
        out = []
        for lang in langs:
            items = [{"t": title()} for _ in range(n)]
            out.append({"name": lang, "items": items})
        return out

    reading = [{"kind": "books", "src": "demo", "groups": books(40, ["English", "Português", "Français"])},
               {"kind": "comics", "src": "demo", "groups": books(25, ["Comics"])},
               {"kind": "manga", "src": "demo", "groups": books(20, ["Manga (EN)", "Manga (PT)"])},
               {"kind": "audiobooks", "src": "demo", "groups": [{"name": "Audiobooks", "items": [
                   {"t": title(), "by": f"{r.choice(['Ana', 'Ben', 'Clara', 'Dev', 'Eli'])} {r.choice(['Moss', 'Reed', 'Stone', 'Vale'])}",
                    "size": r.randint(100, 900) * 2 ** 20} for _ in range(18)]}]}]
    reading[0]["groups"][0]["items"].append(dict(reading[0]["groups"][0]["items"][3]))
    reading[0]["groups"][0]["items"][3]["dup"] = reading[0]["groups"][0]["items"][-1]["dup"] = 2

    music = []
    for _ in range(28):
        artist = f"{r.choice(['The', 'DJ', 'Los', ''])} {r.choice(B)} {r.choice(['Band', 'Collective', 'Trio', 'Club', ''])}".strip()
        albums = [{"t": f"{r.choice(A)} {r.choice(B)}", "n": r.choice([1, 2, 9, 10, 11, 12, 14]), "a": r.randint(1970, 2026)}
                  for _ in range(r.randint(1, 6))]
        music.append({"t": " ".join(artist.split()), "albums": albums})
    music.sort(key=lambda a: a["t"].lower())

    collections = [{"name": "Activities", "groups": [
        {"name": g, "items": [{"t": f"{title(False)}.pdf", "n": 1, "size": r.randint(100, 9000) * 1024} for _ in range(r.randint(5, 15))]}
        for g in ("Colouring pages", "Puzzles", "Science at home", "Paper crafts")]}]

    today = time.time()
    day = lambda k: time.strftime("%Y-%m-%d", time.localtime(today - k * 86400))
    news = []
    for k in range(10):
        m = r.randrange(len(movies))
        news.append({"d": day(k), "g": "movies", "t": movies[m]["t"], "x": movies[m]["lib"], "h": f"#/movie/{m}"})
        s = r.randrange(len(shows))
        news.append({"d": day(k), "g": "shows", "t": shows[s]["t"], "x": f"{shows[s]['neps']} ep.", "h": f"#/show/{s}"})
    news.append({"d": day(1), "g": "games", "t": "Turbo Badger Rally (Europe)", "x": "Mega Drive / Genesis", "h": "#/games/Sega/genesis"})
    gone = [{"d": day(3), "g": "movies", "t": "The Copper Fox (old copy)", "x": "Movies"},
            {"d": day(9), "g": "games", "t": "Pixel Golf (Japan)", "x": "Super Nintendo"}]
    requests = [{"t": title(), "a": "2025", "type": "movie", "status": "pending", "by": "Sam", "d": day(2)},
                {"t": title(False), "a": "2024", "type": "show", "status": "processing", "by": "Robin", "d": day(5)}]
    from .builder import count
    n_books = lambda kinds: count([b for b in reading if b["kind"] in kinds])
    items = {"jellyfin": count(video), "sonarr": len(shows), "radarr": len(sagas), "seerr": len(requests),
             "romm": count(games), "kavita": n_books(("books", "comics", "manga")), "audiobookshelf": n_books(("audiobooks",)),
             "navidrome": count(music), "folder:Activities": count(collections)}
    sources = {n: {"ok": True, "items": k, "ms": r.randint(80, 900)} for n, k in items.items()}
    return {"generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": 1, "sources": sources, "video": video,
            "games": games, "books": reading, "music": music, "collections": collections, "requests": requests,
            "news": sorted(news, key=lambda x: x["d"], reverse=True), "gone": gone}
