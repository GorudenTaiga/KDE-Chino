"""Membandingkan dan menyalin file antara repo dan laptop."""
import difflib
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import jsonc
from .errors import ChinoError
from .manifest import Entry, Manifest, walk


@dataclass(frozen=True)
class Change:
    entry: Entry
    kind: str  # baru | beda | hapus


def _exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def _executable(path: Path) -> bool:
    return bool(path.stat().st_mode & 0o100)


def _merge(entry: Entry, base: Path, donor: Path) -> str:
    try:
        return jsonc.transplant(base.read_text(), donor.read_text(), entry.keep)
    except ValueError as e:
        raise ChinoError(f"{entry.dst} atau {entry.src}: {e}") from e


def wanted(entry: Entry) -> bytes:
    """Isi yang seharusnya ada di laptop."""
    if entry.keep and entry.dst.is_file():
        return _merge(entry, entry.src, entry.dst).encode()
    data = entry.src.read_bytes()
    return data.replace(b"@HOME@", entry.template.encode()) if entry.template else data


def _for_repo(entry: Entry) -> bytes:
    """Isi laptop dalam bentuk yang disimpan di repo."""
    if entry.keep and entry.src.is_file():
        return _merge(entry, entry.dst, entry.src).encode()
    data = entry.dst.read_bytes()
    return data.replace(entry.template.encode(), b"@HOME@") if entry.template else data


def _same(entry: Entry) -> bool:
    if entry.src.is_symlink() or entry.dst.is_symlink():
        return entry.src.is_symlink() and entry.dst.is_symlink() and os.readlink(entry.src) == os.readlink(entry.dst)
    if not entry.dst.is_file() or _executable(entry.src) != _executable(entry.dst):
        return False
    want, have = wanted(entry), entry.dst.read_bytes()
    return want == have or bool(entry.keep) and jsonc.same(want.decode(), have.decode())


def diff(entries: list[Entry], extras: list[Entry] = ()) -> list[Change]:
    out = []
    for e in entries:
        if not _exists(e.dst):
            out.append(Change(e, "baru"))
        elif e.mode != "once" and not _same(e):
            out.append(Change(e, "beda"))
    return out + [Change(e, "hapus") for e in extras]


def describe(change: Change, detail: bool = False) -> str:
    """Satu baris per perubahan; dengan `detail`, isi perbedaannya ikut ditampilkan."""
    e = change.entry
    line = f"  {change.kind:<5} {e.dst}"
    if change.kind != "beda" or not e.dst.is_file() or e.src.is_symlink():
        return line
    try:
        old, new = e.dst.read_text().splitlines(), wanted(e).decode().splitlines()
    except UnicodeDecodeError:
        return line + "  (biner)"
    lines = list(difflib.unified_diff(old, new, "laptop", "repo", lineterm="", n=1))[2:]
    plus, minus = sum(x[0] == "+" for x in lines), sum(x[0] == "-" for x in lines)
    line += f"  (+{plus} -{minus})" if lines else "  (izin eksekusi)"
    return "\n".join([line, *("      " + x for x in lines)]) if detail else line


def write(dst: Path, data: bytes, executable: bool) -> None:
    """Tulis lewat file sementara, supaya file lama tetap utuh jika gagal di tengah."""
    mode = dst.stat().st_mode & 0o777 if dst.is_file() else 0o644
    mode = mode | 0o111 & (mode >> 2 | 0o100) if executable else mode & ~0o111
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".chino-tmp-", dir=dst.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, dst)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def link(dst: Path, target: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".chino-tmp-{os.getpid()}-{dst.name}")
    tmp.symlink_to(target)
    os.replace(tmp, dst)


def save_backup(path: Path, root: Path, backup: Path) -> None:
    target = backup / path.relative_to(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target, follow_symlinks=False)


def apply(changes: list[Change], backup: Path, root: Path | None = None) -> None:
    root = root or Path.home()
    for c in changes:
        dst = c.entry.dst
        try:
            if _exists(dst):
                save_backup(dst, root if dst.is_relative_to(root) else Path("/"), backup)
            if c.kind == "hapus":
                dst.unlink()
            elif c.entry.src.is_symlink():
                link(dst, os.readlink(c.entry.src))
            else:
                write(dst, wanted(c.entry), _executable(c.entry.src))
        except OSError as e:
            raise ChinoError(f"{dst}: {e.strerror or e}. File ini tidak diubah; perbaiki penyebabnya, "
                             "lalu jalankan perintah yang sama lagi.") from e


def git_ignored(repo: Path, paths: list[Path]) -> list[Path]:
    r = subprocess.run(["git", "-C", repo, "check-ignore", "-z", "--stdin", "--no-index"],
                       input="\0".join(map(str, paths)), capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise ChinoError(f"git check-ignore gagal: {r.stderr.strip()}")
    return [Path(p) for p in r.stdout.split("\0") if p]


def refuse_secrets(repo: Path, data: dict[Path, bytes]) -> None:
    if not shutil.which("gitleaks"):
        raise ChinoError("gitleaks belum terpasang, jadi file belum bisa diperiksa dari kunci rahasia")
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "laporan"
        base = Path(tmp) / "isi"
        for src, content in data.items():
            target = base / src.relative_to(repo)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        r = subprocess.run(["gitleaks", "dir", str(base), "--redact", "--no-banner", "--exit-code", "3",
                            "--report-format", "csv", "--report-path", str(report)], capture_output=True, text=True)
        if r.returncode == 3:
            text = report.read_text()
            names = [str(s.relative_to(repo)) for s in data if str(base / s.relative_to(repo)) in text]
            raise ChinoError("ada yang terlihat seperti kunci rahasia, jadi tidak ada yang disimpan: " + ", ".join(names))
        if r.returncode:
            raise ChinoError(f"gitleaks gagal: {r.stderr.strip()[-300:]}")


def sync(entries: list[Entry], repo: Path, backup: Path) -> list[Path]:
    """Salin isi laptop ke repo. Mengembalikan file repo yang berubah."""
    data, modes = {}, {}
    for e in entries:
        if e.mode != "copy" or not e.dst.is_file() or (e.src.is_file() and _same(e)):
            continue
        data[e.src], modes[e.src] = _for_repo(e), _executable(e.dst)
    if not data:
        return []
    if bad := git_ignored(repo, list(data)):
        raise ChinoError("diabaikan oleh .gitignore, jadi tidak disimpan: "
                         + ", ".join(str(p.relative_to(repo)) for p in bad))
    refuse_secrets(repo, data)
    for src, content in data.items():
        try:
            if src.exists():
                save_backup(src, repo, backup / "repo")
            write(src, content, modes[src])
        except OSError as e:
            raise ChinoError(f"{src}: {e.strerror or e}") from e
    return list(data)


def resolve_new(manifest: Manifest, home: Path, paths: list[str]) -> list[Entry]:
    """Ubah argumen `chino sync PATH...` menjadi daftar file."""
    out = []
    for raw in paths:
        path = Path(os.path.abspath(Path(raw).expanduser()))
        if not path.exists():
            raise ChinoError(f"{raw} tidak ada")
        if not path.is_relative_to(home) or path == home:
            raise ChinoError(f"{raw} berada di luar {home}")
        found = [path / f for f in walk(path)] if path.is_dir() else [path]
        out += [manifest.entry_for(f, home) for f in found]
    return out
