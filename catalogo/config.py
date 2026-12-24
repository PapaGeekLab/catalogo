"""Settings, read from environment variables (usually a .env file next to docker-compose.yml).

Every secret can also be given as a file, Docker-secrets style: set FOO_FILE=/run/secrets/foo instead of FOO.
Nothing here is ever sent to the browser: /api/status only says which sources are switched on.
"""
import os
from dataclasses import dataclass, field


def env(name, default=""):
    path = os.environ.get(name + "_FILE")
    if path:
        try:
            with open(path, encoding="utf-8") as fh:
                return fh.read().strip()
        except OSError:
            return default
    return os.environ.get(name, default).strip()


def env_bool(name, default=False):
    v = env(name, "")
    if not v:
        return default
    return v.lower() in ("1", "true", "yes", "on")


def env_int(name, default):
    try:
        return int(env(name, str(default)))
    except ValueError:
        return default


def url(name):
    return env(name).rstrip("/")


def parse_folders(spec):
    """'Activities=/folders/activities, Comics=/folders/comics' -> [('Activities', '/folders/activities'), ...]"""
    out = []
    for part in (spec or "").split(","):
        if "=" in part:
            name, path = part.split("=", 1)
            if name.strip() and path.strip():
                out.append((name.strip(), path.strip()))
    return out


@dataclass
class Config:
    port: int = 8080
    data_dir: str = "/data"
    refresh_hours: float = 6
    demo: bool = False
    title: str = "Catálogo"
    app_username: str = ""
    app_password: str = ""
    languages: list = field(default_factory=lambda: ["en"])
    timeout: int = 60

    jellyfin_url: str = ""
    jellyfin_api_key: str = ""
    jellyfin_public_url: str = ""
    jellyfin_watched: bool = False
    jellyfin_libraries: list = field(default_factory=list)

    sonarr_url: str = ""
    sonarr_api_key: str = ""
    radarr_url: str = ""
    radarr_api_key: str = ""
    seerr_url: str = ""
    seerr_api_key: str = ""

    romm_url: str = ""
    romm_token: str = ""
    romm_username: str = ""
    romm_password: str = ""
    roms_dir: str = ""

    kavita_url: str = ""
    kavita_api_key: str = ""
    audiobookshelf_url: str = ""
    audiobookshelf_token: str = ""
    navidrome_url: str = ""
    navidrome_username: str = ""
    navidrome_password: str = ""

    folders: list = field(default_factory=list)

    @classmethod
    def from_env(cls):
        try:
            hours = float(env("REFRESH_HOURS", "6"))
        except ValueError:
            hours = 6
        return cls(
            port=env_int("PORT", 8080),
            data_dir=env("DATA_DIR", "/data"),
            refresh_hours=hours,
            demo=env_bool("DEMO"),
            title=env("APP_TITLE", "Catálogo") or "Catálogo",
            app_username=env("APP_USERNAME"),
            app_password=env("APP_PASSWORD"),
            languages=[x.strip().lower() for x in env("PREFERRED_LANGUAGES", "en").split(",") if x.strip()] or ["en"],
            timeout=env_int("HTTP_TIMEOUT", 60),
            jellyfin_url=url("JELLYFIN_URL"),
            jellyfin_api_key=env("JELLYFIN_API_KEY"),
            jellyfin_public_url=url("JELLYFIN_PUBLIC_URL"),
            jellyfin_watched=env_bool("JELLYFIN_WATCHED"),
            jellyfin_libraries=[x.strip() for x in env("JELLYFIN_LIBRARIES").split(",") if x.strip()],
            sonarr_url=url("SONARR_URL"),
            sonarr_api_key=env("SONARR_API_KEY"),
            radarr_url=url("RADARR_URL"),
            radarr_api_key=env("RADARR_API_KEY"),
            seerr_url=url("SEERR_URL"),
            seerr_api_key=env("SEERR_API_KEY"),
            romm_url=url("ROMM_URL"),
            romm_token=env("ROMM_TOKEN"),
            romm_username=env("ROMM_USERNAME"),
            romm_password=env("ROMM_PASSWORD"),
            roms_dir=env("ROMS_DIR"),
            kavita_url=url("KAVITA_URL"),
            kavita_api_key=env("KAVITA_API_KEY"),
            audiobookshelf_url=url("AUDIOBOOKSHELF_URL"),
            audiobookshelf_token=env("AUDIOBOOKSHELF_TOKEN"),
            navidrome_url=url("NAVIDROME_URL"),
            navidrome_username=env("NAVIDROME_USERNAME"),
            navidrome_password=env("NAVIDROME_PASSWORD"),
            folders=parse_folders(env("FOLDERS")),
        )

    def enabled(self):
        """Which sources are configured (names only, safe to show)."""
        return {
            "jellyfin": bool(self.jellyfin_url and self.jellyfin_api_key),
            "sonarr": bool(self.sonarr_url and self.sonarr_api_key),
            "radarr": bool(self.radarr_url and self.radarr_api_key),
            "seerr": bool(self.seerr_url and self.seerr_api_key),
            "romm": bool(self.romm_url and (self.romm_token or (self.romm_username and self.romm_password))),
            "roms_dir": bool(self.roms_dir),
            "kavita": bool(self.kavita_url and self.kavita_api_key),
            "audiobookshelf": bool(self.audiobookshelf_url and self.audiobookshelf_token),
            "navidrome": bool(self.navidrome_url and self.navidrome_username and self.navidrome_password),
            "folders": bool(self.folders),
        }
