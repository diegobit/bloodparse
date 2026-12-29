#!/usr/bin/env python3
"""Turn the measurements of scripts/benchmark.py into benchmarks/results.json and the tables in BENCHMARKS.md.

    scripts/benchmark_results.py             the saved measurements, as a draft
    scripts/benchmark_results.py --final     the same, marked as the numbers to publish; refused after a --trial
    scripts/benchmark_results.py --no-page   without BENCHMARKS.md
    scripts/benchmark_results.py --measurements mac.json --results mac-results.json
                                             of another machine: the tables go to mac-results.md, and BENCHMARKS.md stays as it is

results.json is the one file that the README's chart, the website and the film read:

- `final`, `date`, `machine`, `conditions` (one line to show beside the numbers), `bloodparse_commit`, `blood`
- `programs`: `id`, `name`, `version`, `commit`, `url`, `language`, `reads` and `built` (how); bloodparse first
- `sections`: `id`, `title` and `note`, the caveats in plain words
- `rows`: `id` (these stay the same), `section`, `label`, `short` (26 characters at most), `main` (the ones to show if there is room for few), `better`
  ("lower" or "higher"), `unit`, `max` for scores, and
  - `values`: for each program `value`, `number` (rounded, without the unit), `display` (with it) and `low` and `high`, the middle half of
    the runs. A program that can't do it has `value` null and a `why`. `words` is the share of the file's words that it gave, and one with
    under 80% has `incomplete`: its speed says little, so it can't win. `errors` says for how many files it ended with an error, though it gave text
  - `winner`: a program, or "tie", or "unclear" where the runs were too uneven to say. `level`: who shares the lead then
  - `gap`: bloodparse against the best other program: `other`, `text` ("1.4×" or "14%"), `leads` (true, false, or null for a tie) and `ratio`, how many
    times the other's value bloodparse's is
- `frontier`: speed against accuracy on the same pages. For each test, `which` ("all" pages or those "set aside"): `points` with `program`, `ocr`, `score` and `ms` a page,
  `beaten_by`, the programs both faster and more accurate than bloodparse (`both_settings`: than with and without OCR, `sure`: the score isn't chance), `leads` (does bloodparse without OCR score higher than each other without OCR: true, false, or null if it may be chance), and `on_frontier`
- `processor_time`: `note` and `rows`, like the rows of speed, scans and Office, but with the seconds that all cores together were busy, and in each value `cores`, how many
  that is on average while the program runs. The points of `frontier` have it as `cpu_ms`. Files made before it was measured don't have it
- `options` in a row and in an entry of `frontier`: the same for bloodparse with an option, the way of reading PDFs that is not the default: `bloodparse-auto`, its own PDF
  reader where that can, or `bloodparse-pdfium`. It is in none
  of the other fields, so `winner`, `gap` and `beaten_by` are those of the default
- `same_output`: where bloodparse's output equals LiteParse's, and why not where it doesn't

A lead counts if it is over 2%, more than bloodparse differed from itself in that row, and the interval of the paired ratio leaves out 1.
Rows where a run takes under 10 ms need 15%, as such leads were seen to change from machine to machine."""
import argparse, json, math, pathlib, re, statistics, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from benchmark import DEFAULT, OFFICE_DIFFERS, OPTION, OTHER_READER, OTHERS, ROOT
from accuracy import set_aside

LEAST, SHORT_RUN, SHORT_LEAST, ENOUGH_WORDS = 0.02, 0.010, 0.15, 0.8
# id: section, label, short label, whether it is one of the main rows, how many files or pages (for the time of one run)
ROWS = {
    "pdf-1-text": ("speed", "One-page PDF to text, start to finish", "one-page PDF", True),
    "pdf-1-markdown": ("speed", "One-page PDF to Markdown, start to finish", "one page to Markdown", False),
    "pdf-121-text": ("speed", "Apple 10-K, 121 pages, to text", "121 pages to text", True),
    "pdf-121-json": ("speed", "Apple 10-K, 121 pages, to JSON", "121 pages to JSON", False),
    "pdf-121-markdown": ("speed", "Apple 10-K, 121 pages, to Markdown", "121 pages to Markdown", True),
    "pdf-11-markdown": ("speed", "11 documents to Markdown, 576 pages, one after another", "576 pages to Markdown", True),
    "pdf-11-batch": ("speed", "11 documents to Markdown, 576 pages, in one run", "576 pages in one run", False),
    "pdf-pictures-text": ("speed", "64 MB PDF full of pictures, to text", "64 MB of pictures", True),
    "png-20": ("speed", "20 pages to PNG pictures", "20 pages to PNG", True),
    "scan-6": ("scans", "Reading a clean scan with OCR, 6 pages", "6 scanned pages", True),
    "scan-real": ("scans", "Reading 5 real scans with OCR, a page each", "5 real scans", True),
    "scan-searchable": ("scans", "5 real scans with old invisible text, a page each", "5 searchable scans", True),
    "docx-small": ("office", "10 small Word files, one after another", "10 small Word files", True),
    "xlsx-small": ("office", "10 small Excel files, one after another", "10 small Excel files", True),
    "pptx-small": ("office", "10 small PowerPoint files, one after another", "10 small PowerPoints", True),
    "docx-large": ("office", "Word file with 3,000 paragraphs and 100 tables", "large Word file", True),
    "xlsx-large": ("office", "Excel file with 60,000 rows", "large Excel file", True),
    "pptx-large": ("office", "PowerPoint file with 300 slides", "large PowerPoint", True),
}
MEMORY_MAIN = ("pdf-1-text", "pdf-pictures-text", "pdf-121-markdown", "scan-6", "xlsx-large")  # and the size
BUILDS = {"fresh_dev": ("Fresh development build", "dev, from nothing"), "incremental_dev": ("Development build after a change to a shared constant", "dev, after a change"),
          "incremental_dev_inside": ("Development build after a change inside a function", "dev, small change"),
          "fresh_release": ("Fresh release build", "release, from nothing"), "incremental_release": ("Release build after a change to a shared constant", "release, after a change"),
          "incremental_release_inside": ("Release build after a change inside a function", "release, small change")}
