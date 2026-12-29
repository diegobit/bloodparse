#!/usr/bin/env python3
"""Measure bloodparse against LiteParse and the other document readers written in Blood, on this machine.

    scripts/benchmark.py --work DIR                    everything (docs/checks.md says how long it takes)
    scripts/benchmark.py --work DIR --only runs        one part, keeping the saved rest: same, runs, builds, accuracy or frontier
    scripts/benchmark.py --work DIR --newest           only say which of the other programs have a newer commit
    scripts/benchmark.py --work DIR --runs 4 --trial   a short try: never marked as final

Needs cargo, git, git-lfs and scripts/setup.sh run before, and LibreOffice, or LiteParse is left out for Office files. Downloads and builds are kept in --work. It writes every single
measurement to benchmarks/measurements.json. Then scripts/benchmark_results.py makes benchmarks/results.json of them, the one
file that the README's chart, the website and the film read, and the tables in BENCHMARKS.md.

Method, after https://github.com/anomalyco/blood-benchmarks: all programs are built here, as their projects build what they release, from the commits
below, with their own release settings. Each gets only the kinds of files it reads. Runs of the programs alternate and the
order changes every round. bloodparse runs twice in each, which shows how much is noise.

Where bloodparse and LiteParse are compared, they do the same work: outputs that should be equal are compared byte for byte
before anything is timed, and any difference that DIFFERENCES.md doesn't explain stops the run (see `EXPECTED`)."""
import argparse, collections, concurrent.futures, datetime, hashlib, html, json, os, pathlib, platform, random, re, shlex, shutil, statistics, struct, subprocess, sys,\
    tempfile, time, urllib.request, zipfile, zlib

import accuracy

ROOT = pathlib.Path(__file__).resolve().parent.parent
LITEPARSE = "4ba3c654a1177ed95095e466ad752c1296e0540b"
# The other programs: what they are, and how they are built: as their projects build what they release, or as the README says if there is no
# release. `how` tells readers. The two programs whose releases are linked on older systems get the same options here
MAC = sys.platform == "darwin"
OTHERS = {
    "pdfblood": dict(name="pdfblood", repo="https://github.com/ohernandezdev/pdfblood", commit="5ad22abe831e9f3c83fcb1cafffaed43e06c4ad0",
                     version="0.3.1", blood="0.0.26", build="pdfblood", made="pdfblood",
                     how="Like its release (package_mac.sh): `blood build` for any Apple processor and macOS 15 or later." if MAC else
                     "Like its release (package.sh): static with musl and its own cache for memory, for any x86-64 processor. musl is built beforehand."),
    "bloodling": dict(name="bloodling", repo="https://github.com/Mamdouh66/bloodling", commit="4cb65ccfef6e8affda63c65aee4444f17f5b1e34",
                      version="0.1.0-beta.2", blood="0.0.25", build=["blood", "build", "docling.cli.main", "-o", "bloodling", "--release"], made="bloodling",
                      env={"BLOOD_CPU": "generic", **({"MACOSX_DEPLOYMENT_TARGET": "15.0"} if MAC else {})},
                      how="With the options of its release (release.sh), so for any Apple processor and macOS 15 or later." if MAC else
                      "With the options of its release (release.sh), so for any x86-64 processor, but on this system instead of Ubuntu 20.04."),
    "markitdown": dict(name="bloody-markitdown", repo="https://github.com/pcstyleorg/bloody-markitdown",
                       commit="0ac866327d220d85d7779438d7e86d95d9691a00", version="0.3.3", blood="0.0.25", build=["./release.sh"], made="build/markitdown",
                       how="Like its release (release.sh), with a profile of an earlier run, but on this system instead of an older one."),
    "bpdf-sn41lz": dict(name="bpdf (sn41lz)", repo="https://github.com/sn41lz/bpdf", commit="129f267e6bd25d7dc4ad57ed47319ba352b1f557",
                        version="0.1.0", blood="0.0.23", build=["blood", "build", "--release", "-o", "bpdf"], made="bpdf",
                        how="`blood build --release`, as its README says. It has no releases."),
    "bpdf-aligunesv": dict(name="bpdf (aligunesv)", repo="https://github.com/aligunesv/bpdf", commit="1c0a93a3fcde2ca0390cefcc88264ee4c7c3151a",
                           version="0.1.0", blood="0.0.26", build=["blood", "build", "-o", "bpdf"], made="bpdf",
                           how="`blood build`, as its README says, which builds a release. It has no releases."),
    "blooddoc": dict(name="blooddoc", repo="https://github.com/IAmUnbounded/blooddoc", commit="bac3dbaa1ae4303a57c39cf2e1b3d84fa14a3005",
                     version="0.1.0", blood="0.0.26", build=["blood", "build", "--opt", "3", "--lto", "thin", "-o", "blooddoc"], made="blooddoc",
                     how="`blood build --opt 3 --lto thin`, as its README says. It has no releases."),
}
POI = ("https://github.com/apache/poi", "7b4112e1e35af42d24374154c54f75b0ecc9bf32")  # Apache-2.0
CUAD = ("https://zenodo.org/records/4595826/files/CUAD_v1.zip", "c38f490a984420b8a62600db401fafd5")  # CC BY 4.0
SMALL = 500_000  # bytes, of an Office file that counts as small
OFFICE = {"docx": "document", "xlsx": "spreadsheet", "pptx": "slideshow"}
# Why bloodparse's output may differ from LiteParse's, by what is asked for: words that DIFFERENCES.md has if it is so, the reason, and
# a test of the two outputs. Any other difference stops the run, as then nobody has looked at it
SPACES = ("2.1Term", "bloodparse puts the space back between the number of a clause and its text, which LiteParse leaves out (\"2.1Term\").",
          lambda ours, theirs: b"".join(ours.split()) == b"".join(theirs.split()))
MOST_WORDS = lambda ours, theirs: difference(ours, theirs)["words_in_both"] >= 0.95
ORDER = ("Reading order, read better", "bloodparse has steps of its own that keep columns apart. That is extra work, and its time is in the numbers.", MOST_WORDS)
# only where words differ: an output with the same words in another order is ORDER's
LETTERS = ("Letters that LiteParse loses", "bloodparse reads accents and other letters that LiteParse loses, and has steps of its own that keep columns apart. That is extra work, and its "
           "time is in the numbers.", lambda ours, theirs: 0.95 <= difference(ours, theirs)["words_in_both"] < 1)
EXPECTED = {
    "text": [SPACES, LETTERS, ORDER],
    "json": [SPACES, LETTERS, ORDER],
    "markdown": [("Tables of numbers, read better", "bloodparse looks for tables of numbers on the whole page first, and reads their rows and columns better. It also tells contracts typed in an "
                  "even-width font from code, keeps columns apart with steps of its own, and reads accents and other letters that LiteParse loses. All of this is extra work, "
                  "and its time is in the numbers.", MOST_WORDS)],
    "ocr": [("reads one by one are joined to lines", "bloodparse joins the words that Tesseract finds to lines before it lays out the page, and LiteParse takes gaps between them for columns at times.",
             MOST_WORDS)],
}
OFFICE_DIFFERS = "Office files aren't compared: bloodparse reads them itself, and LiteParse has LibreOffice turn them into a PDF first."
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
SCANNED = range(21, 27)  # the pages of the 10-K that the made-up scan shows
TESSDATA = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec/"
LANGUAGES = {"eng.traineddata": "8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba",
             "tur.traineddata": "e0c3338dc17503dc7d335a507c9ae01b2b46cfd07561171e1e1ac55d85e8e438"}
