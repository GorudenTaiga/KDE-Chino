"""Daftar file yang dikelola: isi `home/` ditambah aturan di manifest.toml."""
import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path

from .errors import ChinoError


@dataclass(frozen=True)
class Entry:
    src: Path
    dst: Path
    mode: str = "copy"  # copy | once (hanya jika belum ada) | oneway (tidak ikut sync)
    keep: list = field(default_factory=list)  # jalur nilai JSON yang menjadi milik laptop
    template: str = ""  # folder home yang menggantikan @HOME@


def ignored(path: Path) -> bool:
    return "__pycache__" in path.parts or path.suffix == ".pyc"


def walk(folder: Path) -> list[Path]:
    """Semua file di dalam folder, relatif terhadapnya."""
    return sorted(p.relative_to(folder) for p in folder.rglob("*")
                  if (p.is_file() or p.is_symlink()) and not ignored(p))


@dataclass
class Manifest:
    repo: Path
    data: dict

    def _entry(self, rel: Path, home: Path) -> Entry:
        rule = next((r for r in self.data.get("rule", []) if fnmatch(str(rel), r["path"])), {})
        return Entry(self.repo / "home" / rel, home / rel, rule.get("mode", "copy"), rule.get("keep", []),
                     str(home) if rule.get("template") else "")

    def _links(self, root: str, target: Path):
        """(src, dst, mode) untuk tiap [[link]]; src dan dst bisa berupa file atau folder."""
        for link in self.data.get("link", []):
            if link.get("root", "home") == root:
                yield self.repo / link["src"], target / link["dst"], link.get("mode", "copy")

    def _link_entries(self, root: str, target: Path) -> list[Entry]:
        out = []
        for src, dst, mode in self._links(root, target):
            if src.is_dir():
                out += [Entry(src / f, dst / f, mode) for f in walk(src)]
            elif src.is_file():
                out.append(Entry(src, dst, mode))
            else:
                raise ChinoError(f"manifest.toml: {src.relative_to(self.repo)} tidak ada")
        return out

    def entries(self, home: Path) -> list[Entry]:
        return [self._entry(f, home) for f in walk(self.repo / "home")] + self._link_entries("home", home)

    def system_entries(self, root: Path = Path("/")) -> list[Entry]:
        base = self.repo / "system"
        try:
            product = (root / "sys/class/dmi/id/product_name").read_text().strip()
        except OSError:
            product = ""
        skip = [p for only in self.data.get("only", []) if only["product"] != product for p in only["path"]]
        return [Entry(base / f, root / f) for f in walk(base) if not any(fnmatch(str(f), p) for p in skip)] \
            + self._link_entries("system", root)

    def extras(self, home: Path) -> list[Entry]:
        """File di folder `mirror` yang ada di laptop, tetapi tidak ada di repo."""
        out, base = [], self.repo / "home"
        for pattern in self.data.get("mirror", []):
            for folder in base.glob(pattern):
                rel = folder.relative_to(base)
                known = set(walk(folder))
                out += [self._entry(rel / f, home) for f in walk(home / rel) if f not in known]
        return out

    def new_in_links(self, home: Path) -> list[Entry]:
        """File baru di folder yang ditautkan, misalnya wallpaper baru. Hanya disebutkan, tidak disalin."""
        return [Entry(src / f, dst / f) for src, dst, mode in self._links("home", home) if src.is_dir() and mode == "copy"
                for f in walk(dst) if not (src / f).exists()]

    def entry_for(self, path: Path, home: Path) -> Entry:
        """Tempat di repo untuk file laptop yang belum terdaftar."""
        for src, dst, mode in self._links("home", home):
            if mode == "copy" and path.is_relative_to(dst):
                return Entry(src / path.relative_to(dst), path)
        return self._entry(path.relative_to(home), home)


def load(repo: Path) -> Manifest:
    try:
        data = tomllib.loads((repo / "manifest.toml").read_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise ChinoError(f"manifest.toml tidak bisa dibaca: {e}") from e
    return Manifest(repo, data)
