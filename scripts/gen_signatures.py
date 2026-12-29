#!/usr/bin/env python3
"""Writes file_signatures.blood: how the Rust crate file-format 0.29.0, which LiteParse uses, tells file types apart.

usage: scripts/gen_signatures.py path/to/file-format-0.29.0 > src/input/file_signatures.blood
(cargo puts it in ~/.cargo/registry/src/ when it builds LiteParse)
"""
import ast
import pathlib
import re
import sys

src = pathlib.Path(sys.argv[1]) / "src"
formats, signatures, readers = ((src / f"{n}.rs").read_text() for n in ("formats", "signatures", "readers"))
EXT = dict(re.findall(r'format = (\w+)\n(?:.*\n)*?\s+extension = "([^"]+)"', formats))
LITERAL = r'b"(?:[^"\\]|\\.)*"'


def raw(literal):
    # Rust's \0 is one character, where Python reads on for octal digits
    return ast.literal_eval(re.sub(r"\\(.)", lambda m: r"\x00" if m[1] == "0" else m[0], literal))


def blob(name, doc, lines):
    print(f'\n/// {doc}\nconst {name}: str = """\n')
    for line in lines:
        print("    " + line)
    print('\n    """')


def arms(function):
    """What each text stands for that a reader compares with."""
    body = readers[readers.index(f"fn {function}<"):]
    body = body[:body.index("\n    }\n")]
    found = re.findall(r'"([^"\n]+)" => (?:\{\s*)?(?:return Ok\()?Self::(\w+)', body)
    return [f"{text}={EXT[name]}" for text, name in found]


# those that file_type.blood looks into further
CONTAINERS = ("CompoundFileBinary", "ExtensibleMarkupLanguage", "PortableDocumentFormat", "Zip")
rows = []
for block in re.split(r"\bformat = ", signatures)[1:]:
    name = re.match(r"\w+", block)[0]
    values = []
    for line in re.findall(r"value = (.*)", block):
        parts = re.findall(rf"({LITERAL})(?: offset = (\d+))?", line)
        values.append("+".join(f"{offset or 0}:{raw(literal).hex()}" for literal, offset in parts))
    rows.append(f"{EXT[name]}{'*' if name in CONTAINERS else ''} {' '.join(values)}")
assert len({r.split()[0] for r in rows}) > 200

print("/// Written by scripts/gen_signatures.py; edit that instead.\nnamespace bloodparse;")
blob("FILE_SIGNATURES", "File types by their first bytes, the first match counts: an extension, then ways to match. Each is places and the bytes there, in hex. A star is for types that hold others.", rows)
blob("CFB_CLASSES", "What the class of the root entry says of a compound file, such as those of Word before 2007.", arms("from_cfb_reader"))
zipped = arms("from_zip_reader")
blob("ZIP_ENTRIES", "What a file with this name says of the zip archive it is in.", [a for a in zipped if not re.match(r"(application|image)/", a)])
blob("ZIP_MIMETYPES", "What the file `mimetype` in a zip archive can say.", [a for a in zipped if re.match(r"(application|image)/", a)])
