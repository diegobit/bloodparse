#!/usr/bin/env python3
"""Measure bloodparse against LiteParse on this machine and write the table in BENCHMARKS.md.

    scripts/benchmark.py                 everything (about 45 minutes)
    scripts/benchmark.py --only runs     speed, memory and size; keeps the saved build times
    scripts/benchmark.py --only builds   build times; keeps the rest
    scripts/benchmark.py --render        only write BENCHMARKS.md again from the saved results

Needs cargo, git and scripts/setup.sh run before. It fetches LiteParse and the PDFs once, into --work.
Method, after https://github.com/anomalyco/blood-benchmarks: both programs are built for the same CPU and use the same
PDFium, output must be equal byte for byte before anything is timed, runs of the programs alternate and the order turns
round every time, and a row has a winner only if the interval of the paired ratio (see `ratio`) leaves out 1 and the gap
is over 2%, and more than bloodparse differed from itself. BENCHMARKS.md says how to read the table."""
import argparse, datetime, hashlib, json, math, os, pathlib, platform, random, re, shutil, statistics, struct, subprocess, sys, time,\
    urllib.request, zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LITEPARSE = "4ba3c654a1177ed95095e466ad752c1296e0540b"
# Papers from arXiv, with the version, so that they stay the same
PAPERS = {
    "1207.7214v2": "e038215492b06a5f79bab24098c0004c75b0588f99724d8ea2345a6ece0bd53b",
    "1412.6980v9": "eab9c73ae2ceda884b94830bda99312254bac4806f6c9f045cbab90721ecda31",
    "1512.03385v1": "1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a",
    "1706.03762v7": "bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697",
    "1810.04805v2": "5692a5514787a8c6727b4ff3b726a3385798bc68e12138d1d4af83947e2acf6e",
    "2005.14165v4": "97fd272f1fdfc18677462d0292f5fbf26ca86b4d1b485c2dba03269b643a0e83",
    "2203.02155v1": "c1984bb50a5b90fddb895fdc3a0f72e5bc977148c9f63ef6040cbe7a3e1f0d98",
    "2303.08774v6": "c33a66dadca2388d7b172d6293b00dc32b71110c6f38fafe0d41112e61be7774",
    "2307.09288v2": "1df284ce95f783002074bfe8f21d47c646b396ceb1736ea3ec0ea212fc070d91",
    "math/0211159v1": "945e278613c45ea1ab617b28c3095783d0e68958dc0546dfcfa9b42b9674fbe1",
}
PAGES = 576  # of Apple's 10-K (121) and the papers (455)
SCANNED = range(21, 27)  # the pages of the 10-K that the made-up scan shows
TESSDATA = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec/"
LANGUAGES = {"eng.traineddata": "8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba",
             "tur.traineddata": "e0c3338dc17503dc7d335a507c9ae01b2b46cfd07561171e1e1ac55d85e8e438"}
FORMATS = ("text", "json", "markdown")
LIB = str(ROOT / "vendor/lib")
TESSERACT = {}  # where LiteParse's build keeps Tesseract, once --work is known
X86 = platform.machine() in ("x86_64", "AMD64")
CPU = {"BLOOD_CPU": "x86-64-v3", "RUSTFLAGS": "-C target-cpu=x86-64-v3"} if X86 else {}
# The same constant of the layout code, in both programs, is changed for the incremental builds
EDIT = re.compile(r"(const FLOWING_SPACE_ADV_RATIO: f32 = )[0-9.]+")


def sh(cmd, cwd=None, env=None):
    done = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if done.returncode:
        sys.exit(f"failed: {' '.join(map(str, cmd))}\n{done.stdout[-3000:]}")
    return done.stdout.strip()


def say(text):
    print(text, file=sys.stderr, flush=True)


def clean_env(**extra):
    drop = ("BLOOD_", "CARGO_BUILD", "CARGO_PROFILE", "CARGO_TARGET", "RUSTFLAGS", "RUSTC_WRAPPER", "LITEPARSE_")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    return {**env, "LD_LIBRARY_PATH": LIB, "DYLD_LIBRARY_PATH": LIB, "PDFIUM_LIB_PATH": LIB,
            "PDFIUM_INCLUDE_PATH": str(ROOT / "vendor/include"), **TESSERACT, **extra}


# Input

