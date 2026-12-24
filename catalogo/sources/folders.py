"""Any folder you want listed (activities, printables, comics outside Kavita…): one card per sub-folder."""
import os

from ..util import SourceError, mark_duplicates, norm


def _size(p):
    if os.path.isfile(p):
        return os.path.getsize(p), 1
    t = n = 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try:
                t += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
            n += 1
    return t, n


def collection(name, path):
    if not os.path.isdir(path):
        raise SourceError(f"{name}: {path} is not a folder (is the volume mounted?)")
    groups, loose = [], []
    for d in sorted(os.listdir(path), key=norm):
        p = os.path.join(path, d)
        if d.startswith("."):
            continue
        if os.path.isdir(p):
            items = []
            for e in sorted(os.listdir(p), key=norm):
                if e.startswith("."):
                    continue
                size, n = _size(os.path.join(p, e))
                items.append({"t": e, "n": n, "size": size})
            mark_duplicates(items, lambda x: norm(x["t"].rsplit(".", 1)[0]))
            groups.append({"name": d, "items": items})
        else:
            size, n = _size(p)
            loose.append({"t": d, "n": n, "size": size})
    if loose:
        groups.insert(0, {"name": name, "items": mark_duplicates(loose, lambda x: norm(x["t"].rsplit(".", 1)[0]))})
    return {"name": name, "groups": groups}
