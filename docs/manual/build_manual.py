#!/usr/bin/env python3
"""
Build the TARZAN user manual from the TARZAN GitHub wiki.

Running this script (it takes no parameters):

    python3 build_manual.py

1. clones the wiki (https://github.com/andreamanini98/TARZAN.wiki.git) into ``wiki/``
   next to this script, replacing any previous copy;
2. translates every wiki page from GitHub-flavoured Markdown into LaTeX, writing
   a self-contained LaTeX project into ``latex/`` (one file per chapter, plus the
   preamble, the title page, and every figure, downloaded from GitHub);
3. compiles the project with XeLaTeX and stores the result as ``TARZAN_Manual.pdf``
   next to this script.

Requirements: git, a TeX distribution providing ``xelatex`` (``latexmk`` is used when
available), and network access. Optional: ``pygments`` (syntax highlighting of code
blocks) and ``rsvg-convert``/``cairosvg``/``inkscape`` (to convert SVG figures to PDF).

Only the Python standard library is needed; everything else is detected at run time.
"""

import datetime
import hashlib
import html
import math
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

try:  # Optional: syntax highlighting of code blocks.
    from pygments import highlight
    from pygments.formatters import LatexFormatter
    from pygments.lexers import get_lexer_by_name
    from pygments.util import ClassNotFound
    HAVE_PYGMENTS = True
except ImportError:  # pragma: no cover - depends on the environment
    HAVE_PYGMENTS = False


# --------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------

WIKI_GIT_URL = "https://github.com/andreamanini98/TARZAN.wiki.git"
WIKI_WEB_URL = "https://github.com/andreamanini98/TARZAN/wiki"
REPO_WEB_URL = "https://github.com/andreamanini98/TARZAN"

API_DOCS_URL = "https://andreamanini98.github.io/TARZAN/"  # Doxygen documentation (online)

# Docker image of TARZAN on Zenodo (this DOI always resolves to the latest version). The
# manual cites it in "About this Manual"; if a wiki page already lists a reference with
# this DOI, that reference is cited instead of adding a new one.
ZENODO_DOI = "10.5281/zenodo.24786313"
ZENODO_REFERENCE = ('A. Manini, M. Rossi, and P. San Pietro, "TARZAN Artifact -- Extended Version". '
                    'Docker image of TARZAN, Zenodo, 2026. DOI: '
                    f'[{ZENODO_DOI}](https://doi.org/{ZENODO_DOI}).')

HERE = Path(__file__).resolve().parent
WIKI_DIR = HERE / "wiki"
LATEX_DIR = HERE / "latex"
CHAPTERS_DIR = LATEX_DIR / "chapters"
FIGURES_DIR = LATEX_DIR / "figures"
BUILD_DIR = LATEX_DIR / "build"
OUTPUT_PDF = HERE / "TARZAN_Manual.pdf"
# Doxygen pages (Markdown) included as appendices: (path in the repository, online page).
# Each page is downloaded from the REPO_BRANCH branch on GitHub; if that fails (e.g. no
# network), the copy in the local checkout of the repository is used instead.
REPO_BRANCH = "main"
REPO_RAW_URL = f"https://raw.githubusercontent.com/andreamanini98/TARZAN/{REPO_BRANCH}"
REPO_ROOT = HERE.parent.parent
APPENDICES = [
    ("docs/doc_pages/lianaGrammar.md", API_DOCS_URL + "lianaGrammar.html"),
]
# License of TARZAN (path in the repository, fetched like the appendices): reported in the
# last appendix and summarised in a copyright notice on the back of the title page.
LICENSE_FILE = "LICENSE"

# Logo for the title page: the first file that exists is used. The original PNG logo of
# the repository comes first; assets/tarzan-logo.pdf is a vector tracing of it.
LOGO_SOURCES = [REPO_ROOT / "tlogo.png", HERE / "assets" / "tarzan-logo.pdf"]

HOME_PAGE = "Home"
HOME_CHAPTER_TITLE = "Introduction"

# LaTeX sectioning commands, assigned to the Markdown heading levels used in each page.
SECTIONING = ["section", "subsection", "subsubsection", "paragraph"]

# Width of the text block, in characters of the (\small) table font, and the space taken
# by the padding of each table column: used to fit tables within the page margins.
TABLE_CHARS_PER_LINE = 90
TABLE_COLUMN_PADDING = 2.2

# Inline code tokens longer than this get extra line-break opportunities (after / _ . etc.).
CODE_TOKEN_BREAK_LENGTH = 10

# Pygments lexers for fenced code block languages; other languages are printed verbatim.
LEXER_ALIASES = {
    "cpp": "cpp", "c++": "cpp", "c": "c", "h": "cpp", "hpp": "cpp",
    "cmake": "cmake",
    "bash": "bash", "sh": "bash", "shell": "bash", "zsh": "bash", "console": "bash",
    "python": "python", "py": "python",
    "json": "json", "yaml": "yaml", "yml": "yaml",
}

# Rewordings applied to the wiki text, where it refers to wiki pages (chapters of the
# manual) or to the wiki itself: (chapter title, text in the wiki, text in the manual).
# Every occurrence in that chapter is replaced. A rule that no longer matches (e.g.
# because the wiki was edited) is reported when building the manual.
WIKI_REWORDING = [
    (HOME_CHAPTER_TITLE, "This wiki contains", "This manual contains"),
    ("Installation", "in the following wiki documentation", "in this manual"),
    ("Timed CLTLoc Games", "are given in the next sections", "are given in the following chapters"),
    ("Solving TCG", "refer to the next section", "refer to the next chapter"),
    ("Synthesizing Winning Controller Strategies", "in the previous section", "in the previous chapter"),
    ("Synthesizing Winning Controller Strategies", "reference to the previous pages", "reference to the previous chapters"),
]

# Tool names typeset in small caps: name in the text -> spelling for \textsc. Where the
# font has no small caps (bold and sans-serif text, e.g. headings), the name is printed
# as it is written in the text (see \toolname in the preamble).
SMALL_CAPS_NAMES = {"TARZAN": "Tarzan", "Uppaal": "Uppaal", "TChecker": "TChecker"}

# Box titles for Markdown paragraphs starting with e.g. "**Warning:**".
CALLOUTS = {"warning": "Warning", "note": "Note", "important": "Important", "tip": "Tip", "update": "Update"}

# Characters that the main text font may lack, or that need special handling in LaTeX.
UNICODE_TEXT = {
    "\u2010": "-",                     # hyphen (used in wiki page names)
    "\u2011": "-",                     # non-breaking hyphen
    "\u2013": "--",
    "\u2014": "---",
    "\u00a0": "~",                     # &nbsp;
    "\u2192": r"\ensuremath{\rightarrow}",
    "\u2190": r"\ensuremath{\leftarrow}",
    "\u21d2": r"\ensuremath{\Rightarrow}",
    "\u2264": r"\ensuremath{\leq}",
    "\u2265": r"\ensuremath{\geq}",
    "\u2260": r"\ensuremath{\neq}",
    "\u2026": r"\ldots{}",
    "\u00d7": r"\ensuremath{\times}",
}

LATEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "{": r"\{", "}": r"\}",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
}


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------

def log(message):
    print(f"[build_manual] {message}", flush=True)


def run(cmd, cwd=None, check=True, quiet=False):
    """Runs a command, returning the CompletedProcess."""
    result = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and result.returncode != 0:
        if not quiet:
            sys.stderr.write(result.stdout[-4000:] + "\n" + result.stderr[-4000:] + "\n")
        raise RuntimeError(f"command failed ({result.returncode}): {' '.join(map(str, cmd))}")
    return result


def escape_text(text):
    """Escapes plain text for LaTeX (outside of math and code)."""
    out = []
    for ch in text:
        if ch in LATEX_SPECIAL:
            out.append(LATEX_SPECIAL[ch])
        elif ch in UNICODE_TEXT:
            out.append(UNICODE_TEXT[ch])
        else:
            out.append(ch)
    return "".join(out)


def typographic_conventions(latex):
    """Applies the manual's typographic conventions to escaped (LaTeX) text: C++ with a
    monospaced "++", "e.g."/"i.e." in italics, and tool names in small caps."""
    latex = re.sub(r"(?<![A-Za-z])C\+\+", r"C\\texttt{++}", latex)
    latex = re.sub(r"(?<![A-Za-z\\])([eE]\.g\.|[iI]\.e\.)", r"\\emph{\1\\@}", latex)
    for name, small_caps in SMALL_CAPS_NAMES.items():
        latex = re.sub(rf"(?<![A-Za-z\\]){re.escape(name)}(?![A-Za-z])",
                       lambda m: f"\\toolname{{{small_caps}}}{{{name}}}", latex)
    return latex


