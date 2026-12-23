"""Pembaca JSON yang menerima komentar dan koma di akhir, serta mengingat letak tiap nilai.

Letak nilai dipakai untuk mengganti satu nilai tanpa mengubah format dan komentar lainnya.
"""
import json
import re

_SPACE = re.compile(r"(?:\s+|//[^\n]*|/\*.*?\*/)*", re.S)
_DECODER = json.JSONDecoder()


def parse(text: str):
    """Mengembalikan (nilai, {jalur: (awal, akhir)})."""
    spans = {}

    def skip(i):
        return _SPACE.match(text, i).end()

    def fail(i):
        raise ValueError(f"JSON tidak valid di baris {text.count(chr(10), 0, i) + 1}")

    def value(i, path):
        start = i = skip(i)
        if text[i:i + 1] == "{":
            result, i = {}, skip(i + 1)
            while text[i:i + 1] != "}":
                if text[i:i + 1] != '"':
                    fail(i)
                key, i = _DECODER.raw_decode(text, i)
                i = skip(i)
                if text[i:i + 1] != ":":
                    fail(i)
                result[key], i = value(i + 1, (*path, key))
                i = separator(i, "}")
            i += 1
        elif text[i:i + 1] == "[":
            result, i = [], skip(i + 1)
            while text[i:i + 1] != "]":
                item, i = value(i, (*path, len(result)))
                result.append(item)
                i = separator(i, "]")
            i += 1
        else:
            try:
                result, i = _DECODER.raw_decode(text, i)
            except ValueError:
                fail(i)
        spans[path] = (start, i)
        return result, i

    def separator(i, end):
        i = skip(i)
        if text[i:i + 1] == ",":
            return skip(i + 1)
        if text[i:i + 1] != end:
            fail(i)
        return i

    try:
        result, i = value(0, ())
    except json.JSONDecodeError as e:
        fail(e.pos)
    if skip(i) != len(text):
        fail(i)
    return result, spans


def transplant(text: str, donor: str, paths) -> str:
    """Salin nilai pada `paths` dari `donor` ke `text`; jalur yang tidak ada di salah satunya dilewati."""
    _, spans = parse(text)
    _, donor_spans = parse(donor)
    edits = [(spans[p], donor_spans[p]) for p in map(tuple, paths) if p in spans and p in donor_spans]
    for (start, end), (a, b) in sorted(edits, reverse=True):
        text = text[:start] + donor[a:b] + text[end:]
    return text


def same(a: str, b: str) -> bool:
    return parse(a)[0] == parse(b)[0]
