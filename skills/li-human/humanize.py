#!/usr/bin/env python3
"""
humanize.py - strip the machine fingerprint out of a draft.

Three passes, in this order:

  1. INVISIBLE   delete or normalise the characters a human keyboard never
                 produces: zero-width joiners, word joiners, soft hyphens,
                 BOMs, Unicode tag characters, non-breaking and narrow spaces.
                 These survive copy-paste and are the most mechanical tell in
                 any generated text.
  2. TYPOGRAPHIC em dash -> comma, en dash -> hyphen, curly quotes -> straight,
                 ellipsis -> three dots, bullet -> hyphen.
  3. LEXICAL     replace the slop lexicon in slop.json with plain words,
                 preserving capitalisation and leaving URLs untouched.

Structural tells (rule-of-three, "not just X, it's Y", hashtag walls) are
REPORTED, never auto-rewritten - rewriting a sentence's shape needs judgement,
so that is the model's job, not a regex's.

Usage
  python3 humanize.py draft.txt
  python3 humanize.py draft.txt --report
  pbpaste | python3 humanize.py - --report
  python3 humanize.py draft.txt --json
  python3 humanize.py draft.txt -o clean.txt
  python3 humanize.py draft.txt --keep leverage,robust   # words you really use
"""

import argparse
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
LEX = os.path.join(HERE, "slop.json")

URL_RE = re.compile(r"https?://\S+|www\.\S+|\S+@\S+\.\S+")
SENT_RE = re.compile(r"[^.!?\n]+[.!?]*")


def load_lexicon(path=LEX):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _cp(spec):
    """'U+200B' -> '\\u200b';  'U+E0000-U+E007F' -> (start, end)."""
    if "-" in spec:
        a, b = spec.split("-")
        return (int(a[2:], 16), int(b[2:], 16))
    return int(spec[2:], 16)


def protect_urls(text):
    """Swap URLs for placeholders so no pass rewrites inside a link."""
    found = []

    def stash(m):
        found.append(m.group(0))
        return f"\x00URL{len(found) - 1}\x00"

    return URL_RE.sub(stash, text), found


def restore_urls(text, found):
    for i, url in enumerate(found):
        text = text.replace(f"\x00URL{i}\x00", url)
    return text


def pass_invisible(text, lex):
    """Delete or space-normalise invisible characters. Returns (text, hits)."""
    hits = []
    for entry in lex["invisible"]:
        cp = _cp(entry["cp"])
        if isinstance(cp, tuple):
            pattern = "[" + re.escape(chr(cp[0])) + "-" + re.escape(chr(cp[1])) + "]"
        else:
            pattern = re.escape(chr(cp))
        n = len(re.findall(pattern, text))
        if n:
            hits.append({"name": entry["cp"] + " " + entry["name"], "count": n,
                         "action": entry["action"]})
            text = re.sub(pattern, "" if entry["action"] == "delete" else " ", text)
    # Any remaining Cf (format) character is invisible by definition.
    stray = [c for c in text if unicodedata.category(c) == "Cf"]
    if stray:
        hits.append({"name": "other invisible format chars", "count": len(stray),
                     "action": "delete"})
        text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return text, hits


def pass_typographic(text, lex):
    hits = []
    for entry in lex["typographic"]:
        ch = entry["from"]
        n = text.count(ch)
        if not n:
            continue
        hits.append({"name": f"{ch} {entry['name']}", "count": n, "to": entry["to"].strip() or "(space)"})
        if ch == "—":
            # Never cross a line break: a dash that opens a line is a list
            # marker, one that ends a line is dropped, and only a dash inside
            # a line becomes a comma (" word — word " and "word—word").
            text = re.sub(r"(?m)^([ \t]*)—[ \t]*", r"\1- ", text)
            text = re.sub(r"(?m)[ \t]*—[ \t]*$", "", text)
            text = re.sub(r"[ \t]*—[ \t]*", ", ", text)
        elif ch == "–":
            text = re.sub(r"(?m)^([ \t]*)–[ \t]*", r"\1- ", text)  # list marker
            text = re.sub(r"[ \t]*–[ \t]*(?=\d)", "-", text)      # 5–10  -> 5-10
            text = re.sub(r"[ \t]+–[ \t]+", ", ", text)            # used as em dash
            text = text.replace("–", "-")
        else:
            text = text.replace(ch, entry["to"])
    # A comma inserted before existing punctuation reads wrong.
    text = re.sub(r"(?:,[ \t]*)+([,.;:!?])", r"\1", text)
    text = re.sub(r",[ \t]*\n", "\n", text)
    return text, hits