def fetch(work):
    lite, pdfs = work / "liteparse", work / "pdfs"
    if not (lite / "Cargo.toml").exists():
        say("fetching LiteParse")
        sh(["git", "init", "-q", lite])
        sh(["git", "fetch", "-q", "--depth", "1", "https://github.com/run-llama/liteparse", LITEPARSE], lite)
        sh(["git", "checkout", "-q", "FETCH_HEAD"], lite)
    if sh(["git", "rev-parse", "HEAD"], lite) != LITEPARSE:
        sys.exit(f"{lite} is not LiteParse at {LITEPARSE}")
    sh(["cargo", "fetch"], lite)  # not --locked: at this commit, Cargo.lock has older versions of LiteParse's own crates
    # LiteParse's build would download these from github.com, which some cloud machines block
    data = work / "tesseract-rs/tessdata"
    data.mkdir(parents=True, exist_ok=True)
    for name, want in LANGUAGES.items():
        if not (data / name).exists():
            (data / name).write_bytes(urllib.request.urlopen(TESSDATA + name).read())
        if hashlib.sha256((data / name).read_bytes()).hexdigest() != want:
            (data / name).unlink()
            sys.exit(f"{name} is not the file scripts/setup.sh uses")
    pdfs.mkdir(parents=True, exist_ok=True)
    shutil.copy(lite / "demo/docs/apple-10k-2024.pdf", pdfs)
    for paper, want in PAPERS.items():
        path = pdfs / (paper.replace("/", "_") + ".pdf")
        if not path.exists():
            say(f"fetching arXiv {paper}")
            path.write_bytes(urllib.request.urlopen(f"https://arxiv.org/pdf/{paper}").read())
            time.sleep(3)
        if hashlib.sha256(path.read_bytes()).hexdigest() != want:
            path.unlink()
            sys.exit(f"arXiv {paper} is not the file this benchmark was made with")
    big = work / "big.pdf"
    if not big.exists():
        noise, side = random.Random(1), 816
        big.write_bytes(picture_pdf(((side, side, 3, noise.randbytes(side * side * 3)) for _ in range(32)), 32, (72, 300, 400, 400), True))


def make_scan(work, program):
    """A PDF with pictures of pages of the 10-K and no text."""
    scan, shots = work / "scan.pdf", work / "shots"
    if scan.exists():
        return
    say("making a scan")
    apple, pages = work / "pdfs/apple-10k-2024.pdf", f"{SCANNED[0]}-{SCANNED[-1]}"
    sh([program, "screenshot", apple, "--output-dir", shots, "--quiet", "--dpi", "150", "--target-pages", pages], env=clean_env())
    pictures = [grey(shots / f"page_{n}.png") for n in SCANNED]
    scan.write_bytes(picture_pdf(pictures, len(pictures), (0, 0, 612, 792), False))