SETS = {"parsebench": "ParseBench", "olmocr": "olmOCR-bench", "opendataloader": "opendataloader-bench"}
KINDS = {"words": "words found", "order": "reading order", "tables": "tables", "table cells": "table cells", "tiny print": "tiny print",
         "old scans": "old scans", "old scans order": "old scans, order"}
NO_OFFICE_NOTE = ("LiteParse isn't in these rows, as it needs LibreOffice, which this machine doesn't have. Small files show mostly how fast a program starts: "
                  "leads under 15% there changed from machine to machine and are shown as ties.")
NEWER_BLOODLING = ("bloodling 0.1.0-beta.3 came out on the day of these measurements and reads PDFs, scans and pictures too, best with Docling's models, a download of 450 MB. "
                   "It wasn't measured: these are the numbers of beta.2, which reads none of them.")
CPU_NOTE = ("The time that all processor cores together were busy, for the same runs. This machine has {cores} cores, and all programs could use all of them. One that spreads its work over "
            "several is done sooner, but spares no work: this table shows the work, and in brackets how many cores were busy on average where that is 1.2 or more.")
READERS = {"pdfium": "Both use the same PDFium library.",
           "auto": "LiteParse uses PDFium. bloodparse uses a reader of its own, and the same PDFium for what that one can't read."}
NOTES = {
    "speed": "Whole runs of the programs, from start to exit, without OCR. bloodparse and LiteParse get the same options. {readers} The other "
             "programs read PDFs with code of their own, so their output differs, also in how much of the page they work out.",
    "scans": "OCR is Tesseract in bloodparse and LiteParse, in the same version, with the same language file, resolution and workers, and it takes most of the time. The other "
             "programs have no OCR: of scans with old invisible text they copy that text, which takes no time, while {scans}",
    "office": "LiteParse has LibreOffice turn the file into a PDF, which starts anew each time, so this compares two ways of working more than two programs. Small files show mostly how fast a program starts: "
              "leads under 15% there changed from machine to machine and are shown as ties.",
    "memory": "The highest use of memory of a run, by the system's count. For several files it is the one that took most. bloodparse and LiteParse also need PDFium, a library of about 8 MB, which the size leaves out. The others need no such library.",
    "build": "Not like for like: each program has other parts and packages. They are built as 'How each was built' below says. PDFium, Tesseract and resvg are built beforehand for bloodparse, PDFium and "
             "Tesseract for LiteParse, and a C library for pdfblood. bloody-markitdown's recipe builds its program, runs it for a profile and builds two programs again.",
    "accuracy": "Scores from 0 to 100 on public test sets, with default options, so with OCR for bloodparse and LiteParse. LiteParse was partly tuned on these sets, and bloodparse is a port of it. bloodparse's own rules for tables and reading order were made "
                "on 60% of these pages. The table of speed against accuracy has the other 40% apart. docs/accuracy.md has the details.",
}


