"""Minimal YAML subset parser/dumper (stdlib only).

Supports the subset used by exp-design project files:
- block mappings and sequences (indentation based)
- sequences of mappings ("- key: value" followed by indented keys)
- sequences at the same indent as their parent key
- flow sequences ``[a, b]`` and flow mappings ``{a: 1, b: 2}``
- scalars: str, int, float, bool, null, quoted strings
- comments starting with ``#`` (outside quotes)

It is intentionally small: no anchors, aliases, multi-line strings, or tags.
"""
from __future__ import annotations

import re

__all__ = ["loads", "load", "dumps", "dump"]


# ------------------------------------------------------------------ parsing

def _strip_comment(line: str) -> str:
    out: list[str] = []
    quote: str | None = None
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _preprocess(text: str) -> list[tuple[int, str]]:
    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        s = _strip_comment(raw)
        if not s.strip():
            continue
        indent = len(s) - len(s.lstrip(" "))
        lines.append((indent, s.strip()))
    return lines


def _scalar(s: str):
    s = s.strip()
    if not s:
        return None
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        return s[1:-1]
    low = s.lower()
    if low in ("null", "~", "none"):
        return None
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if re.fullmatch(r"[+-]?\d+", s):
        return int(s)
    if re.fullmatch(r"[+-]?(\d+\.\d*|\.\d+|\d+)([eE][+-]?\d+)?", s):
        try:
            return float(s)
        except ValueError:
            pass
    return s


def _split_flow(s: str) -> list[str]:
    items: list[str] = []
    depth = 0
    quote: str | None = None
    cur: list[str] = []
    for ch in s:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
            cur.append(ch)
        elif ch in "[{":
            depth += 1
            cur.append(ch)
        elif ch in "]}":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            items.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        items.append("".join(cur).strip())
    return items


def _split_key(s: str) -> tuple[str | None, str | None]:
    depth = 0
    quote: str | None = None
    for i, ch in enumerate(s):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == ":" and depth == 0:
            if i + 1 == len(s) or s[i + 1] == " ":
                return s[:i].strip(), s[i + 1:].strip()
    return None, None


def _value(s: str):
    s = s.strip()
    if s.startswith("[") and s.endswith("]"):
        return [_value(x) for x in _split_flow(s[1:-1])]
    if s.startswith("{") and s.endswith("}"):
        d: dict = {}
        for item in _split_flow(s[1:-1]):
            k, v = _split_key(item)
            if k is None:
                raise ValueError(f"bad flow mapping entry: {item!r}")
            d[str(_scalar(k))] = _value(v or "")
        return d
    return _scalar(s)


def _parse_map(lines: list[tuple[int, str]], i: int, indent: int) -> tuple[dict, int]:
    d: dict = {}
    while i < len(lines):
        ind, content = lines[i]
        if ind != indent or content.startswith("- "):
            break
        k, rest = _split_key(content)
        if k is None:
            raise ValueError(f"cannot parse mapping line: {content!r}")
        if rest:
            d[str(_scalar(k))] = _value(rest)
            i += 1
            continue
        # nested block (deeper indent) or sequence at same indent
        if i + 1 < len(lines) and lines[i + 1][0] > indent:
            val, i = _parse_block(lines, i + 1, lines[i + 1][0])
        elif i + 1 < len(lines) and lines[i + 1][0] == indent and lines[i + 1][1].startswith("- "):
            val, i = _parse_seq(lines, i + 1, indent)
        else:
            val, i = None, i + 1
        d[str(_scalar(k))] = val
    return d, i


def _parse_seq(lines: list[tuple[int, str]], i: int, indent: int) -> tuple[list, int]:
    out: list = []
    while i < len(lines):
        ind, content = lines[i]
        if ind != indent or not (content == "-" or content.startswith("- ")):
            break
        rest = content[2:].strip() if content.startswith("- ") else ""
        if not rest:
            if i + 1 < len(lines) and lines[i + 1][0] > indent:
                val, i = _parse_block(lines, i + 1, lines[i + 1][0])
            else:
                val, i = None, i + 1
            out.append(val)
            continue
        k, v = _split_key(rest)
        if k is None:
            out.append(_value(rest))
            i += 1
            continue
        # sequence item is a mapping; inline first pair + following keys at indent+2
        item_indent = indent + 2
        d: dict = {}
        if v:
            d[str(_scalar(k))] = _value(v)
            i += 1
        elif i + 1 < len(lines) and lines[i + 1][0] > item_indent:
            val, i = _parse_block(lines, i + 1, lines[i + 1][0])
            d[str(_scalar(k))] = val
        else:
            d[str(_scalar(k))] = None
            i += 1
        if i < len(lines) and lines[i][0] == item_indent and not lines[i][1].startswith("- "):
            rest_map, i = _parse_map(lines, i, item_indent)
            d.update(rest_map)
        out.append(d)
    return out, i


def _parse_block(lines: list[tuple[int, str]], i: int, indent: int):
    if i >= len(lines):
        return None, i
    if lines[i][1].startswith("- ") or lines[i][1] == "-":
        return _parse_seq(lines, i, lines[i][0])
    return _parse_map(lines, i, lines[i][0])


def loads(text: str):
    """Parse a YAML subset string into Python objects."""
    lines = _preprocess(text)
    if not lines:
        return None
    value, _ = _parse_block(lines, 0, lines[0][0])
    return value


def load(path) -> object:
    with open(path, encoding="utf-8") as fh:
        return loads(fh.read())


# ------------------------------------------------------------------ dumping

_NEEDS_QUOTE = re.compile(r"[:#\[\]{},&*!|>'\"%@`]|^\s|\s$")


def _dump_scalar(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v) if isinstance(v, float) else str(v)
    s = str(v)
    if s == "" or _NEEDS_QUOTE.search(s) or s.lower() in ("null", "true", "false", "yes", "no", "on", "off"):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return s


def _dump_value(v, indent: int, lines: list[str]) -> None:
    pad = " " * indent
    if isinstance(v, dict):
        for k, val in v.items():
            if isinstance(val, dict) and val:
                lines.append(f"{pad}{k}:")
                _dump_value(val, indent + 2, lines)
            elif isinstance(val, list) and val:
                lines.append(f"{pad}{k}:")
                _dump_value(val, indent + 2, lines)
            elif isinstance(val, dict):
                lines.append(f"{pad}{k}: {{}}")
            elif isinstance(val, list):
                lines.append(f"{pad}{k}: []")
            else:
                lines.append(f"{pad}{k}: {_dump_scalar(val)}")
    elif isinstance(v, list):
        for item in v:
            if isinstance(item, dict) and item:
                first = True
                for k, val in item.items():
                    prefix = f"{pad}- " if first else f"{pad}  "
                    first = False
                    if isinstance(val, (dict, list)) and val:
                        lines.append(f"{prefix}{k}:")
                        _dump_value(val, indent + 4, lines)
                    else:
                        lines.append(f"{prefix}{k}: {_dump_scalar(val)}")
            else:
                lines.append(f"{pad}- {_dump_scalar(item)}")
    else:
        lines.append(f"{pad}{_dump_scalar(v)}")


def dumps(obj) -> str:
    lines: list[str] = []
    _dump_value(obj, 0, lines)
    return "\n".join(lines) + "\n"


def dump(obj, path) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(dumps(obj))
