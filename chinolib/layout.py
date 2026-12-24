"""Susunan panel dan widget Plasma, dibaca dan ditulis lewat file konfigurasinya.

Script Plasma di desktop yang berjalan sengaja tidak dipakai: Plasma 6.8 crash saat script membaca
ukuran panel di monitor yang sedang tidak terhubung.
"""
import copy
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from . import files
from .errors import ChinoError

APPLETS = "plasma-org.kde.plasma.desktop-appletsrc"
VIEWS = "plasmashellrc"
LOCATIONS = {"3": "top", "4": "bottom", "5": "left", "6": "right"}
ROOT = "Containments"

# Keadaan sementara, atau teks pribadi. Tidak masuk repo dan tidak diubah saat memasang.
IGNORED_KEYS = {"popupHeight", "popupWidth", "LastVideo", "LastVideoPosition", "DarkLightScheduleState",
                "panelWidgets", "pluginFound", "globalSettings", "lastPreset", "noteText", "favoritesPortedToKAstats", "costumeDay"}
IGNORED_GROUPS = {"ConfigDialog"}
SECRET_KEY = re.compile(r"token|secret|passw|api_?key", re.I)
# Hanya nilai awal untuk widget baru; sesudahnya milik pengguna.
FIRST_ONLY = {"local.chino.mascot": {"costumeIndex", "costumeStyle"}}
# Ditulis oleh chino-theme.
_GLASS = {"bgColor", "surfaceColor", "inputBgColor", "borderColor", "accentColor", "textColor", "subtextColor",
          "dimColor", "weekendColor", "userBubbleTextColor"}
THEME_KEYS = {
    "com.arvin.dynamicisland": {"theme"},
    "local.chino.photocard": {"cardBgColor", "captionColor"},
    "org.kde.image": {"Image"},
    **{f"local.chino.{n}": _GLASS for n in ("glasscalendar", "glassnote", "ai", "devdock", "pomodoro", "dailyscrum", "mascot", "sholat", "catatan", "suhu")},
}


# Gambar koleksi pribadi: namanya tidak masuk repo, dan pilihan pengguna tidak ditimpa saat memasang.
COLLECTION = "/Pictures/Koleksi-Chino/"


def _pictures(value: str, own: bool) -> str:
    return ";".join(p for p in value.split(";") if p and (COLLECTION in p) == own)


class Ini(dict):
    """{grup: {kunci: nilai}}. Nilai dibiarkan persis seperti di file, termasuk tanda escape."""

    @classmethod
    def parse(cls, text: str) -> "Ini":
        ini, group = cls(), None
        for line in text.split("\n"):  # splitlines() juga memotong di U+2028, yang boleh ada di dalam nilai
            if line.startswith("["):
                group = ini.setdefault(tuple(line.strip()[1:-1].split("][")), {})
            elif "=" in line and group is not None:
                key, value = line.split("=", 1)
                group[key] = value
        return ini

    def dump(self) -> str:
        return "\n".join(f"[{']['.join(g)}]\n" + "".join(f"{k}={v}\n" for k, v in kv.items())
                         for g, kv in self.items() if kv)

    def under(self, prefix: tuple) -> dict:
        return {g[len(prefix):]: kv for g, kv in self.items() if g[:len(prefix)] == prefix}

    def children(self, prefix: tuple) -> list[str]:
        return list(dict.fromkeys(g[len(prefix)] for g in self if len(g) > len(prefix) and g[:len(prefix)] == prefix))

    def remove(self, prefix: tuple) -> None:
        for g in [g for g in self if g[:len(prefix)] == prefix]:
            del self[g]


def _ignored(plugin: str, group: tuple, key: str) -> bool:
    return key in IGNORED_KEYS or key in THEME_KEYS.get(plugin, ()) or bool(IGNORED_GROUPS & set(group) or SECRET_KEY.search(key))


def _config(ini: Ini, prefix: tuple, plugin: str, home: str) -> dict:
    out = {}
    for group, kv in ini.under(prefix).items():
        keep = {k: (_pictures(v, own=False) if k == "imagePaths" and COLLECTION in v else v).replace(home, "@HOME@")
                for k, v in sorted(kv.items()) if not _ignored(plugin, group, k)}
        if keep:
            out["/".join(group)] = keep
    return dict(sorted(out.items()))


def _geometries(value: str) -> dict:
    return dict(item.split(":", 1) for item in value.split(";") if ":" in item)


