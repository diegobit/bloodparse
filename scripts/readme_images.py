#!/usr/bin/env python3
"""Draws the README's pictures into docs/images, each for GitHub's light and dark theme. Needs only Python.

scripts/readme_images.py          the banner, and the chart of the numbers in BENCHMARKS.md
scripts/readme_images.py --demo   also the before and after, which runs ./bp on docs/images/blood_count.pdf

Run it after scripts/benchmark.py, so that the chart keeps up with the table."""
import base64
import html
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMAGES = ROOT / "docs/images"
DEMO = IMAGES / "blood_count.pdf"
THEMES = {
    "light": dict(paper="#ffffff", tint="#fdf3f4", rule="#efc4ca", ink="#1b0f11", soft="#75565b", blood="#c8102e",
                  deep="#8a0c1f", shine="#ef5a6c", glass="#ffffff", label="#ffffff"),
    "dark": dict(paper="#150a0c", tint="#211013", rule="#54262e", ink="#f7eded", soft="#bd9ea2", blood="#e5243b",
                 deep="#8e0f22", shine="#ff7a88", glass="#211013", label="#f7eded"),
}
# Shown in the chart, by their names in BENCHMARKS.md. Rows that LiteParse wins stay in.
CHART = [
    ("Speed", [
        ("Apple 10-K, 121 pages, to text", "121 pages to text"),
        ("Apple 10-K, 121 pages, to JSON", "121 pages to JSON"),
        ("Apple 10-K, 121 pages, to Markdown", "121 pages to Markdown"),
        ("11 documents to Markdown, 576 pages, in one run", "576 pages to Markdown"),
        ("Reading a scan with OCR, 6 pages", "6 scanned pages, with OCR"),
        ("One-page PDF, start to finish", "One page, start to finish"),
        ("20 pages to PNG pictures", "20 pages to PNG"),
    ]),
    ("Memory and size", [
        ("Peak RAM, the scan with OCR", "Peak memory, with OCR"),
        ("Peak RAM, Apple 10-K to text", "Peak memory, 121 pages to text"),
        ("Peak RAM, the 11 documents in one run", "Peak memory, 576 pages"),
        ("Peak RAM, one-page PDF", "Peak memory, one page"),
        ("Program size, without PDFium", "Program size, without PDFium"),
    ]),
    ("Build time", [
        ("Fresh release build", "Release build, from nothing"),
        ("Incremental release build", "Release build, after a change"),
    ]),
]
# "bloodparse" in Barlow Condensed ExtraBold (OFL), 1000 units an em, with the holes of both o's made into drops.
DROP = "M{x} -412C{x} -412 {a} -262 {a} -190A58 58 0 0 0 {b} -190C{b} -262 {x} -412 {x} -412Z"
WORDMARK = (
    "M429 -352V-165Q429 8 292 8Q234 8 201 -34Q199 -36 197 -36Q195 -35 195 -32V-12Q195 -7 192 -4Q188 0 183 0H41Q36 0 32 -4"
    "Q29 -7 29 -12V-688Q29 -693 32 -696Q36 -700 41 -700H183Q188 -700 192 -696Q195 -693 195 -688V-482Q195 -480 196 -480"
    "Q199 -480 208 -489Q240 -525 292 -525Q429 -525 429 -352ZM230 -383Q214 -383 204 -371Q195 -359 195 -339V-178Q195 -158 204 "
    "-146Q214 -134 230 -134Q245 -134 254 -146Q263 -158 263 -178V-339Q263 -359 254 -371Q245 -383 230 -383Z"
    "M480 -12V-688Q480 -693 484 -696Q487 -700 492 -700H634Q639 -700 642 -696Q646 -693 646 -688V-12Q646 -7 642 -4Q639 0 634 0"
    "H492Q487 0 484 -4Q480 -7 480 -12Z"
    "M696 -165V-352Q696 -430 750 -478Q803 -525 898 -525Q993 -525 1046 -478Q1100 -431 1100 -352V-165Q1100 -84 1047 -38"
    "Q994 8 898 8Q802 8 749 -38Q696 -84 696 -165Z" + DROP.format(x=898, a=840, b=956) +
    "M1148 -165V-352Q1148 -430 1202 -478Q1255 -525 1350 -525Q1445 -525 1498 -478Q1552 -431 1552 -352V-165Q1552 -84 1499 -38"
    "Q1446 8 1350 8Q1254 8 1201 -38Q1148 -84 1148 -165Z" + DROP.format(x=1350, a=1292, b=1408) +
    "M1846 -700H1988Q1993 -700 1996 -696Q2000 -693 2000 -688V-12Q2000 -7 1996 -4Q1993 0 1988 0H1846Q1841 0 1838 -4Q1834 -7 "
    "1834 -12V-32Q1834 -35 1832 -36Q1830 -36 1828 -34Q1795 8 1737 8Q1600 8 1600 -165V-352Q1600 -525 1737 -525Q1795 -525 1828 "
    "-481Q1830 -478 1832 -478Q1834 -479 1834 -482V-688Q1834 -693 1838 -696Q1841 -700 1846 -700ZM1834 -178V-339Q1834 -359 1824 "
    "-371Q1815 -383 1799 -383Q1784 -383 1775 -371Q1766 -359 1766 -339V-178Q1766 -158 1775 -146Q1784 -134 1799 -134Q1815 -134 "
    "1824 -146Q1834 -158 1834 -178Z",
    "M2461 -352V-165Q2461 8 2324 8Q2266 8 2233 -36Q2231 -39 2229 -38Q2227 -38 2227 -35V171Q2227 176 2224 180Q2220 183 2215 183"
    "H2073Q2068 183 2064 180Q2061 176 2061 171V-505Q2061 -510 2064 -514Q2068 -517 2073 -517H2215Q2220 -517 2224 -514Q2227 "
    "-510 2227 -505V-485Q2227 -483 2229 -483Q2233 -483 2239 -491Q2272 -525 2324 -525Q2461 -525 2461 -352ZM2262 -383Q2246 -383 "
    "2236 -371Q2227 -359 2227 -339V-178Q2227 -158 2236 -146Q2246 -134 2262 -134Q2277 -134 2286 -146Q2295 -158 2295 -178V-339"
    "Q2295 -359 2286 -371Q2277 -383 2262 -383Z"
    "M2918 -358V-12Q2918 -7 2914 -4Q2911 0 2906 0H2764Q2759 0 2756 -4Q2752 -7 2752 -12V-36Q2752 -39 2750 -40Q2748 -40 2746 -37"
    "Q2712 8 2640 8Q2502 8 2502 -149Q2502 -216 2527 -251Q2552 -286 2596 -298Q2639 -309 2707 -309H2747Q2752 -309 2752 -314V-338"
    "Q2752 -358 2741 -370Q2730 -383 2713 -383Q2700 -383 2692 -376Q2683 -368 2680 -354Q2679 -342 2668 -342L2522 -343Q2510 -343 "
    "2510 -355Q2515 -434 2570 -480Q2626 -525 2713 -525Q2805 -525 2862 -479Q2918 -433 2918 -358ZM2752 -156V-193Q2752 -198 2747 "
    "-198H2717Q2697 -198 2684 -186Q2672 -174 2672 -154Q2672 -135 2682 -125Q2692 -115 2707 -115Q2724 -115 2738 -126Q2752 -138 "
    "2752 -156Z"
    "M3266 -513Q3273 -507 3272 -498L3249 -357Q3248 -346 3235 -349Q3221 -353 3210 -353Q3193 -353 3178 -347Q3160 -341 3148 -322"
    "Q3137 -303 3137 -280V-13Q3137 -8 3134 -4Q3130 -1 3125 -1H2983Q2978 -1 2974 -4Q2971 -8 2971 -13V-505Q2971 -510 2974 -514"
    "Q2978 -517 2983 -517H3125Q3130 -517 3134 -514Q3137 -510 3137 -505V-473Q3137 -469 3138 -468Q3140 -468 3142 -471Q3169 -524 "
    "3223 -524Q3248 -524 3266 -513Z"
    "M3296 -150V-156Q3296 -161 3300 -164Q3303 -168 3308 -168H3442Q3447 -168 3450 -164Q3454 -161 3454 -156V-154Q3454 -136 3466 "
    "-126Q3479 -115 3494 -115Q3508 -115 3516 -124Q3524 -132 3524 -145Q3524 -163 3507 -172Q3490 -182 3453 -194L3431 -201Q3302 "
    "-245 3302 -361Q3302 -437 3353 -481Q3404 -525 3489 -525Q3576 -525 3628 -478Q3680 -430 3680 -352Q3680 -341 3668 -341H3538"
    "Q3533 -341 3530 -344Q3526 -348 3526 -353V-361Q3526 -377 3517 -386Q3508 -396 3493 -396Q3478 -396 3470 -386Q3461 -375 3461 "
    "-361Q3461 -339 3481 -327Q3501 -315 3537 -303Q3581 -288 3613 -272Q3645 -255 3668 -224Q3691 -194 3691 -147Q3691 -75 3638 "
    "-34Q3584 8 3495 8Q3404 8 3350 -36Q3296 -79 3296 -150Z"
    "M4117 -213H3899Q3894 -213 3894 -208V-178Q3894 -158 3904 -146Q3913 -134 3929 -134Q3943 -134 3952 -144Q3961 -154 3964 -169"
    "Q3965 -180 3977 -180L4115 -172Q4120 -172 4124 -168Q4127 -165 4126 -159Q4117 8 3929 8Q3834 8 3781 -38Q3728 -83 3728 -165"
    "V-352Q3728 -430 3782 -478Q3835 -525 3929 -525Q4023 -525 4076 -478Q4129 -431 4129 -352V-225Q4129 -220 4126 -216Q4122 -213 "
    "4117 -213ZM3894 -339V-308Q3894 -303 3899 -303H3958Q3963 -303 3963 -308V-339Q3963 -358 3954 -370Q3944 -383 3929 -383"
    "Q3913 -383 3904 -371Q3894 -359 3894 -339Z",
)


