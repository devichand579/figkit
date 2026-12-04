"""Live papers: find and read any arXiv paper through alphaXiv, and pull its real figures from arXiv.

alphaXiv (https://www.alphaxiv.org/docs/mcp) answers in text only, so figures come from arXiv. The paper's HTML
page is used first: `<img>` PNGs as-is and `<object>` SVGs rasterized with PyMuPDF. When there is no HTML page,
or arXiv could not convert some of its graphics (often PDF figures), every figure is cropped from the PDF instead:
the region drawn directly above each "Figure N." caption, so numbers and captions match the PDF. Environment:
  ALPHAXIV_API_KEY      key from alphaXiv Settings > MCP/API (required for search and read)
  ALPHAXIV_MCP_URL      endpoint override (default https://api.alphaxiv.org/mcp/v1)
  FIGKIT_PAPERS_CACHE   where downloaded pages and figures go (default ~/.cache/figkit/papers)
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import fitz

ALPHAXIV_URL = "https://api.alphaxiv.org/mcp/v1"
KEY_HELP = "set ALPHAXIV_API_KEY (create a key at https://www.alphaxiv.org under Settings > MCP/API)"
PRIORITIES = ("default", "recency", "historical", "popular")
RASTER_PX = 1600
PDF_GAP = 24

_PDF_CAPTION = re.compile(r"\s*(?:Figure|Fig\.)\s*(\d+)\s*[.:|]")
_ARXIV_ID = re.compile(r"(\d{4}\.\d{4,5})(v\d+)?|([a-z][a-z.-]+/\d{7})(v\d+)?", re.I)


class AlphaXivError(RuntimeError):
    pass


def arxiv_id(paper: str) -> str:
    """Bare arXiv id (version kept if given) from an id, an arxiv.org / alphaxiv.org URL, or `[ID=...]` text."""
    m = _ARXIV_ID.search(paper)
    if not m:
        raise ValueError(f"no arXiv id in {paper!r}; pass an id like 2406.11717 or an arxiv.org/alphaxiv.org URL")
    return "".join(g for g in m.groups() if g)


def _sse_message(raw: str, request_id: int) -> dict[str, Any]:
    if raw.lstrip().startswith("{"):
        return json.loads(raw)
    for block in raw.split("\n\n"):
        data = "\n".join(line[5:].lstrip() for line in block.splitlines() if line.startswith("data:"))
        if data:
            msg = json.loads(data)
            if msg.get("id") == request_id:
                return msg
    raise AlphaXivError(f"no response in alphaXiv stream: {raw[:200]!r}")


def call_alphaxiv(tool: str, arguments: dict[str, Any]) -> str:
    """Call one alphaXiv MCP tool. The server is sessionless, so each call is a single JSON-RPC POST."""
    key = os.environ.get("ALPHAXIV_API_KEY")
    if not key:
        raise AlphaXivError(KEY_HELP)
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    req = urllib.request.Request(
        os.environ.get("ALPHAXIV_MCP_URL", ALPHAXIV_URL), data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                 "MCP-Protocol-Version": "2025-06-18", "Authorization": f"Bearer {key}", "User-Agent": "figkit"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            raw = r.read().decode()
    except urllib.error.HTTPError as exc:
        detail = exc.headers.get("x-auth-error") or exc.read().decode(errors="replace")[:300]
        hint = f"; {KEY_HELP}" if exc.code in (401, 403) else ""
        raise AlphaXivError(f"alphaXiv {tool}: HTTP {exc.code} {detail}{hint}") from exc
    msg = _sse_message(raw, 1)
    if "error" in msg:
        raise AlphaXivError(f"alphaXiv {tool}: {msg['error'].get('message', msg['error'])}")
    result = msg["result"]
    text = "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
    if result.get("isError"):
        raise AlphaXivError(f"alphaXiv {tool}: {text}")
    return text


def discover(question: str, keywords: list[str], difficulty: int = 4, prioritize: str = "default",
             published_after: str | None = None, published_before: str | None = None) -> str:
    """Ranked candidate papers (5-15) with [ID=...] handles, titles, dates, votes, and abstract previews."""
    if prioritize not in PRIORITIES:
        raise ValueError(f"prioritize must be one of {PRIORITIES}")
    args: dict[str, Any] = {"question": question, "keywords": keywords or [question],
                            "difficulty": max(1, min(10, int(difficulty)))}
    if prioritize != "default":
        args["prioritize"] = prioritize
    if published_after:
        args["published_after"] = published_after
    if published_before:
        args["published_before"] = published_before
    return call_alphaxiv("discover_papers", args)


def read(paper: str, queries: list[str] | None = None, full_text: bool = False) -> str:
    """With queries: the PDF pages that answer them (XML, citable). Without: the paper's report or full text."""
    if queries:
        return call_alphaxiv("answer_pdf_queries", {"paper": paper, "queries": queries})
    url = paper if paper.startswith("http") else f"https://arxiv.org/abs/{arxiv_id(paper)}"
    return call_alphaxiv("get_paper_content", {"url": url, "fullText": full_text})