def _containers(ini: Ini) -> tuple[list, list]:
    """Desktop (satu per layar) dan panel yang pernah punya layar."""
    desktops, panels = {}, []
    for cid in sorted(ini.children((ROOT,)), key=int):
        c = ini.get((ROOT, cid), {})
        screen = int(c.get("lastScreen", -1))
        if screen < 0 or "plugin" not in c or c["plugin"].endswith("systemtray"):
            continue
        if c.get("location") in LOCATIONS:
            panels.append((screen, LOCATIONS[c["location"]], cid))
        else:
            desktops.setdefault(screen, cid)
    return sorted(desktops.items()), sorted(panels, key=lambda p: (p[0], list(LOCATIONS.values()).index(p[1])))


def _applets(ini: Ini, cid: str) -> list[str]:
    ids = sorted(ini.children((ROOT, cid, "Applets")), key=int)
    order = [i for i in ini.get((ROOT, cid, "General"), {}).get("AppletOrder", "").split(";") if i in ids]
    return order + [i for i in ids if i not in order]


def _plugin(ini: Ini, cid: str, aid: str) -> str:
    return ini.get((ROOT, cid, "Applets", aid), {}).get("plugin", "")


def _read(home: Path) -> tuple[Ini, Ini]:
    path = home / ".config" / APPLETS
    if not path.is_file():
        raise ChinoError("Plasma belum pernah berjalan. Selesaikan login pertama ke desktop, lalu ulangi.")
    views = home / ".config" / VIEWS
    return Ini.parse(path.read_text()), Ini.parse(views.read_text() if views.is_file() else "")


def _wallpaper(ini: Ini, cid: str, home: Path) -> dict:
    """Wallpaper desktop ini. Selama gambar koleksi terpasang, yang dicatat adalah wallpaper sebelumnya."""
    wall = ini[(ROOT, cid)].get("wallpaperplugin", "org.kde.image")
    group = (ROOT, cid, "Wallpaper", "org.kde.image", "General")
    if wall == "org.kde.image" and COLLECTION in ini.get(group, {}).get("Image", ""):
        try:
            old = json.loads((home / ".local/state/chino/wallpaper-lama.json").read_text())[cid]
            wall = old["plugin"]
            ini = Ini({**ini, group: {k: str(old[k]) for k in ("Image", "FillMode", "Blur") if (k, str(old[k])) != ("Blur", "false")}})
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return {"plugin": wall, "config": _config(ini, (ROOT, cid, "Wallpaper", wall), wall, str(home))}


def export(home: Path) -> dict:
    ini, views = _read(home)
    desktops, panels = _containers(ini)

    def widgets(cid, geometries=None):
        for aid in _applets(ini, cid):
            plugin = _plugin(ini, cid, aid)
            w = {"plugin": plugin}
            if geometries is not None:
                box = [int(float(n)) for n in geometries.get(f"Applet-{aid}", "0,0,0,0,0").split(",")]
                w["geometry"] = box if box[4:] != [0] else box[:4]
            w["config"] = _config(ini, (ROOT, cid, "Applets", aid, "Configuration"), plugin, str(home))
            yield w

    out = {"desktops": [], "panels": []}
    for screen, cid in desktops:
        c = ini[(ROOT, cid)]
        out["desktops"].append({
            "screen": screen, "plugin": c["plugin"],
            "wallpaper": _wallpaper(ini, cid, home),
            "widgets": list(widgets(cid, _geometries(c.get("ItemGeometriesHorizontal", "")))),
        })
    for screen, location, cid in panels:
        view = {k: v for k, v in sorted(views.get(("PlasmaViews", f"Panel {cid}"), {}).items()) if k != "shell"}
        size = dict(sorted(views.get(("PlasmaViews", f"Panel {cid}", "Defaults"), {}).items()))
        out["panels"].append({"screen": screen, "location": location, "view": view, "size": size,
                              "widgets": list(widgets(cid))})
    return out


@dataclass
class Plan:
    applets_text: str
    views_text: str
    changed: bool = False
    added: bool = False
    messages: list[str] = field(default_factory=list)


