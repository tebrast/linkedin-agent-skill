# Overnight report: linkedin-agent-skill

Branch: `claude/clever-mendel-b333te`, pushed. 5 commits on top of `add2c23`.
No pull request opened, nothing merged to main. This file is committed to the
work branch only; delete it before merging.

## First, two corrections to your instructions

- **There was no plan.** "Follow the plan step by step" pointed at nothing: no
  PLAN, TODO or roadmap in the repo, and nothing in the conversation. So I
  wrote my own: check every claim the README makes against the code, fix what
  was broken, then make sure it stays fixed. If you had a different plan in
  your head, it wasn't written down, and that's the problem to fix.
- **Your Mac was never at risk.** This ran in a cloud container. Nothing ran on
  your machine.

## What was broken, and is now fixed

The humanizer (`/li-human`) is what the README calls "the reason the rest are
usable". It had real bugs. Three of them damaged text:

| bug | before | after |
| --- | --- | --- |
| Em dash ate newlines | `— item\n— item` collapsed into one line; `line —\nnext` joined two lines | dash list markers become `- `; a dash at the end of a line is dropped |
| Deleting a phrase left debris | `It grew 40%. Notably, revenue doubled.` → `It grew 40%., revenue doubled.` | `It grew 40%. Revenue doubled.` |
| Punctuation cleanup joined lines | `Wait…\n…what` → `Wait......what` | lines kept |
| Ellipsis lost a dot on every pass | `…and` → `..and` → `.and` | stable |
| Leading indentation collapsed | `    code` → ` code` | kept |
| Phrases ending in `?` never matched | "What are your thoughts?" was in the lexicon and never fired | fires |
| Curly apostrophes hid slop | `In today’s fast-paced world` scored 0 stock terms in detect.py | counted |
| Curly apostrophes hid structural tells | `It’s not just X, it’s Y` not flagged on raw drafts | flagged |
| Inflections slipped through | `leveraged`, `delving`, `spearheaded`, `utilised` untouched | 50 forms added; lexicon is 113 → 163 terms |
| Short text could never pass | every 1-line comment or DM was held at REVIEW and told to "fix BURSTINESS" | unjudgeable checks show `n/a` and are left out of the verdict |
| Empty input | scored PASS | scored EMPTY |
| Overlapping terms double-counted | "a testament to" = 2 hits | 1 hit |
| `detect.py --json` | always exited 0 | exits 0 on PASS, 1 otherwise, same as text mode |
| Missing file | Python traceback | one-line error |

I found the last four line-joining/idempotence bugs by fuzzing `humanize(humanize(x)) == humanize(x)`
over more than 150k random inputs across five runs. The final 48k-case run
found 0 failures.

## Docs that said things that weren't true

- **"Every skill reads voice.md."** Only 2 of 11 did. The 7 other skills that
  write copy now read it, and a test enforces it.
- **The README's sample scores (24.8 → 69.7) couldn't be reproduced.** The
  draft they came from isn't in the repo. I replaced them with a real draft
  in `examples/`: 14.4 FLAGGED → 34.9 after humanize.py → 84.3 PASS after a
  hand rewrite. Every number can now be reproduced.
- **li-human's SKILL.md told Claude to run `python3 humanize.py`.** That only
  works from inside the skill folder, which is never the working directory
  after install. It now says where the scripts live.
- `log.md` was written by two skills and read by a third, in no defined
  format. There is one now.

## Added

- `tests/`: 45 stdlib tests covering data integrity, every fix above,
  hook-reference consistency and a seeded fuzz. They pass on Python 3.8 and
  3.9 (run here) and on 3.13.
- `.github/workflows/test.yml`. It took two tries to find Python versions
  that exist on ubuntu-latest (now 26.04): it runs 3.10 and 3.14. **CI is
  green** on the last commit (`fecaa34`). The two earlier red runs were the
  Python-version problem, not test failures.

## What I did NOT fix, because those calls are yours

1. **detect.py penalises iPhones.** It treats curly quotes as "characters a
   phone keyboard does not produce". iOS smart punctuation produces them by
   default. The hand-written example post scores **84.3 PASS with straight
   apostrophes and 67.9 REVIEW with iPhone ones**, with no other change. The
   pipeline is safe because humanize.py straightens quotes first. But
   anyone running detect.py on their own writing to ask "will this get
   flagged?" gets a false REVIEW. That's the exact use case the skill sells.
   My recommendation: weight curly quotes at about a quarter of their current
   weight, and fix the docstring.
2. **The lexicon does collateral damage.** `landscape→market` turns "landscape
   photographer" into "market photographer". `journey→process`,
   `harness→use`, `vital→important` and `foster→build` break literal uses
   ("foster care"). It's a global find-and-replace with no context.
3. **The humanizer makes BURSTINESS worse.** It deletes short punchy lines
   ("Let that sink in."), which leaves sentences more uniform: 61 → 41 on the
   example. The tool is fighting its own scorer.
4. **The skills state folklore as fact.** "LinkedIn suppresses posts with
   outbound links", "never send more than 20 invites a day", "carousels are
   the highest-dwell format", "most profiles land in the 30s and 40s". None
   of these is sourced. The README's best section is titled "The fine print,
   which is the honest part". These claims don't meet its standard.

## The uncomfortable one

This repo is in **your** account (`tebrast`), but it is someone else's work.
The LICENSE, README credit, `plugin.json`, `marketplace.json` and every
install command point to Jake Schincariol and `github.com/Jakeschincariol/...`.
I left all of that untouched: MIT requires keeping the notice, and changing
attribution isn't my call. But be clear about the consequence. **Anyone who
follows this README installs his repo, not yours, and gets none of
tonight's fixes.** So decide which of these you're doing:

- **Contributing upstream?** Then these 5 commits should become a PR to his
  repo. That's the highest-leverage move here: the fixes reach everyone who
  installs it.
- **Forking to maintain your own version?** Then the install URLs, the
  plugin `repository` field and the marketplace `owner` need to point to
  you. Keep his copyright line and add your own.
- **Using it privately?** Then none of the publishing questions matter.
  Install from this branch.

What I'd push back on is the version where this sits in your account
indefinitely with his install links in it, while you tell yourself you're
"building something". A fork you don't publish, that also isn't upstreamed,
is a hobby with extra steps.

## Next steps, in priority order

1. Read the diff: `git log -p add2c23..claude/clever-mendel-b333te`. 15 minutes.
2. Decide upstream, fork or private (above). Everything else depends on it.
3. Make the curly-quote call (item 1 under "not fixed").
4. If you're publishing: either source the folklore claims or soften them.