def grey(path):
    """Width, height, 1 and the pixels of a PNG with 4 bytes a pixel, in grey."""
    data, at, packed = path.read_bytes(), 8, b""
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        if kind == b"IHDR":
            width, height, depth, colour = struct.unpack(">IIBB", body[:10])
            assert (depth, colour) == (8, 6), path
        elif kind == b"IDAT":
            packed += body
        at += size + 12
    raw, stride, above, out = zlib.decompress(packed), width * 4, bytes(width * 4), bytearray()
    for y in range(height):
        how, row = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride) if how else ():
            a, b, c = row[x - 4] if x > 3 else 0, above[x], above[x - 4] if x > 3 else 0
            if how == 4:
                p = a + b - c
                a = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            row[x] = (row[x] + (a, b, (a + b) // 2, a)[how - 1]) & 255
        above = row
        out += bytes((r * 299 + g * 587 + b * 114) // 1000 for r, g, b in zip(row[::4], row[1::4], row[2::4]))
    return width, height, 1, bytes(out)


def picture_pdf(pictures, pages, box, text):
    """A PDF with a picture on each page, in `box` (left, bottom, width, height), and maybe a line of text."""
    out, offsets = bytearray(b"%PDF-1.4\n"), []

    def add(body):
        offsets.append(len(out))
        out.extend(b"%d 0 obj\n" % len(offsets) + body + b"\nendobj\n")

    add(b"<</Type/Catalog/Pages 2 0 R>>")
    add(b"<</Type/Pages/Count %d/Kids[%s]>>" % (pages, b" ".join(b"%d 0 R" % (4 + 3 * i) for i in range(pages))))
    add(b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>")
    for i, (wide, high, channels, pixels) in enumerate(pictures):
        n = 4 + 3 * i
        draw = b"BT /F 12 Tf 72 740 Td (Picture %d of %d) Tj ET " % (i + 1, pages) if text else b""
        draw += b"q %d 0 0 %d %d %d cm /I Do Q" % (box[2], box[3], box[0], box[1])
        add(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents %d 0 R"
            b"/Resources<</Font<</F 3 0 R>>/XObject<</I %d 0 R>>>>>>" % (n + 1, n + 2))
        add(b"<</Length %d>>stream\n%s\nendstream" % (len(draw), draw))
        colour = b"Gray" if channels == 1 else b"RGB"
        add(b"<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/Device%s/BitsPerComponent 8/Length %d>>stream\n"
            % (wide, high, colour, len(pixels)) + pixels + b"\nendstream")
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(offsets) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(offsets) + 1, start)
    return bytes(out)


# Builds

def rust_build(lite, target, release, cpu=True):
    env = clean_env(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true", **(CPU if cpu else {}))
    sh(["cargo", "build", "-p", "liteparse", "--no-default-features", "--features", "tesseract",
        *(["--release"] if release else [])], lite, env)
    return target / ("release" if release else "debug") / "lit"


def blood_build(source, cache, out, release):
    env = clean_env(BLOOD_CACHE_DIR=str(cache), **CPU)
    if not cache.exists():
        sh(["blood", "pkg", "fetch"], source, env)
    sh(["blood", "build", "--release" if release else "--dev", "-o", out], source, env)
    return out


def binaries(work):
    say("building the release programs")
    found = {"liteparse": rust_build(work / "liteparse", work / "target-cpu", True),
             "liteparse_default": rust_build(work / "liteparse", work / "target", True, cpu=False),
             "bloodparse": blood_build(ROOT, work / "cache", work / "bp", True)}
    sizes = {}
    for name, path in found.items():
        shutil.copy(path, work / "stripped")
        sh(["strip", work / "stripped"])
        sizes[name] = (work / "stripped").stat().st_size
    return found, sizes


def edit(path, step):
    text, count = EDIT.subn(rf"\g<1>0.30{step:02}", path.read_text())
    if count != 1:
        sys.exit(f"{path}: the constant for incremental builds is gone")
    path.write_text(text)


def build_times(work, runs, edits):
    """Seconds of fresh and incremental builds, on copies of the source, with packages downloaded and Tesseract built."""
    times = {}
    stage = work / "stage"
    shutil.rmtree(stage, ignore_errors=True)
    sh(["git", "clone", "-q", work / "liteparse", stage / "liteparse"])
    ours = stage / "bloodparse"
    ours.mkdir(parents=True)
    for name in sh(["git", "ls-files", "*.blood", "*.c", "package.lock"], ROOT).splitlines():
        (ours / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, ours / name)
    for name in ("lib", "include", "tesseract", "resvg"):
        shutil.copytree(ROOT / "vendor" / name, ours / "vendor" / name)
    sh(["blood", "pkg", "fetch"], ours, clean_env(BLOOD_CACHE_DIR=str(stage / "packages")))
    rust_file, blood_file = stage / "liteparse/crates/liteparse/src/projection.rs", ours / "src/layout/grid.blood"
    for release in (False, True):
        kind = "release" if release else "dev"
        built = {
            "liteparse": lambda: rust_build(stage / "liteparse", stage / "target", release),
            "bloodparse": lambda: blood_build(ours, stage / "cache", stage / "bp", release),
        }

        def timed(row, name):
            start = time.perf_counter()
            path = built[name]()
            times.setdefault(row, {}).setdefault(name, []).append(time.perf_counter() - start)
            return hashlib.sha256(path.read_bytes()).digest()

        for run in range(runs):
            for name in sorted(built, reverse=run % 2 == 1):
                shutil.rmtree(stage / ("target" if name == "liteparse" else "cache"), ignore_errors=True)
                if name == "bloodparse":
                    shutil.copytree(stage / "packages", stage / "cache")
                timed(f"fresh_{kind}", name)
                say(f"fresh {kind} build, {name}: {times[f'fresh_{kind}'][name][-1]:.1f} s")
        before = {}
        for step in range(edits + 1):  # the first is left out: it warms up the caches for incremental builds
            edit(rust_file, step + 1)
            edit(blood_file, step + 1)
            for name in sorted(built, reverse=step % 2 == 1):
                digest = timed(f"incremental_{kind}", name)
                if digest == before.get(name):
                    sys.exit(f"{name}: the edit did not change the program")
                before[name] = digest
        for name in built:
            del times[f"incremental_{kind}"][name][0]
            say(f"incremental {kind} build, {name}: {statistics.median(times[f'incremental_{kind}'][name]):.2f} s")
    shutil.rmtree(stage)
    return times


# Runs

def commands(work):
    apple, out = work / "pdfs/apple-10k-2024.pdf", work / "out"
    parse = ["--no-ocr", "--quiet", "--format"]
    return {
        **{name: ["parse", apple, *parse, name] for name in FORMATS},
        "batch": ["batch-parse", work / "pdfs", out, *parse, "markdown"],
        "render": ["screenshot", apple, "--output-dir", out, "--quiet", "--target-pages", "1-20"],
        "small": ["parse", ROOT / "fixtures/pdf/sample.pdf", *parse, "text"],
        "big": ["parse", work / "big.pdf", *parse, "text"],
        "ocr": ["parse", work / "scan.pdf", "--quiet", "--tessdata-path", ROOT / "vendor/tessdata", "--format", "text"],
    }


# Starts the programs. The peak memory the system reports for a program is at least that of the process that started it,
# so this one is kept small (about 9 MiB). It prints the exit code, seconds and peak memory of each run.
STARTER = """
import os, sys, time
quiet = [(os.POSIX_SPAWN_OPEN, n, "/dev/null", os.O_RDWR, 0) for n in (0, 1, 2)]
for line in sys.stdin:
    args = line.rstrip("\\n").split("\\t")
    start = time.perf_counter()
    pid = os.posix_spawn(args[0], args, os.environ, file_actions=quiet)
    _, status, usage = os.wait4(pid, 0)
    seconds = time.perf_counter() - start
    print(status, seconds, usage.ru_maxrss, flush=True)
"""


class Starter:
    def __init__(self):
        self.child = subprocess.Popen([sys.executable, "-I", "-S", "-c", STARTER], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, env=clean_env(), text=True)

    def run(self, program, args, out):
        """Seconds and peak memory in MiB."""
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        self.child.stdin.write("\t".join(map(str, [program, *args])) + "\n")
        self.child.stdin.flush()
        status, seconds, peak = self.child.stdout.readline().split()
        if status != "0":
            sys.exit(f"{program} {args}: wait status {status}")
        return float(seconds), int(peak) / (1024 if sys.platform == "linux" else 1024 * 1024)


def outputs(program, args, out):
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    done = subprocess.run([program, *args], capture_output=True, env=clean_env())
    if done.returncode:
        sys.exit(f"{program} {args}: exit {done.returncode}\n{done.stderr.decode(errors='replace')[-500:]}")
    return {"stdout": done.stdout, **{str(p.relative_to(out)): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}}


def check_same(work, programs):
    """The outputs of every program are equal for every input. Returns how many were compared."""
    everything = list(commands(work).values())
    everything += [["parse", pdf, "--no-ocr", "--quiet", "--format", f] for pdf in sorted((work / "pdfs").glob("*.pdf")) for f in FORMATS]
    for args in everything:
        want = outputs(programs["liteparse"], args, work / "out")
        if not any(want.values()):
            sys.exit(f"no output: {args}")
        for name in ("liteparse_default", "bloodparse"):
            if outputs(programs[name], args, work / "out") != want:
                sys.exit(f"{name} differs from LiteParse, so nothing was timed: {' '.join(map(str, args))}")
    return len(everything)


def run_times(work, programs, runs):
    seconds, memory, starter = {}, {}, Starter()
    order = [*programs, "bloodparse_again"]  # the same program twice shows how much is noise
    for step in range(runs + 1):  # the first round is a warm-up
        for row, args in commands(work).items():
            if row == "ocr" and step % 4:  # slow, so in a quarter of the rounds, without the two extra programs
                continue
            names = ["liteparse", "bloodparse"] if row == "ocr" else order
            for name in names if (step // 4 if row == "ocr" else step) % 2 else names[::-1]:
                s, mib = starter.run(programs[name.removesuffix("_again")], args, work / "out")
                if step:
                    seconds.setdefault(row, {}).setdefault(name, []).append(s)
                    memory.setdefault(row, {}).setdefault(name, []).append(mib)
        say(f"round {step} of {runs}")
    return seconds, memory


# The table

def ratio(ours, theirs):
    """How many times theirs ours is: the median of the paired ratios, and the interval around it.

    The interval goes from one of the sorted ratios to the one as far from the other end. It is the narrowest such that
    holds the true median in at least 95% of cases, or all of them if there are too few: see `coverage`."""
    pairs = sorted(a / b for a, b in zip(ours, theirs))
    skip = max((k for k in range(len(pairs) // 2) if coverage(len(pairs), k) >= 0.95), default=0)
    return statistics.median(pairs), pairs[skip], pairs[-1 - skip]


def coverage(count, skip=0):
    """How often the median lies between the sorted values, without `skip` of them at each end."""
    return 1 - 2 * sum(math.comb(count, k) for k in range(skip + 1)) / 2**count


def winner(ours, theirs, least):
    """The percentage says how much more the loser took."""
    mid, low, high = ratio(ours, theirs) if isinstance(ours, list) else [ours / theirs] * 3
    if abs(mid - 1) <= least:
        return "Tie"
    if low <= 1 <= high:
        return "Unclear"
    name, times = ("🩸 bloodparse", 1 / mid) if mid < 1 else ("🦀 LiteParse", mid)
    return f"{name} {times:.1f}×" if times >= 1.5 else f"{name} +{(times - 1) * 100:.0f}%"


def noise(rows):
    """The most that bloodparse differed from itself in any of the rows."""
    return max(abs(ratio(v["bloodparse_again"], v["bloodparse"])[0] - 1) for v in rows.values() if "bloodparse_again" in v)


def table(saved):
    seconds, memory, builds = saved["seconds"], saved["memory_mib"], saved["build_seconds"]
    lines = ["| Benchmark | bloodparse | LiteParse | Winner |", "| :--- | ---: | ---: | :--- |"]

    def row(label, values, show, least=0.02):
        ours, theirs = values["bloodparse"], values["liteparse"]
        mid = lambda v: statistics.median(v) if isinstance(v, list) else v
        lines.append(f"| {label} | {show(mid(ours))} | {show(mid(theirs))} | {winner(ours, theirs, least)} |")

    def timed(label, name, show):
        row(label, seconds[name], show, max(0.02, noise(seconds)))

    def peak(label, name):
        row(f"Peak RAM, {label}", memory[name], mib, max(0.02, noise(memory)))

    ms = lambda s: f"{s * 1000:.0f} ms" if s >= 0.02 else f"{s * 1000:.1f} ms"
    mib = lambda m: f"{m:.1f} MiB"
    lines.append("| **Parsing speed** | | | |")
    for name, title in zip(FORMATS, ("text", "JSON", "Markdown")):
        timed(f"Apple 10-K, 121 pages, to {title}", name, ms)
    timed(f"11 documents to Markdown, {PAGES} pages, in one run", "batch", lambda s: f"{PAGES / s:.0f} pages/s")
    timed("One-page PDF, start to finish", "small", ms)
    timed("64 MB PDF full of pictures, to text", "big", ms)
    timed("20 pages to PNG pictures", "render", ms)
    timed(f"Reading a scan with OCR, {len(SCANNED)} pages", "ocr", lambda s: f"{s:.1f} s")
    lines.append("| **Memory and size** | | | |")
    for name, title in zip(FORMATS, ("text", "JSON", "Markdown")):
        peak(f"Apple 10-K to {title}", name)
    peak("the 11 documents in one run", "batch")
    peak("one-page PDF", "small")
    peak("64 MB PDF full of pictures", "big")
    peak("20 pages to PNG pictures", "render")
    peak("the scan with OCR", "ocr")
    row("Program size, without PDFium", saved["size_bytes"], lambda b: mib(b / 2**20), 0)
    if builds:
        lines.append("| **Build speed** | | | |")
        for kind, title in (("dev", "development"), ("release", "release")):
            row(f"Fresh {title} build", builds[f"fresh_{kind}"], lambda s: f"{s:.1f} s")
            row(f"Incremental {title} build", builds[f"incremental_{kind}"], lambda s: f"{s:.2f} s")
    return "\n".join(lines)


def render(saved):
    start, end = "<!-- table: written by scripts/benchmark.py -->", "<!-- end of table -->"
    page = ROOT / "BENCHMARKS.md"
    text = page.read_text()
    before, rest = text.split(start)
    after = rest.split(end)[1]
    m = saved["machine"]
    note = (f"{m['cpu']}, {m['cores']} cores, {m['system']}, {saved['date']}. Medians of {saved['runs']} runs "
            f"(OCR: {len(saved['seconds']['ocr']['bloodparse'])}; builds: {len(saved['build_seconds'].get('fresh_dev', {}).get('bloodparse', []))} fresh, "
            f"{len(saved['build_seconds'].get('incremental_dev', {}).get('bloodparse', []))} incremental). "
            f"bloodparse at {saved['bloodparse_commit'][:7]}, Blood {m['blood']}, Rust {m['rust']}. All {saved['outputs_compared']} outputs compared were equal, byte for "
            f"byte. bloodparse timed against itself differed by up to {noise(saved['seconds']) * 100:.1f}% in "
            f"time and {noise(saved['memory_mib']) * 100:.1f}% in memory.")
    if noise(saved["seconds"]) > 0.05:
        say("Warning: bloodparse differed from itself by over 5%, so ties say little. Try again on an idle machine.")
    page.write_text(f"{before}{start}\n{note}\n\n{table(saved)}\n{end}{after}")


def machine():
    cpu = platform.processor()
    if sys.platform == "linux":
        cpu = re.search(r"model name\s*: (.*)", pathlib.Path("/proc/cpuinfo").read_text())[1]
    elif sys.platform == "darwin":
        cpu = sh(["sysctl", "-n", "machdep.cpu.brand_string"])
    return {"cpu": cpu, "cores": os.cpu_count(), "system": f"{platform.system()} {platform.machine()}",
            "blood": sh(["blood", "--version"]).split()[1], "rust": sh(["rustc", "--version"]).split()[1]}


def save(path, results):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=1) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", type=pathlib.Path, default=ROOT / "vendor/benchmark", help="folder for downloads and builds")
    parser.add_argument("--results", type=pathlib.Path, default=ROOT / "benchmarks/results.json")
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--build-runs", type=int, default=3)
    parser.add_argument("--build-edits", type=int, default=5)
    parser.add_argument("--only", choices=("runs", "builds"))
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()
    if not args.render:
        saved = json.loads(args.results.read_text()) if args.only and args.results.exists() else {"build_seconds": {}}
        work = args.work.resolve()
        work.mkdir(parents=True, exist_ok=True)
        TESSERACT["TESSERACT_RS_CACHE_DIR"] = str(work / "tesseract-rs")
        fetch(work)
        about = {"date": datetime.date.today().isoformat(), "machine": machine(), "liteparse_commit": LITEPARSE,
                 "bloodparse_commit": sh(["git", "log", "-1", "--format=%H", "--", "*.blood", "package.lock"], ROOT)}
        if any(saved.get(k, v) != v for k, v in about.items() if k != "date"):
            sys.exit("the saved results are from another machine, compiler or commit: measure everything again")
        saved.update(about)
        programs, sizes = binaries(work)
        if args.only != "builds":
            saved["size_bytes"] = sizes
            make_scan(work, programs["liteparse"])
            saved["outputs_compared"] = check_same(work, programs)
            say(f"{saved['outputs_compared']} outputs equal")
            time.sleep(20)
            saved["load_before"], saved["runs"] = os.getloadavg()[0], args.runs
            saved["seconds"], saved["memory_mib"] = run_times(work, programs, args.runs)
            save(args.results, saved)  # so that a failed build loses nothing
        if args.only != "runs":
            saved["build_seconds"] = build_times(work, args.build_runs, args.build_edits)
        save(args.results, saved)
        if "seconds" not in saved:
            sys.exit("only build times so far: run --only runs for the table")
    saved = json.loads(args.results.read_text())
    render(saved)
    print(table(saved))


if __name__ == "__main__":
    main()