FORMATS = ("text", "json", "markdown")
LIB = str(ROOT / "vendor/lib")
TESSERACT = {}  # where LiteParse's build keeps Tesseract, once --work is known
ARCH = "x86_64" if platform.machine() in ("x86_64", "AMD64") else "aarch64"
SOURCE = ("*.blood", "package.lock", "scripts/build_release.sh", "scripts/function_order")  # what makes the program
RELEASE_SCRIPT = ROOT / "scripts/build_release.sh"  # builds what bloodparse ships, if there is such a script
OURS_HOW = "Like its release (`scripts/build_release.sh`), with link-time optimization." if RELEASE_SCRIPT.exists() else "`blood build --release`, which is what its packages hold."
LITEPARSE_HOW = "`cargo build --release -p liteparse`, as in its release workflow, so without settings for this processor."
# What is changed for the incremental builds, the same of the layout code in both programs: a named constant, which is the slow case for bloodparse,
# as Blood keeps all constants together and most parts of the program read them, and a number inside a function
EDITS = {"": (re.compile(r"(const FLOWING_SPACE_ADV_RATIO: f32 = )[0-9.]+"), "0.30"),
         "_inside": (re.compile(r"(let reach: f32 = if kind == LEFT \{ |delta_min_filter\(&mut anchor_left, &lines, page\.page_height, )[0-9.]+"), "0.25")}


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

