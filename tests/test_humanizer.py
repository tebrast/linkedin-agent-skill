"""Tests for skills/li-human: the lexicon, humanize.py and detect.py.

Standard library only, same as the scripts.  Run from the repo root:

    python3 -m unittest discover -s tests -v
"""

import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUMAN = os.path.join(ROOT, "skills", "li-human")
sys.path.insert(0, HUMAN)

import detect  # noqa: E402
import humanize  # noqa: E402

LEX = humanize.load_lexicon()


def clean(text):
    return humanize.humanize(text, LEX)[0]


class LexiconIntegrity(unittest.TestCase):
    def test_sections_present(self):
        for key in ("invisible", "typographic", "words", "phrases", "structures"):
            self.assertIn(key, LEX)
            self.assertTrue(LEX[key], key)

    def test_no_duplicate_terms(self):
        finds = [e["find"].lower() for e in LEX["words"] + LEX["phrases"]]
        dupes = sorted({f for f in finds if finds.count(f) > 1})
        self.assertEqual(dupes, [])

    def test_entries_well_formed(self):
        for e in LEX["words"] + LEX["phrases"]:
            self.assertTrue({"find", "replace", "family"} <= set(e) <= {"find", "replace", "family", "except_next"}, e)
            for w in e.get("except_next", []):
                self.assertRegex(w, r"^[a-z]+\*?$", e)
            self.assertEqual(e["find"], e["find"].strip(), e)
            self.assertEqual(e["find"], e["find"].lower(), e)

    def test_replacements_are_not_slop(self):
        """A replacement that is itself in the lexicon would be flagged by detect.py."""
        finds = {e["find"].lower() for e in LEX["words"] + LEX["phrases"]}
        bad = [(e["find"], e["replace"]) for e in LEX["words"] + LEX["phrases"]
               if e["replace"] and e["replace"].lower() in finds]
        self.assertEqual(bad, [])

    def test_structure_regexes_compile(self):
        for s in LEX["structures"]:
            re.compile(s["regex"])
            self.assertTrue(s.get("fix"), s["id"])

    def test_invisible_codepoints_parse(self):
        for e in LEX["invisible"]:
            humanize._cp(e["cp"])
            self.assertIn(e["action"], ("delete", "space"), e)