def escape_code(text):
    """Escapes text typeset in monospace. Spaces are the preferred line-break points;
    long tokens (e.g. paths) also get break opportunities after separators, so that
    they never stick out of the margins."""
    out = []
    for token in re.split(r"( +)", text):
        breakable = len(token) > CODE_TOKEN_BREAK_LENGTH
        for ch in token:
            if ch in LATEX_SPECIAL:
                out.append(LATEX_SPECIAL[ch])
            elif ch == "\u00a0":
                out.append("~")
            elif ch == "-":
                out.append("-{}")  # avoid the "--" ligature
            else:
                out.append(ch)
            if breakable and ch in "/_.:,;=":
                out.append(r"\codebreak{}")
    return "".join(out)


def plain_text(markdown):
    """A rough plain-text rendering of an inline Markdown fragment (used for widths,
    PDF bookmarks and labels)."""
    text = re.sub(r"<[^>]+>", "", markdown)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[`*]", "", text)
    text = re.sub(r"(?<!\w)_|_(?!\w)", "", text)
    text = re.sub(r"\$([^$]*)\$", r"\1", text)
    text = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\[a-zA-Z]+", "", text)
    return html.unescape(text).strip()


def slugify(text):
    text = text.replace("\u2010", "-")
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return text or "page"


# --------------------------------------------------------------------------------------
# Wiki pages
# --------------------------------------------------------------------------------------

class WikiPage:
    def __init__(self, path):
        self.path = path
        self.name = path.stem                                          # e.g. "0-‐-A-Refined-..."
        match = re.match(r"^(\d+)", self.name)
        self.number = int(match.group(1)) if match else None
        if self.name == HOME_PAGE:
            self.title = HOME_CHAPTER_TITLE
        else:
            # GitHub wikis display '-' as a space and U+2010 as a literal hyphen.
            title = self.name.replace("-", " ").replace("\u2010", "-")
            title = re.sub(r"^\d+\s*-\s*", "", title)                  # drop the "N - " prefix
            self.title = re.sub(r"\s+", " ", title).strip()
        self.slug = slugify(self.title)
        self.label = f"chap:{self.slug}"
        self.urls = {f"{WIKI_WEB_URL}/{urllib.parse.quote(self.name)}", f"{WIKI_WEB_URL}/{self.name}"}
        if self.name == HOME_PAGE:
            self.urls |= {WIKI_WEB_URL, WIKI_WEB_URL + "/"}

    def sort_key(self):
        if self.name == HOME_PAGE:
            return (0, 0, "")
        if self.number is not None:
            return (1, self.number, self.name)
        return (2, 0, self.name.lower())


def clone_wiki():
    """Clones a fresh copy of the wiki next to this script. If cloning fails (e.g. no
    network), a previously cloned copy is used, when available."""
    staging = WIKI_DIR.with_name(WIKI_DIR.name + ".tmp")
    if staging.exists():
        shutil.rmtree(staging)
    log(f"cloning {WIKI_GIT_URL}")
    try:
        run(["git", "clone", "--quiet", "--depth", "1", WIKI_GIT_URL, str(staging)])
        if WIKI_DIR.exists():
            shutil.rmtree(WIKI_DIR)
        staging.rename(WIKI_DIR)
    except RuntimeError:
        if staging.exists():
            shutil.rmtree(staging)
        if not (WIKI_DIR / ".git").exists():
            raise
        log("warning: cloning failed, using the previously cloned wiki")
    info = run(["git", "log", "-1", "--format=%h%n%cs"], cwd=WIKI_DIR).stdout.split()
    return {"commit": info[0], "date": info[1]} if len(info) == 2 else {"commit": "unknown", "date": ""}


def collect_pages():
    pages = [WikiPage(p) for p in WIKI_DIR.glob("*.md") if not p.name.startswith("_")]
    pages.sort(key=WikiPage.sort_key)
    return pages


def fetch_repository_file(repo_path):
    """Returns the content of a file of the TARZAN repository, downloaded from GitHub
    (branch REPO_BRANCH) or, if that fails, read from the local checkout; None if
    neither is available."""
    url = f"{REPO_RAW_URL}/{repo_path}"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "tarzan-manual-builder"})
        with urllib.request.urlopen(request, timeout=60) as response:
            text = response.read().decode("utf-8")
        log(f"using {repo_path} (downloaded from GitHub, branch {REPO_BRANCH})")
        return text
    except Exception as exc:  # network errors, HTTP errors (e.g. file not pushed yet), ...
        local = REPO_ROOT / repo_path
        if local.is_file():
            log(f"warning: could not download {url} ({exc}); using the local copy {local}")
            return local.read_text(encoding="utf-8")
        log(f"warning: could not download {url} ({exc}) and no local copy exists")
        return None


LICENSE_LABEL = "app:license"


def license_chapter(converter, text):
    """The license as an appendix, and the copyright notice for the back of the title
    page. Returns (title, appendix LaTeX, copyright-page LaTeX)."""
    paragraphs = [" ".join(line.strip() for line in block.splitlines())
                  for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip())]
    title = "License"
    if paragraphs and len(paragraphs[0]) < 60 and "license" in paragraphs[0].lower():
        title = paragraphs.pop(0)  # e.g. "MIT License"
    copyright_lines = [p for p in paragraphs if p.lower().startswith("copyright")]

    def tex(paragraph):
        paragraph = re.sub(r"\((c|C)\)", "\u00a9", paragraph)  # "(c)" -> copyright sign
        return converter.inline(paragraph)

    appendix = (f"% Generated by build_manual.py from the file {LICENSE_FILE} of the TARZAN repository.\n"
                f"% Do not edit: changes are overwritten when the manual is rebuilt.\n\n"
                f"\\chapter{{{escape_text(title)}}}\n\\label{{{LICENSE_LABEL}}}\n\n"
                f"\\toolname{{Tarzan}}{{TARZAN}} is distributed under the following license, reported from "
                f"the file \\inlinecode{{{escape_code(LICENSE_FILE)}}} of its repository.\n\n"
                # Legal text: no hyphenation (it would split e.g. "MERCHANTABILITY").
                + "\\begingroup\\raggedright\\hyphenpenalty=10000\\exhyphenpenalty=10000\n\n"
                + "\n\n".join(tex(p) for p in paragraphs) + "\\par\n\\endgroup\n")
    copyright_page = ("% Generated by build_manual.py. Do not edit: changes are overwritten when the manual is rebuilt.\n"
                      "\\clearpage\n\\thispagestyle{empty}\n\\null\\vfill\n\\noindent{\\small\n"
                      + "".join(f"{tex(c)}\\par\n" for c in copyright_lines)
                      + "\\medskip\n"
                      f"\\toolname{{Tarzan}}{{TARZAN}} is distributed under the {escape_text(title)}; "
                      f"the full text is reported in Appendix~\\ref{{{LICENSE_LABEL}}}.\\par}}\n"
                      "\\clearpage\n")
    return title, appendix, copyright_page


def read_footer():
    """The wiki footer (e.g. "Name, Affiliation") is used as the manual's author line."""
    footer = WIKI_DIR / "_Footer.md"
    if not footer.exists():
        return None, None
    text = plain_text(footer.read_text(encoding="utf-8")).replace("\n", " ").strip()
    if not text:
        return None, None
    author, _, affiliation = text.partition(",")
    return author.strip(), affiliation.strip() or None


# --------------------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------------------

class FigureStore:
    """Downloads figures referenced by the wiki into latex/figures (SVGs become PDFs)."""

    CONTENT_TYPES = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg",
                     "image/jpg": ".jpg", "image/svg+xml": ".svg", "image/gif": ".gif"}

    def __init__(self):
        self.cache = {}

    def get(self, url, hint):
        """Returns the figure path relative to latex/, or None if it cannot be used."""
        if url in self.cache:
            return self.cache[url]
        result = None
        try:
            result = self._fetch(url, hint)
        except Exception as exc:  # network errors, conversion errors, ...
            log(f"warning: could not include figure {url}: {exc}")
        self.cache[url] = result
        return result

    def _fetch(self, url, hint):
        if not re.match(r"^https?://", url):
            local = (WIKI_DIR / url).resolve()
            if not local.is_file():
                raise FileNotFoundError(url)
            data, ext = local.read_bytes(), local.suffix.lower()
        else:
            request = urllib.request.Request(url, headers={"User-Agent": "tarzan-manual-builder"})
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read()
                ctype = response.headers.get_content_type()
            ext = self.CONTENT_TYPES.get(ctype) or Path(urllib.parse.urlparse(url).path).suffix.lower()
        if ext not in (".pdf", ".png", ".jpg", ".jpeg", ".svg"):
            ext = self._sniff(data)
        stem = f"{slugify(hint)[:40]}-{hashlib.sha1(url.encode()).hexdigest()[:8]}"
        target = FIGURES_DIR / f"{stem}{ext}"
        target.write_bytes(data)
        if ext == ".svg":
            target = self._svg_to_pdf(target)
        return target.relative_to(LATEX_DIR).as_posix()

    @staticmethod
    def _sniff(data):
        if data.startswith(b"%PDF"):
            return ".pdf"
        if data.startswith(b"\x89PNG"):
            return ".png"
        if data.startswith(b"\xff\xd8"):
            return ".jpg"
        if b"<svg" in data[:2048]:
            return ".svg"
        raise ValueError("unsupported image format")

    @staticmethod
    def _svg_to_pdf(svg):
        pdf = svg.with_suffix(".pdf")
        converters = []
        if shutil.which("rsvg-convert"):
            converters.append(["rsvg-convert", "-f", "pdf", "-o", str(pdf), str(svg)])
        if shutil.which("inkscape"):
            converters.append(["inkscape", str(svg), "--export-type=pdf", f"--export-filename={pdf}"])
        for cmd in converters:
            if run(cmd, check=False).returncode == 0 and pdf.exists():
                svg.unlink()
                return pdf
        try:
            import cairosvg  # type: ignore
            cairosvg.svg2pdf(url=str(svg), write_to=str(pdf))
            svg.unlink()
            return pdf
        except ImportError:
            pass
        raise RuntimeError("no SVG converter found (install rsvg-convert, inkscape or cairosvg)")


# --------------------------------------------------------------------------------------
# Markdown -> LaTeX
# --------------------------------------------------------------------------------------

FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^\s`]*)\s*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HR_RE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
HTML_BLOCK_RE = re.compile(r"^\s*<(p|div|img|figure|details|table|center|picture)\b", re.I)
HTML_LINK_IMG_RE = re.compile(r"^\s*<a\b")
CALLOUT_RE = re.compile(r"^\*\*(%s):?\*\*:?\s*" % "|".join(CALLOUTS), re.I)
GRAMMAR_LANGUAGE = "x-html-grammar"
REFERENCES_HEADING_RE = re.compile(r"^\W*(references?|bibliography)\W*$", re.I)
LABEL_RE = re.compile(r"^\*\*[^*]+\*\*:?$")
WARNING_HEADING_RE = re.compile(r"^\W*(warning|note|important)\W*$", re.I)

