"""Manualen (docs/MANUAL.md og docs/MANUAL.da.md) som HTML.

Bruges af hjælp-siden i KeyTray-vinduet og af tools/build_manual.py, der laver PDF'erne.
Konverteringen dækker kun den Markdown, manualen bruger: overskrifter, afsnit, lister,
tabeller, citater, kodeblokke, fed, kode, links og billeder. Al tekst bliver HTML-escapet.
"""
from __future__ import annotations

import base64
import html
import re
from pathlib import Path
from typing import Callable

REPO = "https://github.com/mrestore-dk/keytray"


def slug(text: str) -> str:
    """Samme anker som GitHub laver for en overskrift."""
    s = re.sub(r"[^\w\- ]", "", text.strip().lower())
    return s.replace(" ", "-")


def _inline(text: str, link: Callable[[str], tuple[str, bool]], img: Callable[[str], str]) -> str:
    out, pos = [], 0
    pattern = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)|\[([^\]]+)\]\(([^)]+)\)|`([^`]+)`|\*\*([^*]+)\*\*")
    for m in pattern.finditer(text):
        out.append(html.escape(text[pos:m.start()]))
        if m.group(2) is not None:
            out.append(f'<img src="{html.escape(img(m.group(2)))}" alt="{html.escape(m.group(1))}" loading="lazy">')
        elif m.group(4) is not None:
            href, external = link(m.group(4))
            ext = ' target="_blank" rel="noopener"' if external else ""
            out.append(f'<a href="{html.escape(href)}"{ext}>{_inline(m.group(3), link, img)}</a>')
        elif m.group(5) is not None:
            out.append(f"<code>{html.escape(m.group(5))}</code>")
        else:
            out.append(f"<strong>{_inline(m.group(6), link, img)}</strong>")
        pos = m.end()
    out.append(html.escape(text[pos:]))
    return "".join(out)


def to_html(md: str, link: Callable[[str], tuple[str, bool]], img: Callable[[str], str]) -> str:
    lines, out, i = md.splitlines(), [], 0
    inl = lambda t: _inline(t, link, img)  # noqa: E731
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
            i += 1
            continue
        m = re.match(r"(#{1,4}) (.+)", line)
        if m:
            n, text = len(m.group(1)), m.group(2)
            out.append(f'<h{n} id="{slug(text)}">{inl(text)}</h{n}>')
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, body = rows[0], rows[1:]
            out.append("<table><thead><tr>" + "".join(f"<th>{inl(c)}</th>" for c in head) + "</tr></thead><tbody>" +
                       "".join("<tr>" + "".join(f"<td>{inl(c)}</td>" for c in r) + "</tr>" for r in body) +
                       "</tbody></table>")
            continue
        if line.startswith("> "):
            quote = []
            while i < len(lines) and lines[i].startswith("> "):
                quote.append(lines[i][2:])
                i += 1
            out.append(f"<blockquote><p>{inl(' '.join(quote))}</p></blockquote>")
            continue
        m = re.match(r"(\s*)(\d+\.|-) (.+)", line)
        if m:
            tag = "ol" if m.group(2)[0].isdigit() else "ul"
            items = []
            while i < len(lines):
                m = re.match(r"(\s*)(\d+\.|-) (.+)", lines[i])
                if not m:
                    break
                if m.group(1) and items:  # underpunkt
                    items[-1] += f"<ul><li>{inl(m.group(3))}</li></ul>"
                else:
                    items.append(inl(m.group(3)))
                i += 1
            joined = "".join(f"<li>{x}</li>" for x in items).replace("</ul></li><li><ul>", "")
            out.append(f"<{tag}>{joined}</{tag}>".replace("</ul><ul>", ""))
            continue
        para = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,4} |```|\||> |\s*(\d+\.|-) )", lines[i]):
            para.append(lines[i])
            i += 1
        out.append(f"<p>{inl(' '.join(para))}</p>")
    return "\n".join(out)