def rust_build(lite, target, release):
    env = clean_env(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true")
    sh(["cargo", "build", "-p", "liteparse", *(["--release"] if release else [])], lite, env)
    return target / ("release" if release else "debug") / "lit"


def blood_build(source, cache, out, release):
    env = clean_env(BLOOD_CACHE_DIR=str(cache))
    if not cache.exists():
        sh(["blood", "pkg", "fetch"], source, env)
    if release and RELEASE_SCRIPT.exists():
        sh([source / "scripts/build_release.sh", out], source, env)
    else:
        sh(["blood", "build", "--release" if release else "--dev", "-o", out], source, env)
    return out


def binaries(work):
    say("building the release programs")
    found = {"bloodparse": blood_build(ROOT, work / "cache", work / "bp", True),
             "liteparse": rust_build(work / "liteparse", work / "target-release", True),
             **{name: build_other(work, work / "others" / name, about) for name, about in OTHERS.items()}}
    sizes = {}
    for name, path in found.items():
        shutil.copy(path, work / "stripped")
        sh(["strip", work / "stripped"])
        sizes[name] = (work / "stripped").stat().st_size
    return found, sizes


def fetch_other(folder, about):
    if not (folder / ".git").exists():
        say(f"fetching {about['name']}")
        sh(["git", "init", "-q", folder])
        sh(["git", "fetch", "-q", "--depth", "1", about["repo"], about["commit"]], folder)
        sh(["git", "checkout", "-q", "FETCH_HEAD"], folder)
    if sh(["git", "rev-parse", "HEAD"], folder) != about["commit"]:
        sys.exit(f"{folder} is not {about['name']} at {about['commit']}")


def like_pdfblood(work, folder, env):
    """The command and settings with which pdfblood's project builds its releases. On Linux its script first makes a C library to link with, once."""
    if MAC:
        return ["blood", "build", "-o", "pdfblood"], {"BLOOD_CPU": "generic", "MACOSX_DEPLOYMENT_TARGET": "15.0"}
    made = lambda: next((p.parents[3] for p in (work / "pdfblood-musl").glob(f"musl-*-{ARCH}/usr/lib/*/complete")), None)
    if not made():
        say("pdfblood's own release script makes its C library")
        sh(["scripts/package.sh"], folder, {**env, "PDFBLOOD_BUILD_CACHE": str(work / "pdfblood-musl"), "ALLOW_CHANGES": "1",
                                            "TARGETS": "x64" if ARCH == "x86_64" else "arm64"})
    return ["blood", "build", "--target", f"{ARCH}-unknown-linux-musl", "-o", "pdfblood"], {"BLOOD_CPU": "generic", "BLOOD_MUSL_SYSROOT": str(made())}


def build_other(work, folder, about, cache=None):
    """Builds another program, with the Blood version that it pins. Built the same way already, it is left as it is."""
    fetch_other(folder, about)
    made, way = folder / about["made"], folder / ".git/bloodparse-built"
    if cache or not made.exists() or not way.exists() or way.read_text() != about["how"]:
        home = pathlib.Path.home() / ".blood/toolchains" / f"v{about['blood']}"
        if not home.exists():
            sys.exit(f"{about['name']} pins Blood {about['blood']}: run `blood toolchain install {about['blood']}` first")
        env = clean_env(BLOOD_TOOLCHAIN=about["blood"], PDFBLOOD_BLOOD_HOME=str(home), **({"BLOOD_CACHE_DIR": str(cache)} if cache else {}))
        if (folder / "package.lock").exists():
            sh(["blood", "pkg", "fetch"], folder, env)
        command, more = like_pdfblood(work, folder, env) if about["build"] == "pdfblood" else (about["build"], about.get("env", {}))
        start = time.perf_counter()
        sh(command, folder, {**env, **more})
        about["seconds"] = time.perf_counter() - start
        way.write_text(about["how"])
    return made


def edit(path, which, step):
    change, number = EDITS[which]
    text, count = change.subn(rf"\g<1>{number}{step:02}", path.read_text())
    if count != 1:
        sys.exit(f"{path}: the number for incremental builds is gone")
    path.write_text(text)


def build_times(work, runs, edits):
    """Seconds of fresh and incremental builds, on copies of the source, with packages downloaded and Tesseract built."""
    times = {}
    stage = work / "stage"
    shutil.rmtree(stage, ignore_errors=True)
    sh(["git", "clone", "-q", work / "liteparse", stage / "liteparse"])
    ours = stage / "bloodparse"
    ours.mkdir(parents=True)
    for name in [*sh(["git", "ls-files", "*.blood", "*.c", "package.lock"], ROOT).splitlines(), *sh(["git", "ls-files", "scripts/build_release.sh", "scripts/function_order"], ROOT).splitlines()]:
        (ours / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, ours / name)
    for name in ("lib", "include", "tesseract", "resvg", "start"):
        if (ROOT / "vendor" / name).exists():
            shutil.copytree(ROOT / "vendor" / name, ours / "vendor" / name, symlinks=True)
    sh(["blood", "pkg", "fetch"], ours, clean_env(BLOOD_CACHE_DIR=str(stage / "packages")))
    rust_file, blood_file = stage / "liteparse/crates/liteparse/src/projection.rs", ours / "src/layout/grid.blood"
    # Of the others only a release build from nothing: each is its own code, so there is no change to make that is the same in all
    for run in range(runs):
        for name, about in OTHERS.items():
            fetch_other(work / "others" / name, about)
            shutil.rmtree(stage / name, ignore_errors=True)
            shutil.rmtree(stage / "cache", ignore_errors=True)
            sh(["git", "clone", "-q", work / "others" / name, stage / name])
            copy = dict(about)
            build_other(work, stage / name, copy, stage / "cache")
            times.setdefault("fresh_release", {}).setdefault(name, []).append(copy["seconds"])
            say(f"fresh release build, {name}: {copy['seconds']:.1f} s")
    shutil.rmtree(stage / "cache", ignore_errors=True)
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
        for which in EDITS:
            row = f"incremental_{kind}{which}"
            for step in range(edits + 1):  # the first is left out: it warms up the caches for incremental builds
                edit(rust_file, which, step + 1)
                edit(blood_file, which, step + 1)
                for name in sorted(built, reverse=step % 2 == 1):
                    digest = timed(row, name)
                    if digest == before.get(name):
                        sys.exit(f"{name}: the edit did not change the program")
                    before[name] = digest
            for name in built:
                del times[row][name][0]
                say(f"{row.replace('_', ' ')}, {name}: {statistics.median(times[row][name]):.2f} s")
    shutil.rmtree(stage)
    return times


# More input: Office files, and real scans

def fetch_poi(work):
    folder = work / "poi"
    if not (folder / ".git/bloodparse-ready").exists():
        say("fetching Apache POI's test files")
        folder.mkdir(exist_ok=True)
        for args in (["init", "-q"], ["sparse-checkout", "set", *(f"test-data/{kind}" for kind in OFFICE.values())],
                     ["remote", "add", "origin", POI[0]], ["fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", POI[1]],
                     ["checkout", "-q", "FETCH_HEAD"]):
            sh(["git", *args], folder)
        (folder / ".git/bloodparse-ready").touch()
    return folder / "test-data"


def by_chance(paths):
    """The same order everywhere, and one that nobody chose."""
    return sorted(paths, key=lambda p: hashlib.sha256(p.name.encode()).digest())


def small_office(work, programs):
    """Ten small files of each kind out of Apache POI's test files, the first in a random order that every program can read. Without
    LibreOffice that leaves out LiteParse, so the files may be others."""
    readers = [name for name in OFFICE_READERS if name != "liteparse" or libreoffice()]
    saved = work / ("office.json" if len(readers) == len(OFFICE_READERS) else "office-no-libreoffice.json")
    if saved.exists():
        return [pathlib.Path(p) for p in json.loads(saved.read_text())]
    chosen, data = [], fetch_poi(work)
    for kind, folder in OFFICE.items():
        found = []
        for path in by_chance(p for p in (data / folder).glob(f"*.{kind}") if p.stat().st_size <= SMALL and zipfile.is_zipfile(p)):
            # a file with no text would only show how fast a program starts
            if len(office_words(path)) >= 20 and all(reads(programs[name], office_args(name, path)) for name in readers):
                found.append(path)
            if len(found) == 10:
                break
        chosen += found
    saved.write_text(json.dumps([str(p) for p in chosen]))
    return chosen


def reads(program, args):
    """Whether the program succeeds within a minute and prints something."""
    try:
        done = subprocess.run([program, *map(str, args)], capture_output=True, env=small_env(), timeout=60, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False
    return done.returncode == 0 and bool(done.stdout.strip())


def real_scans(work, programs):
    """Five real scans without text and five with invisible text from an earlier OCR, picked by chance from the pages of the
    accuracy test. LiteParse says which pages have such text."""
    saved = work / "scans.json"
    if not saved.exists():
        say("looking for scans")
        pdfs = by_chance({pdf for _, pdf, _, _ in accuracy.load_pages(work / "accuracy", list(accuracy.SETS))})

        def kind(pdf):
            done = subprocess.run([programs["liteparse"], "is-complex", pdf, "--compact", "--quiet"], capture_output=True, env=clean_env())
            pages = json.loads(done.stdout or b"[]")
            if pages and all("invisible-text-layer" in p["reasons"] for p in pages):
                return "searchable"
            return "scan" if pages and all(p["full_page_image"] and not p["text_length"] for p in pages) else None

        with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
            kinds = list(pool.map(kind, pdfs))
        saved.write_text(json.dumps({k: [str(p) for p, found in zip(pdfs, kinds) if found == k][:5] for k in ("scan", "searchable")}))
    return {k: [pathlib.Path(p) for p in v] for k, v in json.loads(saved.read_text()).items()}


def make_office(work):
    """Large files of each kind, always the same: 3,000 paragraphs and 100 tables, 60,000 rows, 300 slides."""
    words = "invoice payment supplier quarter agreement delivery total amount notice period party service order contract report " \
            "account balance annual review machine office department request record schedule".split()
    draw = random.Random(7)
    some = lambda n: " ".join(draw.choices(words, k=n))
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    main, rel = "http://schemas.openxmlformats.org/", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ooxml = "application/vnd.openxmlformats-officedocument."

    def write(name, parts, types, links):
        """`links`: of the part named first, the parts it leads to with their kinds."""
        listed = "".join(f'<Override PartName="/{part}" ContentType="{ooxml}{kind}+xml"/>' for part, kind in types.items())
        parts["[Content_Types].xml"] = (f'<Types xmlns="{main}package/2006/content-types"><Default Extension="rels" ContentType='
                                        f'"application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>{listed}</Types>')
        for part, targets in links.items():
            folder, _, file = part.rpartition("/")
            path = f"{folder}/_rels/{file}.rels" if part else "_rels/.rels"
            parts[path] = f'<Relationships xmlns="{main}package/2006/relationships">' + "".join(
                f'<Relationship Id="rId{n}" Type="{rel}/{kind}" Target="/{target}"/>' for n, (kind, target) in enumerate(targets, 1)) + "</Relationships>"
        with zipfile.ZipFile(work / name, "w", zipfile.ZIP_DEFLATED) as out:
            for path in ["[Content_Types].xml", *(p for p in parts if p != "[Content_Types].xml")]:
                out.writestr(zipfile.ZipInfo(path, (2026, 1, 1, 0, 0, 0)), head + parts[path], zipfile.ZIP_DEFLATED)

    if not (work / "large.docx").exists():
        w, body = f'xmlns:w="{main}wordprocessingml/2006/main"', []
        run = lambda text: f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'
        for n in range(3000):
            if n % 10 == 0:
                body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>{run(some(4))}</w:p>')
            body.append(f"<w:p>{run(some(20))}<w:r><w:rPr><w:b/></w:rPr><w:t>{some(2)}</w:t></w:r>{run(' ' + some(20))}</w:p>")
            if n % 30 == 0:
                rows = "".join("<w:tr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="1800" w:type="dxa"/></w:tcPr><w:p>{run(some(2))}</w:p></w:tc>' for _ in range(5)) + "</w:tr>"
                               for _ in range(10))
                grid = '<w:gridCol w:w="1800"/>' * 5
                body.append(f"<w:tbl><w:tblPr/><w:tblGrid>{grid}</w:tblGrid>{rows}</w:tbl>")
        styles = (f'<w:styles {w}><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>'
                  '<w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style></w:styles>')
        write("large.docx", {"word/document.xml": f"<w:document {w}><w:body>{''.join(body)}</w:body></w:document>", "word/styles.xml": styles},
              {"word/document.xml": "wordprocessingml.document.main", "word/styles.xml": "wordprocessingml.styles"},
              {"": [("officeDocument", "word/document.xml")], "word/document.xml": [("styles", "word/styles.xml")]})
    if not (work / "large.xlsx").exists():
        s, texts = f'xmlns="{main}spreadsheetml/2006/main"', [some(3) for _ in range(5000)]
        rows = "".join(f'<row r="{y}">' + "".join(f'<c r="{c}{y}" t="s"><v>{draw.randrange(5000)}</v></c>' for c in "ABC")
                       + "".join(f'<c r="{c}{y}"><v>{draw.randrange(10**6) / 100}</v></c>' for c in "DEF") + "</row>" for y in range(1, 60001))
        write("large.xlsx", {
            "xl/workbook.xml": f'<workbook {s} xmlns:r="{rel}"><sheets><sheet name="Ledger" sheetId="1" r:id="rId1"/></sheets></workbook>',
            "xl/worksheets/sheet1.xml": f"<worksheet {s}><sheetData>{rows}</sheetData></worksheet>",
            "xl/sharedStrings.xml": f"<sst {s}>" + "".join(f"<si><t>{t}</t></si>" for t in texts) + "</sst>"},
              {"xl/workbook.xml": "spreadsheetml.sheet.main", "xl/worksheets/sheet1.xml": "spreadsheetml.worksheet",
               "xl/sharedStrings.xml": "spreadsheetml.sharedStrings"},
              {"": [("officeDocument", "xl/workbook.xml")],
               "xl/workbook.xml": [("worksheet", "xl/worksheets/sheet1.xml"), ("sharedStrings", "xl/sharedStrings.xml")]})
    if not (work / "large.pptx").exists():
        a = f'xmlns:a="{main}drawingml/2006/main" xmlns:r="{rel}" xmlns:p="{main}presentationml/2006/main"'
        tree = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>')

        def shape(n, place, y, high, lines):
            text = "".join(f"<a:p><a:r><a:rPr lang=\"en-US\" sz=\"1400\"/><a:t>{line}</a:t></a:r></a:p>" for line in lines)
            return (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Box {n}"/><p:cNvSpPr/><p:nvPr><p:ph {place}/></p:nvPr></p:nvSpPr><p:spPr><a:xfrm>'
                    f'<a:off x="500000" y="{y}"/><a:ext cx="8000000" cy="{high}"/></a:xfrm></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/>{text}</p:txBody></p:sp>')

        slides = {f"ppt/slides/slide{n}.xml": f"<p:sld {a}><p:cSld><p:spTree>{tree}" + shape(2, 'type="title"', 300000, 900000, [some(5)])
                  + shape(3, 'idx="1"', 1500000, 4500000, [some(12) for _ in range(6)]) + "</p:spTree></p:cSld></p:sld>" for n in range(1, 301)}
        colors = "".join(f'<a:{c}><a:srgbClr val="{v}"/></a:{c}>' for c, v in
                         zip("dk1 lt1 dk2 lt2 accent1 accent2 accent3 accent4 accent5 accent6 hlink folHlink".split(), ["000000", "FFFFFF"] * 6))
        font = '<a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/>'
        fill, line = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>', '<a:ln><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
        plain = "<a:effectStyle><a:effectLst/></a:effectStyle>"
        theme = (f'<a:theme {a} name="T"><a:themeElements><a:clrScheme name="T">{colors}</a:clrScheme><a:fontScheme name="T"><a:majorFont>{font}</a:majorFont>'
                 f'<a:minorFont>{font}</a:minorFont></a:fontScheme><a:fmtScheme name="T"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{line * 3}</a:lnStyleLst>'
                 f'<a:effectStyleLst>{plain * 3}</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')
        empty = f"<p:cSld><p:spTree>{tree}</p:spTree></p:cSld>"
        colormap = ('<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" '
                    'accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>')
        listed = "".join(f'<p:sldId id="{255 + n}" r:id="rId{n + 1}"/>' for n in range(1, 301))
        master, layout = "ppt/slideMasters/slideMaster1.xml", "ppt/slideLayouts/slideLayout1.xml"
        write("large.pptx", {
            "ppt/presentation.xml": f'<p:presentation {a}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>{listed}</p:sldIdLst>'
                                    '<p:sldSz cx="9144000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
            master: f'<p:sldMaster {a}>{empty}{colormap}<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>',
            layout: f"<p:sldLayout {a}>{empty}</p:sldLayout>", "ppt/theme/theme1.xml": theme, **slides},
              {"ppt/presentation.xml": "presentationml.presentation.main", master: "presentationml.slideMaster", layout: "presentationml.slideLayout",
               "ppt/theme/theme1.xml": "theme", **{p: "presentationml.slide" for p in slides}},
              {"": [("officeDocument", "ppt/presentation.xml")], "ppt/presentation.xml": [("slideMaster", master), *(("slide", p) for p in slides)],
               master: [("slideLayout", layout), ("theme", "ppt/theme/theme1.xml")], layout: [("slideMaster", master)], **{p: [("slideLayout", layout)] for p in slides}})


def words(text):
    """How often each word is there, without HTML's marks: some tables are written with them."""
    return collections.Counter(re.findall(r"\w+", html.unescape(re.sub(r"</?[a-zA-Z][^<>]*>", " ", text)).lower()))


def office_words(path):
    """The words that the file itself holds, out of its XML."""
    found = []
    try:
        with zipfile.ZipFile(path) as parts:
            for name in parts.namelist():
                if re.fullmatch(r"word/document\.xml|ppt/slides/slide\d+\.xml|xl/sharedStrings\.xml", name):
                    text = parts.read(name).decode("utf-8", "replace")
                    # words cut into several runs stay whole, and paragraphs apart
                    text = re.sub(r"</(?:w:p|a:p|si|x:si)>|<w:(?:tab|br)\b[^>]*>|<a:br\b[^>]*>", "\0", text)
                    found.append("".join(t or " " for t in re.findall(r"<(?:w:|a:|x:)?t(?: [^>]*)?>([^<]*)</|\0", text)))
    except (zipfile.BadZipFile, zlib.error, RuntimeError):  # damaged, or with a password
        return collections.Counter()
    return words(" ".join(found))


# Runs

OFFICE_READERS = ("bloodparse", "liteparse", "bloodling", "markitdown", "blooddoc")
NO_OFFICE, NO_PDF, NO_OCR, NO_PICTURES = "reads PDFs only", "doesn't read PDFs", "has no OCR", "doesn't draw pages"
ONLY_MARKDOWN, NO_BATCH = "writes Markdown only", "takes one file at a time"
# bloodparse has two ways to read PDFs: with PDFium, or with a reader of its own where that can (`auto`). The program's default is measured as bloodparse,
# and the other beside it for PDFs, where it never takes its place
DEFAULT = re.search(r'default: "(\w+)"\) pdf_reader', (ROOT / "program/commands.blood").read_text())[1]
OTHER_READER = {"pdfium": "auto", "auto": "pdfium"}[DEFAULT]
OPTION, OPTION_ARGS = f"bloodparse-{OTHER_READER}", ["--pdf-reader", OTHER_READER]
NO_LIBREOFFICE = "needs LibreOffice for Office files, which this machine doesn't have"


def libreoffice():
    """LibreOffice where LiteParse looks for it, or None."""
    in_app = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    return shutil.which("libreoffice") or shutil.which("soffice") or (in_app if os.access(in_app, os.X_OK) else None)


def pdf_args(name, form, pdf):
    """How each program is asked for a form of a PDF, without OCR, or why it can't."""
    if name in ("bloodparse", "liteparse"):
        return ["parse", pdf, "--no-ocr", "--quiet", "--format", form]
    if name == "bloodling":
        return NO_PDF
    if form == "json":
        return "has no JSON of the same kind"
    if form == "text" and name in ("markitdown", "bpdf-aligunesv", "blooddoc"):
        return ONLY_MARKDOWN
    return {"pdfblood": [form, pdf], "markitdown": [pdf], "bpdf-sn41lz": ["md" if form == "markdown" else "text", pdf], "bpdf-aligunesv": [pdf], "blooddoc": ["parse", pdf]}[name]


def office_args(name, path):
    if name == "liteparse" and not libreoffice():
        return NO_LIBREOFFICE
    if name in ("bloodparse", "liteparse"):
        return ["parse", path, "--no-ocr", "--quiet", "--format", "markdown"]
    return {"bloodling": [path, "--quiet", "--image-export-mode", "placeholder", "--output", "-"], "markitdown": [path], "blooddoc": ["parse", path]}.get(name, NO_OFFICE)


def scan_args(name, pdf):
    if name in ("bloodparse", "liteparse"):
        return ["parse", pdf, "--quiet", "--tessdata-path", ROOT / "vendor/tessdata", "--format", "markdown"]
    return pdf_args(name, "markdown", pdf)


def rows(work, office, scans):
    """Of each row: whether it is slow, and for a program the runs that it takes, one for each file, or why it can't."""
    apple, out, pdfs = work / "pdfs/apple-10k-2024.pdf", work / "out", sorted((work / "pdfs").glob("*.pdf"))
    ours = ("bloodparse", "liteparse")

    def each(args, files):
        def of(name):
            found = [args(name, f) for f in files]
            return found[0] if isinstance(found[0], str) else found
        return of

    def form(name, files):
        return each(lambda program, pdf: pdf_args(program, name, pdf), files)

    def batch(name):
        if name in ours:
            return [["batch-parse", work / "pdfs", out, "--no-ocr", "--quiet", "--format", "markdown"]]
        if name == "blooddoc":
            return [["batch", work / "pdfs", "--out-dir", out]]
        return [["markdown", work / "pdfs"]] if name == "pdfblood" else NO_PDF if name == "bloodling" else NO_BATCH

    def ocr(files):
        return each(lambda name, pdf: scan_args(name, pdf) if name in ours or name == "bloodling" else NO_OCR, files)

    pages = [["screenshot", apple, "--output-dir", out, "--quiet", "--target-pages", "1-20"]]
    small = {kind: [p for p in office if p.suffix == f".{kind}"] for kind in OFFICE}

    def with_option(row, of):
        if row.startswith("pdf-"):
            return lambda name: [[*args, *OPTION_ARGS] for args in of("bloodparse")] if name == OPTION else of(name)
        return lambda name: "the option is timed for PDFs with text only" if name == OPTION else of(name)

    return {row: (slow, with_option(row, of)) for row, (slow, of) in {
        "pdf-1-text": (False, form("text", [ROOT / "fixtures/pdf/sample.pdf"])),
        "pdf-1-markdown": (False, form("markdown", [ROOT / "fixtures/pdf/sample.pdf"])),
        "pdf-121-text": (False, form("text", [apple])),
        "pdf-121-json": (False, form("json", [apple])),
        "pdf-121-markdown": (False, form("markdown", [apple])),
        "pdf-11-markdown": (False, form("markdown", pdfs)),
        "pdf-11-batch": (False, batch),
        "pdf-pictures-text": (False, form("text", [work / "big.pdf"])),
        "png-20": (False, lambda name: pages if name in ours else NO_PDF if name == "bloodling" else NO_PICTURES),
        **{f"{kind}-small": (False, each(office_args, small[kind])) for kind in OFFICE},
        **{f"{kind}-large": (False, each(office_args, [work / f"large.{kind}"])) for kind in OFFICE},
        "scan-6": (False, ocr([work / "scan.pdf"])),
        "scan-real": (True, ocr(scans["scan"])),
        "scan-searchable": (True, each(scan_args, scans["searchable"])),
    }.items()}


def slow_here(slow, row, name):
    """LiteParse starts LibreOffice for every Office file, which takes seconds."""
    return slow or (name == "liteparse" and row.split("-")[0] in OFFICE)


def small_env():
    """The time of a program's start grows with the environment, and those of cloud machines are large."""
    keep = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "USER", "TMPDIR") if k in os.environ}
    return {**keep, "LD_LIBRARY_PATH": LIB, "DYLD_LIBRARY_PATH": LIB}