PH_OPEN, PH_CLOSE = "\ue000", "\ue001"
BOLD_OPEN, BOLD_CLOSE, ITAL_OPEN, ITAL_CLOSE = "\ue010", "\ue011", "\ue012", "\ue013"


class Converter:
    def __init__(self, pages, figures):
        self.figures = figures
        self.url_to_label = {}
        for page in pages:
            for url in page.urls:
                self.url_to_label[url.rstrip("/")] = page.label
        self.pygments_used = False
        # References of all pages, collected for a single bibliography at the end of
        # the manual: (key, Markdown text) pairs, in order of appearance.
        self.bibliography = []
        self._bib_keys_by_text = {}
        self.page_citations = {}  # reference number used in the current page -> key

    # ---------------------------------------------------------------- page level

    def convert_page(self, page):
        text = page.path.read_text(encoding="utf-8")
        text = self._preprocess(text)
        for title, old, new in WIKI_REWORDING:
            if title == page.title:
                if old in text:
                    text = text.replace(old, new)
                else:
                    log(f"warning: rewording rule not applied, \"{old}\" not found in chapter \"{title}\"")
        lines = text.split("\n")

        # Drop a leading H1 on the home page: the chapter title replaces it.
        if page.name == HOME_PAGE:
            while lines and not lines[0].strip():
                lines.pop(0)
            if lines and re.match(r"^#\s", lines[0]):
                lines.pop(0)

        return self._chapter(lines, page.title, page.label, page.slug,
                             f"the wiki page \"{page.name}\"")

    def convert_doxygen_page(self, name, text, online_url):
        """Converts a Doxygen Markdown page (e.g. docs/doc_pages/lianaGrammar.md) into a
        chapter (used for the appendices). Returns (title, LaTeX)."""
        text = text.replace("\r\n", "\n").replace("\t", "    ")
        title, lines = slugify(Path(name).stem), []
        in_html = False
        for line in text.split("\n"):
            stripped = line.strip()
            m = re.match(r"^[@\\]page\s+(\S+)\s*(.*)$", stripped)
            if m:
                title = m.group(2).strip() or m.group(1)
                continue
            if stripped == "\\htmlonly":
                in_html = True
                continue
            if stripped == "\\endhtmlonly":
                in_html = False
                continue
            if in_html:
                # Grammars are written as coloured HTML <pre> blocks: keep them as code
                # blocks of a dedicated "language", typeset by grammar_block().
                if re.match(r"^\s*<pre\b", line):
                    lines.append("```" + GRAMMAR_LANGUAGE)
                    rest = re.sub(r"^\s*<pre\b[^>]*>", "", line)
                    if rest.strip():
                        lines.append(rest)
                elif re.match(r"^\s*</pre>\s*$", line):
                    lines.append("```")
                else:
                    lines.append(line)
                continue
            if re.search(r"\]\(@ref\b", stripped) and re.fullmatch(r"\[[^\]]*\]\(@ref[^)]*\)", stripped):
                continue  # navigation links of the Doxygen site
            if HR_RE.match(line):
                continue  # separators between sections (sections already separate them)
            lines.append(re.sub(r"[@\\]ref\s+(\w+)", r"\1", line))
        slug = slugify(title)
        intro = (f"This appendix reproduces the page [{title}]({online_url}) of the online "
                 f"[TARZAN documentation]({API_DOCS_URL}).")
        latex = self._chapter([intro, ""] + lines, title, f"app:{slug}", slug,
                              f"the documentation page \"{name}\"")
        return title, latex

    def _chapter(self, lines, title, label, slug, origin):
        lines = self._extract_references(slug, lines)

        levels = sorted({len(m.group(1)) for line in self._outside_code(lines)
                         if (m := HEADING_RE.match(line))})
        self.level_map = {lvl: SECTIONING[min(i, len(SECTIONING) - 1)] for i, lvl in enumerate(levels)}

        body = self.convert_blocks(lines)
        header = (f"% Generated by build_manual.py from {origin}.\n"
                  f"% Do not edit: changes are overwritten when the manual is rebuilt.\n\n"
                  f"\\chapter{{{self.title_tex(title)}}}\n\\label{{{label}}}\n\n")
        return header + body.strip() + "\n"

    def _extract_references(self, slug, lines):
        """Removes the "References" sections of a page, moving their entries ("[n] ...")
        to the bibliography at the end of the manual. Citations "[n]" in the page are
        later turned into links to the corresponding bibliography entries; identical
        entries cited by different pages share the same bibliography entry."""
        self.page_citations = {}
        kept, i, n = [], 0, len(lines)
        in_code = None
        while i < n:
            line = lines[i]
            fence = FENCE_RE.match(line)
            if in_code is None and fence:
                in_code = fence.group(2)[0]
            elif in_code is not None:
                if line.strip().startswith(in_code * 3) and not line.strip().strip(in_code):
                    in_code = None
            heading = HEADING_RE.match(line) if in_code is None else None
            if not (heading and REFERENCES_HEADING_RE.match(heading.group(2))):
                kept.append(line)
                i += 1
                continue
            # Collect the section, up to the next heading of the same or a higher level.
            level, section = len(heading.group(1)), []
            i += 1
            while i < n:
                other = HEADING_RE.match(lines[i])
                if other and len(other.group(1)) <= level:
                    break
                section.append(lines[i])
                i += 1
            entries, current = [], None
            for entry_line in section:
                text = re.sub(r"^\s*(?:[-*+]\s+)?", "", entry_line).rstrip()
                m = re.match(r"^\[(\d+)\]\s*(.*)$", text)
                if m:
                    current = [m.group(1), m.group(2)]
                    entries.append(current)
                elif current is not None and text and not HR_RE.match(entry_line):
                    current[1] += " " + text
                elif not text:
                    current = None
            if not entries:  # not a list of numbered references: keep the section as it is
                kept.append(line)
                kept.extend(section)
                continue
            for number, text in entries:
                text = text.strip()
                key = self._bib_keys_by_text.get(text)
                if key is None:
                    key = f"ref:{slug}:{number}"
                    self._bib_keys_by_text[text] = key
                    self.bibliography.append((key, text))
                self.page_citations[number] = key
        while kept and (not kept[-1].strip() or HR_RE.match(kept[-1])):
            kept.pop()
        return kept

    def reference_key(self, text, contains, key, first=False):
        """Returns the key of the bibliography entry containing `contains`; if there is
        none, adds `text` as a new entry (at the beginning if `first`)."""
        for existing_key, existing_text in self.bibliography:
            if contains in existing_text:
                return existing_key
        if first:
            self.bibliography.insert(0, (key, text))
        else:
            self.bibliography.append((key, text))
        self._bib_keys_by_text[text] = key
        return key

    def bibliography_tex(self):
        """The bibliography with the references of all pages (empty if there are none)."""
        if not self.bibliography:
            return ""
        width = str(len(self.bibliography))
        out = ["% Generated by build_manual.py. Do not edit: changes are overwritten when the manual is rebuilt.",
               f"\\begin{{thebibliography}}{{{width}}}"]
        for key, text in self.bibliography:
            saved, self.page_citations = self.page_citations, {}
            out.append(f"\\bibitem{{{key}}} {self.inline(text)}")
            self.page_citations = saved
        out.append("\\end{thebibliography}")
        return "\n".join(out) + "\n"

    @staticmethod
    def _preprocess(text):
        text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
        # Remove the "Prev / Next" navigation links appended to every page.
        text = re.sub(r"<a\b[^>]*>\s*(?:\u2190\s*)?<strong>\s*(?:Prev|Next)\s*</strong>\s*(?:\u2192\s*)?</a>",
                      "", text, flags=re.S | re.I)
        lines = text.split("\n")
        # Drop trailing blank lines, '&nbsp;' fillers and horizontal rules left behind.
        while lines and (not lines[-1].strip() or lines[-1].strip() == "&nbsp;" or HR_RE.match(lines[-1])):
            lines.pop()
        return "\n".join(lines)

    @staticmethod
    def _outside_code(lines):
        in_code = None
        for line in lines:
            m = FENCE_RE.match(line)
            if in_code is None and m:
                in_code = m.group(2)[0]
                continue
            if in_code is not None:
                if line.strip().startswith(in_code * 3) and not line.strip().strip(in_code):
                    in_code = None
                continue
            yield line

    # ---------------------------------------------------------------- block level

    def _starts_block(self, lines, i):
        """True if lines[i] starts a block that interrupts a paragraph."""
        line = lines[i]
        if FENCE_RE.match(line) or HEADING_RE.match(line) or HR_RE.match(line):
            return True
        if line.strip() == "$$" or line.lstrip().startswith(">"):
            return True
        if HTML_BLOCK_RE.match(line) or self._is_link_image_block(lines, i):
            return True
        if self._is_table_start(lines, i):
            return True
        m = LIST_RE.match(line)
        if m and (not m.group(2)[0].isdigit() or m.group(2)[:-1] == "1"):
            return True
        return False

    @staticmethod
    def _is_table_start(lines, i):
        return (lines[i].lstrip().startswith("|") and i + 1 < len(lines)
                and TABLE_SEP_RE.match(lines[i + 1]) is not None)

    @staticmethod
    def _is_link_image_block(lines, i):
        """An <a ...> on its own line wrapping an <img> (a clickable figure)."""
        if not HTML_LINK_IMG_RE.match(lines[i]):
            return False
        chunk = []
        for line in lines[i:i + 10]:
            chunk.append(line)
            if "</a>" in line:
                break
        chunk = "\n".join(chunk)
        return "<img" in chunk.lower() and "</a>" in chunk

    def convert_blocks(self, lines):
        out = []
        i, n = 0, len(lines)
        # A "#### ! WARNING !" heading becomes a box holding the block that follows it.
        box_open = False
        box_start = 0

        def close_box():
            nonlocal box_open
            if box_open:
                out.append("\\end{calloutbox}\n")
                box_open = False

        while i < n:
            line = lines[i]
            stripped = line.strip()

            if not stripped:
                i += 1
                continue
            if box_open and len(out) > box_start:
                close_box()

            # Fenced code block.
            m = FENCE_RE.match(line)
            if m:
                indent, fence, lang = len(m.group(1)), m.group(2), m.group(3).lower()
                code = []
                i += 1
                while i < n:
                    s = lines[i].strip()
                    if s.startswith(fence[0] * len(fence)) and not s.strip(fence[0]):
                        i += 1
                        break
                    raw = lines[i]
                    code.append(raw[indent:] if raw[:indent].strip() == "" else raw)
                    i += 1
                out.append(self.code_block(code, lang))
                continue

            # Heading.
            m = HEADING_RE.match(line)
            if m:
                close_box()
                title = m.group(2)
                if WARNING_HEADING_RE.match(title):
                    word = WARNING_HEADING_RE.match(title).group(1).lower()
                    out.append(f"\\begin{{calloutbox}}{{{CALLOUTS[word]}}}\n")
                    box_open = True
                    box_start = len(out)
                else:
                    cmd = self.level_map.get(len(m.group(1)), "paragraph")
                    out.append(self.heading(cmd, title))
                i += 1
                continue

            # Display math: $$ ... $$ on their own lines.
            if stripped == "$$" or (stripped.startswith("$$") and not stripped.endswith("$$")):
                math = [stripped[2:]]
                i += 1
                while i < n and not lines[i].strip().endswith("$$"):
                    math.append(lines[i])
                    i += 1
                if i < n:
                    math.append(lines[i].strip()[:-2])
                    i += 1
                body = "\n".join(l for l in math if l.strip())
                out.append(f"\\[\n{body.strip()}\n\\]\n")
                continue

            # Horizontal rule.
            if HR_RE.match(line):
                out.append("\\par\\medskip\\noindent\\textcolor{rulegray}{\\rule{\\linewidth}{0.4pt}}\\par\\medskip\n")
                i += 1
                continue

            # Table.
            if self._is_table_start(lines, i):
                rows = []
                while i < n and lines[i].lstrip().startswith("|"):
                    rows.append(lines[i])
                    i += 1
                out.append(self.table(rows))
                continue

            # HTML blocks (figures, centred paragraphs, ...).
            if HTML_BLOCK_RE.match(line) or self._is_link_image_block(lines, i):
                chunk, i = self._collect_html(lines, i)
                out.append(self.html_block(chunk))
                continue

            # Block quote.
            if stripped.startswith(">"):
                quote = []
                while i < n and lines[i].strip().startswith(">"):
                    quote.append(re.sub(r"^\s*>\s?", "", lines[i]))
                    i += 1
                out.append("\\begin{quote}\n" + self.convert_blocks(quote) + "\\end{quote}\n")
                continue

            # List.
            if LIST_RE.match(line):
                items, i = self._collect_list(lines, i)
                out.append(self.list_block(items))
                continue

            # Paragraph.
            para = [stripped]
            i += 1
            while i < n and lines[i].strip() and not self._starts_block(lines, i):
                para.append(lines[i].strip())
                i += 1
            out.append(self.paragraph(" ".join(para)))

        close_box()
        return "\n".join(out)

    @staticmethod
    def _collect_html(lines, i):
        first = lines[i]
        chunk = [first]
        i += 1
        closing = None
        m = re.match(r"^\s*<(\w+)", first)
        tag = m.group(1).lower() if m else ""
        if tag in ("p", "div", "a", "details", "table", "center", "figure", "picture"):
            closing = f"</{tag}>"
        if closing and closing in first.lower():
            return "\n".join(chunk), i
        while i < len(lines):
            if closing is None and not lines[i].strip():
                break
            chunk.append(lines[i])
            i += 1
            if closing and closing in lines[i - 1].lower():
                break
        return "\n".join(chunk), i

    @staticmethod
    def _collect_list(lines, i):
        """Collects list items as (indent, ordered, text-lines) tuples."""
        items = []
        n = len(lines)
        while i < n:
            line = lines[i]
            m = LIST_RE.match(line)
            if m:
                items.append([len(m.group(1)), m.group(2)[0].isdigit(), [m.group(3).strip()]])
                i += 1
                continue
            if not line.strip():
                # A blank line ends the list unless the next line continues it.
                j = i + 1
                while j < n and not lines[j].strip():
                    j += 1
                if j < n and (LIST_RE.match(lines[j]) or
                              (items and len(lines[j]) - len(lines[j].lstrip()) > items[-1][0])):
                    i = j
                    continue
                break
            if FENCE_RE.match(line) or HEADING_RE.match(line) or HTML_BLOCK_RE.match(line):
                break
            items[-1][2].append(line.strip())  # continuation line
            i += 1
        return items, i

    # ---------------------------------------------------------------- emitters

    @staticmethod
    def title_tex(title):
        """A plain-text title (e.g. a chapter title) as LaTeX, with a plain version for
        the PDF bookmarks when formatting is applied."""
        plain = escape_text(title)
        formatted = typographic_conventions(plain)
        return formatted if formatted == plain else f"\\texorpdfstring{{{formatted}}}{{{plain}}}"

    def heading(self, cmd, title):
        formatted = self.inline(title)
        plain = escape_text(plain_text(title))
        if formatted != plain:
            formatted = f"\\texorpdfstring{{{formatted}}}{{{plain}}}"
        return f"\\{cmd}{{{formatted}}}\n"

    def paragraph(self, text):
        m = CALLOUT_RE.match(text)
        if m:
            title = CALLOUTS[m.group(1).lower()]
            rest = text[m.end():]
            rest = rest[:1].upper() + rest[1:]  # "**Warning:** be careful" -> "Be careful"
            return f"\\begin{{calloutbox}}{{{title}}}\n{self.inline(rest)}\n\\end{{calloutbox}}\n"
        if LABEL_RE.match(text):
            # A lone bold label (e.g. a file name introducing a code block): keep it on
            # the same page as what follows.
            return f"\\needspace{{5\\baselineskip}}\n{self.inline(text)}\\par\\nopagebreak[4]\n"
        return self.inline(text) + "\n"

    def list_block(self, items):
        out = []
        stack = []  # (indent, environment)

        for indent, ordered, text in items:
            env = "enumerate" if ordered else "itemize"
            while stack and indent < stack[-1][0] and len(stack) > 1:
                out.append(f"\\end{{{stack.pop()[1]}}}")
            if not stack or indent >= stack[-1][0] + 2:
                stack.append((indent, env))
                out.append(f"\\begin{{{env}}}")
            out.append(f"  \\item {self.inline(' '.join(text))}")
        while stack:
            out.append(f"\\end{{{stack.pop()[1]}}}")
        return "\n".join(out) + "\n"

    def code_block(self, code, lang):
        if lang == GRAMMAR_LANGUAGE:
            return self.grammar_block(code)
        code = [line.rstrip() for line in code]
        while code and not code[0]:
            code.pop(0)
        while code and not code[-1]:
            code.pop()
        source = "\n".join(code)
        lexer_name = LEXER_ALIASES.get(lang)
        if HAVE_PYGMENTS and lexer_name:
            try:
                lexer = get_lexer_by_name(lexer_name, stripnl=False, ensurenl=False)
                formatter = LatexFormatter(nowrap=True, commandprefix="PYG")
                body = highlight(source, lexer, formatter).rstrip("\n")
                self.pygments_used = True
                return f"\\begin{{codeblock}}\n{body}\n\\end{{codeblock}}\n"
            except ClassNotFound:
                pass
        return f"\\begin{{plaincode}}\n{source}\n\\end{{plaincode}}\n"

    @staticmethod
    def grammar_block(html_lines):
        """Typesets a grammar written as an HTML <pre> block whose <span>s mark
        non-terminals (bold) and terminals (coloured). The layout is monospaced, so the
        alignment of the original is kept; symbols that the monospace font may lack are
        drawn in boxes exactly one character wide."""
        # ($ is an ordinary character inside Verbatim: math needs \ensuremath.)
        wide = {"\u27e8": r"\grmsym{\ensuremath{\langle}}", "\u27e9": r"\grmsym{\ensuremath{\rangle}}",
                "\u03b5": r"\grmsym{\ensuremath{\varepsilon}}"}

        def esc(text):
            text = html.unescape(text)
            out = []
            k = 0
            while k < len(text):
                if text.startswith("\u2015\u2015>", k):  # "――>" is the rule arrow
                    out.append(r"\grmarrow{}")
                    k += 3
                    continue
                ch = text[k]
                out.append({"\\": r"\grmbs{}", "{": r"\grmob{}", "}": r"\grmcb{}"}.get(ch, wide.get(ch, ch)))
                k += 1
            return "".join(out)

        def convert(line):
            out, pos = [], 0
            for m in re.finditer(r"<span\s+style=\"([^\"]*)\"\s*>(.*?)</span>", line):
                out.append(esc(re.sub(r"<[^>]+>", "", line[pos:m.start()])))
                style, content = m.group(1).lower(), esc(m.group(2))
                if "bold" in style:
                    out.append(f"\\grmnt{{{content}}}")
                elif "color" in style:
                    out.append(f"\\grmt{{{content}}}")
                else:
                    out.append(content)
                pos = m.end()
            out.append(esc(re.sub(r"<[^>]+>", "", line[pos:])))
            return "".join(out).rstrip()

        lines = [convert(line) for line in html_lines]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        return "\\begin{grammarblock}\n" + "\n".join(lines) + "\n\\end{grammarblock}\n"

    def table(self, rows):
        def split_row(row):
            row = row.strip()
            if row.startswith("|"):
                row = row[1:]
            if row.endswith("|") and not row.endswith("\\|"):
                row = row[:-1]
            cells, current, in_code = [], [], False
            k = 0
            while k < len(row):
                ch = row[k]
                if ch == "\\" and k + 1 < len(row) and row[k + 1] == "|":
                    current.append("|")
                    k += 2
                    continue
                if ch == "`":
                    in_code = not in_code
                if ch == "|" and not in_code:
                    cells.append("".join(current).strip())
                    current = []
                else:
                    current.append(ch)
                k += 1
            cells.append("".join(current).strip())
            return cells

        header = split_row(rows[0])
        aligns = []
        for spec in split_row(rows[1]):
            spec = spec.strip()
            if spec.startswith(":") and spec.endswith(":"):
                aligns.append("c")
            elif spec.endswith(":"):
                aligns.append("r")
            else:
                aligns.append("l")
        body = [split_row(r) for r in rows[2:]]
        ncols = len(header)
        body = [(r + [""] * ncols)[:ncols] for r in body]
        aligns = (aligns + ["l"] * ncols)[:ncols]

        colspec = self._table_colspec([header] + body, aligns)

        out = ["\\begin{manualtable}", f"\\begin{{xltabular}}{{\\linewidth}}{{{colspec}}}", "\\toprule"]
        out.append(" & ".join(f"\\tableheader{{{self.inline(c)}}}" for c in header) + " \\\\")
        out.append("\\midrule\n\\endhead")
        out.append("\\bottomrule\n\\endlastfoot")
        for k, r in enumerate(body):
            sep = "\\addlinespace[2pt]" if k < len(body) - 1 else ""
            out.append(" & ".join(self.inline(c) for c in r) + " \\\\" + sep)
        out += ["\\end{xltabular}", "\\end{manualtable}"]
        return "\n".join(out) + "\n"

    @staticmethod
    def _table_colspec(rows, aligns):
        """Chooses column types and widths so that the table always fits the text width.

        Widths are estimated in characters of the table font (monospace text counts
        more than proportional text). If every row fits on one line, columns keep their
        natural width. Otherwise, columns whose content is short keep their natural
        width, and the remaining space is split among the other columns (wrapping X
        columns) so as to minimise the estimated height of the table."""
        def text_len(cell):
            code = sum(len(c) for c in re.findall(r"`([^`]*)`", cell))
            rest = len(plain_text(re.sub(r"`[^`]*`", "", cell)))
            return rest + 1.25 * code

        def longest_word(cell):
            words = [(len(w), False) for w in plain_text(re.sub(r"`[^`]*`", " ", cell)).split()]
            words += [(len(w), True) for c in re.findall(r"`([^`]*)`", cell) for w in c.split()]
            return max((1.25 * n if code else n for n, code in words), default=1)

        ncols = len(aligns)
        lengths = [[text_len(r[c]) for c in range(ncols)] for r in rows]
        natural = [max(row[c] for row in lengths) for c in range(ncols)]
        minimum = [max(6.0, max(longest_word(r[c]) for r in rows) + 1) for c in range(ncols)]
        budget = TABLE_CHARS_PER_LINE - TABLE_COLUMN_PADDING * ncols

        if sum(natural) <= budget:
            return "@{}" + "".join(aligns) + "@{}"

        # Columns that fit within a fair share of the free space keep their natural width.
        flexible, available = list(range(ncols)), budget
        while True:
            share = available / len(flexible)
            fixed = [c for c in flexible if natural[c] <= share]
            if not fixed or len(fixed) == len(flexible):
                break
            for c in fixed:
                flexible.remove(c)
                available -= natural[c]

        # Split the remaining space among the flexible columns, minimising the estimated
        # number of lines of the table (a coarse search over all splits of the space).
        def cost(widths):
            # Height of the table, plus a smaller penalty for every wrapped cell (so that
            # a cell is not wrapped when another one in the same row is taller anyway).
            total = 0.0
            for row in lengths:
                lines = [max(1, math.ceil(row[c] / (0.9 * w))) for c, w in zip(flexible, widths)]
                total += max(lines) + 0.25 * sum(lines)
            return total

        steps = 60 if len(flexible) <= 3 else 12
        unit = available / steps
        best = None
        for split in Converter._compositions(steps, len(flexible)):
            widths = [k * unit for k in split]
            if any(w < minimum[c] for c, w in zip(flexible, widths)):
                continue
            # Prefer fewer lines; break ties by keeping widths close to natural proportions.
            key = (cost(widths), sum(abs(w / available - natural[c] / sum(natural[f] for f in flexible))
                                     for c, w in zip(flexible, widths)))
            if best is None or key < best[0]:
                best = (key, widths)
        if best is None:  # nothing satisfies the minimum widths: split proportionally
            weights = [max(natural[c], minimum[c]) for c in flexible]
            widths = [available * w / sum(weights) for w in weights]
        else:
            widths = best[1]

        mean = sum(widths) / len(widths)
        hsize = dict(zip(flexible, (w / mean for w in widths)))
        spec = []
        for c in range(ncols):
            if c not in hsize:
                spec.append(aligns[c])
            else:
                align = {"l": r"\raggedright", "c": r"\centering", "r": r"\raggedleft"}[aligns[c]]
                spec.append(f">{{\\hsize={hsize[c]:.3f}\\hsize\\linewidth=\\hsize{align}\\arraybackslash}}X")
        return "@{}" + "".join(spec) + "@{}"

    @staticmethod
    def _compositions(total, parts):
        """All ways of writing total as an ordered sum of parts positive integers."""
        if parts == 1:
            yield (total,)
            return
        for first in range(1, total - parts + 2):
            for rest in Converter._compositions(total - first, parts - 1):
                yield (first,) + rest

    def html_block(self, chunk):
        images = re.findall(r"<img\b[^>]*>", chunk, flags=re.I | re.S)
        if images:
            out = []
            link = re.search(r"<a\b[^>]*href=\"([^\"]+)\"", chunk, flags=re.I)
            for tag in images:
                out.append(self.figure(tag, link.group(1) if link else None))
            return "\n".join(out)
        # A block of HTML without images: keep its text (e.g. a centred paragraph).
        inner = re.sub(r"^\s*<(p|div|center)\b[^>]*>", "", chunk, flags=re.I)
        inner = re.sub(r"</(p|div|center)>\s*$", "", inner.strip(), flags=re.I)
        content = self.convert_blocks(inner.split("\n")).strip()
        if re.search(r"align=\"center\"|<center", chunk, flags=re.I):
            return f"\\begin{{highlightbox}}\n{content}\n\\end{{highlightbox}}\n"
        return content + "\n"

    def figure(self, tag, link=None):
        attrs = dict((k.lower(), v) for k, v in
                     re.findall(r"(\w+)\s*=\s*\"?([^\"\s/>]+(?:[^\">]*?)?)\"?(?=\s|/?>)", tag))
        attrs.update({k.lower(): v for k, v in re.findall(r"(\w+)\s*=\s*\"([^\"]*)\"", tag)})
        src = attrs.get("src")
        if not src:
            return ""
        alt = attrs.get("alt", "figure")
        width = 1.0
        w = attrs.get("width", "")
        if w.endswith("%"):
            try:
                width = max(0.05, min(1.0, float(w[:-1]) / 100))
            except ValueError:
                pass
        path = self.figures.get(html.unescape(src), alt)
        if path is None:
            return (f"\\begin{{center}}\\fbox{{\\parbox{{0.8\\linewidth}}{{\\centering Figure "
                    f"``{escape_text(alt)}'' is available online:\\\\ \\url{{{src}}}}}}}\\end{{center}}\n")
        graphic = (f"\\includegraphics[width={width:.2f}\\linewidth,height=0.75\\textheight,"
                   f"keepaspectratio]{{{path}}}")
        if link:
            graphic = f"\\href{{{link}}}{{{graphic}}}"
        return f"\\begin{{center}}\n{graphic}\n\\end{{center}}\n"

    # ---------------------------------------------------------------- inline level

    def inline(self, text):
        """Converts an inline Markdown fragment to LaTeX."""
        protected = []

        def protect(latex):
            protected.append(latex)
            return f"{PH_OPEN}{len(protected) - 1}{PH_CLOSE}"

        # Code spans.
        def code_span(m):
            content = m.group(2)
            if content.startswith(" ") and content.endswith(" ") and content.strip():
                content = content[1:-1]
            return protect(f"\\inlinecode{{{escape_code(content)}}}")
        text = re.sub(r"(`+)(.+?)(?<!`)\1(?!`)", code_span, text)

        # Backslash escapes.
        text = re.sub(r"\\([!\"#%&'()*+,\-./:;<=>?@\[\]^_`{|}~\\$])",
                      lambda m: protect(escape_text(m.group(1))), text)

        # Math.
        text = re.sub(r"\$\$(.+?)\$\$", lambda m: protect(f"\\[{m.group(1)}\\]"), text, flags=re.S)
        text = re.sub(r"(?<![\\$])\$(?!\s)([^$]+?)(?<![\s\\])\$(?!\d)",
                      lambda m: protect(f"${m.group(1)}$"), text)

        # Citations of the page's references, e.g. "[1]" or "[1, 2]".
        def citation(m):
            numbers = [x.strip() for x in m.group(1).split(",")]
            if not all(x in self.page_citations for x in numbers):
                return m.group(0)
            return protect(f"\\cite{{{','.join(self.page_citations[x] for x in numbers)}}}")
        if self.page_citations:
            text = re.sub(r"\[(\d+(?:\s*,\s*\d+)*)\](?![(\[])", citation, text)

        # Inline HTML.
        text = re.sub(r"<br\s*/?>", lambda m: protect("\\newline{}"), text, flags=re.I)
        text = re.sub(r"<a\b[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>",
                      lambda m: protect(self.link(m.group(1), m.group(2))), text, flags=re.I | re.S)
        text = re.sub(r"<(strong|b)>(.*?)</\1>", lambda m: f"**{m.group(2)}**", text, flags=re.I | re.S)
        text = re.sub(r"<(em|i)>(.*?)</\1>", lambda m: f"*{m.group(2)}*", text, flags=re.I | re.S)
        text = re.sub(r"<code>(.*?)</code>",
                      lambda m: protect(f"\\inlinecode{{{escape_code(html.unescape(m.group(1)))}}}"),
                      text, flags=re.I | re.S)
        text = re.sub(r"<img\b[^>]*>", lambda m: protect(self.figure(m.group(0))), text, flags=re.I)
        text = re.sub(r"</?(span|p|div|center|sup|sub|kbd)\b[^>]*>", "", text, flags=re.I)

        # Markdown images and links.
        text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
                      lambda m: protect(self.figure(f'<img alt="{m.group(1)}" src="{m.group(2)}">')), text)
        text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)",
                      lambda m: protect(self.link(m.group(2), m.group(1))), text)
        text = re.sub(r"<(https?://[^>\s]+)>", lambda m: protect(self.link(m.group(1), None)), text)
        text = re.sub(r"(?<![\w(\"'=])(https?://[^\s<>\"]+[^\s<>\".,;:!?)\]])",
                      lambda m: protect(self.link(m.group(1), None)), text)

        # Emphasis.
        text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", lambda m: BOLD_OPEN + m.group(1) + BOLD_CLOSE, text)
        text = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", lambda m: BOLD_OPEN + m.group(1) + BOLD_CLOSE, text)
        text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])",
                      lambda m: ITAL_OPEN + m.group(1) + ITAL_CLOSE, text)
        text = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])",
                      lambda m: ITAL_OPEN + m.group(1) + ITAL_CLOSE, text)

        # Plain text (straight double quotes become typographic ones).
        text = re.sub(r'(?<![\w"])"(?=\S)([^"]+?)(?<=\S)"(?![\w"])', "\u201c\\1\u201d", html.unescape(text))
        text = escape_text(text)
        text = typographic_conventions(text)
        text = (text.replace(BOLD_OPEN, "\\textbf{").replace(BOLD_CLOSE, "}")
                    .replace(ITAL_OPEN, "\\emph{").replace(ITAL_CLOSE, "}"))

        # Restore protected fragments (they may be nested).
        pattern = re.compile(f"{PH_OPEN}(\\d+){PH_CLOSE}")
        while pattern.search(text):
            text = pattern.sub(lambda m: protected[int(m.group(1))], text)
        return text

    def link(self, url, label):
        url = html.unescape(url).strip()
        label_tex = self.inline(label) if label is not None else None
        target = self.url_to_label.get(url.rstrip("/").split("#")[0])
        if target:
            text = label_tex or "this chapter"
            return f"\\hyperref[{target}]{{{text}}} (Chapter~\\ref*{{{target}}})"
        safe_url = url.replace("\\", "\\\\").replace("#", "\\#").replace("%", "\\%")
        if label_tex is None or plain_text(label) == url:
            return f"\\url{{{safe_url}}}"
        return f"\\href{{{safe_url}}}{{{label_tex}}}"