def font(family, weight, name):
    data = base64.b64encode((IMAGES / f"fonts/{name}.woff2").read_bytes()).decode()
    return f"@font-face{{font-family:{family};font-weight:{weight};src:url(data:font/woff2;base64,{data})}}"


# A picture on GitHub can't load other files, so each carries the letters it uses.
MEDIUM = ("Barlow", 500, "BarlowCondensed-Medium")
SEMIBOLD = ("Barlow", 600, "BarlowCondensed-SemiBold")
EXTRABOLD = ("Barlow", 800, "BarlowCondensed-ExtraBold")
MONO = ("Mono", 500, "JetBrainsMono-Medium")


def fonts(*used):
    return "".join(font(*f) for f in used)


def svg(width, height, title, style, body, t):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'role="img"><title>{html.escape(title)}</title><style>{style}</style>'
            f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="18" fill="{t["paper"]}" '
            f'stroke="{t["rule"]}" stroke-width="2"/>\n{body}\n</svg>\n')


def wave(left, right, top, bottom, high, length):
    """A liquid with a wavy surface, one wave wider than its vessel, so that it can move by one and look the same."""
    x, d = left - length, f"M{left - length} {top}"
    while x < right + length:
        d += f"q{length / 4} {-high} {length / 2} 0t{length / 2} 0"
        x += length
    return d + f"V{bottom}H{left - length}Z"


