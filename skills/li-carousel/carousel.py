#!/usr/bin/env python3
"""
carousel.py - turn slide copy into a LinkedIn document post.

Input is plain text, one slide per block, blocks separated by a line that is
just "---". The first line of a block is the headline; the rest is the body.
A leading "#" on the headline is allowed and ignored.

    Stop writing proposals from scratch
    The 4-part template we use for every deal over $10k
    ---
    Why it matters
    Proposals were eating 5 hours each. That is a day a week.
    ---
    ...

Output is one HTML file, one 1080x1350 (4:5) page per slide, numbered, with
the handle on every slide. Print it to PDF with Chrome or Chromium, or pass
--pdf and this script finds a Chrome and does it for you.

It also checks the copy against the li-carousel rules - 8 to 12 slides, a
cover of 6 words or fewer, headlines of 3-7 words, at most 25 body words a
slide - and prints a warning for each one it breaks. Warnings never stop the
build; the rules are the skill's, and the user can overrule them.

Usage
  python3 carousel.py slides.txt --handle @you -o carousel.html
  python3 carousel.py slides.txt --handle @you --pdf carousel.pdf
  python3 carousel.py slides.txt --accent "#0a66c2" --pdf carousel.pdf
"""

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

WIDTH, HEIGHT = 1080, 1350

CHROME_CANDIDATES = [
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/opt/pw-browsers/chromium",
]


def parse(text):
    """Split into [(headline, body)]. Blank blocks are dropped."""
    slides = []
    for block in re.split(r"(?m)^[ \t]*---[ \t]*$", text):
        lines = [l.rstrip() for l in block.strip().splitlines()]
        if not lines or not lines[0].strip():
            continue
        head = re.sub(r"^#+\s*", "", lines[0]).strip()
        body = "\n".join(lines[1:]).strip()
        slides.append((head, body))
    return slides


def words(s):
    return len(re.findall(r"\S+", s))


def lint(slides):
    warnings = []
    n = len(slides)
    if n < 8:
        warnings.append(f"{n} slides: under 8 reads as a text post cut into pieces")
    if n > 12:
        warnings.append(f"{n} slides: over 12 and completion falls off")
    for i, (head, body) in enumerate(slides, 1):
        hw, bw = words(head), words(body)
        if i == 1:
            if hw > 6:
                warnings.append(f"slide 1: cover is {hw} words, keep it to 6")
        elif not 3 <= hw <= 7:
            warnings.append(f"slide {i}: headline is {hw} words, aim for 3-7")
        if bw > 25:
            warnings.append(f"slide {i}: {bw} body words, over 25 is two slides")
    return warnings


def render(slides, handle="", accent="#0a66c2"):
    n = len(slides)
    pages = []
    for i, (head, body) in enumerate(slides, 1):
        kind = "cover" if i == 1 else "slide"
        paras = "".join(f"<p>{html.escape(p)}</p>" for p in body.split("\n") if p.strip())
        pages.append(
            f'<section class="{kind}">'
            f'<div class="num">{i}/{n}</div>'
            f"<h1>{html.escape(head)}</h1>"
            f'<div class="body">{paras}</div>'
            f'<div class="handle">{html.escape(handle)}</div>'
            "</section>"
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>carousel</title>
<style>
  @page {{ size: {WIDTH}px {HEIGHT}px; margin: 0; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ background: #fff; }}
  body {{ font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #111; }}
  section {{
    width: {WIDTH}px; height: {HEIGHT}px; position: relative; overflow: hidden;
    padding: 140px 110px 160px; display: flex; flex-direction: column; justify-content: center;
    page-break-after: always; break-after: page;
  }}
  section:last-child {{ page-break-after: auto; break-after: auto; }}
  h1 {{ font-size: 76px; line-height: 1.08; font-weight: 800; letter-spacing: -1px; }}
  .cover {{ background: {accent}; color: #fff; }}
  .cover h1 {{ font-size: 104px; }}
  .body {{ margin-top: 48px; }}
  .body p {{ font-size: 40px; line-height: 1.35; margin-top: 20px; }}
  .slide h1 {{ border-left: 14px solid {accent}; padding-left: 36px; }}
  .num, .handle {{ position: absolute; font-size: 28px; opacity: .7; }}
  .num {{ top: 64px; right: 80px; font-weight: 700; }}
  .handle {{ bottom: 64px; left: 110px; }}
</style>
</head>
<body>
{chr(10).join(pages)}
</body>
</html>
"""


def find_chrome(explicit=None):
    for c in ([explicit] if explicit else []) + CHROME_CANDIDATES:
        path = shutil.which(c) or (c if os.path.isfile(c) else None)
        if path:
            return path
    return None


def print_pdf(html_path, pdf_path, chrome):
    cmd = [chrome, "--headless", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer", "--print-to-pdf-no-header",
           f"--print-to-pdf={os.path.abspath(pdf_path)}",
           "file://" + os.path.abspath(html_path)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.isfile(pdf_path):
        raise RuntimeError((r.stderr or r.stdout or "chrome failed").strip().splitlines()[-1])


def utf8_stdio():
    """Read and write UTF-8 whatever the console's code page is.

    On Windows the default can be cp1252, which cannot read an emoji or
    curly quote from a pipe, or print the report's em dash, and crashes.
    """
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8",
                               errors="strict" if stream is sys.stdin else "replace")


def main():
    utf8_stdio()
    ap = argparse.ArgumentParser(description="Build a LinkedIn carousel (document post) from slide copy.")
    ap.add_argument("input", nargs="?", default="-", help="slide copy file, or - for stdin")
    ap.add_argument("-o", "--out", help="write the HTML here (default: next to the PDF, or stdout)")
    ap.add_argument("--pdf", help="also print to this PDF with Chrome/Chromium")
    ap.add_argument("--handle", default="", help="shown small on every slide, e.g. @you")
    ap.add_argument("--accent", default="#0a66c2", help="the one accent colour (CSS colour)")
    ap.add_argument("--chrome", help="path to a Chrome/Chromium binary, if it is not found")
    args = ap.parse_args()

    try:
        if args.input == "-":
            text = sys.stdin.read()
        else:
            with open(args.input, encoding="utf-8") as fh:
                text = fh.read()
    except (OSError, UnicodeDecodeError) as e:
        sys.exit(f"carousel.py: {e}")

    slides = parse(text)
    if not slides:
        sys.exit("carousel.py: no slides found (separate slides with a line of ---)")
    for w in lint(slides):
        print(f"warning: {w}", file=sys.stderr)

    page = render(slides, args.handle, args.accent)
    html_path = args.out
    if not html_path and args.pdf:
        html_path = os.path.splitext(args.pdf)[0] + ".html"
    if html_path:
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(page)
        print(f"wrote {html_path}  ({len(slides)} slides, {WIDTH}x{HEIGHT})", file=sys.stderr)
    else:
        sys.stdout.write(page)

    if args.pdf:
        chrome = find_chrome(args.chrome)
        if not chrome:
            sys.exit("carousel.py: no Chrome/Chromium found. Open the HTML in Chrome, "
                     "Print > Save as PDF, margins None, or pass --chrome PATH.")
        try:
            print_pdf(html_path, args.pdf, chrome)
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            sys.exit(f"carousel.py: printing failed: {e}")
        print(f"wrote {args.pdf}", file=sys.stderr)


if __name__ == "__main__":
    main()