# --------------------------------------------------------------------------------------
# LaTeX project
# --------------------------------------------------------------------------------------

PREAMBLE = r"""% Generated by build_manual.py. Do not edit: changes are overwritten when the manual is rebuilt.
\documentclass[11pt,a4paper,oneside,openany]{book}

% ---------------------------------------------------------------- fonts and language
\usepackage{fontspec}
\IfFontExistsTF{Menlo}{%
  \setmonofont{Menlo}[Scale=MatchLowercase]%
}{\IfFontExistsTF{DejaVu Sans Mono}{%
  \setmonofont{DejaVu Sans Mono}[Scale=MatchLowercase]%
}{}}
\usepackage[english]{babel}
\usepackage{amsmath,amssymb}
\usepackage{microtype}
\setlength{\emergencystretch}{3em}  % avoids lines sticking out of the margins

% ---------------------------------------------------------------- page layout
\usepackage[a4paper,margin=2.5cm,headheight=14pt]{geometry}
\usepackage{xcolor}
\definecolor{tarzan}{HTML}{C94400}
\definecolor{tarzandark}{HTML}{8A2F00}
\definecolor{codebg}{HTML}{F6F8FA}
\definecolor{codeframe}{HTML}{D0D7DE}
\definecolor{rulegray}{HTML}{B0B0B0}
\definecolor{calloutbg}{HTML}{FFF4E5}
\definecolor{highlightbg}{HTML}{F3F4F6}

\usepackage{fancyhdr}
\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\small\sffamily\color{gray}\nouppercase{\leftmark}}
\fancyhead[R]{\small\sffamily\color{gray}TARZAN User Manual}
\fancyfoot[C]{\small\sffamily\thepage}
\renewcommand{\headrulewidth}{0.4pt}
\fancypagestyle{plain}{\fancyhf{}\fancyfoot[C]{\small\sffamily\thepage}\renewcommand{\headrulewidth}{0pt}}

\usepackage{titlesec}
\titleformat{\chapter}[display]
  {\normalfont\sffamily\bfseries\color{tarzandark}\raggedright}
  {\LARGE\color{tarzan}\chaptertitlename\ \thechapter}
  {8pt}
  {\huge}[\vspace{2pt}{\color{tarzan}\titlerule[1.2pt]}]
\titlespacing*{\chapter}{0pt}{0pt}{24pt}
\titleformat{\section}{\normalfont\sffamily\Large\bfseries\color{tarzandark}}{\thesection}{0.8em}{}
\titleformat{\subsection}{\normalfont\sffamily\large\bfseries\color{tarzandark}}{\thesubsection}{0.8em}{}
\titleformat{\subsubsection}{\normalfont\sffamily\normalsize\bfseries\color{tarzandark}}{\thesubsubsection}{0.8em}{}
\setcounter{secnumdepth}{3}
\setcounter{tocdepth}{2}

\usepackage{parskip}
\usepackage{needspace}
\usepackage{enumitem}
\setlist{itemsep=2pt,topsep=4pt}

% ---------------------------------------------------------------- figures and tables
\usepackage{graphicx}
\usepackage{array,booktabs,tabularx,xltabular}
\newenvironment{manualtable}
  {\par\smallskip\begingroup\small\renewcommand{\arraystretch}{1.3}\setlength{\tabcolsep}{5pt}}
  {\endgroup\par\smallskip}
\newcommand{\tableheader}[1]{\textbf{\sffamily #1}}

% ---------------------------------------------------------------- code
\usepackage{fvextra}
\usepackage[most]{tcolorbox}
\tcbset{codestyle/.style={enhanced,breakable,colback=codebg,colframe=codeframe,boxrule=0.5pt,
  arc=2pt,left=6pt,right=6pt,top=3pt,bottom=3pt,before skip=6pt,after skip=10pt}}
\fvset{fontsize=\footnotesize,breaklines=true,breakanywhere=true,breaksymbolleft={},
  breaksymbolindentleft=0pt,breakindent=1.5em,tabsize=4}
\DefineVerbatimEnvironment{plaincodeinner}{Verbatim}{}
\DefineVerbatimEnvironment{codeinner}{Verbatim}{commandchars=\\\{\}}
\newenvironment{plaincode}{\VerbatimEnvironment\begin{tcolorbox}[codestyle]\begin{plaincodeinner}}
  {\end{plaincodeinner}\end{tcolorbox}}
\newenvironment{codeblock}{\VerbatimEnvironment\begin{tcolorbox}[codestyle]\begin{codeinner}}
  {\end{codeinner}\end{tcolorbox}}
\newcommand{\inlinecode}[1]{\texttt{#1}}
% Tool names: real small caps in regular roman text; elsewhere (bold or sans-serif text,
% whose fonts have no small caps) the name as written in the text.
\makeatletter
\DeclareRobustCommand{\toolname}[2]{{% robust: also used in headings (moving arguments)
  \edef\tool@series{\f@series}\def\tool@medium{m}%
  \edef\tool@family{\f@family}\edef\tool@roman{\rmdefault}%
  \ifx\tool@series\tool@medium
    \ifx\tool@family\tool@roman\textsc{#1}\else#2\fi
  \else#2\fi}}
\makeatother
% Grammars (appendix): non-terminals, terminals, and symbols kept one character wide.
\newlength{\grmcharwidth}
\newcommand{\grmsym}[1]{\settowidth{\grmcharwidth}{M}\makebox[\grmcharwidth]{#1}}
\newcommand{\grmarrow}{\settowidth{\grmcharwidth}{MMM}\makebox[\grmcharwidth]{$\longrightarrow$}}
\newcommand{\grmnt}[1]{\textbf{#1}}
\newcommand{\grmt}[1]{\textcolor{tarzandark}{#1}}
\newcommand{\grmbs}{\char`\\}
\newcommand{\grmob}{\char`\{}
\newcommand{\grmcb}{\char`\}}
\DefineVerbatimEnvironment{grammarinner}{Verbatim}{commandchars=\\\{\},fontsize=\footnotesize}
\newenvironment{grammarblock}{\VerbatimEnvironment\begin{tcolorbox}[codestyle]\begin{grammarinner}}
  {\end{grammarinner}\end{tcolorbox}}
\newcommand{\codebreak}{\penalty200\relax}  % discouraged (but allowed) break inside inline code
\input{pygments}

% ---------------------------------------------------------------- boxes
% The box is a single filled area (no separate title area and no frame drawn beneath
% it): otherwise PDF viewers may show a thin, zoom-dependent line under the title.
\newtcolorbox{calloutbox}[1]{enhanced,breakable,frame hidden,colback=calloutbg,
  boxrule=0pt,leftrule=3pt,arc=0pt,left=8pt,right=8pt,top=6pt,bottom=6pt,
  borderline west={3pt}{1.5pt}{tarzan},
  before skip=8pt,after skip=10pt,
  before upper={{\sffamily\bfseries\color{tarzandark}#1\par}\smallskip}}
\newtcolorbox{highlightbox}{enhanced,breakable,colback=highlightbg,colframe=highlightbg,
  arc=2pt,left=10pt,right=10pt,top=6pt,bottom=6pt,before skip=8pt,after skip=10pt}

% ---------------------------------------------------------------- links
\usepackage{xurl}
\urlstyle{same}
\usepackage[hidelinks]{hyperref}
\hypersetup{colorlinks=true,linkcolor=tarzandark,urlcolor=tarzan,citecolor=tarzandark,
  pdftitle={TARZAN User Manual},pdfsubject={TARZAN: Timed Automata Region and Zone library}}
\usepackage{bookmark}

% ---------------------------------------------------------------- bibliography
\usepackage[nottoc,notlot,notlof]{tocbibind}  % lists the references in the table of contents
\addto\captionsenglish{\renewcommand{\bibname}{References}}
"""