# Starts the programs. The peak memory the system reports for a program is at least that of the process that started it. Python
# takes 11 MiB, more than some of these programs, so this one is in C (under 2 MiB). It prints the exit code, seconds, peak
# memory and processor time of each run. That time is of all cores together, and of the programs that it started and waited for, such as LibreOffice.
STARTER = r"""
#define _GNU_SOURCE
#include <fcntl.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
extern char **environ;
int main(void) {
    static char line[1 << 16], *args[256];
    posix_spawn_file_actions_t quiet;
    posix_spawn_file_actions_init(&quiet);
    for (int n = 0; n < 3; n++) posix_spawn_file_actions_addopen(&quiet, n, "/dev/null", O_RDWR, 0);
    while (fgets(line, sizeof line, stdin)) {
        int count = 0, status = 0;
        line[strcspn(line, "\n")] = 0;
        for (char *part = strtok(line, "\t"); part && count < 255; part = strtok(NULL, "\t")) args[count++] = part;
        args[count] = NULL;
        struct timespec start, end;
        struct rusage usage;
        pid_t child;
        clock_gettime(CLOCK_MONOTONIC, &start);
        if (posix_spawn(&child, args[0], &quiet, NULL, args, environ)) return 1;
        wait4(child, &status, 0, &usage);
        clock_gettime(CLOCK_MONOTONIC, &end);
        printf("%d %.9f %ld %.6f\n", status, (end.tv_sec - start.tv_sec) + (end.tv_nsec - start.tv_nsec) / 1e9, usage.ru_maxrss,
               usage.ru_utime.tv_sec + usage.ru_stime.tv_sec + (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) / 1e6);
        fflush(stdout);
    }
}
"""