def plan(data: dict, home: Path, reset: bool = False) -> Plan:
    ini, views = _read(home)
    before = copy.deepcopy(ini), copy.deepcopy(views)
    result = Plan("", "")
    say = result.messages.append
    desktops, panels = _containers(ini)
    desktops = dict(desktops)
    activity = next((ini[(ROOT, c)].get("activityId", "") for c in desktops.values()), "")
    last = max((int(n) for g in ini for n in g[1::2] if n.isdigit()), default=0)

    def new_id():
        nonlocal last
        last += 1
        return str(last)

    def set_config(prefix, plugin, config, new=True):
        first = set() if new else FIRST_ONLY.get(plugin, set())
        changed = False
        for group, kv in config.items():
            target = ini.setdefault(prefix + tuple(x for x in group.split("/") if x), {})
            for k, v in kv.items():
                if k in first and k in target:
                    continue
                v = v.replace("@HOME@", str(home))
                if k == "imagePaths" and (own := _pictures(target.get(k, ""), own=True)):
                    v = f"{own};{v}"
                changed |= target.get(k) != v
                target[k] = v
        if reset:
            for group, kv in ini.under(prefix).items():
                wanted = config.get("/".join(group), {})
                for k in [k for k in kv if k not in wanted and k not in first and not _ignored(plugin, group, k)]:
                    del kv[k]
                    changed = True
        return changed

    def match(cid, old, wanted):
        """{urutan di repo: nomor widget}. Yang isinya sama didahulukan, lalu yang paling mirip,
        supaya widget sejenis milik pengguna tidak tertimpa."""
        spare = defaultdict(list)
        for aid in old:
            spare[_plugin(ini, cid, aid)].append(aid)
        boxes = _geometries(ini[(ROOT, cid)].get("ItemGeometriesHorizontal", ""))

        def differences(w, aid):
            have = _config(ini, (ROOT, cid, "Applets", aid, "Configuration"), w["plugin"], str(home))
            pairs = [{(g, k, v) for g, kv in c.items() for k, v in kv.items()} for c in (have, w["config"])]
            box = [int(float(n)) for n in boxes.get(f"Applet-{aid}", "").split(",") if n][:4]
            return len(pairs[0] ^ pairs[1]) + ("geometry" in w and box != w["geometry"][:4])

        found = {}
        for limit in (0, float("inf")):
            for i, w in enumerate(wanted):
                near = [a for a in spare[w["plugin"]] if differences(w, a) <= limit]
                if i not in found and near:
                    found[i] = min(near, key=lambda a: differences(w, a))
                    spare[w["plugin"]].remove(found[i])
        return found

    def set_widgets(cid, wanted, where):
        old = _applets(ini, cid)
        matched = match(cid, old, wanted)
        ids = []
        for i, w in enumerate(wanted):
            name = w["plugin"]
            new = i not in matched
            aid = new_id() if new else matched[i]
            ids.append(aid)
            if new:
                ini[(ROOT, cid, "Applets", aid)] = {"immutability": "1", "plugin": name}
            changed = set_config((ROOT, cid, "Applets", aid, "Configuration"), name, w["config"], new)
            if "geometry" in w:
                changed |= set_geometry(cid, aid, w["geometry"])
            if new:
                result.added = True
                say(f"tambah {name} di {where}")
            elif changed:
                say(f"ubah {name} di {where}")
        for aid in [a for a in old if a not in ids]:
            if reset:
                ini.remove((ROOT, cid, "Applets", aid))
                for k in [k for k in ini[(ROOT, cid)] if k.startswith("ItemGeometries")]:
                    _put_geometry(ini[(ROOT, cid)], k, aid, None)
                say(f"hapus {_plugin(before[0], cid, aid)} dari {where}")
            else:
                say(f"{_plugin(ini, cid, aid)} di {where} tidak ada di repo, dibiarkan")
        return old, ids

    def set_geometry(cid, aid, box):
        c, value = ini[(ROOT, cid)], ",".join(map(str, box if len(box) == 5 else [*box, 0]))
        current = _geometries(c.get("ItemGeometriesHorizontal", "")).get(f"Applet-{aid}")
        if current and [float(n) for n in current.split(",")] == [float(n) for n in value.split(",")]:
            return False
        for k in {"ItemGeometriesHorizontal", *(k for k in c if k.startswith("ItemGeometries"))}:
            _put_geometry(c, k, aid, value)
        return True

    for d in data["desktops"]:
        where = f"desktop layar {d['screen'] + 1}"
        cid = desktops.get(d["screen"])
        if cid is None:
            cid = new_id()
            ini[(ROOT, cid)] = {"activityId": activity, "formfactor": "0", "immutability": "1",
                                "lastScreen": str(d["screen"]), "location": "0", "plugin": d["plugin"]}
        c, wall = ini[(ROOT, cid)], d["wallpaper"]["plugin"]
        chosen = ini.get((ROOT, cid, "Wallpaper", "org.kde.image", "General"), {}).get("Image", "")
        if not (c.get("wallpaperplugin") == "org.kde.image" and COLLECTION in chosen):
            changed = c.get("wallpaperplugin") != wall
            c["wallpaperplugin"] = wall
            if set_config((ROOT, cid, "Wallpaper", wall), wall, d["wallpaper"]["config"]) or changed:
                say(f"ubah wallpaper {where}")
        if c["plugin"] != d["plugin"]:
            c["plugin"] = d["plugin"]
            say(f"ubah jenis {where}")
        set_widgets(cid, d["widgets"], where)

    names = {"top": "atas", "bottom": "bawah", "left": "kiri", "right": "kanan"}
    left = list(panels)
    for p in data["panels"]:
        where = f"panel {names[p['location']]} layar {p['screen'] + 1}"
        found = next((x for x in left if x[:2] == (p["screen"], p["location"])), None)
        if found:
            left.remove(found)
            cid = found[2]
        else:
            cid = new_id()
            code = next(k for k, v in LOCATIONS.items() if v == p["location"])
            ini[(ROOT, cid)] = {"activityId": "", "formfactor": "2" if code in "34" else "3", "immutability": "1",
                                "lastScreen": str(p["screen"]), "location": code, "plugin": "org.kde.panel"}
            say(f"tambah {where}")
        view = views.setdefault(("PlasmaViews", f"Panel {cid}"), {"shell": "org.kde.plasma.desktop"})
        size = views.setdefault(("PlasmaViews", f"Panel {cid}", "Defaults"), {})
        old = dict(view), dict(size)
        if reset:
            for target, wanted in ((view, {**p["view"], "shell": ""}), (size, p["size"])):
                for k in [k for k in target if k not in wanted]:
                    del target[k]
        view.update(p["view"])
        size.update(p["size"])
        if found and old != (view, size):
            say(f"ubah ukuran {where}")
        order, ids = set_widgets(cid, p["widgets"], where)
        # Widget tambahan milik pengguna tetap di sebelah kanan tetangganya.
        for i, aid in enumerate(order):
            if aid not in ids and not reset:
                ids.insert(ids.index(order[i - 1]) + 1 if i else 0, aid)
        general = ini.setdefault((ROOT, cid, "General"), {})
        if [i for i in order if i in ids] != ids:
            if set(order) == set(ids):
                say(f"ubah urutan {where}")
            general["AppletOrder"] = ";".join(ids)
    for screen, location, cid in left:
        where = f"panel {names[location]} layar {screen + 1}"
        if reset:
            ini.remove((ROOT, cid))
            views.remove(("PlasmaViews", f"Panel {cid}"))
            say(f"hapus {where}")
        else:
            say(f"{where} tidak ada di repo, dibiarkan")

    for x in (ini, views):
        for g in [g for g, kv in x.items() if not kv]:
            del x[g]
    result.changed = (ini, views) != before
    result.applets_text, result.views_text = ini.dump(), views.dump()
    if result.changed and any(x["screen"] for x in data["desktops"] + data["panels"]):
        say("Susunan layar 2 tampil saat monitor itu terhubung.")
    return result


def _put_geometry(container: dict, key: str, aid: str, value: str | None) -> None:
    boxes = _geometries(container.get(key, ""))
    if value is None:
        boxes.pop(f"Applet-{aid}", None)
    else:
        boxes[f"Applet-{aid}"] = value
    container[key] = "".join(f"{k}:{v};" for k, v in boxes.items())


def apply(data: dict, home: Path, backup: Path, reset: bool = False, stop=None, start=None) -> list[str]:
    """Pasang susunan. `stop` dan `start` menghentikan dan menyalakan plasmashell, karena ia menimpa file ini."""
    _read(home)
    if stop:
        stop()
    try:
        result = plan(data, home, reset)  # dibaca ulang setelah plasmashell menyimpan keadaan terakhirnya
        if result.changed:
            for name, text in ((APPLETS, result.applets_text), (VIEWS, result.views_text)):
                path = home / ".config" / name
                if path.is_file():
                    files.save_backup(path, home, backup)
                files.write(path, text.encode(), False)
    finally:
        if start:
            start()
    return result.messages