def banner(t):
    style = f"""
.wave{{animation:wave 5s linear infinite}}.quick{{animation-duration:3.4s}}
.flow{{animation:flow 1.6s linear infinite}}
.drop{{animation:fall 2.4s cubic-bezier(.5,0,.9,.6) infinite}}
@keyframes wave{{to{{transform:translateX(var(--w))}}}}
@keyframes flow{{to{{stroke-dashoffset:-48}}}}
@keyframes fall{{0%{{transform:translateY(-16px);opacity:0}}25%{{transform:none;opacity:1}}85%{{opacity:1}}100%{{transform:translateY(var(--h));opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.wave,.flow,.drop{{animation:none}}}}
text{{font-family:Barlow,sans-serif}}"""
    # The page: a blood bag with a folded corner, hung by a hole in its top.
    page = "M92 40H224L272 88V262Q272 282 252 282H92Q72 282 72 262V60Q72 40 92 40Z"
    b = [f'<clipPath id="page"><path d="{page}"/></clipPath>',
         f'<path d="{page}" fill="{t["glass"]}"/>',
         f'<g clip-path="url(#page)"><path class="wave" style="--w:100px" d="{wave(72, 272, 122, 290, 9, 100)}" fill="{t["deep"]}"/>'
         f'<path class="wave quick" style="--w:80px" d="{wave(72, 272, 130, 290, 8, 80)}" fill="{t["blood"]}"/></g>',
         f'<path d="{page}" fill="none" stroke="{t["ink"]}" stroke-width="5" stroke-linejoin="round"/>',
         f'<path d="M224 40V76Q224 88 236 88H272Z" fill="{t["paper"]}" stroke="{t["ink"]}" stroke-width="5" stroke-linejoin="round"/>',
         f'<rect x="134" y="58" width="44" height="12" rx="6" fill="{t["paper"]}" stroke="{t["ink"]}" stroke-width="4"/>',
         f'<rect x="98" y="152" width="148" height="104" rx="7" fill="{t["label"]}"/>',
         '<text x="112" y="196" font-size="42" font-weight="800" fill="#1b0f11">PDF</text>']
    for y, wide in ((208, 120), (222, 104), (236, 78)):
        b.append(f'<rect x="112" y="{y}" width="{wide}" height="6" rx="3" fill="#d8a5ac"/>')
    # The tube: from the bag, under the name, up and over the vials.
    vials = [(1040, "TEXT", 176), (1112, "JSON", 150), (1184, "MARKDOWN", 164)]
    tube = "M172 284V296Q172 318 194 318H964Q986 318 986 296V68Q986 46 1008 46H1184Q1206 46 1206 60V72"
    tube_branches = "M1062 46V72M1134 46V72"
    for d in (tube, tube_branches):
        b.append(f'<path d="{d}" fill="none" stroke="{t["ink"]}" stroke-width="15"/>'
                 f'<path d="{d}" fill="none" stroke="{t["blood"]}" stroke-width="8"/>')
    b.append(f'<path class="flow" d="{tube}" fill="none" stroke="{t["shine"]}" stroke-width="3" stroke-linecap="round" '
             f'stroke-dasharray="12 36"/>')
    b.append(f'<rect x="158" y="278" width="28" height="16" rx="4" fill="{t["ink"]}"/>')
    for i, (x, name, top) in enumerate(vials):
        glass = f"M{x} 108H{x + 44}V278A22 22 0 0 1 {x} 278Z"
        middle = x + 22
        b += [f'<clipPath id="v{i}"><path d="{glass}"/></clipPath><path d="{glass}" fill="{t["glass"]}"/>',
              f'<path class="drop" style="--h:{top - 100}px;animation-delay:{i * -0.8}s" fill="{t["blood"]}" '
              f'd="M{middle} 78q8 12 8 18a8 8 0 0 1 -16 0q0 -6 8 -18Z"/>',
              f'<g clip-path="url(#v{i})"><path class="wave" style="--w:44px;animation-delay:{-i}s" '
              f'd="{wave(x, x + 44, top, 310, 5, 44)}" fill="{t["blood"]}"/></g>',
              f'<path d="{glass}" fill="none" stroke="{t["ink"]}" stroke-width="5" stroke-linejoin="round"/>',
              f'<path d="M{x - 6} 108H{x + 50}" stroke="{t["ink"]}" stroke-width="7" stroke-linecap="round"/>',
              f'<rect x="{x + 7}" y="184" width="30" height="92" rx="5" fill="{t["label"]}"/>',
              f'<text transform="translate({x + 29} 230) rotate(-90)" text-anchor="middle" font-size="20" font-weight="800" '
              f'letter-spacing=".6" fill="#1b0f11">{name}</text>']
    b.append(f'<g transform="translate(316 210) scale(.154)" fill-rule="evenodd"><path d="{WORDMARK[0]}" fill="{t["blood"]}"/>'
             f'<path d="{WORDMARK[1]}" fill="{t["ink"]}"/></g>')
    title = "bloodparse: a PDF page as a blood bag, with a tube to three vials, for text, JSON and Markdown"
    return svg(1280, 350, title, fonts(EXTRABOLD) + style, "\n".join(b), t)