def _match_case(src, repl):
    if not repl:
        return repl
    if src.isupper() and len(src) > 1:
        return repl.upper()
    if src[0].isupper():
        return repl[0].upper() + repl[1:]
    return repl


def term_pattern(find, except_next=()):
    """Regex for one lexicon entry.

    Spaces match any run of whitespace, a straight apostrophe also matches a
    curly one, and the word boundary is only asserted on an end that is a
    word character - so "what are your thoughts?" can match at end of line.

    except_next lists words that mark a literal use, so the term is left alone
    when one follows it: "landscape photographer", "foster care", "vital signs".
    A trailing * matches any ending ("photograph*").
    """
    body = "".join(r"\s+" if c == " " else "['\u2019]" if c == "'" else re.escape(c)
                   for c in find)
    head = r"\b" if re.match(r"\w", find[0]) else ""
    tail = r"\b" if re.match(r"\w", find[-1]) else ""
    guard = ""
    if except_next:
        alts = "|".join(re.escape(w[:-1]) + r"\w*" if w.endswith("*") else re.escape(w) + r"\b"
                        for w in except_next)
        guard = r"(?![ \t]+(?:" + alts + "))"
    return re.compile(head + body + tail + guard, re.IGNORECASE)


def without_kept(lex, keep):
    """Return a copy of the lexicon minus the words the user actually uses.

    A kept word also keeps its inflections - keeping "leverage" keeps
    "leverages", "leveraged" and "leveraging" - because voice.md lists words,
    not every form of them. Matching is on the stem, so it is deliberately
    loose for long words and exact for short ones.
    """
    kept = [k.strip().lower() for item in (keep or []) for k in item.split(",") if k.strip()]
    if not kept:
        return lex

    def is_kept(find):
        if find in kept:
            return True
        head = find.split()[0]
        for k in kept:
            if " " in k or len(k) < 5:
                continue
            stem = k[:-1] if k.endswith("e") else k
            if head.startswith(stem) and len(head) <= len(k) + 4:
                return True
        return False

    out = dict(lex)
    out["words"] = [e for e in lex["words"] if not is_kept(e["find"])]
    out["phrases"] = [e for e in lex["phrases"] if not is_kept(e["find"])]
    return out


DELETED = "\x01"   # marks where a phrase was cut, so the next word can be capitalised