@dataclass
class Figure:
    number: int | None
    anchor: str
    caption: str
    graphics: list[str] = field(default_factory=list)
    inline_vector: bool = False
    missing: bool = False
    pdf_clip: tuple[int, float, float, float, float] | None = None

    def summary(self) -> dict[str, Any]:
        out: dict[str, Any] = {"figure": self.number, "anchor": self.anchor, "caption": self.caption,
                               "images": 1 if self.pdf_clip else len(self.graphics)}
        if self.inline_vector and not self.graphics:
            out["note"] = "drawn inline (TikZ); view it on the HTML page"
        elif self.missing and not self.graphics:
            out["note"] = "arXiv could not convert this graphic; ask paper_read how the figure is built"
        return out


class _FigureParser(HTMLParser):
    """Top-level LaTeXML `<figure class="ltx_figure">` blocks with their graphics and main caption."""

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.figures: list[Figure] = []
        self._fig_depth = 0
        self._caption_depth: int | None = None
        self._math_depth = 0
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        cls = a.get("class", "").split()
        if tag == "figure":
            if self._fig_depth:
                self._fig_depth += 1
            elif "ltx_figure" in cls:
                self.figures.append(Figure(None, a.get("id", ""), ""))
                self._fig_depth = 1
            return
        if not self._fig_depth:
            return
        fig = self.figures[-1]
        if tag == "figcaption" and self._fig_depth == 1 and not fig.caption:
            self._caption_depth, self._text = self._fig_depth, []
        elif tag == "math" and self._caption_depth is not None:
            self._math_depth += 1
            self._text.append(a.get("alttext", ""))
        elif tag == "img" and "ltx_missing_image" in cls:
            fig.missing = True
        elif tag == "img" and a.get("src") and not a["src"].startswith("data:"):
            fig.graphics.append(urljoin(self.base_url, a["src"]))
        elif tag == "object" and a.get("data"):
            fig.graphics.append(urljoin(self.base_url, a["data"]))
        elif tag == "svg" and "ltx_picture" in cls:
            fig.inline_vector = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "math" and self._math_depth:
            self._math_depth -= 1
        elif tag == "figcaption" and self._caption_depth is not None:
            fig = self.figures[-1]
            fig.caption = re.sub(r"\s+", " ", "".join(self._text)).strip()
            m = re.match(r"(?:Figure|Fig\.)\s*(\d+)\s*[:.]?\s*", fig.caption)
            if m:
                fig.number, fig.caption = int(m.group(1)), fig.caption[m.end():]
            self._caption_depth = None
        elif tag == "figure" and self._fig_depth:
            self._fig_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._caption_depth is not None and not self._math_depth:
            self._text.append(data)