def source(docs: Path, lang: str) -> Path:
    return docs / ("MANUAL.da.md" if lang == "da" else "MANUAL.md")


STYLE = """
:root{--bg:#1C1926;--surface:#252131;--rule:#3A3450;--accent:#C9B8F0;--ink:#EEEAF6;--mist:#9D96B3;--code:#2D2840;color-scheme:dark}
:root[data-theme=light]{--bg:#FFFFFF;--surface:#F6F4FB;--rule:#DDD6EC;--accent:#6A53B8;--ink:#1F1A2E;--mist:#5E5775;--code:#ECE8F6;color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "Segoe UI Variable Text","Segoe UI",system-ui,sans-serif}
main{max-width:820px;margin:0 auto;padding:28px 34px 60px}
h1{font:600 34px/1.2 "Bahnschrift","Segoe UI",sans-serif;margin:8px 0 14px}
h2{font:600 23px/1.25 "Bahnschrift","Segoe UI",sans-serif;margin:42px 0 10px;padding-top:12px;border-top:1px solid var(--rule)}
h3{font-size:17px;margin:26px 0 6px}
a{color:var(--accent)}p,li{max-width:72ch}li{margin:3px 0}
code{background:var(--code);padding:1px 6px;border-radius:5px;font:13px Consolas,"Cascadia Mono",monospace}
pre{background:var(--code);padding:12px 16px;border-radius:10px;overflow:auto}pre code{padding:0;background:none}
table{border-collapse:collapse;margin:12px 0;width:100%;font-size:14px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--rule);vertical-align:top}th{color:var(--mist);font-weight:600}
blockquote{margin:14px 0;padding:10px 16px;border-left:4px solid var(--accent);background:var(--surface);border-radius:0 10px 10px 0}
blockquote p{margin:0}
img{max-width:100%;border-radius:12px;border:1px solid var(--rule);margin:10px 0;display:block}
@media print{body{font-size:11pt}main{max-width:none;padding:0}h2{break-after:avoid;margin-top:28px}
 img,table,pre,blockquote{break-inside:avoid}a{text-decoration:none}}
@page{size:A4;margin:16mm 16mm 18mm}
"""


def page(md: str, lang: str, link, img, theme: str = "dark", extra_head: str = "") -> str:
    title = "KeyTray-manual" if lang == "da" else "KeyTray manual"
    return (f'<!DOCTYPE html><html lang="{lang}" data-theme="{theme}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>'
            f"<style>{STYLE}</style>{extra_head}</head><body><main>{to_html(md, link, img)}</main></body></html>")


def _repo_link(target: str, lang: str, help_url: Callable[[str], str] | None) -> tuple[str, bool]:
    if target.startswith("#"):
        return target, False
    if target in ("MANUAL.md", "MANUAL.da.md") and help_url:
        return help_url("da" if target.endswith(".da.md") else "en"), False
    if target.startswith("http"):
        return target, True
    clean = target.replace("../", "")
    return f"{REPO}/blob/main/{clean if '/' in target and '../' in target else 'docs/' + clean}", True


def help_page(docs: Path, lang: str, theme: str, help_url: Callable[[str], str],
              img_url: Callable[[str], str], extra_head: str = "") -> str:
    """Hjælp-siden i vinduet."""
    md = source(docs, lang).read_text(encoding="utf-8")
    return page(md, lang, lambda t: _repo_link(t, lang, help_url), img_url, theme, extra_head)


def pdf_html(docs: Path, lang: str) -> str:
    """Selvstændig HTML til PDF: lyst tema og billederne indlejret."""
    md = source(docs, lang).read_text(encoding="utf-8")

    def embed(src: str) -> str:
        p = (docs / src).resolve()
        if not p.is_file() or docs.resolve() not in p.parents:
            return ""
        return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode()

    return page(md, lang, lambda t: _repo_link(t, lang, None), embed, "light")
