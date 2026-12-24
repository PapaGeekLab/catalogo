"""Games, grouped by maker then console: from RomM (API) or from a plain folder of ROMs (one sub-folder per console)."""
import base64
import os

from ..util import SourceError, http, mark_duplicates, qs, title_key

# folder / RomM slug -> (maker, name). Unknown slugs land in "Other" with their own name.
CONSOLES = {
    "nes": ("Nintendo", "NES"), "famicom": ("Nintendo", "Famicom"), "fds": ("Nintendo", "Famicom Disk System"),
    "snes": ("Nintendo", "Super Nintendo"), "sfam": ("Nintendo", "Super Famicom"), "n64": ("Nintendo", "Nintendo 64"),
    "ngc": ("Nintendo", "GameCube"), "gc": ("Nintendo", "GameCube"), "wii": ("Nintendo", "Wii"), "wiiu": ("Nintendo", "Wii U"),
    "switch": ("Nintendo", "Switch"), "gb": ("Nintendo", "Game Boy"), "gbc": ("Nintendo", "Game Boy Color"),
    "gba": ("Nintendo", "Game Boy Advance"), "nds": ("Nintendo", "Nintendo DS"), "3ds": ("Nintendo", "Nintendo 3DS"),
    "n3ds": ("Nintendo", "Nintendo 3DS"), "virtualboy": ("Nintendo", "Virtual Boy"), "pokemon-mini": ("Nintendo", "Pokémon mini"),
    "psx": ("Sony", "PlayStation"), "ps": ("Sony", "PlayStation"), "ps2": ("Sony", "PlayStation 2"),
    "ps3": ("Sony", "PlayStation 3"), "psp": ("Sony", "PSP"), "psvita": ("Sony", "PS Vita"),
    "ps4": ("Sony", "PlayStation 4"), "ps5": ("Sony", "PlayStation 5"),
    "sg1000": ("Sega", "SG-1000"), "sms": ("Sega", "Master System"), "genesis": ("Sega", "Mega Drive / Genesis"),
    "genesis-slash-megadrive": ("Sega", "Mega Drive / Genesis"), "megadrive": ("Sega", "Mega Drive / Genesis"),
    "gamegear": ("Sega", "Game Gear"), "segacd": ("Sega", "Mega-CD"), "sega32": ("Sega", "32X"), "sega32x": ("Sega", "32X"),
    "saturn": ("Sega", "Saturn"), "dc": ("Sega", "Dreamcast"), "dreamcast": ("Sega", "Dreamcast"),
    "neogeoaes": ("SNK", "Neo Geo"), "neogeo": ("SNK", "Neo Geo"), "neogeocd": ("SNK", "Neo Geo CD"),
    "ngp": ("SNK", "Neo Geo Pocket"), "ngpc": ("SNK", "Neo Geo Pocket Color"),
    "xbox": ("Microsoft", "Xbox"), "xbox360": ("Microsoft", "Xbox 360"), "xboxone": ("Microsoft", "Xbox One"),
    "arcade": ("Arcade", "Arcade"), "mame": ("Arcade", "MAME"), "fbneo": ("Arcade", "FinalBurn Neo"),
    "cps1": ("Arcade", "Capcom CPS-1"), "cps2": ("Arcade", "Capcom CPS-2"), "cps3": ("Arcade", "Capcom CPS-3"),
    "atari2600": ("Atari", "Atari 2600"), "atari5200": ("Atari", "Atari 5200"), "atari7800": ("Atari", "Atari 7800"),
    "atari800": ("Atari", "Atari 800"), "lynx": ("Atari", "Lynx"), "jaguar": ("Atari", "Jaguar"), "atari-st": ("Atari", "Atari ST"),
    "tg16": ("NEC", "PC Engine / TurboGrafx-16"), "pce": ("NEC", "PC Engine / TurboGrafx-16"),
    "turbografx-cd": ("NEC", "PC Engine CD"), "pc-9800-series": ("NEC", "PC-98"),
    "win": ("PC", "Windows"), "windows": ("PC", "Windows"), "dos": ("PC", "MS-DOS"),
    "acpc": ("Computers", "Amstrad CPC"), "c64": ("Computers", "Commodore 64"), "amiga": ("Computers", "Amiga"),
    "msx": ("Computers", "MSX"), "msx2": ("Computers", "MSX2"), "zxspectrum": ("Computers", "ZX Spectrum"),
    "zxs": ("Computers", "ZX Spectrum"), "apple2": ("Computers", "Apple II"),
    "3do": ("Other", "3DO"), "cdi": ("Other", "CD-i"), "colecovision": ("Other", "ColecoVision"),
    "intellivision": ("Other", "Intellivision"), "vectrex": ("Other", "Vectrex"), "wonderswan": ("Other", "WonderSwan"),
    "wonderswan-color": ("Other", "WonderSwan Color"), "ngage": ("Other", "N-Gage"), "openbor": ("Other", "OpenBOR"),
}
MAKERS = ["Sony", "Nintendo", "Sega", "Microsoft", "SNK", "Arcade", "Atari", "NEC", "PC", "Computers", "Other"]