TITLEPAGE = r"""% Generated by build_manual.py. Do not edit: changes are overwritten when the manual is rebuilt.
\begin{titlepage}
  \newgeometry{margin=2.5cm}
  \centering
  \vspace*{3.5cm}
  <<logo>>
  {\color{tarzan}\rule{\linewidth}{1.2pt}}\par\vspace{0.8cm}
  {\sffamily\bfseries\fontsize{30}{36}\selectfont\color{tarzandark} User Manual\par}
  \vspace{0.6cm}
  {\sffamily\Large Timed Automata Region and Zone library\\[2pt] for real-time systems ANalysis\par}
  \vspace{0.8cm}
  {\color{tarzan}\rule{\linewidth}{1.2pt}}\par
  \vspace{2cm}
  <<author>>
  \vfill
  {\small\sffamily\color{gray}
    Generated from the TARZAN wiki\\
    \url{<<wiki>>}\\[4pt]
    Wiki revision \texttt{<<commit>>}<<date>> \quad\textbullet\quad Built on <<today>>\par}
  \restoregeometry
\end{titlepage}
"""

MAIN = r"""% Generated by build_manual.py. Do not edit: changes are overwritten when the manual is rebuilt.
\input{preamble}

\begin{document}

\frontmatter
\input{titlepage}
\input{copyright}
\pagestyle{plain}
\tableofcontents
<<about>>

\mainmatter
\pagestyle{fancy}
<<chapters>>
<<appendices>>
<<bibliography>>

\end{document}
"""


