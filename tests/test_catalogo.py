"""Tests: python -m unittest discover -s tests   (standard library only, no network)."""
import base64
import gzip
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from catalogo.builder import Builder, count
from catalogo.config import Config, parse_folders
from catalogo.server import State, make_handler
from catalogo.sources import arr, folders, games
from catalogo.util import lang2, mark_duplicates, norm, title_key


class Helpers(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(norm("Amélie (2001)!"), "amelie 2001")
        self.assertEqual(title_key("Pixel Golf (Europe) (Rev 1) [!]"), "pixel golf")

    def test_lang2(self):
        self.assertEqual(lang2("por"), "pt")
        self.assertEqual(lang2("pt-BR"), "pt")
        self.assertEqual(lang2("und"), None)
        self.assertEqual(lang2("eng"), "en")

    def test_duplicates(self):
        items = mark_duplicates([{"t": "A (USA)"}, {"t": "A (Europe)"}, {"t": "B"}], lambda x: title_key(x["t"]))
        self.assertEqual([x.get("dup") for x in items], [2, 2, None])

    def test_folders_spec(self):
        self.assertEqual(parse_folders("Activities=/a, Comics = /b ,bad"), [("Activities", "/a"), ("Comics", "/b")])

    def test_secret_from_file(self):
        with tempfile.NamedTemporaryFile("w", delete=False) as fh:
            fh.write("s3cret\n")
        try:
            os.environ["JELLYFIN_API_KEY_FILE"] = fh.name
            self.assertEqual(Config.from_env().jellyfin_api_key, "s3cret")
        finally:
            del os.environ["JELLYFIN_API_KEY_FILE"]
            os.unlink(fh.name)


class Sources(unittest.TestCase):
    def test_games_grouping(self):
        out = games.group([{"id": "snes", "games": [{"t": "X (USA)"}, {"t": "X (Europe)"}]}, {"id": "weird", "name": "Weird box", "games": []}])
        self.assertEqual([m["maker"] for m in out], ["Nintendo", "Other"])
        self.assertEqual(out[0]["consoles"][0]["name"], "Super Nintendo")
        self.assertEqual(out[0]["consoles"][0]["games"][0]["dup"], 2)

    def test_games_folder(self):
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "genesis"))
            with open(os.path.join(d, "genesis", "Turbo Badger (Europe).md"), "wb") as fh:
                fh.write(b"x" * 10)
            out = games.from_folder(d)
            self.assertEqual(out[0]["consoles"][0]["games"], [{"t": "Turbo Badger (Europe)", "size": 10}])
        finally:
            shutil.rmtree(d)

    def test_collection(self):
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "Puzzles"))
            for n in ("maze.pdf", "maze.png", "sudoku.pdf"):
                with open(os.path.join(d, "Puzzles", n), "w") as fh:
                    fh.write("x")
            c = folders.collection("Activities", d)
            self.assertEqual(c["groups"][0]["name"], "Puzzles")
            self.assertEqual(sum(1 for i in c["groups"][0]["items"] if i.get("dup")), 2)
        finally:
            shutil.rmtree(d)

    def test_sonarr_cross_check(self):
        """Missing only when neither Sonarr nor Jellyfin has the episode."""
        shows = [{"t": "Show", "tvdb": "1", "codes": {(1, 1), (1, 2)}}]
        sonarr = {("tvdb", "1"): {"seasons": {1: [3, [(1, None), (3, None)]], 2: [2, [(1, None), (2, None)]]}, "status": "ended"}}
        arr.apply_sonarr(shows, sonarr)
        s = shows[0]
        self.assertEqual(s["seasons"], [{"s": 1, "n": 3, "f": 1}, {"s": 2, "n": 2, "f": 2}])
        self.assertEqual(s["miss"], [{"s": 1, "e": [3]}, {"s": 2, "all": 1, "n": 2}])


class BuildAndServe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.cfg = Config(data_dir=cls.tmp, demo=True, app_password="pw", app_username="me", jellyfin_api_key="SHOULD-NOT-LEAK",
                         jellyfin_url="http://example.invalid")
        cls.state = State(cls.cfg)
        cls.state.refresh()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.state))
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(cls.tmp)

    def get(self, path, auth=True, headers=None, method="GET"):
        h = dict(headers or {})
        if auth:
            h["Authorization"] = "Basic " + base64.b64encode(b"me:pw").decode()
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", headers=h, method=method, data=b"" if method == "POST" else None)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, dict(e.headers), e.read()

    def test_demo_catalog(self):
        with open(os.path.join(self.tmp, "catalog.json"), encoding="utf-8") as fh:
            cat = json.load(fh)
        self.assertGreater(len(cat["video"]["movies"]), 100)
        self.assertGreater(count(cat["games"]), 500)
        self.assertTrue(cat["app"]["demo"])

    def test_health_without_login(self):
        self.assertEqual(self.get("/healthz", auth=False)[0], 200)

    def test_login_required(self):
        code, headers, _ = self.get("/api/catalog", auth=False)
        self.assertEqual(code, 401)
        self.assertIn("Basic", headers.get("WWW-Authenticate", ""))

    def test_catalog_gzip_and_etag(self):
        code, h, body = self.get("/api/catalog", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(code, 200)
        self.assertEqual(h.get("Content-Encoding"), "gzip")
        json.loads(gzip.decompress(body))
        self.assertEqual(self.get("/api/catalog", headers={"If-None-Match": h["ETag"]})[0], 304)

    def test_no_secret_anywhere(self):
        for path in ("/api/catalog", "/api/status"):
            self.assertNotIn(b"SHOULD-NOT-LEAK", self.get(path)[2])

    def test_static_and_traversal(self):
        self.assertEqual(self.get("/")[0], 200)
        self.assertIn("default-src 'self'", self.get("/")[1].get("Content-Security-Policy", ""))
        for bad in ("/../catalogo/config.py", "/%2e%2e/catalogo/config.py", "/covers/../catalog.json", "/covers/x.json"):
            self.assertEqual(self.get(bad)[0], 404, bad)

    def test_cover(self):
        name = next(f for f in os.listdir(os.path.join(self.tmp, "covers")) if f.endswith(".svg"))
        code, h, _ = self.get("/covers/" + name)
        self.assertEqual((code, h["Content-Type"]), (200, "image/svg+xml"))

    def test_refresh_needs_header(self):
        self.assertEqual(self.get("/api/refresh", method="POST")[0], 403)
        self.assertEqual(self.get("/api/refresh", method="POST", headers={"X-Catalogo": "1"})[0], 202)


class History(unittest.TestCase):
    def test_new_and_gone(self):
        tmp = tempfile.mkdtemp()
        try:
            b = Builder(Config(data_dir=tmp))
            cat = {"video": {"movies": [{"t": "A", "a": 2000, "lib": "Movies"}, {"t": "B", "a": 2001, "lib": "Movies"}], "shows": []}}
            news, gone = b.history(cat, [])
            self.assertEqual(news, [])  # first run: everything was already there
            cat["video"]["movies"] = [{"t": "A", "a": 2000, "lib": "Movies"}, {"t": "C", "a": 2002, "lib": "Movies"}]
            news, gone = b.history(cat, [])
            self.assertEqual([n["t"] for n in news], ["C"])
            self.assertEqual([g["t"] for g in gone], ["B"])
            # a failing source must not make its items "gone"
            news, gone = b.history({"video": None}, ["jellyfin"])
            self.assertEqual([g["t"] for g in gone], ["B"])
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
