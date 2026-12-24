"""python -m catalogo            -> start the web server
python -m catalogo --build    -> build catalog.json once and print a summary (handy to test your .env)"""
import json
import sys

from .builder import Builder
from .config import Config
from .server import main

if __name__ == "__main__":
    if "--build" in sys.argv:
        cat = Builder(Config.from_env()).build()
        print(json.dumps(cat.get("sources", {}), indent=2, ensure_ascii=False))
    else:
        main()