class OtherDataFiles(unittest.TestCase):
    def load(self, *parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
            return json.load(fh)

    def test_hooks(self):
        hooks = self.load("skills", "li-post", "hooks.json")["hooks"]
        self.assertEqual(len(hooks), 21)
        ids = [h.get("id") or h.get("name") for h in hooks]
        self.assertEqual(len(ids), len(set(ids)))

    def test_rubric_sums_to_total(self):
        rubric = self.load("skills", "li-profile", "rubric.json")
        self.assertEqual(len(rubric["items"]), 12)
        self.assertEqual(sum(i["points"] for i in rubric["items"]), rubric["total"])
        self.assertEqual(rubric["total"], 100)

    def test_plugin_manifests_parse(self):
        self.load(".claude-plugin", "plugin.json")
        self.load(".claude-plugin", "marketplace.json")

    def test_every_skill_has_matching_frontmatter(self):
        skills = sorted(d for d in os.listdir(os.path.join(ROOT, "skills")))
        self.assertEqual(len(skills), 11)
        for name in skills:
            with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as fh:
                head = fh.read().split("---")[1]
            self.assertIn(f"name: {name}\n", head)
            self.assertIn("description:", head)


class SkillCrossReferences(unittest.TestCase):
    """The SKILL.md files lean on each other; keep the references honest."""

    def skill(self, name):
        with open(os.path.join(ROOT, "skills", name, "SKILL.md"), encoding="utf-8") as fh:
            return fh.read()

    def test_hook_references_match_hooks_json(self):
        with open(os.path.join(ROOT, "skills", "li-post", "hooks.json"), encoding="utf-8") as fh:
            names = {h["id"]: h["name"] for h in json.load(fh)["hooks"]}
        for name in os.listdir(os.path.join(ROOT, "skills")):
            for num, label in re.findall(r"#(\d{1,2}) +([A-Z][a-z]+)", self.skill(name)):
                self.assertIn(int(num), names, f"{name}: #{num}")
                self.assertIn(label, names[int(num)], f"{name}: #{num} {label}")

    def test_writing_skills_read_voice_profile(self):
        """README promises every skill reads voice.md; the ones that write do."""
        for name in os.listdir(os.path.join(ROOT, "skills")):
            if name in ("li-human", "li-audit"):   # cleans / analyses, writes no new copy
                continue
            self.assertIn("~/.claude/linkedin/voice.md", self.skill(name), name)


class HumanizeTypography(unittest.TestCase):
    def test_em_dash_mid_line_becomes_comma(self):
        self.assertEqual(clean("Fast — and cheap."), "Fast, and cheap.\n")
        self.assertEqual(clean("word—word"), "word, word\n")

    def test_em_dash_list_markers_keep_their_lines(self):
        self.assertEqual(clean("— one\n— two"), "- one\n- two\n")
        self.assertEqual(clean("– one\n– two"), "- one\n- two\n")

    def test_em_dash_at_line_end_does_not_join_lines(self):
        self.assertEqual(clean("Line one —\nline two"), "Line one\nline two\n")

    def test_en_dash_range(self):
        self.assertEqual(clean("5–10 people"), "5-10 people\n")

    def test_quotes_and_ellipsis(self):
        self.assertEqual(clean("He said “hi”… and ‘left’."), "He said \"hi\"... and 'left'.\n")

    def test_invisible_characters(self):
        self.assertEqual(clean("a​b c\U000E0041d⁠e"), "ab cde\n")

    def test_urls_untouched(self):
        url = "https://example.com/robust—seamless"
        self.assertIn(url, clean(f"See {url} now"))
        self.assertIn("me@robust.io", clean("mail me@robust.io"))


class HumanizeLexicon(unittest.TestCase):
    def test_case_preserved(self):
        self.assertEqual(clean("Leverage it. LEVERAGE it."), "Use it. USE it.\n")

    def test_inflections(self):
        self.assertEqual(clean("We leveraged it and spearheaded the move."),
                         "We used it and led the move.\n")

    def test_curly_apostrophe_phrases(self):
        self.assertEqual(clean("In today’s fast-paced world, we win."), "Right now, we win.\n")

    def test_phrase_ending_in_question_mark(self):
        self.assertEqual(clean("Great launch. What are your thoughts?"), "Great launch.\n")

    def test_deleted_opener_takes_comma_and_capitalises(self):
        self.assertEqual(clean("It grew 40%. Notably, revenue doubled."),
                         "It grew 40%. Revenue doubled.\n")
        self.assertEqual(clean("Importantly, we shipped."), "We shipped.\n")
        self.assertEqual(clean("Here's the thing: it works."), "It works.\n")
        self.assertEqual(clean("I'm thrilled to share that we raised $2M."), "We raised $2M.\n")

    def test_deleted_mid_sentence_stays_lowercase(self):
        self.assertEqual(clean("We shipped, and notably it was fast."),
                         "We shipped, and it was fast.\n")

    def test_deleted_line_leaves_no_debris(self):
        self.assertEqual(clean("Para one.\n\nLet that sink in.\n\nNext."), "Para one.\n\nNext.\n")

    def test_no_comma_before_full_stop(self):
        self.assertEqual(clean("And so, notably."), "And so.\n")

    def test_abbreviations_left_alone(self):
        self.assertEqual(clean("e.g., this stays."), "e.g., this stays.\n")

    def test_indentation_preserved(self):
        self.assertEqual(clean("Keep  this\n    indented"), "Keep this\n    indented\n")

    def test_literal_uses_left_alone(self):
        self.assertEqual(clean("A landscape photographer."), "A landscape photographer.\n")
        self.assertEqual(clean("The AI landscape is shifting."), "The AI market is shifting.\n")
        self.assertEqual(clean("We do foster care. We foster trust."),
                         "We do foster care. We build trust.\n")
        self.assertEqual(clean("Check vital signs."), "Check vital signs.\n")

    def test_word_boundaries(self):
        # 'thus' must not fire inside 'enthusiast', nor 'vital' inside 'revitalize'.
        self.assertEqual(clean("An enthusiast will revitalize it."),
                         "An enthusiast will revitalize it.\n")

    def test_idempotent(self):
        with open(os.path.join(ROOT, "examples", "terrible-draft.txt"), encoding="utf-8") as fh:
            once = clean(fh.read())
        self.assertEqual(clean(once), once)

    def test_ellipsis_at_line_start_survives(self):
        self.assertEqual(clean("…and then"), "...and then\n")
        self.assertEqual(clean("Wait…\n…what"), "Wait...\n...what\n")

    def test_no_dangling_comma(self):
        self.assertEqual(clean("We won, and notably,"), "We won, and\n")

    def test_idempotent_on_random_mixes(self):
        """humanize(humanize(x)) == humanize(x) over seeded junk built from the lexicon."""
        import random
        rng = random.Random(1234)
        atoms = [e["find"] for e in LEX["words"] + LEX["phrases"]] + [
            "\u2014", " \u2014 ", "\u2013", "\n", "\n\n", "\u2014\n", "\n\u2014 ", "\u201c",
            "\u2019", "\u2026", "\n\u2026", "\u200b", "\u00a0", ". ", ", ", "? ", ":", ";",
            "https://x.com/a\u2014b", "e.g.,", "5\u201310", "We", "the team", "Notably,"]
        for _ in range(1500):
            text = "".join(rng.choice(atoms) + (" " if rng.random() < .6 else "")
                           for _ in range(rng.randint(1, 20)))
            once = clean(text)
            self.assertEqual(clean(once), once, repr(text))

    def test_structures_flagged_not_rewritten(self):
        text = "It's not just a tool, it's a mindset."
        out, report = humanize.humanize(text, LEX)
        self.assertEqual(out, text + "\n")
        self.assertIn('"It\'s not just X, it\'s Y"', [f["name"] for f in report["structures"]])


class KeepWords(unittest.TestCase):
    def test_kept_word_and_inflections_survive(self):
        lex = humanize.without_kept(LEX, ["leverage"])
        out, _ = humanize.humanize("We leveraged robust tools. Leverage matters.", lex)
        self.assertEqual(out, "We leveraged solid tools. Leverage matters.\n")

    def test_comma_separated_and_phrases(self):
        lex = humanize.without_kept(LEX, ["leverage, robust", "deep dive"])
        out, _ = humanize.humanize("A robust deep dive.", lex)
        self.assertEqual(out, "A robust deep dive.\n")

    def test_short_words_match_exactly(self):
        # Keeping 'thus' must not keep anything else that starts with 'thu'.
        lex = humanize.without_kept(LEX, ["thus"])
        removed = {e["find"] for e in LEX["words"]} - {e["find"] for e in lex["words"]}
        self.assertEqual(removed, {"thus"})

    def test_original_lexicon_untouched(self):
        n = len(LEX["words"])
        humanize.without_kept(LEX, ["leverage"])
        self.assertEqual(len(LEX["words"]), n)

    def test_detect_cli_respects_keep(self):
        text = "We leveraged it. " * 3
        out = subprocess.run([sys.executable, os.path.join(HUMAN, "detect.py"), "-", "--json",
                              "--keep", "leverage"], input=text, capture_output=True, text=True)
        self.assertIn("0 stock terms", json.loads(out.stdout)["checks"]["SLOP DENSITY"]["detail"])


class Detect(unittest.TestCase):
    def run_text(self, text):
        return detect.run(text, LEX)

    def test_empty_is_not_a_pass(self):
        _, score, verdict = self.run_text("")
        self.assertEqual(verdict, "EMPTY")
        self.assertEqual(score, 0.0)

    def test_short_clean_comment_can_pass(self):
        results, _, verdict = self.run_text("Ran the same test at 40 people. Opposite result.")
        self.assertIsNone(results["BURSTINESS"][0])
        self.assertEqual(verdict, "PASS")

    def test_curly_slop_counted(self):
        results, _, _ = self.run_text("In today’s fast-paced world, what are your thoughts?")
        self.assertIn("2 stock terms", results["SLOP DENSITY"][1])

    def test_overlapping_terms_count_once(self):
        results, _, _ = self.run_text("This is a testament to us.")
        self.assertIn("1 stock terms", results["SLOP DENSITY"][1])

    def test_curly_contractions_and_structures_counted(self):
        straight = ("I'm sure we'll ship it. It's not just a tool, it's a mindset. "
                    "You're right that we've got work left to do here before the launch next week.")
        curly = straight.replace("'", "’")
        a, _, _ = self.run_text(straight)
        b, _, _ = self.run_text(curly)
        self.assertEqual(a["VOICE"][0], b["VOICE"][0])
        self.assertIn("not-just", b["VOICE"][1])

    def test_readme_example_numbers(self):
        """README.md and examples/README.md quote these scores; keep them true."""
        expected = {"terrible-draft.txt": (14.4, "FLAGGED"),
                    "terrible-draft.clean.txt": (34.9, "FLAGGED"),
                    "terrible-draft.rewritten.txt": (84.3, "PASS")}
        for name, (score, verdict) in expected.items():
            with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as fh:
                _, got, v = self.run_text(fh.read())
            self.assertEqual((round(got, 1), v), (score, verdict), name)
        with open(os.path.join(ROOT, "examples", "terrible-draft.txt"), encoding="utf-8") as fh:
            raw = fh.read()
        with open(os.path.join(ROOT, "examples", "terrible-draft.clean.txt"), encoding="utf-8") as fh:
            self.assertEqual(clean(raw), fh.read(), "regenerate terrible-draft.clean.txt")

    def test_humanize_improves_score(self):
        with open(os.path.join(ROOT, "examples", "terrible-draft.txt"), encoding="utf-8") as fh:
            raw = fh.read()
        _, before, v1 = self.run_text(raw)
        _, after, _ = self.run_text(clean(raw))
        self.assertEqual(v1, "FLAGGED")
        self.assertGreater(after, before + 10)


class CommandLine(unittest.TestCase):
    def cli(self, script, *args, stdin=""):
        return subprocess.run([sys.executable, os.path.join(HUMAN, script), *args],
                              input=stdin, capture_output=True, text=True, encoding="utf-8")

    def test_humanize_stdin(self):
        r = self.cli("humanize.py", "-", stdin="It is crucial — really.")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, "It is important, really.\n")

    def test_humanize_json(self):
        r = self.cli("humanize.py", "-", "--json", stdin="robust")
        self.assertEqual(json.loads(r.stdout)["text"], "solid\n")

    def test_missing_file_is_one_line_error(self):
        for script in ("humanize.py", "detect.py"):
            r = self.cli(script, "/no/such/file.txt")
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn("Traceback", r.stderr)
            self.assertIn("No such file", r.stderr)

    def test_windows_code_page_does_not_crash(self):
        """cp1252 consoles could not read curly quotes/emoji or print the report."""
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        text = "It is \u201ccrucial\u201d \u2014 really \U0001F680."
        r = subprocess.run([sys.executable, os.path.join(HUMAN, "humanize.py"), "-", "--report"],
                           input=text.encode("utf-8"), capture_output=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertEqual(r.stdout.decode("utf-8"), 'It is "important", really \U0001F680.\n')

    def test_detect_exit_codes_and_json(self):
        r = self.cli("detect.py", "-", "--json", stdin="")
        self.assertEqual(json.loads(r.stdout)["verdict"], "EMPTY")
        self.assertEqual(r.returncode, 1)
        r = self.cli("detect.py", "-", stdin="Ran it at 40 people. Opposite result.")
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