def number(shown):
    return float(re.match(r"[\d.]+", shown)[0])


def benchmarks():
    """The rows of the table in BENCHMARKS.md: name, both results, bloodparse's as a share of LiteParse's, and who won."""
    rows = {}
    for line in (ROOT / "BENCHMARKS.md").read_text().splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not line.startswith("|") or len(cells) != 4 or not re.match(r"\d", cells[1]):
            continue
        name, ours, theirs, won = cells
        gap = re.search(r"\+(\d+)%|([\d.]+)×", won)
        if gap:
            more = 1 + int(gap[1]) / 100 if gap[1] else float(gap[2])
            share = more if "LiteParse" in won else 1 / more
        else:
            share = number(ours) / number(theirs)
            if "pages/s" in ours:
                share = 1 / share
        rows[name] = ours, theirs, share, won
    return rows


def verdict(section, share, won):
    if won in ("Tie", "Unclear"):
        return "tie" if won == "Tie" else "too close to call"
    gap = re.search(r"\+(\d+%)|([\d.]+×)", won)
    by = gap[1] or gap[2]
    less, more = ("less", "more") if section.startswith("Memory") else ("faster", "slower")
    if section.startswith("Memory") and gap[2]:
        less = "smaller"
    # "+14%" is what the loser took more, so say it of the loser.
    if share > 1:
        return f"{by} {more}"
    return f"{by} {less}" if gap[2] else f"LiteParse {by} {more}"


