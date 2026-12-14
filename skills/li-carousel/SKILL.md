---
name: li-carousel
description: >-
  Build a LinkedIn document post (carousel) - slide-by-slide copy, the cover
  that earns the swipe, and the PDF to upload. Use when the user says
  "carousel", "document post", "slides for LinkedIn", "turn this into a
  carousel", or has a list-shaped idea that would die as a text post.
---

# li-carousel

Document posts are the highest-dwell format on LinkedIn, because a swipe is
counted and a scroll is not. The format rewards one idea broken into steps.
It punishes a text post cut into pieces.

## When to use it instead of a text post

Use a carousel when the idea has **sequence** - steps, a countdown, a
before/after progression, a framework with parts. Use a text post when the
idea is one claim. Splitting one claim across eight slides is the most common
way carousels fail, and if that is what the user has, say so and hand them to
`/li-post`.

**Voice.** Read `~/.claude/linkedin/voice.md` if it exists and write in that
voice. If it does not, say once that `/li-post` builds it from three past
posts, and write plainly until then. Do not invent a voice.

## Structure

8-12 slides. Under 8 is a text post. Over 12 and the completion rate falls off
a cliff.

```
1        COVER      the hook, 6 words or fewer, plus one line of promise
2        THE STAKE  why this matters, in one sentence
3-N      ONE IDEA PER SLIDE. A headline of 3-7 words, and at most 25 words
                    under it. If a slide needs a paragraph, it is two slides.
N+1      RECAP      the whole thing as a list, so the screenshot is useful
LAST     CTA        one action. Follow, comment a keyword, or the link. One.
```

## Slide copy rules

- **Slide 1 is 80% of the result.** Six words. Big. The rest of the deck
  cannot save a cover nobody swipes.
- **Number every slide** (3/10). Completion goes up when people can see the
  end.
- **No slide is a paragraph.** If you cannot say it in 25 words, split it.
- **The recap slide is the one people screenshot.** Make it standalone.
- **The user's handle on every slide**, small, bottom corner. Screenshots
  travel without you.

## Making the PDF

LinkedIn wants a PDF, 1080x1350 (4:5) for maximum feed real estate, under
100MB, under 300 pages. `carousel.py` in this folder builds exactly that from
the approved copy. Write the slides to a file, one block per slide, separated
by a line of `---`, headline first:

```bash
python3 carousel.py slides.txt --handle @them --pdf carousel.pdf
python3 carousel.py slides.txt --handle @them --accent "#e4572e" --pdf carousel.pdf
```

It writes `carousel.html` next to the PDF, one numbered 1080x1350 page per
slide with the handle on every one, type never under 28px, and prints the PDF
with whatever Chrome, Chromium or Edge it finds (`--chrome PATH` if it finds
none; without one, open the HTML in a browser and print to PDF with margins
set to None). It also warns on stderr for every rule in this file the copy
breaks: slide count, cover length, headline length, body words. Fix those or
tell the user why you kept them.

The script is in this skill's folder, not the user's project: call it by that
path. If the user has a brand skill or design system in the project, use its
colour as `--accent`, or build the HTML from it by hand with the same
1080x1350 page size, and do not invent a palette.

## Output

The slide-by-slide copy first, as a numbered list the user can read in ten
seconds. Then the accompanying **post text** - a carousel still needs 2-3
lines above it, which is the actual hook in the feed. Run both through
`/li-human`. Then build the PDF only if the user approves the copy.

Nothing is uploaded to LinkedIn. The user posts the PDF themselves.
