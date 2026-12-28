# Where the output differs from LiteParse's on purpose

bloodparse aims to give the output LiteParse 2.26.0 gives, byte for byte, but for the bugs of LiteParse that are fixed
here.
What isn't ported is in [ROADMAP.md](ROADMAP.md), not here.

## Fixed
None of these changes a result saved from LiteParse in `fixtures`, and each has a test of its own.

| What LiteParse does | When | Here |
|---|---|---|
| Misses a heading that a bookmark names (Markdown) | The page is turned on its side or upside down, starts elsewhere than at 0, or has a `/UserUnit`: the bookmark's height in the file is taken for the one on the page | The bookmark is placed on the page as it is shown. One to the edge of such a page may name any line on it, as with LiteParse. `y_pdf` in the JSON is still the number in the file |
| Says that a scan with old OCR text under it needs no OCR (`is-complex`, `--complexity`, OCR) | The page is turned on its side: its size is compared with that of the unturned scan | The reason `invisible-text-layer` is given |
| Takes two columns of ragged lines for a table, and reads across them | A third, sparse column, such as equation numbers or a chart's labels, was dropped: the numbers of the wrong columns are looked at after that | The numbers of the columns that are left are used |
| Leaves a wide fraction in pieces | Papers and slides set by TeX on pages much wider than US Letter, as every page is taken to be 612 points wide | The page's own width counts if it is wider |
| Gives a heading the box of a line that isn't part of it, and a long note in larger type the box of only one of its lines | Headings of several lines that reach the limit of 140 characters. Boxes only steer which blocks belong together | The box is the one around its lines |
| Writes screenshots to the root directory | `screenshot -o ""` | They go to the current directory, which LiteParse prepares for them too |

LiteParse stops with a crash, which also ends a whole `batch-parse`, where bloodparse always went on:

- a bookmark that leads to itself (its stack overflows, or it never ends);
- a very large page with a drawn line on it, such as 14,400 by 14,400 units with a `/UserUnit` of 100 (it asks for
  12 GB of memory, and for 585 GB on some others).

## Known bugs that are still here
Fixing these changes results saved from LiteParse for made-up pages (`fixtures/complexity`, `fixtures/ocr` and
`fixtures/ocr_merge`), so they wait for a decision on how to check them.

- All text is misplaced and squeezed a little on a page with a filled in form field whose `/CropBox` reaches past its
  `/MediaBox`.
- Text drawn as shapes is measured in the wrong place on a page that is turned, starts elsewhere than at 0 or has a
  `/UserUnit`, so the page can be sent to OCR without need, or not be sent.
- On a slanted scan read by OCR, the page's own text, such as a stamped page number, comes out where it was moved to set
  the scan straight, up to some tens of points off.

## Odd, but kept
These may look like bugs, but are choices or limits of LiteParse, and are the same here.

- A bookmark that two others lead to is listed twice.
- A numbered heading in bold ends with its line, while one without a number can go on in the next.
- A line without a level of its own joins the heading right above it when it has the same type and spacing, even if it
  is the first line of the text.
- Bold Fraktur and sans-serif letters of Unicode's math alphabets aren't turned into LaTeX.
- The box of an image drawn as a rule is rounded once more than others, which can change its last digit.
- An OCR request that fails is sent up to 10 times, which can take over a minute.