def game_name(filename):
    base = filename.rsplit(".", 1)[0] if "." in filename[-6:] else filename
    return " ".join(base.split())


def group(per_console):
    """[{id, name, games}] -> [{maker, consoles:[...]}] in a stable order."""
    makers = {}
    order = {slug: i for i, slug in enumerate(CONSOLES)}
    for c in per_console:
        maker, name = CONSOLES.get(c["id"], ("Other", c.get("name") or c["id"]))
        c["name"] = c.get("name") or name
        mark_duplicates(c["games"], lambda g: title_key(g["t"]))
        makers.setdefault(maker, []).append(c)
    out = []
    for m in MAKERS + sorted(set(makers) - set(MAKERS)):
        if makers.get(m):
            out.append({"maker": m, "consoles": sorted(makers[m], key=lambda c: (order.get(c["id"], 999), c["name"]))})
    return out


def from_folder(path):
    if not os.path.isdir(path):
        raise SourceError(f"ROMS_DIR {path} is not a folder (is the volume mounted?)")
    consoles = []
    for d in sorted(os.listdir(path)):
        p = os.path.join(path, d)
        if d.startswith(".") or not os.path.isdir(p):
            continue
        games = []
        for f in sorted(os.listdir(p)):
            if f.startswith("."):
                continue
            fp = os.path.join(p, f)
            try:
                size = os.path.getsize(fp) if os.path.isfile(fp) else sum(
                    os.path.getsize(os.path.join(r, x)) for r, _, fs in os.walk(fp) for x in fs)
            except OSError:
                size = 0
            games.append({"t": game_name(f), "size": size})
        consoles.append({"id": d.lower(), "name": CONSOLES.get(d.lower(), (None, d))[1], "games": games})
    return group(consoles)


def from_romm(cfg):
    if cfg.romm_token:
        h = {"Authorization": f"Bearer {cfg.romm_token}"}
    else:
        h = {"Authorization": "Basic " + base64.b64encode(f"{cfg.romm_username}:{cfg.romm_password}".encode()).decode()}
    base = cfg.romm_url
    consoles = []
    for p in http(f"{base}/api/platforms", h, timeout=cfg.timeout):
        if not p.get("rom_count", 1):
            continue
        games, offset = [], 0
        while True:
            r = http(f"{base}/api/roms?" + qs(platform_id=p["id"], limit=500, offset=offset, order_by="name"), h,
                     timeout=cfg.timeout)
            items = r.get("items", []) if isinstance(r, dict) else (r or [])
            for g in items:
                cover = g.get("path_cover_s") or g.get("url_cover") or g.get("path_cover_small")
                games.append({"t": g.get("name") or game_name(g.get("fs_name") or "?"),
                              "size": g.get("fs_size_bytes") or g.get("file_size_bytes") or 0,
                              **({} if cover else {"nocover": 1})})
            offset += len(items)
            total = r.get("total") if isinstance(r, dict) else None
            if not items or (total is not None and offset >= total) or (total is None and isinstance(r, list)):
                break
        slug = (p.get("fs_slug") or p.get("slug") or str(p["id"])).lower()
        consoles.append({"id": slug, "name": p.get("display_name") or p.get("custom_name") or p.get("name") or slug, "games": games})
    return group(consoles)
