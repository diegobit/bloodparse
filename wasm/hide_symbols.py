#!/usr/bin/env python3
"""Makes every symbol that a WebAssembly object file defines local to it, but for those that start with a prefix, which
lose it. PDFium comes with a C library of its own, and Blood's runtime defines some of the same names, several as stubs.

llvm-objcopy can't do this for WebAssembly. The format: https://github.com/WebAssembly/tool-conventions/blob/main/Linking.md

Usage: hide_symbols.py IN.o PREFIX OUT.o
"""
import sys

SYMBOL_TABLE = 8
FUNCTION, DATA, GLOBAL, SECTION, TAG, TABLE = range(6)
WEAK, LOCAL, HIDDEN, UNDEFINED, EXPLICIT_NAME = 1, 2, 4, 0x10, 0x40


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, n):
        self.at += n
        assert self.at <= len(self.data), "the file is cut short"
        return self.data[self.at - n : self.at]

    def number(self):
        value = shift = 0
        while True:
            b = self.take(1)[0]
            value |= (b & 0x7F) << shift
            shift += 7
            if b < 0x80:
                return value

    def text(self):
        return self.take(self.number())

    def more(self):
        return self.at < len(self.data)


def number(n):
    out = bytearray()
    while True:
        out.append(n & 0x7F | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out)


def text(b):
    return number(len(b)) + b


def symbol_table(data, prefix):
    r = Reader(data)
    count = r.number()
    out, kept = bytearray(number(count)), 0
    for _ in range(count):
        kind = r.take(1)[0]
        flags = r.number()
        rest = b""
        if kind == SECTION:
            rest = number(r.number())
        else:
            index = b"" if kind == DATA else number(r.number())
            named = kind == DATA or not flags & UNDEFINED or flags & EXPLICIT_NAME
            name = r.text() if named else None
            if kind == DATA and not flags & UNDEFINED:
                rest = b"".join(number(r.number()) for _ in range(3))
            if not flags & UNDEFINED:
                if name.startswith(prefix):
                    name = name[len(prefix) :]
                    kept += 1
                else:
                    flags = flags & ~(WEAK | HIDDEN) | LOCAL
            rest = index + (text(name) if named else b"") + rest
        out += bytes([kind]) + number(flags) + rest
    assert not r.more()
    return bytes(out), kept


def main():
    source, prefix, target = sys.argv[1:]
    data = open(source, "rb").read()
    assert data[:8] == b"\0asm\1\0\0\0", f"{source} is no WebAssembly file"
    r = Reader(data[8:])
    out, kept = bytearray(data[:8]), 0
    while r.more():
        section = r.take(1)[0]
        body = r.text()
        if section == 0:
            b = Reader(body)
            if b.text() == b"linking":
                new = bytearray(text(b"linking") + number(b.number()))
                while b.more():
                    kind = b.take(1)[0]
                    part = b.text()
                    if kind == SYMBOL_TABLE:
                        part, kept = symbol_table(part, prefix.encode())
                    new += bytes([kind]) + text(part)
                body = bytes(new)
        out += bytes([section]) + text(body)
    assert kept, f"no symbol starts with {prefix}"
    with open(target, "wb") as f:
        f.write(out)


main()
