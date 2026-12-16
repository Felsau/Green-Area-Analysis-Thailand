"""Tiny Markdown -> HTML renderer for screenshots of the C29/C31 evidence files.

No Markdown library is installed in the project venvs, so this covers only the subset the
evidence files use: headings, paragraphs, nested '-' / '1.' lists, pipe tables, **bold**,
*italic*, `code`, <br> and bare http(s) links. Usage: python -I render_md.py IN.md OUT.html
"""

from __future__ import annotations

import html
import re
import sys


def inline(text: str) -> str:
    parts = re.split(r"(`[^`]*`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) >= 2:
            out.append("<code>" + html.escape(part[1:-1]) + "</code>")
            continue
        s = html.escape(part, quote=False).replace("&lt;br&gt;", "<br>")
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\*\w])\*(?!\s)(.+?)(?<!\s)\*(?![\*\w])", r"<em>\1</em>", s)
        s = re.sub(r"(https?://[^\s<)]+)", r'<a href="\1">\1</a>', s)
        out.append(s)
    return "".join(out)


def render(md: str) -> str:
    lines = md.replace("\r\n", "\n").lstrip("﻿").split("\n")
    out: list[str] = []
    stack: list[tuple[int, str]] = []  # (indent, tag)
    para: list[str] = []

    def close_lists(to_indent: int = -1) -> None:
        while stack and stack[-1][0] > to_indent:
            out.append("</li></" + stack.pop()[1] + ">")

    def flush_para() -> None:
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    i = 0
    while i < len(lines):
        line = lines[i]
        m_list = re.match(r"^(\s*)(-|\d+\.)\s+(.*)$", line)
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s\-:|]+\|\s*$", lines[i + 1]):
            flush_para(); close_lists()
            head = [c.strip() for c in line.strip().strip("|").split("|")]
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>")
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue
        if m_list:
            flush_para()
            indent = len(m_list.group(1))
            tag = "ol" if m_list.group(2)[0].isdigit() else "ul"
            if stack and indent > stack[-1][0]:
                out.append(f"<{tag}><li>")
                stack.append((indent, tag))
            else:
                close_lists(indent)
                if stack and stack[-1][0] == indent:
                    out.append("</li><li>")
                else:
                    out.append(f"<{tag}><li>")
                    stack.append((indent, tag))
            out.append(inline(m_list.group(3)))
        elif re.match(r"^#{1,6} ", line):
            flush_para(); close_lists()
            level = len(line.split(" ", 1)[0])
            out.append(f"<h{level}>{inline(line[level + 1:])}</h{level}>")
        elif not line.strip():
            flush_para(); close_lists()
        elif stack and line.startswith(" "):
            out.append(" " + inline(line.strip()))
        else:
            close_lists()
            para.append(line.strip())
        i += 1
    flush_para(); close_lists()
    return "\n".join(out)


CSS = """
body{font-family:"Segoe UI","Leelawadee UI",Tahoma,sans-serif;max-width:980px;margin:24px auto;padding:0 24px;
color:#1f2328;font-size:15px;line-height:1.6}
h1{font-size:1.7em;border-bottom:1px solid #d0d7de;padding-bottom:.3em}h2{font-size:1.35em;border-bottom:1px solid #d0d7de;padding-bottom:.3em;margin-top:1.6em}
table{border-collapse:collapse;margin:12px 0;display:block;overflow:auto}th,td{border:1px solid #d0d7de;padding:5px 10px;vertical-align:top}
th{background:#f6f8fa}tr:nth-child(2n) td{background:#f6f8fa}code{background:#eff1f3;padding:.1em .35em;border-radius:5px;font-size:88%}
a{color:#0969da;text-decoration:none}ul,ol{padding-left:2em}
"""


def main() -> int:
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, encoding="utf-8-sig") as f:
        body = render(f.read())
    title = html.escape(src.replace("\\", "/").rsplit("/", 1)[-1])
    with open(dst, "w", encoding="utf-8") as f:
        f.write(f'<!DOCTYPE html><html lang="th"><head><meta charset="utf-8"><title>{title}</title><style>{CSS}</style></head><body>\n{body}\n</body></html>\n')
    return 0


if __name__ == "__main__":
    sys.exit(main())