def chart(t):
    rows = benchmarks()
    page = (ROOT / "BENCHMARKS.md").read_text()
    commit, date = re.search(r"bloodparse at (\w+)", page)[1], re.search(r"\d{4}-\d\d-\d\d", page)[0]
    left, right, least, most = 660, 1000, 1 / 16, 2
    at = lambda share: left + (right - left) * math.log(share / least) / math.log(most / least)
    b = [f'<text x="40" y="62" font-size="38" font-weight="800" fill="{t["ink"]}">Blood work</text>',
         f'<path d="M40 82H1240" stroke="{t["blood"]}" stroke-width="4"/>']
    y = 112
    for x, anchor, head in ((40, "start", "Test"), (500, "end", "bloodparse"), (620, "end", "LiteParse"),
                            (at(1), "middle", "LiteParse = 1×"), (1040, "start", "Finding")):
        b.append(f'<text x="{x:.0f}" y="{y}" text-anchor="{anchor}" class="soft">{head}</text>')
    y, first = 122, 122
    marks = []
    for section, tests in CHART:
        y += 34
        marks.append(f'<text x="40" y="{y}" font-size="22" font-weight="800" fill="{t["blood"]}">{section}</text>')
        y += 10
        for i, (name, short) in enumerate(tests):
            ours, theirs, share, won = rows[name]
            if i % 2 == 0:
                marks.append(f'<rect x="28" y="{y}" width="1224" height="32" rx="5" fill="{t["tint"]}"/>')
            middle, x = y + 16, at(share)
            base = middle + 7
            better = share < 1 and won not in ("Tie", "Unclear")
            marks += [
                f'<text x="40" y="{base}">{html.escape(short)}</text>',
                f'<text x="500" y="{base}" text-anchor="end" font-weight="600">{ours}</text>',
                f'<text x="620" y="{base}" text-anchor="end" class="soft">{theirs}</text>',
                f'<path d="M{at(1):.1f} {middle}H{x:.1f}" stroke="{t["blood"]}" stroke-width="3"/>',
                f'<circle cx="{x:.1f}" cy="{middle}" r="6.5" fill="{t["blood"] if better else t["paper"]}" '
                f'stroke="{t["blood"]}" stroke-width="3"/>',
                f'<text x="1040" y="{base}" font-weight="{600 if better else 500}">{verdict(section, share, won)}</text>']
            y += 32
    y += 8
    for share, name in ((1 / 16, "1/16"), (1 / 8, "1/8"), (1 / 4, "1/4"), (1 / 2, "1/2"), (1, "1×"), (2, "2×")):
        wide, color = (2.5, t["ink"]) if share == 1 else (1, t["rule"])
        b.append(f'<path d="M{at(share):.1f} {first}V{y}" stroke="{color}" stroke-width="{wide}"/>')
        marks.append(f'<text x="{at(share):.1f}" y="{y + 22}" text-anchor="middle" class="soft" font-size="17">{name}</text>')
    # The bands go under the lines of the scale, and the marks over them.
    bands = [m for m in marks if m.startswith("<rect")]
    b = b[:2] + bands + b[2:] + [m for m in marks if not m.startswith("<rect")]
    b.append(f'<text x="40" y="{y + 22}" class="soft" font-size="17">Left of the line, bloodparse takes less. '
             f'A filled dot is a clear win for it.</text>')
    b.append(f'<text x="40" y="{y + 46}" class="soft" font-size="17">Commit {commit}, {date}, on a shared cloud machine. '
             f'Every row and how it was measured: BENCHMARKS.md</text>')
    style = fonts(MEDIUM, SEMIBOLD, EXTRABOLD) + (f"text{{font-family:Barlow,sans-serif;font-size:21px;font-weight:500;fill:{t['ink']}}}"
                       f".soft{{fill:{t['soft']}}}")
    # Attributes lose to a style sheet, so sizes and colours given on a text move into its style.
    text = re.sub(r'<text([^>]*)>', lambda m: "<text" + styled(m[1]) + ">", "\n".join(b))
    return svg(1280, y + 68, "Benchmarks of bloodparse against LiteParse, as a lab report", style, text, t)


