#!/usr/bin/env python3
"""Lists the functions that most files need, so that build_release.sh puts them side by side in the program.

The system loads a program in pieces of 64 KB. What a small Word file needs was spread over 90 of them. Side by side it starts the
program 0.1 to 0.2 ms sooner, and 3 to 6 MB less of it are in memory. Run it now and then: names that are gone only bring less.

    order_functions.py FILE...    a few Word, Excel and PowerPoint files, small and large, and two or three PDFs with text

Writes scripts/function_order/first_functions.txt. Needs Linux, valgrind and what build_release.sh needs. Takes about 5 minutes."""
import bisect, collections, os, pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent


def functions_run(profile, starts, program):
    """The places in `starts` of the functions that a run went through, from the addresses in Callgrind's file."""
    objects, here, at, found = {}, None, 0, set()
    for line in open(profile):
        if m := re.match(r"(c?)ob=\((\d+)\)(?: (.*))?", line):
            if m[3]:
                objects[m[2]] = m[3].strip()
            if not m[1]:
                here = objects.get(m[2])
        elif m := re.match(r"(0x[0-9a-f]+|[+-]\d+|\*) ", line):
            at = int(m[1], 16) if m[1].startswith("0x") else at if m[1] == "*" else at + int(m[1])
            if here == program:
                found.add(bisect.bisect_right(starts, at) - 1)
    return found


files = [os.path.abspath(f) for f in sys.argv[1:]]
if not files:
    sys.exit(__doc__)
with tempfile.TemporaryDirectory() as work:
    program = os.path.realpath(work) + "/bp"
    subprocess.run(["blood", "build", "--lto", "thin", "--symbols", "-o", program], cwd=ROOT, check=True)
    listed = subprocess.run(["nm", "-n", "-S", program], check=True, capture_output=True, text=True).stdout
    symbols = {}  # the first name at each address
    for line in listed.splitlines():
        part = line.split()
        if len(part) == 4 and part[2] in "tTwW" and int(part[1], 16):
            symbols.setdefault(int(part[0], 16), part[3])
    starts, names, used = list(symbols), list(symbols.values()), collections.Counter()
    for f in files:
        profile = work + "/profile"
        run = ["valgrind", "--tool=callgrind", "--dump-instr=yes", f"--callgrind-out-file={profile}", program, "parse", f, "--format", "markdown", "-q", "--no-ocr"]
        subprocess.run(run, check=True, capture_output=True)
        used.update(functions_run(profile, starts, program))
# what most files need comes first
order = sorted((i for i in used if i >= 0), key=lambda i: (-used[i], i))
(ROOT / "scripts/function_order/first_functions.txt").write_text("".join(names[i] + "\n" for i in order))
print(f"{len(order)} functions, {sum(used[i] == len(files) for i in order)} of them for every file")
