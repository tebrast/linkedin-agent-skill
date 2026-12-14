# Examples

One deliberately terrible draft, taken through the whole `/li-human` loop. Every
number below comes from running the scripts on these files, and the test
suite checks that the humanizer still improves the score.

| file | what it is | human score |
| --- | --- | --- |
| `terrible-draft.txt` | the input: slop, an em dash, curly quotes, a zero-width space, a no-break space, a hashtag wall | 14.4 FLAGGED |
| `terrible-draft.clean.txt` | `humanize.py` output, structural tells still unrewritten | 34.9 FLAGGED |
| `terrible-draft.rewritten.txt` | the hand rewrite the script tells you to do | 84.3 PASS |

Reproduce from `skills/li-human/`:

```bash
python3 humanize.py ../../examples/terrible-draft.txt --report -o ../../examples/terrible-draft.clean.txt
python3 detect.py ../../examples/terrible-draft.txt ../../examples/terrible-draft.clean.txt
python3 detect.py ../../examples/terrible-draft.rewritten.txt
```

What the middle row shows: the script gets SLOP DENSITY and FINGERPRINT to 100
on its own. It cannot touch SPECIFICITY (there are no numbers or names to keep),
it leaves the four structural tells for you, and BURSTINESS actually drops,
because deleting the short punchy filler lines ("Let that sink in.") leaves
sentences that are more even in length. The jump to PASS is the rewrite: real
figures, a named month, a concession, sentences of very different lengths.

The rewritten post is illustrative. Its numbers are invented for the example,
which is exactly what the skills will not do with your posts.

## Carousel

`carousel-slides.txt` is slide copy in the format `/li-carousel` writes. From
the repo root:

```bash
python3 skills/li-carousel/carousel.py examples/carousel-slides.txt --handle @you --pdf carousel.pdf
```

That gives 9 numbered 1080x1350 pages, ready to upload as a document post.