def styled(attributes):
    found = re.findall(r' (font-size|font-weight|fill)="([^"]*)"', attributes)
    rest = re.sub(r' (font-size|font-weight|fill)="[^"]*"', "", attributes)
    css = ";".join(f"{k}:{v}{'px' if k == 'font-size' else ''}" for k, v in found)
    return rest + (f' style="{css}"' if css else "")


def bp(*arguments):
    env = dict(os.environ, LD_LIBRARY_PATH=str(ROOT / "vendor/lib"))
    return subprocess.run([ROOT / "bp", *arguments], check=True, capture_output=True, text=True, env=env).stdout


def demo_parts():
    with tempfile.TemporaryDirectory() as folder:
        bp("screenshot", DEMO, "-o", folder, "--dpi", "144")
        picture = base64.b64encode(next(pathlib.Path(folder).glob("*.png")).read_bytes()).decode()
    page = json.loads(bp("parse", DEMO, "--no-ocr", "-q", "--format", "json"))["pages"][0]
    return picture, page, bp("parse", DEMO, "--no-ocr", "-q", "--format", "markdown").rstrip("\n").split("\n")


def demo(t, parts):
    """The page as bp draws it, with the boxes of its JSON on top, beside its Markdown. Nothing here is written by hand."""
    picture, page, lines = parts
    size, top, left = 520, 78, 40
    scale = size / page["width"]
    b = [f'<text x="{left}" y="52" class="head">In: a PDF, with the boxes it finds</text>',
         f'<text x="{left + size + 60}" y="52" class="head">Out: Markdown</text>',
         f'<image x="{left}" y="{top}" width="{size}" height="{size}" href="data:image/png;base64,{picture}"/>',
         f'<rect x="{left}" y="{top}" width="{size}" height="{size}" fill="none" stroke="{t["rule"]}" stroke-width="2"/>']
    for item in page["text_items"]:
        x, y, w, h = (item[k] * scale for k in ("x", "y", "width", "height"))
        b.append(f'<rect x="{left + x - 2:.1f}" y="{top + y - 1:.1f}" width="{w + 4:.1f}" height="{h + 2:.1f}" rx="2" '
                 f'fill="#c8102e" fill-opacity=".08" stroke="#c8102e" stroke-width="1.4"/>')
    x = left + size + 60
    b.append(f'<rect x="{x}" y="{top}" width="{1240 - x}" height="{size}" rx="8" fill="{t["tint"]}"/>')
    b.append(f'<path d="M{left + size + 14} {top + size / 2}h30m-11 -11l11 11l-11 11" fill="none" stroke="{t["blood"]}" '
             f'stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
    y = top + 38
    for line in wrapped(lines, 62):
        mark = re.match(r"#+ ", line)
        kind = "mark" if mark else "code"
        b.append(f'<text x="{x + 24}" y="{y:.0f}" xml:space="preserve" class="{kind}">{html.escape(line)}</text>')
        y += 24
    style = fonts(SEMIBOLD, MONO) + (f".head{{font:600 24px Barlow,sans-serif;fill:{t['ink']}}}"
                       f".code,.mark{{font:500 15px Mono,monospace;fill:{t['ink']}}}.mark{{fill:{t['blood']}}}")
    title = "A page of a made-up lab report, and the Markdown that bloodparse makes of it"
    return svg(1280, top + size + 40, title, style, "\n".join(b), t)


def wrapped(lines, most):
    for line in lines:
        while len(line) > most:
            cut = line.rfind(" ", 0, most)
            yield line[:cut]
            line = line[cut + 1:]
        yield line


def main():
    parts = demo_parts() if "--demo" in sys.argv[1:] else None
    for name, t in THEMES.items():
        (IMAGES / f"banner-{name}.svg").write_text(banner(t))
        (IMAGES / f"blood-work-{name}.svg").write_text(chart(t))
        if parts:
            (IMAGES / f"before-after-{name}.svg").write_text(demo(t, parts))


if __name__ == "__main__":
    main()