class Starter:
    def __init__(self, work):
        (work / "starter.c").write_text(STARTER)
        sh(["cc", "-O2", "-o", work / "starter", work / "starter.c"])
        self.child = subprocess.Popen([work / "starter"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=small_env(), text=True)

    def run(self, program, args, out, strict):
        """Seconds, peak memory in MiB and seconds of processor time."""
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        self.child.stdin.write("\t".join(map(str, [program, *args])) + "\n")
        self.child.stdin.flush()
        status, seconds, peak, busy = self.child.stdout.readline().split()
        if status != "0" and strict:
            sys.exit(f"{program} {args}: wait status {status}")
        return float(seconds), int(peak) / (1024 if sys.platform == "linux" else 1024 * 1024), float(busy)


def outputs(program, args, out, codes=None):
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    done = subprocess.run([program, *map(str, args)], capture_output=True, env=small_env(), stdin=subprocess.DEVNULL)
    if done.returncode and codes is not None and done.stdout:
        codes.append(done.returncode)
    elif done.returncode:
        sys.exit(f"{program} {args}: exit {done.returncode}\n{done.stderr.decode(errors='replace')[-500:]}")
    return {"stdout": done.stdout, **{str(p.relative_to(out)): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}}


# Where the output differs

def difference(ours, theirs):
    """How much two outputs have in common: the share of LiteParse's words that ours has too, and of its lines."""
    ours, theirs = ours.decode("utf-8", "replace"), theirs.decode("utf-8", "replace")
    share = lambda a, b: sum((a & b).values()) / max(sum(b.values()), 1)
    return {"words_in_both": share(words(ours), words(theirs)),
            "lines_the_same": share(collections.Counter(ours.splitlines()), collections.Counter(theirs.splitlines()))}


def compare(programs, asked, label, form):
    """Compares bloodparse with LiteParse on (name, arguments), several at once, each run with a folder of its own."""
    listed = (ROOT / "DIFFERENCES.md").read_text()
    reasons = [(why, may) for words_there, why, may in EXPECTED.get(form, []) if re.search(words_there, listed)]

    def one(job):
        name, args = job
        out = pathlib.Path(tempfile.mkdtemp(prefix="bench-"))
        args = [out / "out" if a == "OUT" else a for a in args]
        ours, theirs = (outputs(programs[p], args, out / "out") for p in ("bloodparse", "liteparse"))
        shutil.rmtree(out)
        if not any(theirs.values()):
            sys.exit(f"no output: {label} {name}")
        if ours == theirs:
            return None
        why = next((why for why, may in reasons if ours.keys() == theirs.keys() and all(may(ours[k], theirs[k]) for k in ours if ours[k] != theirs[k])), None)
        return {"what": name, "why": why, **difference(ours["stdout"], theirs["stdout"])}

    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        found = [d for d in pool.map(one, asked) if d]
    if strange := [d for d in found if not d["why"]]:
        sys.exit(f"{label}: {len(strange)} of {len(asked)} differ from LiteParse's in a way that EXPECTED has no reason for, so nothing was timed. If it is meant, and in "
                 f"DIFFERENCES.md, add it there:\n" + "\n".join(map(str, strange[:10])))
    say(f"{label}: {len(asked) - len(found)} of {len(asked)} the same")
    return {"id": label, "compared": len(asked), "same": len(asked) - len(found), "why": sorted({d["why"] for d in found}), "different": found}


def same_outputs(work, programs):
    """What is timed for both, in every form, and the 510 contracts of CUAD, 9,348 pages, in text, JSON and Markdown."""
    pdfs = [*sorted((work / "pdfs").glob("*.pdf")), ROOT / "fixtures/pdf/sample.pdf", work / "big.pdf"]
    contracts, unpacked = work / "CUAD_v1.zip", work / "cuad"
    if not contracts.exists():
        say("fetching CUAD's contracts")
        contracts.write_bytes(urllib.request.urlopen(CUAD[0]).read())
    if hashlib.md5(contracts.read_bytes()).hexdigest() != CUAD[1]:
        sys.exit("CUAD_v1.zip is not the file this benchmark was made with")
    if not unpacked.exists():
        with zipfile.ZipFile(contracts) as files:
            for n, name in enumerate(sorted(f for f in files.namelist() if f.lower().endswith(".pdf"))):
                target = work / "cuad-part" / f"{n:03}.pdf"  # some names are too long for some disks
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(files.read(name))
        (work / "cuad-part").rename(unpacked)
    cuad, found = sorted(unpacked.glob("*.pdf")), []
    if len(cuad) != 510:
        sys.exit(f"{len(cuad)} contracts, not 510")
    for form in FORMATS:
        for label, files in (("timed", pdfs), ("cuad", cuad)):
            found.append(compare(programs, [(p.name, ["parse", p, "--no-ocr", "--quiet", "--format", form]) for p in files], f"{label}-{form}", form))
    apple = work / "pdfs/apple-10k-2024.pdf"
    found.append(compare(programs, [("20 pages", ["screenshot", apple, "--output-dir", "OUT", "--quiet", "--target-pages", "1-20"])], "timed-png", "png"))
    found.append(compare(programs, [("scan.pdf", ["parse", work / "scan.pdf", "--quiet", "--tessdata-path", ROOT / "vendor/tessdata", "--format", "text"])],
                         "timed-ocr", "ocr"))
    return found


def auto_same(work, programs):
    """Where bloodparse gives the same with either way of reading PDFs: the files of same_outputs."""
    def one(job):
        path, form = job
        with tempfile.TemporaryDirectory(prefix="bench-") as out:
            args = ["parse", path, "--no-ocr", "--quiet", "--format", form]
            return outputs(programs["bloodparse"], args, pathlib.Path(out) / "out") == outputs(programs["bloodparse"], [*args, *OPTION_ARGS], pathlib.Path(out) / "out")

    files = [*sorted((work / "pdfs").glob("*.pdf")), ROOT / "fixtures/pdf/sample.pdf", work / "big.pdf", *sorted((work / "cuad").glob("*.pdf"))]
    jobs = [(path, form) for path in files for form in FORMATS]
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        same = list(pool.map(one, jobs))
    say(f"with --pdf-reader {OTHER_READER}: {sum(same)} of {len(same)} outputs the same")
    return {"compared": len(same), "same": sum(same), "different": [f"{path.name} to {form}" for (path, form), equal in zip(jobs, same) if not equal]}


def words_kept(work, programs, asked):
    """First, of the words of each row's files, the share that each program gives, as a fast program may leave text out.

    For PDFs the words are those of LiteParse's plain text. The made-up scan has those of the pages it shows. For Office files they come from the XML.
    Second, the rows in which another program ended with an error, but gave something: with how many of the files. bloodparse and LiteParse may not."""
    apple, pdfs, kept, errors = work / "pdfs/apple-10k-2024.pdf", {}, {}, {}

    def file_of(args):
        return next(a for a in args if isinstance(a, pathlib.Path) and a.suffix[1:] in ("pdf", *OFFICE))

    def known(row, file):
        """The words of a file."""
        if file.suffix != ".pdf":
            return office_words(file)
        file, more = (apple, ["--target-pages", f"{SCANNED[0]}-{SCANNED[-1]}"]) if row == "scan-6" else (file, [])
        with tempfile.TemporaryDirectory(prefix="bench-") as out:
            gave = outputs(programs["liteparse"], ["parse", file, "--no-ocr", "--quiet", "--format", "text", *more], pathlib.Path(out) / "out")
        return words(re.sub(r"(?m)^-+ Page \d+ -+$", "", gave["stdout"].decode("utf-8", "replace")))  # LiteParse's own lines

    def one(job):
        row, name, runs = job
        want, got, codes = 0, 0, [] if name in OTHERS else None
        for args in runs:
            with tempfile.TemporaryDirectory(prefix="bench-") as out:
                out = pathlib.Path(out) / "out"
                gave = outputs(programs[name], [out if a == work / "out" else a for a in args], out, codes)
            if row in pdfs:
                there = pdfs[row][file_of(args)]
                want, got = want + sum(there.values()), got + sum((there & words(gave["stdout"].decode("utf-8", "replace"))).values())
        return want and got / want, codes

    jobs = [(row, name, runs) for row, (_, runs_of) in asked.items() for name in programs if not isinstance(runs := runs_of(name), str)]
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        for row, name, runs in jobs:
            # the others have nothing to compare the words with, or the same as in another row
            if name == "bloodparse" and row not in ("png-20", "scan-real", "scan-searchable", "pdf-121-json", "pdf-11-batch"):
                files = [file_of(args) for args in runs]
                pdfs[row] = dict(zip(files, pool.map(lambda f: known(row, f), files)))
        for (row, name, _), (share, codes) in zip(jobs, pool.map(one, jobs)):
            if row in pdfs:
                kept.setdefault(row, {})[name] = share
            if codes:
                errors.setdefault(row, {})[name] = len(codes)
    return kept, errors


def run_times(work, programs, asked, runs):
    """Of each row and program, [round, seconds, peak memory in MiB, seconds of processor time]. Several files in turn: their sums, and the highest peak."""
    found, starter = {}, Starter(work)
    order = [*programs, "bloodparse_again"]  # the same program twice shows how much is noise
    for step in range(runs + 1):  # the first round is a warm-up
        for row, (slow, runs_of) in asked.items():
            turn = order[step % len(order):] + order[:step % len(order)]
            for name in turn if step % 2 else turn[::-1]:
                program = name.removesuffix("_again")
                each = runs_of(program)
                if isinstance(each, str) or (slow_here(slow, row, program) and step % 4 != 1):
                    continue
                measured = [starter.run(programs[program], args, work / "out", program not in OTHERS) for args in each]
                if step:
                    found.setdefault(row, {}).setdefault(name, []).append([step, sum(s for s, _, _ in measured), max(m for _, m, _ in measured), sum(b for _, _, b in measured)])
        say(f"round {step} of {runs}")
    return found


def accuracy_scores(work, programs):
    """scripts/accuracy.py for every program that reads PDFs, with its default options, and for the two with OCR also without.
    bloodparse also runs with the other PDF reader, and its outputs are compared with those of the default."""
    out = work / "accuracy.json"
    lit, tool = programs["liteparse"], lambda name, *args: ["--tool", f"{name}={shlex.join(map(str, args))}"]
    parse = ["parse", "-q", "--format", "markdown", "--image-mode", "off"]
    shutil.copy(programs["bloodparse"], ROOT / "bp")  # accuracy.py scores ./bp
    env = {**clean_env(), "TESSDATA_PREFIX": str(ROOT / "vendor/tessdata")}
    done = subprocess.run([sys.executable, str(ROOT / "scripts/accuracy.py"), "--work", str(work / "accuracy"), "--results", str(out),
                           *tool("liteparse", lit, *parse, "{pdf}"), *tool("pdfblood", programs["pdfblood"], "markdown", "{pdf}"),
                           *tool("markitdown", programs["markitdown"], "{pdf}"), *tool("bpdf-sn41lz", programs["bpdf-sn41lz"], "md", "{pdf}"),
                           *tool("bpdf-aligunesv", programs["bpdf-aligunesv"], "{pdf}"), *tool("blooddoc", programs["blooddoc"], "parse", "{pdf}"),
                           *tool(OPTION, programs["bloodparse"], *parse, *OPTION_ARGS, "{pdf}"), *tool(f"{OPTION}-no-ocr", programs["bloodparse"], *parse, *OPTION_ARGS, "--no-ocr", "{pdf}"),
                           *tool("bloodparse-no-ocr", programs["bloodparse"], *parse, "--no-ocr", "{pdf}"), *tool("liteparse-no-ocr", lit, *parse, "--no-ocr", "{pdf}")],
                          env=env, stdout=subprocess.PIPE, text=True)
    if done.returncode:
        sys.exit("accuracy.py failed")
    found = json.loads(out.read_text())
    kept, auto = work / "accuracy/outputs", {}
    for ocr, end in (("with OCR", ""), ("without OCR", "-no-ocr")):
        default, own = (kept / f"{name}-{accuracy.program_mark(found['commands'][name])}" for name in (f"bloodparse{end}", OPTION + end))
        files = sorted({str(pathlib.Path(f).with_suffix(".json")) for row in found["rows"] for f in row["files"]})
        different = [f for f in files if (default / f).read_bytes() != (own / f).read_bytes()]
        auto[ocr] = {"compared": len(files), "same": len(files) - len(different), "different": different}
        say(f"accuracy pages {ocr}, with --pdf-reader {OTHER_READER}: {len(files) - len(different)} of {len(files)} the same")
    return {"rows": found["rows"], "sets": found["sets"], "auto_same": auto, "failures": {k: len(v) for k, v in found["failures"].items()},
            "endless": {k: ended for k, v in found["failures"].items() if (ended := sorted(f for f, why in v.items() if why.startswith("more than")))}}


def frontier_times(work, programs, rows, endless):
    """Milliseconds that each program takes for each page with text of the accuracy test, one page and program at a time, so that
    speed and accuracy are of the same pages. Medians of three rounds without OCR. OCR takes over a second a page, so the two that have it run
    with it once, on 120 of the pages picked by chance, next to a run without it.

    A program doesn't run on a page that it didn't end on within the minute that accuracy.py gives it, so its time leaves such pages out.
    pdfblood runs in both of its builds, its release and the plain build of its source, as neither is faster on all files."""
    plain = {**OTHERS["pdfblood"], "build": ["scripts/build.sh"], "how": "`scripts/build.sh`"}
    programs = {**programs, "pdfblood-source": build_other(work, work / "others/pdfblood-source", plain)}
    files = by_chance({work / "accuracy/sets" / f for r in rows if not r["scans"] for f in r["files"]})
    parse = ["--quiet", "--format", "markdown", "--image-mode", "off", "--tessdata-path", ROOT / "vendor/tessdata"]

    def args_of(name, pdf):
        program = name.removesuffix("-no-ocr")
        if program in ("bloodparse", OPTION, "liteparse"):
            return program, ["parse", pdf, *(["--no-ocr"] if name != program else []), *parse, *(OPTION_ARGS if program == OPTION else [])]
        return program, pdf_args(program.removesuffix("-source"), "markdown", pdf)

    starter, found = Starter(work), {}

    def measure(names, some, rounds):
        times, busy = {name: {} for name in names}, {name: {} for name in names}
        for step in range(rounds):
            for n, pdf in enumerate(some):
                turn = (step + n) % len(names)
                for name in names[turn:] + names[:turn]:
                    program, args = args_of(name, pdf)
                    if str(pdf.relative_to(work / "accuracy/sets")) in endless.get(name.removesuffix("-source"), ()):
                        continue
                    seconds, _, cpu = starter.run(programs[program], args, work / "out", program in ("bloodparse", OPTION, "liteparse"))
                    for kept, value in ((times, seconds), (busy, cpu)):
                        kept[name].setdefault(str(pdf.relative_to(work / "accuracy/sets")), []).append(value * 1000)
            say(f"speed on the pages of the accuracy test, round {step + 1} of {rounds}")
        return [{name: {f: round(statistics.median(v), 3) for f, v in by_file.items()} for name, by_file in kept.items()} for kept in (times, busy)]

    found["ms"], found["cpu_ms"] = measure(["bloodparse-no-ocr", f"{OPTION}-no-ocr", "liteparse-no-ocr", *(n for n in OTHERS if n != "bloodling"), "pdfblood-source"], files, 3)
    found["ms_with_ocr"], found["cpu_ms_with_ocr"] = measure(["bloodparse", "bloodparse-no-ocr", OPTION, f"{OPTION}-no-ocr", "liteparse", "liteparse-no-ocr"], files[:120], 1)
    return found


def newest():
    for about in OTHERS.values():
        head = sh(["git", "ls-remote", about["repo"], "HEAD"]).split()[0]
        print(f"{about['name']}: {'the newest' if head == about['commit'] else f'NEWER: {head}, here {about['commit']}'}")
    head = sh(["git", "ls-remote", "https://github.com/run-llama/liteparse", "HEAD"]).split()[0]
    print(f"LiteParse: {'the newest' if head == LITEPARSE else f'newer: {head}. bloodparse is a port of {LITEPARSE}, so think before changing it'}")


def machine():
    cpu = platform.processor()
    if sys.platform == "linux":
        cpu = re.search(r"model name\s*: (.*)", pathlib.Path("/proc/cpuinfo").read_text())[1]
    elif sys.platform == "darwin":
        cpu = sh(["sysctl", "-n", "machdep.cpu.brand_string"])
    office = libreoffice()
    return {"cpu": cpu, "cores": os.cpu_count(), "system": f"{platform.system()} {platform.machine()}", "blood": sh(["blood", "--version"]).split()[1],
            "rust": sh(["rustc", "--version"]).split()[1], "libreoffice": sh([office, "--version"]).split()[1] if office else None}


def save(path, results):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=None, separators=(",", ":")).replace('],"', '],\n"') + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", type=pathlib.Path, default=ROOT / "vendor/benchmark", help="folder for downloads and builds")
    parser.add_argument("--measurements", type=pathlib.Path, default=ROOT / "benchmarks/measurements.json")
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--build-runs", type=int, default=3)
    parser.add_argument("--build-edits", type=int, default=5)
    parser.add_argument("--only", choices=("same", "runs", "builds", "accuracy", "frontier"))
    parser.add_argument("--rows", help="with --only runs, only these rows, for a try")
    parser.add_argument("--newest", action="store_true", help="only look for newer commits of the other programs")
    parser.add_argument("--trial", action="store_true", help="not for publishing: results.json says so")
    args = parser.parse_args()
    if args.newest:
        return newest()
    if sys.platform == "linux" and not (ROOT / "vendor/start/done").exists():
        sys.exit("vendor/start is missing, so bloodparse would start later: run scripts/setup.sh again")
    if sys.platform == "linux" and not shutil.which("ld.lld"):
        sys.exit("ld.lld is missing, and without it the releases of bloodparse and pdfblood can't be built: install lld")
    if shutil.disk_usage(ROOT).free < 5 * 2**30:
        sys.exit("less than 5 GB of disk left")
    saved = json.loads(args.measurements.read_text()) if args.only and args.measurements.exists() else {}
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    TESSERACT["TESSERACT_RS_CACHE_DIR"] = str(work / "tesseract-rs")
    fetch(work)
    about = {"machine": machine(), "liteparse_commit": LITEPARSE, "others": {k: v["commit"] for k, v in OTHERS.items()},
             "bloodparse_commit": sh(["git", "log", "-1", "--format=%H", "--", *SOURCE], ROOT)}
    if sh(["git", "status", "--porcelain", "--", *SOURCE], ROOT) and not args.trial:
        sys.exit("bloodparse's source has changes that aren't committed")
    if any(saved.get(k, v) != v for k, v in about.items()):
        sys.exit("the saved results are from another machine, compiler or commit: measure everything again")
    saved.update(about, date=datetime.date.today().isoformat(), trial=args.trial or saved.get("trial", False))
    programs, saved["size_bytes"] = binaries(work)
    programs[OPTION] = programs["bloodparse"]
    saved["built"] = {"bloodparse": OURS_HOW, "liteparse": LITEPARSE_HOW, **{name: about["how"] for name, about in OTHERS.items()}}

    def part(name):
        if args.only not in (None, name):
            return False
        say(f"== {name}, {datetime.datetime.now():%H:%M}")
        return True

    if part("same"):
        make_scan(work, programs["liteparse"])
        saved["same"] = same_outputs(work, programs)
        saved["auto_same"] = auto_same(work, programs)
        save(args.measurements, saved)  # so that what fails later loses nothing
    if part("runs"):
        make_scan(work, programs["liteparse"])
        make_office(work)
        office, scans = small_office(work, programs), real_scans(work, programs)
        asked = rows(work, office, scans)
        if args.rows:
            asked = {k: v for k, v in asked.items() if k in args.rows.split(",")}
        saved["cannot"] = {row: {p: runs for p in programs if isinstance(runs := of(p), str)} for row, (_, of) in asked.items()}
        saved["files"] = {"office": [p.name for p in office], **{k: [str(p.relative_to(work / "accuracy/sets")) for p in v] for k, v in scans.items()}}
        saved["words_kept"], saved["errors"] = words_kept(work, programs, asked)
        say("every program reads its files")
        time.sleep(20)
        saved["load_before"], saved["rounds"] = os.getloadavg()[0], args.runs
        saved["runs"] = run_times(work, programs, asked, args.runs)
        save(args.measurements, saved)
    if part("builds"):
        saved["build_seconds"] = build_times(work, args.build_runs, args.build_edits)
        save(args.measurements, saved)
    if part("accuracy"):
        saved["accuracy"] = accuracy_scores(work, programs)
        save(args.measurements, saved)
    if part("frontier"):
        if "accuracy" not in saved:
            sys.exit("--only frontier needs the scores of --only accuracy first")
        saved["frontier"] = frontier_times(work, programs, saved["accuracy"]["rows"], saved["accuracy"]["endless"])
        save(args.measurements, saved)
    say(f"== done, {datetime.datetime.now():%H:%M}. Now scripts/benchmark_results.py")


if __name__ == "__main__":
    main()
