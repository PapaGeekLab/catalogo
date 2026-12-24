# Catálogo

**Do I already have it?** A read-only inventory of everything on your home media server: movies, shows, games by console, books, comics, audiobooks and music, with one search box.

[Português](README.pt.md)

![Home screen](docs/screenshots/home.png)

Catálogo reads the apps you already run (Jellyfin, Sonarr, Radarr, RomM, Kavita, Audiobookshelf, Navidrome, Seerr) and builds a single, fast list you can open on your phone. Before you buy or download something, type its name: you get a yes or a no in a second.

It **never changes anything** on your servers. It only reads, and your API keys stay inside the container.

## What you get

- **One search for everything**: “Do I already have it?” across movies, shows, games, books and music.
- **Store mode**: a big box and a big answer, for a shop or a flea market.
- **Movies and shows** as a poster grid, with quality badges (4K, HDR, audio languages, subtitled) and a detail card.
- **Missing**: episodes already aired that you don't have (Sonarr cross-checked with Jellyfin, because Sonarr often misses files), and movie collections you only partly own (Radarr). Mark each one “to buy” or “have it”, share the list or print it.
- **Games by maker, then console**, with the same game in several regions grouped together and the one to keep starred.
- **Books by library** (for example one library per language), comics, manga, audiobooks, and books you also own as an audiobook.
- **Music**: artists and albums, plus albums that look incomplete.
- **Duplicates** everywhere, **new this week**, **what disappeared** (handy when a disk goes missing), and **space** used by each section.
- **Any folder** you want listed (printables, activities…).
- Works offline once opened, can be **installed on a phone's home screen**, English and Portuguese interface.

| Movies | Show | Missing | Games |
|---|---|---|---|
| ![Movies](docs/screenshots/movies.png) | ![Show](docs/screenshots/show.png) | ![Missing](docs/screenshots/missing.png) | ![Games](docs/screenshots/games.png) |

<img src="docs/screenshots/mobile.jpg" alt="Store mode on a phone" width="260">

Store mode on a phone. All screenshots use the built-in demo: every title and poster is invented.

## Quick start (Docker)

```bash
git clone https://github.com/PapaGeekLab/catalogo.git
cd catalogo
cp .env.example .env        # DEMO=true by default: try it right away
docker compose up -d
```

Open <http://localhost:8080>. You will see the demo catalogue.

Then edit `.env`: set `DEMO=false`, fill in the sources you use, and restart with `docker compose up -d`. The first build takes from a few seconds to a few minutes depending on the size of your library; the page refreshes by itself.

## Sources

Fill in only what you use. Each source is independent: if one is down, the others still work and its previous list is kept.

| Source | What it adds | What you need |
|---|---|---|
| Jellyfin | movies, shows, posters, quality, who watched what (optional) | URL + API key (Dashboard → API Keys) |
| Sonarr | missing episodes, already aired | URL + API key |
| Radarr | incomplete movie collections | URL + API key |
| Seerr / Jellyseerr / Overseerr | open requests | URL + API key |
| RomM | games by console, games without cover | URL + client API token, or a viewer account |
| ROM folder | games, if you don't use RomM | a folder with one sub-folder per console, mounted read-only |
| Kavita | books, comics, manga (one group per library) | URL + API key |
| Audiobookshelf | audiobooks | URL + API token |
| Navidrome / Subsonic | artists and albums | URL + a user (no admin rights needed) |
| Folders | any other folder | `FOLDERS=Name=/path`, mounted read-only |

Every option is explained in [.env.example](.env.example). Any secret can be given as a file (`JELLYFIN_API_KEY_FILE=/run/secrets/jellyfin`).

Use the addresses the **container** can reach: on the same Docker network use the service name (`http://jellyfin:8096`), otherwise the host's LAN address (`http://192.168.x.x:8096`). `localhost` inside the container is the container itself.

The **Sources** page in the app shows what is connected, how many items each source gave, and the error if one fails (never a key).

## Security

- **Read-only.** Only `GET` requests are sent to your apps (plus Kavita's login call). Nothing is ever downloaded, renamed, deleted or requested.
- **Keys stay on the server.** The browser receives finished lists and small posters, never an address with a key in it.
- **Optional login**: set `APP_PASSWORD` (and `APP_USERNAME`) for HTTP basic auth on the whole app. Do it if the app is reachable from outside your home, and put it behind HTTPS (a reverse proxy such as Caddy, Traefik or Nginx Proxy Manager).
- The container runs as an unprivileged user, read-only root filesystem, no capabilities, 256 MB memory cap, strict Content-Security-Policy, no external requests from the page (no fonts, no trackers, no CDN).
- Pages carry `noindex`. Still, think twice before making your inventory public.

Found a security problem? Please open a private security advisory on GitHub rather than a public issue.

## Without Docker

Python 3.10 or newer, no dependency:

```bash
DEMO=true DATA_DIR=./data python -m catalogo          # web server on port 8080
python -m catalogo --build                            # build once and print what each source returned
```

## Data

Everything lives in the `data/` volume: `catalog.json` (the lists), `history.json` (when each item was first seen, for “new” and “gone”) and `covers/` (small posters). You can delete the folder at any time: it is rebuilt.

Marks (“to buy”, “have it”), the chosen language and “who is watching” are stored in your browser only.

## Development

```bash
python -m unittest discover -s tests     # tests, no network needed
DEMO=true DATA_DIR=./data python -m catalogo
```

The code is small on purpose: `catalogo/sources/` has one file per kind of source, `catalogo/builder.py` puts them together, `catalogo/server.py` serves the app, and `web/` is plain HTML, CSS and JavaScript with no build step. Adding a language is one block in `web/i18n.js`.

Ideas and pull requests are welcome. Please keep it read-only.

## Licence

[MIT](LICENSE). Made by PapaGeekLab.

Catálogo is not affiliated with Jellyfin, Sonarr, Radarr, Seerr, RomM, Kavita, Audiobookshelf or Navidrome. Their names belong to their respective projects.