ABOUT = r"""% Generated by build_manual.py. Do not edit: changes are overwritten when the manual is rebuilt.
\chapter*{About this Manual}
\addcontentsline{toc}{chapter}{About this Manual}
\markboth{About this Manual}{About this Manual}

This manual collects the documentation of \toolname{Tarzan}{TARZAN}, the Timed Automata Region and Zone library
for real-time systems ANalysis. It is generated automatically from the
\href{<<wiki>>}{\toolname{Tarzan}{TARZAN} wiki}: every chapter corresponds to a page of the wiki.
<<appendix_sentence>>

The following resources complement this manual:
\begin{itemize}
  \item \textbf{Source code:} the \toolname{Tarzan}{TARZAN} repository on GitHub, \url{<<repo>>}.
  \item \textbf{API documentation:} the documentation of the classes, functions, and source
    files of \toolname{Tarzan}{TARZAN}, generated with Doxygen, is available online at \url{<<api>>}.
  \item \textbf{Docker image:} a Docker image (for ARM64 and AMD64 architectures) with \toolname{Tarzan}{TARZAN}
    and the scripts to reproduce its experimental results is available on
    Zenodo~\cite{<<zenodo_key>>}, at \url{https://doi.org/<<zenodo_doi>>}.
\end{itemize}
"""