def pass_lexical(text, lex):
    """Replace slop words and phrases. Longest first so phrases win."""
    hits = []
    entries = sorted(lex["phrases"] + lex["words"],
                     key=lambda e: len(e["find"]), reverse=True)
    for entry in entries:
        find = entry["find"]
        pattern = term_pattern(find, entry.get("except_next", ()))
        found = pattern.findall(text)
        if not found:
            continue
        hits.append({"find": find, "replace": entry["replace"] or "(deleted)",
                     "count": len(found), "family": entry["family"]})
        if entry["replace"]:
            text = pattern.sub(lambda m: _match_case(m.group(0), entry["replace"]), text)
        else:
            # A deleted opener takes its trailing comma/colon with it:
            # "Notably, revenue doubled" -> "revenue doubled", not ", revenue".
            cut = re.compile(pattern.pattern + r"[ \t]*[,;:]?[ \t]*", re.IGNORECASE)
            text = cut.sub(DELETED, text)
    # Whatever follows a cut at the start of a sentence starts the sentence now.
    text = re.sub(r"(^|[.!?][\"')\]]?[ \t]+)((?:\x01[ \t]*)+)([a-z])",
                  lambda m: m.group(1) + m.group(3).upper(), text, flags=re.MULTILINE)
    text = text.replace(DELETED, "")
    # Clean up after deletions.
    text = re.sub(r"(?<=\S)[ \t]{2,}", " ", text)
    text = re.sub(r"(?m)^[ \t]*(?:(?:[,;:]|\.(?!\.))\s*)+", "", text)   # not an ellipsis
    text = re.sub(r"[ \t]+([,.;:!?])", r"\1", text)
    text = re.sub(r",[ \t]*([.;:!?])", r"\1", text)
    text = re.sub(r",[ \t]*\n", "\n", text)
    text = re.sub(r"(?m)[ \t]+$", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # An em dash that became a comma, followed by a sentence connective, leaves
    # a splice ("is important, also, it's proof"). Promote it to a full stop.
    text = re.sub(r",\s*(also|so|still|basically|in the end)\s*,\s*",
                  lambda m: ". " + m.group(1)[0].upper() + m.group(1)[1:] + ", ", text)
    return text, hits


def scan_structures(text, lex):
    flags = []
    for s in lex["structures"]:
        try:
            pattern = re.compile(s["regex"], re.MULTILINE)
        except re.error:
            continue
        found = pattern.findall(text)
        if found:
            flags.append({"name": s["name"], "count": len(found), "fix": s["fix"]})
    # Sentence-length uniformity is structural too.
    lens = [len(s.split()) for s in SENT_RE.findall(text) if len(s.split()) > 2]
    if len(lens) >= 4:
        mean = sum(lens) / len(lens)
        var = sum((n - mean) ** 2 for n in lens) / len(lens)
        cv = (var ** 0.5) / mean if mean else 0
        if cv < 0.35:
            flags.append({
                "name": f"Uniform sentence length (variation {cv:.2f})",
                "count": len(lens),
                "fix": "Break one sentence in half. Let another run long. Machines write even.",
            })
    return flags


def humanize(text, lex):
    text, urls = protect_urls(text)
    text, inv = pass_invisible(text, lex)
    text, typo = pass_typographic(text, lex)
    text, lexi = pass_lexical(text, lex)
    text = restore_urls(text, urls)
    text = re.sub(r"[ \t]*,+$", "", text.strip())   # a dangling comma at the very end
    return text + "\n", {
        "invisible": inv,
        "typographic": typo,
        "lexical": lexi,
        "structures": scan_structures(text, lex),
    }


def render_report(report, out=sys.stderr):
    def head(title):
        print(f"\n{title}\n" + "-" * len(title), file=out)

    total = sum(h["count"] for h in report["invisible"]) \
        + sum(h["count"] for h in report["typographic"]) \
        + sum(h["count"] for h in report["lexical"])

    head("HUMANIZE REPORT")
    print(f"{total} machine artefacts removed, "
          f"{len(report['structures'])} structural tells flagged for rewrite", file=out)

    if report["invisible"]:
        head("1. INVISIBLE CHARACTERS")
        for h in report["invisible"]:
            print(f"  {h['count']:>3}x  {h['name']}  -> {h['action']}", file=out)
    if report["typographic"]:
        head("2. TYPOGRAPHY")
        for h in report["typographic"]:
            print(f"  {h['count']:>3}x  {h['name']}  -> {h['to']}", file=out)
    if report["lexical"]:
        head("3. SLOP LEXICON")
        for h in report["lexical"]:
            print(f"  {h['count']:>3}x  {h['find']}  -> {h['replace']}   [{h['family']}]", file=out)
    if report["structures"]:
        head("4. STRUCTURAL TELLS  (not auto-fixed - rewrite these yourself)")
        for h in report["structures"]:
            print(f"  {h['count']:>3}x  {h['name']}\n        {h['fix']}", file=out)
    if not any(report.values()):
        head("CLEAN")
        print("  Nothing to strip.", file=out)
    print("", file=out)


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
    ap = argparse.ArgumentParser(description="Strip the machine fingerprint out of a draft.")
    ap.add_argument("input", nargs="?", default="-", help="file, or - for stdin")
    ap.add_argument("-o", "--out", help="write cleaned text here instead of stdout")
    ap.add_argument("--report", action="store_true", help="print what changed, to stderr")
    ap.add_argument("--json", action="store_true", help="emit {text, report} as JSON")
    ap.add_argument("--lexicon", default=LEX, help="path to slop.json")
    ap.add_argument("--keep", action="append", metavar="WORD",
                    help="a lexicon word you really use and want left alone "
                         "(repeatable, or comma-separated)")
    args = ap.parse_args()

    try:
        if args.input == "-":
            raw = sys.stdin.read()
        else:
            with open(args.input, encoding="utf-8") as fh:
                raw = fh.read()
        lex = without_kept(load_lexicon(args.lexicon), args.keep)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        sys.exit(f"humanize.py: {e}")
    clean, report = humanize(raw, lex)

    if args.json:
        print(json.dumps({"text": clean, "report": report}, indent=2, ensure_ascii=False))
        return
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(clean)
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(clean)
    if args.report:
        render_report(report)


if __name__ == "__main__":
    main()
