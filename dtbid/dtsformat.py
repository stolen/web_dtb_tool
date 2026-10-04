"""Text formatting and syntax highlighting for rendered DTS.

``wrap_dts`` breaks over-long property lines at points that remain valid DTS
(after top-level commas, or between cells inside ``<...>``/``[...]``).
``highlight_dts`` renders DTS text as HTML with token spans.
"""

import html
import re

WIDTH = 100

_TOKEN_RE = re.compile(
    r"/\*.*?\*/"                       # block comment
    r"|//[^\n]*"                       # line comment
    r"|^#[^\n]*"                       # preprocessor directive
    r'|"(?:\\.|[^"\\])*"'             # string
    r"|&\{[^}]*\}|&[A-Za-z_][\w-]*"   # phandle / path reference
    r"|\b0x[0-9a-fA-F]+\b|\b\d+\b"    # number
    r"|[A-Za-z_][\w,.@-]*(?=\s*:)"    # node label
    r"|\b[A-Z][A-Z0-9_]*\b"           # uppercase constant
    r"|[A-Za-z_][\w,.@-]*(?=\s*[={])",  # node or property name
    re.MULTILINE | re.DOTALL,
)


def wrap_dts(text, width=WIDTH):
    """Return ``text`` with property lines longer than ``width`` broken up."""
    return "\n".join(
        wrapped for line in text.split("\n") for wrapped in _wrap_line(line, width)
    )


def _continuation(prefix, indent):
    if len(prefix) <= 60:
        return " " * len(prefix)
    return indent + "        "


def _split_top_level(value):
    parts = []
    buf = []
    depth = 0
    in_string = False
    index = 0
    while index < len(value):
        char = value[index]
        if in_string:
            buf.append(char)
            if char == "\\" and index + 1 < len(value):
                buf.append(value[index + 1])
                index += 2
                continue
            if char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            buf.append(char)
            index += 1
            continue
        if char in "<[":
            depth += 1
        elif char in ">]":
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            index += 1
            if index < len(value) and value[index] == " ":
                index += 1
            continue
        buf.append(char)
        index += 1
    parts.append("".join(buf).strip())
    return parts


def _wrap_segments(prefix, segments, indent, width):
    cont = _continuation(prefix, indent)
    lines = [prefix + segments[0]]
    for segment in segments[1:]:
        if len(lines[-1]) + len(segment) + 3 <= width:
            lines[-1] += ", " + segment
        else:
            lines[-1] += ","
            lines.append(cont + segment)
    lines[-1] += ";"
    return lines


def _wrap_cells(prefix, value, indent, width, open_char, close_char):
    cells = value[1:-1].split()
    if not cells:
        return [prefix + value + ";"]
    cont = _continuation(prefix, indent)
    lines = [prefix + open_char]
    for cell in cells:
        piece = cell if lines[-1].endswith(open_char) else " " + cell
        if len(lines[-1]) + len(piece) > width - len(close_char) - 1:
            lines.append(cont + cell)
        else:
            lines[-1] += piece
    lines[-1] += close_char + ";"
    return lines


def _wrap_line(line, width):
    if len(line) <= width:
        return [line]
    stripped = line.lstrip(" ")
    indent = line[: len(line) - len(stripped)]
    marker = stripped.find(" = ")
    if marker == -1 or not stripped.endswith(";"):
        return [line]

    name = stripped[:marker]
    value = stripped[marker + 3 : -1]
    prefix = indent + name + " = "

    segments = _split_top_level(value)
    if len(segments) > 1:
        return _wrap_segments(prefix, segments, indent, width)
    if value.startswith("<") and value.endswith(">"):
        return _wrap_cells(prefix, value, indent, width, "<", ">")
    if value.startswith("[") and value.endswith("]"):
        return _wrap_cells(prefix, value, indent, width, "[", "]")
    return [line]


def highlight_dts(text):
    """Return ``text`` as HTML with DTS tokens wrapped in spans."""
    out = []
    position = 0
    for match in _TOKEN_RE.finditer(text):
        out.append(html.escape(text[position : match.start()], quote=False))
        token = match.group(0)
        out.append(f'<span class="{_token_class(token, text, match.end())}">')
        out.append(html.escape(token, quote=False))
        out.append("</span>")
        position = match.end()
    out.append(html.escape(text[position:], quote=False))
    return "".join(out)


def _token_class(token, text, end):
    if token.startswith(("/*", "//")):
        return "t-comment"
    if token.startswith("#"):
        return "t-directive"
    if token.startswith('"'):
        return "t-string"
    if token.startswith("&"):
        return "t-ref"
    if token[:2].lower() == "0x" or token[0].isdigit():
        return "t-number"
    rest = text[end:]
    index = 0
    while index < len(rest) and rest[index] in " \t":
        index += 1
    if index < len(rest) and rest[index] == ":":
        return "t-label"
    if token[0].isupper():
        return "t-const"
    return "t-name"


__all__ = ["WIDTH", "highlight_dts", "wrap_dts"]