def ratio(ours, theirs):
    """How many times theirs ours is: the median over the rounds that both ran in, and the interval around it.

    The interval goes from one of the sorted ratios to the one as far from the other end. It is the narrowest such that
    holds the true median in at least 95% of cases, or all of them if there are too few: see `coverage`."""
    theirs = dict(theirs)
    pairs = sorted(value / theirs[step] for step, value in ours if step in theirs)
    skip = max((k for k in range(len(pairs) // 2) if coverage(len(pairs), k) >= 0.95), default=0)
    return statistics.median(pairs), pairs[skip], pairs[-1 - skip]


def coverage(count, skip=0):
    """How often the median lies between the sorted values, without `skip` of them at each end."""
    return 1 - 2 * sum(math.comb(count, k) for k in range(skip + 1)) / 2**count


def show(value, unit):
    """The rounded number and the unit it is in. A time may be shown in ms or s."""
    if unit == "s":
        return (f"{value:.1f}", "s") if value >= 1 else (f"{value * 1000:.0f}", "ms") if value >= 0.02 else (f"{value * 1000:.1f}", "ms")
    return f"{value:.1f}", unit


def gap_text(times):
    return f"{times:,.0f}×" if times >= 20 else f"{times:.1f}×" if times >= 1.5 else f"{(times - 1) * 100:.0f}%"


def make_row(id, section, label, short, main, unit, series, cannot, programs, *, least=LEAST, words=None, errors=None, paired=True):
    """`series`: for each program its [round, value]. Lower is better."""
    values = {}
    for name in programs:
        if name not in series:
            values[name] = {"value": None, "why": cannot.get(name, "not measured")}
            continue
        found = sorted(v for _, v in series[name])
        middle = statistics.median(found)
        quarter = statistics.quantiles(found, n=4, method="inclusive") if len(found) > 1 else [middle] * 3
        number, shown = show(middle, unit)
        values[name] = {"value": middle, "number": number, "display": f"{number} {shown}", "low": quarter[0], "high": quarter[2]}
        if errors and name in errors:
            values[name]["errors"] = errors[name]
        if words and name in words:
            values[name]["words"] = round(words[name], 3)
            if words[name] < ENOUGH_WORDS:
                values[name]["incomplete"] = True

    def verdict(a, b):
        """Whether a takes less than b: True, None for a tie, "unclear", and the ratio."""
        mid, low, high = ratio(series[a], series[b])
        if abs(mid - 1) <= least:
            return None, mid
        return ("unclear" if low <= 1 <= high and paired else mid < 1), mid

    fit = sorted((n for n in values if values[n]["value"] is not None and not values[n].get("incomplete")), key=lambda n: values[n]["value"])
    row = {"id": id, "section": section, "label": label, "short": short, "main": main, "better": "lower", "unit": unit, "values": values}
    if len(fit) < 2:
        return {**row, "winner": fit[0] if fit else None, "level": [], "gap": None}
    best, close = fit[0], []
    for other in fit[1:]:
        said, _ = verdict(best, other)
        if said is not True:
            close.append((other, said))
    row["winner"] = best if not close else "unclear" if all(said == "unclear" for _, said in close) else "tie"
    row["level"] = [best, *(n for n, _ in close)] if close else []
    other = next((n for n in fit if n != "bloodparse"), None)
    if "bloodparse" in fit and other:
        said, mid = verdict("bloodparse", other)
        row["gap"] = {"other": other, "text": gap_text(max(mid, 1 / mid)), "leads": said if isinstance(said, bool) else None, "ratio": mid}
    else:
        row["gap"] = None
    return row


def measured_rows(saved, programs):
    made = []
    for column, unit in ((1, "s"), (2, "MiB")):
        # one row's own noise says little about a quiet row, but in all of them together it shows what the machine does
        own = {row: abs(ratio(*([(r[0], r[column]) for r in runs[n]] for n in ("bloodparse_again", "bloodparse")))[0] - 1)
               for row, runs in saved["runs"].items() if "bloodparse_again" in runs}
        usual = statistics.median(own.values())
        saved.setdefault("noise", {})[unit] = {"usual": usual, "most": max(own.values())}
        for row, about in ROWS.items():
            if row not in saved["runs"]:
                continue
            section, label, short, main = about
            series = {n: [(r[0], r[column]) for r in runs] for n, runs in saved["runs"][row].items() if n in programs}
            least = max(LEAST, usual, own.get(row, 0))
            files = 10 if row.endswith("-small") else 1
            if unit == "s" and min(statistics.median(v for _, v in s) for s in series.values()) / files < SHORT_RUN:
                least = max(least, SHORT_LEAST)
            if unit == "MiB":
                section, label, main = "memory", "Peak memory: " + label.replace(", start to finish", ""), row in MEMORY_MAIN
            args = (row if unit == "s" else f"memory-{row}", section, label, short, main, unit)
            kept, errors = saved["words_kept"].get(row), saved["errors"].get(row)
            made.append(make_row(*args, series, saved["cannot"][row], programs, least=least, words=kept, errors=errors))
            if own_reader := saved["runs"][row].get(OPTION):
                # the same row with the option in the place of the default
                apart = make_row(*args, {**series, "bloodparse": [(r[0], r[column]) for r in own_reader]}, saved["cannot"][row], programs, least=least,
                                 words=kept and {**kept, "bloodparse": kept[OPTION]}, errors=errors)
                made[-1]["options"] = {OPTION: {**apart["values"]["bloodparse"], "gap": apart["gap"], "winner": OPTION if apart["winner"] == "bloodparse" else apart["winner"],
                                              "level": [OPTION if n == "bloodparse" else n for n in apart["level"]]}}
    size = {n: [(1, b / 2**20)] for n, b in saved["size_bytes"].items()}
    made.append(make_row("size", "memory", "Program size, without PDFium", "program size", True, "MiB", size, {}, programs, least=0, paired=False))
    return made


def processor_rows(saved, programs):
    """The time that all cores together were busy, for the rows of times."""
    made = []
    for row, (section, label, short, _) in ROWS.items():
        runs = {n: r for n, r in saved["runs"].get(row, {}).items() if len(r[0]) > 3}
        if "bloodparse" not in runs:
            continue
        series = {n: [(r[0], r[3]) for r in found] for n, found in runs.items()}
        noise = abs(ratio(series["bloodparse_again"], series["bloodparse"])[0] - 1) if "bloodparse_again" in series else 0
        # the system counts it in steps that are large for a short run
        files = 10 if row.endswith("-small") else 1
        short_run = min(statistics.median(v for _, v in s) for s in series.values()) / files < SHORT_RUN
        found = make_row(f"cpu-{row}", section, label, short, False, "s", {n: s for n, s in series.items() if n in programs}, saved["cannot"][row], programs,
                         least=max(LEAST, noise, SHORT_LEAST if short_run else 0), words=saved["words_kept"].get(row))
        cores = {n: round(statistics.median(r[3] / r[1] for r in taken), 2) for n, taken in runs.items()}
        for name, value in found["values"].items():
            if value["value"] is not None:
                value["cores"] = cores[name]
        if OPTION in series:
            middle = statistics.median(v for _, v in series[OPTION])
            found["options"] = {OPTION: {"value": middle, "display": " ".join(show(middle, "s")), "cores": cores[OPTION]}}
        made.append(found)
    return made


def build_rows(saved, programs):
    made = []
    for kind, (label, short) in BUILDS.items():
        if kind in saved.get("build_seconds", {}):
            series = {n: list(enumerate(v)) for n, v in saved["build_seconds"][kind].items()}
            made.append(make_row(f"build-{kind.replace('_', '-')}", "build", label, short, True, "s", series,
                                 dict.fromkeys(programs, "only measured for the release from nothing"), programs))
    return made


def score_rows(saved, programs):
    made = []
    for found in saved.get("accuracy", {}).get("rows", []):
        test, _, kind = found["row"].partition("/")
        if found["pages"] < 10:
            continue
        where = "scans" if found["scans"] else "pages with text"
        values = {}
        for name in programs:
            score = found["scores"].get(name)
            values[name] = {"value": None, "why": "doesn't read PDFs"} if score is None else {"value": score * 100, "number": f"{score * 100:.1f}", "display": f"{score * 100:.1f}"}
        for name in ("bloodparse", "liteparse"):
            values[name]["without_ocr"] = found["scores"][f"{name}-no-ocr"] * 100
        others = {n: found["behind_or_ahead"][n] for n in programs if n in found["behind_or_ahead"]}
        ahead = [n for n, (low, high) in others.items() if high < 0]
        near = [n for n, (low, high) in others.items() if low <= 0 <= high]
        best = max(others, key=lambda n: values[n]["value"])
        ours, theirs = values["bloodparse"]["value"], values[best]["value"]
        low, high = others[best]
        made.append({"id": f"{test}-{kind.replace(' ', '-')}{'-scans' if found['scans'] else ''}", "section": "accuracy", "label": f"{SETS[test]}, {KINDS[kind]}, {found['pages']} {where}",
                     "short": f"{KINDS[kind]}{', scans' if found['scans'] and 'scan' not in kind else ''}", "main": not found["scans"] and test == "parsebench", "better": "higher", "unit": "", "max": 100, "values": values,
                     "winner": max(ahead, key=lambda n: values[n]["value"]) if ahead else "tie" if near else "bloodparse", "level": [] if ahead or not near else ["bloodparse", *near],
                     "gap": {"other": best, "text": f"{abs(ours - theirs):.1f} points", "leads": True if low > 0 else False if high < 0 else None, "ratio": ours / theirs if theirs else None}})
    return made


def frontier(saved, programs):
    """For each row of the accuracy test, and again for its pages that were set aside: score and milliseconds a page of every program on the same
    pages, and which programs are both faster and more accurate than bloodparse."""
    if "frontier" not in saved:
        return []
    ms, sample = saved["frontier"]["ms"], saved["frontier"]["ms_with_ocr"]
    # what OCR adds, from the pages that ran with it
    cpu, cpu_sample = saved["frontier"].get("cpu_ms", {}), saved["frontier"].get("cpu_ms_with_ocr", {})
    cpu_slower = {n: sum(cpu_sample[n].values()) / sum(cpu_sample[f"{n}-no-ocr"].values()) for n in ("bloodparse", OPTION, "liteparse") if n in cpu_sample}
    slower = {n: sum(sample[n].values()) / sum(sample[f"{n}-no-ocr"].values()) for n in ("bloodparse", OPTION, "liteparse") if n in sample}
    made = []

    def judged(part, points, own):
        """Which programs are both faster and more accurate than one bloodparse, the default or the one with its own PDF reader."""
        ours, beaten = [p for p in points if p["program"] == own], {}
        better = lambda a, b: a["score"] > b["score"] and a["ms"] < b["ms"]
        for p in points:
            # a program that beats one setting doesn't count if the other setting beats that program
            over = [o for o in ours if better(p, o)] if p["program"] not in ("bloodparse", OPTION) and not any(better(o, p) for o in ours) else []
            if over:
                other = p["program"] if p["program"] not in slower or p["ocr"] else f"{p['program']}-no-ocr"
                ranges = lambda o: part["behind_or_ahead"] if o["ocr"] and own == "bloodparse" else part["against"][own if o["ocr"] else f"{own}-no-ocr"]
                beaten[p["program"]] = {"program": p["program"], "both_settings": len(over) == len(ours), "without_ocr": not over[0]["ocr"], "sure": all(ranges(o)[other][1] < 0 for o in over)}
        return {"beaten_by": list(beaten.values()), "on_frontier": not any(b["both_settings"] for b in beaten.values())}

    for row in saved["accuracy"]["rows"]:
        if row["scans"] or row["pages"] < 10:
            continue
        test, _, kind = row["row"].partition("/")
        for which, part, files in (("all", row, row["files"]), ("set aside", row.get("set_aside"), [f for f in row["files"] if set_aside(f)])):
            if not part or part["pages"] < 10:
                continue
            points = []
            for name, score in part["scores"].items():
                program = name.removesuffix("-no-ocr")
                ocr = program in slower and name == program
                # the better time, if a program was measured in two builds
                builds = [n for n in (f"{program}-no-ocr" if program in slower else program, f"{program}-source") if n in ms]
                mean = lambda of: statistics.mean(of[f] for f in files if f in of)  # without the pages that the program didn't end on
                fastest = min(builds, key=lambda n: mean(ms[n]))
                time = mean(ms[fastest]) * (slower[program] if ocr else 1)
                number, unit = show(time / 1000, "s")
                points.append({"program": program, "ocr": ocr, "score": round(score * 100, 1), "ms": time, "display": f"{number} {unit}", "sampled": ocr})
                if fastest in cpu:
                    points[-1]["cpu_ms"] = mean(cpu[fastest]) * (cpu_slower[program] if ocr else 1)
            made.append({"id": f"{test}-{kind.replace(' ', '-')}{'' if which == 'all' else '-set-aside'}", "set": SETS[test], "what": KINDS[kind], "which": which, "pages": part["pages"],
                         "points": [p for p in points if p["program"] != OPTION], **judged(part, points, "bloodparse")})
            made[-1]["leads"] = {n.removesuffix("-no-ocr"): True if low > 0 else False if high < 0 else None for n, (low, high) in part["against"]["bloodparse-no-ocr"].items()
                                 if n.removesuffix("-no-ocr") not in ("bloodparse", OPTION) and (n.endswith("-no-ocr") or n not in slower)}
            if OPTION in slower:
                made[-1]["options"] = {OPTION: {"points": [p for p in points if p["program"] == OPTION], **judged(part, points, OPTION)}}
    return made


SEVERAL_CORES = 1.2  # busy cores on average, from which the tables say that a program uses several


def processor_table(found, programs):
    if not found["rows"]:
        return []
    shown = [p for p in programs if any(r["values"][p]["value"] is not None for r in found["rows"])]
    out = ["", "### Processor time", found["note"], "", "| " + " | ".join(["Test", *(programs[p]["name"] for p in shown), "Least"]) + " |", "| :--- |" + " ---: |" * len(shown) + " :--- |"]
    for r in found["rows"]:
        cell = lambda v: "–" if v["value"] is None else v["display"] + ("\\*" if v.get("incomplete") else "") + (f" ({v['cores']:.1f} cores)" if v["cores"] >= SEVERAL_CORES else "")
        best = ("Tie: " if r["winner"] == "tie" else "Unclear: ") + ", ".join(programs[p]["name"] for p in r["level"]) if r["winner"] in ("tie", "unclear") else programs[r["winner"]]["name"]
        out.append(f"| {r['label']} | " + " | ".join(cell(r["values"][p]) for p in shown) + f" | {best} |")
    if any(v.get("incomplete") for r in found["rows"] for v in r["values"].values()):
        out += ["", "\\* It gives under 80% of the words, so its result says little and can't win."]
    return out


def beaten_text(beaten, programs):
    return "; ".join(programs[b["program"]]["name"] + ("" if b["both_settings"] else " (than without OCR)" if b["without_ocr"] else " (than with OCR)") + ("" if b["sure"] else ", but the score may be chance")
                     for b in beaten) or "none"


def auto_tables(results, programs, about):
    """The rows with bloodparse's own PDF reader, which stay out of the other tables."""
    rows = [r for r in results["rows"] if OPTION in r.get("options", {})]
    if not rows:
        return []
    said = ("### bloodparse with its own PDF reader, an experiment", "With `--pdf-reader auto`, bloodparse reads PDFs without PDFium where it can. This is an option, new and not the default, so it is in none of the other tables. ") \
        if OTHER_READER == "auto" else \
        ("### bloodparse with PDFium for all PDFs", "By default bloodparse reads PDFs with a reader of its own, and with PDFium what that one can't read. With `--pdf-reader pdfium` it uses PDFium for all. This is an option, so it is in none of the other tables. ")
    out = ["", said[0], said[1] +
           "The last column has the best other program, and how it stands to bloodparse with the option.", "",
           f"| Test | bloodparse, default | bloodparse, `--pdf-reader {OTHER_READER}` | Best other program |", "| :--- | ---: | ---: | :--- |"]
    for r in rows:
        own = r["options"][OPTION]
        gap, best = own["gap"], "–"
        if gap:
            much, little = ("more memory", "less memory") if r["unit"] == "MiB" else ("slower", "faster")
            said = f"{gap['text']} {much if gap['leads'] else little}" if gap["leads"] is not None else "level or unclear"
            best = f"{programs[gap['other']]['name']}, {r['values'][gap['other']]['display']}, {said}"
        out.append(f"| {r['label']} | {r['values']['bloodparse']['display']} | {own['display']} | {best} |")
    found = [r for r in results["frontier"] if OPTION in r.get("options", {})]
    if found:
        out += ["", "Speed against accuracy, with the programs that are both faster and more accurate:", "",
                f"| Test | Default, no OCR | `{OTHER_READER}`, no OCR | `{OTHER_READER}`, OCR | Than the default | Than `{OTHER_READER}` |", "| :--- | ---: | ---: | ---: | :--- | :--- |"]
        for r in found:
            own, main = ({p["ocr"]: f"{p['score']:.1f}, {p['display']}" for p in points if p["program"] == name}
                         for name, points in ((OPTION, r["options"][OPTION]["points"]), ("bloodparse", r["points"])))
            out.append(f"| {r['set']}, {r['what']}{'' if r['which'] == 'all' else ', set aside'} | {main[False]} | {own[False]} | {own[True]} | {beaten_text(r['beaten_by'], programs)} | "
                       f"{beaten_text(r['options'][OPTION]['beaten_by'], programs)} |")
        out += ["", f"Another program is both faster and more accurate, with OCR and without, in {sum(not r['on_frontier'] for r in found)} of these {len(found)} rows for the default "
                f"and in {sum(not r['options'][OPTION]['on_frontier'] for r in found)} for `{OTHER_READER}`."]
    checked = [("of the files timed here and the 510 contracts of CUAD, to text, JSON and Markdown", about.get("auto_same"))]
    checked += [(f"of the pages of the accuracy test {ocr}, to Markdown", part) for ocr, part in about.get("accuracy", {}).get("auto_same", {}).items()]
    out += ["", "Is its output the same as the default's?", ""]
    for what, part in checked:
        if part:
            other = f" The others: {', '.join(part['different'][:10])}{' and more' if len(part['different']) > 10 else ''}." if part["different"] else ""
            out.append(f"- {part['same']:,} of {part['compared']:,} outputs {what} are the same, byte for byte.{other}")
    return out


def frontier_table(found, programs, endless):
    kinds = [("bloodparse", False), ("bloodparse", True), ("liteparse", False), ("liteparse", True), *((p, False) for p in programs if any(q["program"] == p for q in found[0]["points"]) and p not in ("bloodparse", "liteparse"))]
    head = [programs[p]["name"] + (", OCR" if o else ", no OCR" if p in ("bloodparse", "liteparse") else "") for p, o in kinds]
    out = ["", "### Speed against accuracy, on the same pages",
           "Score, and time a page to Markdown, start to finish. The last column names the programs that are both faster and more accurate than bloodparse. "
           "Set aside are the pages that weren't looked at when bloodparse's own rules were made, so they are the fairer test. pdfblood ran both as its release and as a plain build of its source, and each row has its better time. Times with OCR come from 120 of the pages."
           + (" Pages that a program didn't end on within a minute score 0, and its time leaves them out, so it is better than what a user sees." if endless else ""), "",
           "| Test | Pages | " + " | ".join(head) + " | Faster and more accurate |", "| :--- | ---: |" + " ---: |" * len(head) + " :--- |"]
    for row in found:
        at = {(p["program"], p["ocr"]): p for p in row["points"]}
        out.append(f"| {row['set']}, {row['what']}{'' if row['which'] == 'all' else ', set aside'} | {row['pages']} | " + " | ".join(f"{at[k]['score']:.1f}, {at[k]['display']}" for k in kinds)
                   + f" | {beaten_text(row['beaten_by'], programs)} |")
    lost = [r for r in found if not r["on_frontier"]]
    return out + ["", f"In {len(lost)} of these {len(found)} rows another program is both faster and more accurate than bloodparse, with OCR and without." if lost else
                  "In none of these rows is another program both faster and more accurate than both settings of bloodparse."]


def same_line(same):
    """What the notes say about where bloodparse gives what LiteParse gives."""
    total = lambda start: [f for f in same if f["id"].startswith(start)]
    lines = []
    for start, what in (("timed", "Of the {n} outputs compared for the files timed here"), ("cuad", "On the 510 contracts of CUAD, 9,348 pages")):
        parts = total(start)
        if not parts:
            continue
        if start == "timed":
            lines.append(f"- {what.format(n=sum(p['compared'] for p in parts))}, {sum(p['same'] for p in parts)} equal LiteParse's, byte for byte.")
            for part in parts:
                for d in part["different"]:
                    lines.append(f"  - `{d['what']}` to {part['id'].split('-')[1]}: {d['lines_the_same']:.0%} of LiteParse's lines and {d['words_in_both']:.1%} of its words are the same.")
        else:
            lines.append(f"- {what}: " + ", ".join(f"{p['same']} are equal in {p['id'].split('-')[1]}" for p in parts) + ".")
    for why in dict.fromkeys(why for p in same for why in p["why"]):
        lines.append(f"- Why they differ: {why}")
    lines.append(f"- {OFFICE_DIFFERS}")
    return lines


def page(results, noise, same, about, apart):
    """The tables of BENCHMARKS.md, or of a file apart."""
    programs, out = {p["id"]: p for p in results["programs"]}, []
    m = results["machine"]
    busy = {(r["id"].removeprefix("cpu-"), p): v["cores"] for r in results["processor_time"]["rows"] for p, v in r["values"].items() if v.get("cores", 0) >= SEVERAL_CORES}
    out += [f"{results['conditions']}. {'' if results['final'] else '**A draft, not the numbers to publish.** '}{about['rounds']} rounds, and a quarter as many for real scans and with LibreOffice. "
            f"In time bloodparse differed from itself by {noise['s']['usual']:.1%} in the usual row and {noise['s']['most']:.1%} in the worst, in memory by {noise['MiB']['usual']:.1%} and {noise['MiB']['most']:.1%}. "
            f"Rust {m['rust']}" + (f", LibreOffice {m['libreoffice']}." if m.get("libreoffice") else "."), "",
            "| Program | Version | Commit | Written in | Reads |", "| :--- | :--- | :--- | :--- | :--- |"]
    out += [f"| [{p['name']}]({p['url']}) | {p['version']} | {p['commit'][:7]} | {p['language']} | {', '.join(p['reads'])} |" for p in results["programs"]]
    out += ["", NEWER_BLOODLING]
    for section in results["sections"]:
        found = [r for r in results["rows"] if r["section"] == section["id"]]
        if not found:
            continue
        shown = [p for p in programs if any(r["values"][p]["value"] is not None for r in found)]
        out += ["", f"### {section['title']}", section["note"], "",
                "| " + " | ".join(["Test", *(programs[p]["name"] for p in shown), "Best"]) + " |", "| :--- |" + " ---: |" * len(shown) + " :--- |"]
        for r in found:
            cells = []
            for p in shown:
                v = r["values"][p]
                cells.append("–" if v["value"] is None else v["display"] + ("\\*" if v.get("incomplete") else "") + ("†" if (r["id"], p) in busy else ""))
            if r["winner"] in ("tie", "unclear"):
                best = ("Tie: " if r["winner"] == "tie" else "Unclear: ") + ", ".join(programs[p]["name"] for p in r["level"])
            else:
                best = programs[r["winner"]]["name"] if r["winner"] else "–"
                gap = r["gap"]
                if gap and r["winner"] == "bloodparse":
                    best = f"🩸 bloodparse, by {gap['text']}"
                elif gap and gap["leads"] is False and gap["other"] == r["winner"]:
                    best += f", by {gap['text']} over bloodparse"
            out.append(f"| {r['label']} | " + " | ".join(cells) + f" | {best} |")
        for r in found:
            for p in shown:
                if (n := r["values"][p].get("errors")) and section["id"] != "memory":
                    out += ["", f"{programs[p]['name']} ended with an error in \"{r['label']}\", for {n} of the runs it takes, but gave text."]
        if section["id"] == "accuracy" and (failed := {programs[p]["name"]: n for p, n in about["accuracy"]["failures"].items() if n and p in programs}):
            out += ["", "Pages that a program ended on with an error count as 0: " + ", ".join(f"{n} for {name}" for name, n in failed.items()) + ". Scans are among them."]
            if endless := about["accuracy"].get("endless"):
                out[-1] += " Of these, " + ", ".join(f"{len(files)} for {programs[p]['name']}" for p, files in endless.items() if p in programs) + " hadn't ended after a minute and were stopped."
        if any((r["id"], p) in busy for r in found for p in shown):
            out += ["", f"† It kept more than one of the {m['cores']} cores busy, which a program that uses one can't do. 'Processor time' below has what all cores did together."]
        if any(v.get("incomplete") for r in found for v in r["values"].values()):
            out += ["", "\\* It gives under 80% of the words, so its result says little and can't win."]
    out += processor_table(results["processor_time"], programs)
    if results["frontier"]:
        out += frontier_table(results["frontier"], programs, about["accuracy"].get("endless"))
    out += auto_tables(results, programs, about)
    out += ["", "### How each was built", *(f"- {p['name']}: {p['built']}" for p in results["programs"])]
    out += ["", "### Is the work the same?", *same_line(same)]
    if apart:
        apart.write_text("\n".join(out) + "\n")
        return
    path = ROOT / "BENCHMARKS.md"
    start, end = "<!-- table: written by scripts/benchmark_results.py -->", "<!-- end of table -->"
    before, rest = re.split(re.escape(start), path.read_text(), maxsplit=1)
    path.write_text(before + start + "\n" + "\n".join(out) + "\n" + end + rest.split(end, 1)[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--measurements", type=pathlib.Path, default=ROOT / "benchmarks/measurements.json")
    parser.add_argument("--results", type=pathlib.Path, default=ROOT / "benchmarks/results.json")
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--no-page", action="store_true")
    args = parser.parse_args()
    saved = json.loads(args.measurements.read_text())
    if args.final and (saved["trial"] or any(k not in saved for k in ("same", "runs", "build_seconds", "accuracy", "frontier"))):
        sys.exit("not final: it was a trial, or a part is missing")
    m = saved["machine"]
    programs = [
        {"id": "bloodparse", "name": "bloodparse", "version": "0.1.0", "commit": saved["bloodparse_commit"], "url": "https://github.com/doug-andrade/bloodparse",
         "language": f"Blood {m['blood']}", "reads": ["PDF", "Office", "pictures", "scans"]},
        {"id": "liteparse", "name": "LiteParse", "version": "2.26.0", "commit": saved["liteparse_commit"], "url": "https://github.com/run-llama/liteparse",
         "language": f"Rust {m['rust']}", "reads": ["PDF", "Office with LibreOffice", "pictures", "scans"]},
        *({"id": k, "name": o["name"], "version": o["version"], "commit": o["commit"], "url": o["repo"], "language": f"Blood {o['blood']}",
           "reads": {"bloodling": ["Office", "web pages", "mail"], "markitdown": ["PDF", "Office", "web pages", "mail"], "blooddoc": ["PDF", "Office", "EPUB", "web pages"]}.get(k, ["PDF"])} for k, o in OTHERS.items())]
    ids = [p["id"] for p in programs]
    for p in programs:
        p["built"] = saved["built"][p["id"]]
    if {k: o["commit"] for k, o in OTHERS.items()} != saved["others"]:
        sys.exit("measured with other versions than scripts/benchmark.py names now")
    made = [*measured_rows(saved, ids), *build_rows(saved, ids), *score_rows(saved, ids)]
    searchable = next((r for r in made if r["id"] == "scan-searchable"), None)
    ours_takes_ocr = searchable and searchable["values"]["bloodparse"]["value"] > searchable["values"]["liteparse"]["value"] / 3
    scans = "bloodparse and LiteParse read the page again." if ours_takes_ocr else "LiteParse reads the page again and bloodparse keeps the old text where it is good."
    titles = {"speed": "Speed on PDFs", "scans": "Speed on scans", "office": "Speed on Office files", "memory": "Memory and size", "build": "Build time", "accuracy": "Accuracy"}
    results = {
        "final": args.final, "date": saved["date"], "machine": m, "bloodparse_commit": saved["bloodparse_commit"], "blood": m["blood"],
        "conditions": f"{m['cpu']}, {m['cores']} cores, {m['system']}, {saved['date']}. bloodparse at {saved['bloodparse_commit'][:7]}, Blood {m['blood']}. OCR off but for the scans and the accuracy",
        "programs": programs, "sections": [{"id": k, "title": titles[k], "note": (NO_OFFICE_NOTE if k == "office" and not m.get("libreoffice") else NOTES[k]).replace("{scans}", scans).replace("{readers}", READERS[DEFAULT])} for k in titles],
        "rows": made, "processor_time": {"note": CPU_NOTE.replace("{cores}", str(m["cores"])), "rows": processor_rows(saved, ids)}, "frontier": frontier(saved, ids), "auto_same_output": {"files": saved.get("auto_same"), "accuracy": saved.get("accuracy", {}).get("auto_same")}, "same_output": [{k: v for k, v in part.items() if k != "different"} for part in saved.get("same", [])]}
    args.results.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    if not args.no_page:
        page(results, saved["noise"], saved.get("same", []), saved, None if args.results.resolve() == ROOT / "benchmarks/results.json" else args.results.with_suffix(".md"))
    for r in made:
        gap = r["gap"]
        print(f"{r['id']:34} {r['winner'] or '-':14} " + (f"bloodparse {'ahead' if gap['leads'] else 'behind' if gap['leads'] is False else 'level'} {gap['text']} ({gap['other']})" if gap else ""))


if __name__ == "__main__":
    main()