def fill(template, values):
    """Replaces the <<key>> placeholders of a LaTeX template."""
    for key, value in values.items():
        template = template.replace(f"<<{key}>>", value)
    return template


def pygments_style_defs():
    if not HAVE_PYGMENTS:
        return "% Pygments is not available: code blocks are not highlighted.\n"
    return LatexFormatter(style="default", commandprefix="PYG").get_style_defs() + "\n"


def write_latex_project(pages, wiki_info):
    for directory in (CHAPTERS_DIR, FIGURES_DIR, BUILD_DIR):
        if directory.exists():
            shutil.rmtree(directory)
        directory.mkdir(parents=True)

    figures = FigureStore()
    converter = Converter(pages, figures)

    chapter_inputs = []
    for index, page in enumerate(pages):
        log(f"converting {page.path.name}")
        name = f"{index:02d}-{page.slug}"
        (CHAPTERS_DIR / f"{name}.tex").write_text(converter.convert_page(page), encoding="utf-8")
        chapter_inputs.append(f"\\include{{chapters/{name}}}")

    appendix_inputs, appendix_titles = [], []
    for repo_path, online_url in APPENDICES:
        text = fetch_repository_file(repo_path)
        if text is None:
            log(f"warning: appendix source {repo_path} not found, skipping it")
            continue
        title, latex = converter.convert_doxygen_page(repo_path, text, online_url)
        name = f"{chr(ord('A') + len(appendix_inputs))}-{slugify(title)}"
        (CHAPTERS_DIR / f"{name}.tex").write_text(latex, encoding="utf-8")
        appendix_inputs.append(f"\\include{{chapters/{name}}}")
        appendix_titles.append(f"\\hyperref[app:{slugify(title)}]{{Appendix~\\ref*{{app:{slugify(title)}}}}} "
                               f"reports the {escape_text(title)}, from the online API documentation")

    copyright_tex = ""
    license_text = fetch_repository_file(LICENSE_FILE)
    if license_text is None:
        log(f"warning: {LICENSE_FILE} not found: the manual will not report the license")
    else:
        title, latex, copyright_tex = license_chapter(converter, license_text)
        name = f"{chr(ord('A') + len(appendix_inputs))}-{slugify(title)}"
        (CHAPTERS_DIR / f"{name}.tex").write_text(latex, encoding="utf-8")
        appendix_inputs.append(f"\\include{{chapters/{name}}}")
        appendix_titles.append(f"\\hyperref[{LICENSE_LABEL}]{{Appendix~\\ref*{{{LICENSE_LABEL}}}}} "
                               f"reports the license of \\toolname{{Tarzan}}{{TARZAN}}")
    (LATEX_DIR / "copyright.tex").write_text(copyright_tex, encoding="utf-8")

    zenodo_key = converter.reference_key(ZENODO_REFERENCE, ZENODO_DOI, "ref:zenodo-docker", first=True)
    appendix_sentence = ""
    if appendix_titles:
        appendix_sentence = "In addition, " + "; ".join(appendix_titles) + "."
    (LATEX_DIR / "about.tex").write_text(fill(ABOUT, {
        "wiki": WIKI_WEB_URL, "repo": REPO_WEB_URL, "api": API_DOCS_URL,
        "zenodo_key": zenodo_key, "zenodo_doi": ZENODO_DOI,
        "appendix_sentence": appendix_sentence,
    }), encoding="utf-8")

    logo = ""
    logo_source = next((p for p in LOGO_SOURCES if p.exists()), None)
    if logo_source:
        logo_file = f"tarzan-logo{logo_source.suffix.lower()}"
        shutil.copy(logo_source, FIGURES_DIR / logo_file)
        logo = rf"\includegraphics[width=0.85\linewidth]{{figures/{logo_file}}}\par\vspace{{1.2cm}}"
    else:
        logo = r"{\sffamily\bfseries\fontsize{48}{56}\selectfont\color{tarzan} TARZAN\par}\vspace{1cm}"

    author, affiliation = read_footer()
    author_tex = ""
    if author:
        author_tex = f"{{\\Large {escape_text(author)}\\par}}"
        if affiliation:
            author_tex += f"\\vspace{{4pt}}{{\\large\\itshape {escape_text(affiliation)}\\par}}"

    (LATEX_DIR / "preamble.tex").write_text(PREAMBLE, encoding="utf-8")
    (LATEX_DIR / "pygments.tex").write_text(pygments_style_defs(), encoding="utf-8")
    (LATEX_DIR / "titlepage.tex").write_text(fill(TITLEPAGE, {
        "logo": logo,
        "author": author_tex,
        "wiki": WIKI_WEB_URL,
        "commit": escape_text(wiki_info["commit"]),
        "date": f" ({wiki_info['date']})" if wiki_info["date"] else "",
        "today": datetime.date.today().isoformat(),
    }), encoding="utf-8")
    bibliography = converter.bibliography_tex()
    if bibliography:
        (LATEX_DIR / "references.tex").write_text(bibliography, encoding="utf-8")
    elif (LATEX_DIR / "references.tex").exists():
        (LATEX_DIR / "references.tex").unlink()
    (LATEX_DIR / "main.tex").write_text(fill(MAIN, {
        "about": "\\input{about}",
        "chapters": "\n".join(chapter_inputs),
        "appendices": ("\n\\appendix\n" + "\n".join(appendix_inputs)) if appendix_inputs else "",
        "bibliography": "\n\\backmatter\n\\input{references}" if bibliography else "",
    }), encoding="utf-8")