def _cache_dir(pid: str) -> Path:
    root = Path(os.environ.get("FIGKIT_PAPERS_CACHE", Path.home() / ".cache" / "figkit" / "papers")).expanduser()
    path = root / re.sub(r"[^A-Za-z0-9_.-]", "_", pid)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _get(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "figkit-papers"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(), r.geturl()


def _html_figures(pid: str) -> tuple[str, list[Figure]]:
    page = f"https://arxiv.org/html/{pid}"
    cached = _cache_dir(pid) / "page.html"
    if cached.exists():
        html = cached.read_text()
    else:
        try:
            raw, final = _get(page)
        except urllib.error.HTTPError as exc:
            raise LookupError(f"{pid}: arXiv has no HTML version (HTTP {exc.code})") from exc
        html = raw.decode(errors="replace")
        if "ltx_page_main" not in html and "LaTeXML" not in html:
            raise LookupError(f"{pid}: arXiv HTML conversion unavailable")
        page = final
        cached.write_text(html)
    parser = _FigureParser(page.rstrip("/"))
    parser.feed(html)
    return page, parser.figures


def _pdf(pid: str) -> fitz.Document:
    cached = _cache_dir(pid) / "paper.pdf"
    if not cached.exists():
        cached.write_bytes(_get(f"https://arxiv.org/pdf/{pid}")[0])
    return fitz.open(cached)


def _pdf_figures(doc: fitz.Document) -> list[Figure]:
    """Each "Figure N." caption block plus the images, vector drawings, and labels stacked directly above it."""
    found: dict[int, Figure] = {}
    for pno, page in enumerate(doc):
        blocks = [b for b in page.get_text("blocks") if b[6] == 0]
        art = [fitz.Rect(i["bbox"]) for i in page.get_image_info()]
        art += [d["rect"] for d in page.get_drawings() if d["rect"].width < page.rect.width * 0.98]
        for block in blocks:
            m = _PDF_CAPTION.match(block[4])
            if not m or int(m.group(1)) in found:
                continue
            cap = fitz.Rect(block[:4])
            above = sorted((r for r in art if r.y1 <= cap.y0 + 2 and r.x1 > cap.x0 - 4 and r.x0 < cap.x1 + 4),
                           key=lambda r: -r.y1)
            if not above or cap.y0 - above[0].y1 > PDF_GAP:
                continue
            region = fitz.Rect(above[0])
            for r in above[1:]:
                if r.y1 >= region.y0 - PDF_GAP:
                    region |= r
            for t in blocks:
                tr = fitz.Rect(t[:4])
                if (tr.y0 >= region.y0 - 2 and tr.y1 <= cap.y0 + 1 and tr.x0 >= region.x0 - 30
                        and tr.x1 <= region.x1 + 30 and not _PDF_CAPTION.match(t[4])):
                    region |= tr
            clip = (pno, region.x0 - 4, region.y0 - 4, region.x1 + 4, min(region.y1 + 4, cap.y0))
            caption = re.sub(r"\s+", " ", block[4][m.end():]).strip()
            found[int(m.group(1))] = Figure(int(m.group(1)), f"pdf-p{pno + 1}", caption, pdf_clip=clip)
    return [found[n] for n in sorted(found)]


def list_figures(paper: str) -> tuple[str, list[Figure]]:
    """(source URL, figures in order): arXiv HTML, or the PDF when HTML is unavailable or lost some graphics."""
    pid = arxiv_id(paper)
    try:
        page, figs = _html_figures(pid)
    except LookupError:
        page, figs = "", []
    if page and not any(f.missing for f in figs):
        return page, figs
    try:
        pdf_figs = _pdf_figures(_pdf(pid))
    except urllib.error.HTTPError as exc:
        if page:
            return page, figs
        raise LookupError(f"{pid}: arXiv has neither an HTML page nor a PDF (HTTP {exc.code})") from exc
    if pdf_figs or not page:
        return f"https://arxiv.org/pdf/{pid}", pdf_figs
    return page, figs


def _rasterize(data: bytes, dest: Path) -> Path:
    doc = fitz.open(stream=data, filetype="svg")
    rect = doc[0].rect
    zoom = RASTER_PX / max(rect.width, rect.height, 1)
    doc[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False).save(dest)
    return dest


def figure_images(paper: str, fig: Figure) -> list[Path]:
    """Download (once) a figure's graphics as local PNG/JPG paths; SVGs and PDF crops are rasterized to PNG."""
    pid = arxiv_id(paper)
    cache = _cache_dir(pid)
    if fig.pdf_clip:
        dest = cache / f"fig{fig.number}.png"
        if not dest.exists():
            pno, *box = fig.pdf_clip
            clip = fitz.Rect(*box)
            zoom = RASTER_PX / max(clip.width, clip.height, 1)
            _pdf(pid)[pno].get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, alpha=False).save(dest)
        return [dest]
    out: list[Path] = []
    for i, url in enumerate(fig.graphics):
        stem = f"fig{fig.number or fig.anchor}_{i + 1}"
        suffix = Path(url.split("?")[0]).suffix.lower() or ".png"
        dest = cache / (stem + (".png" if suffix == ".svg" else suffix))
        if not dest.exists():
            data, _ = _get(url)
            if suffix == ".svg":
                _rasterize(data, dest)
            else:
                dest.write_bytes(data)
        out.append(dest)
    return out