def compile_pdf():
    if shutil.which("latexmk"):
        cmd = ["latexmk", "-xelatex", "-interaction=nonstopmode", "-halt-on-error",
               f"-outdir={BUILD_DIR.name}", "main.tex"]
        passes = [cmd]
    elif shutil.which("xelatex"):
        cmd = ["xelatex", "-interaction=nonstopmode", "-halt-on-error",
               f"-output-directory={BUILD_DIR.name}", "main.tex"]
        passes = [cmd] * 3
    else:
        raise RuntimeError("xelatex not found: install a TeX distribution (e.g. TeX Live or MacTeX)")
    # \include needs the chapters/ subdirectory to exist in the output directory.
    (BUILD_DIR / "chapters").mkdir(parents=True, exist_ok=True)
    log("compiling the PDF with XeLaTeX (this may take a while)")
    for cmd in passes:
        result = run(cmd, cwd=LATEX_DIR, check=False)
        if result.returncode != 0:
            log_file = BUILD_DIR / "main.log"
            tail = log_file.read_text(errors="replace")[-3000:] if log_file.exists() else result.stdout[-3000:]
            sys.stderr.write(tail + "\n")
            raise RuntimeError(f"LaTeX compilation failed; see {log_file}")
    report_overfull_boxes(BUILD_DIR / "main.log")
    shutil.copy(BUILD_DIR / "main.pdf", OUTPUT_PDF)
    shutil.rmtree(BUILD_DIR)  # only the sources and the final PDF are kept


def report_overfull_boxes(log_file, tolerance_pt=1.0):
    """Warns about content sticking out of the page margins (e.g. tables that are too
    wide), naming the generated LaTeX file and lines responsible."""
    if not log_file.exists():
        return
    issues, current = [], "main.tex"
    for line in log_file.read_text(errors="replace").splitlines():
        for match in re.finditer(r"\(\./?((?:chapters/)?[\w.-]+\.tex)", line):
            current = match.group(1)
        m = re.search(r"Overfull \\hbox \((\d+(?:\.\d+)?)pt too wide\)(.*)", line)
        if m and float(m.group(1)) > tolerance_pt:
            issues.append(f"{float(m.group(1)):.1f}pt too wide in {current}{m.group(2)}")
    missing = sorted(set(re.findall(r"Missing character: There is no (.+?) in font (.+?)!", log_file.read_text(errors="replace"))))
    for char, font in missing:
        log(f"font check: the character {char} (U+{ord(char[0]):04X}) is missing from font {font}")
    if not issues:
        log("layout check: no content exceeds the page margins")
        return
    log(f"layout check: {len(issues)} line(s) exceed the page margins:")
    for issue in issues:
        log("  " + issue)


def main():
    wiki_info = clone_wiki()
    pages = collect_pages()
    if not pages:
        raise RuntimeError("the wiki contains no Markdown pages")
    write_latex_project(pages, wiki_info)
    compile_pdf()
    log(f"done: {OUTPUT_PDF}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.stderr.write(f"[build_manual] error: {exc}\n")
        sys.exit(1)
