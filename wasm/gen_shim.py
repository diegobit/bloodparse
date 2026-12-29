#!/usr/bin/env python3
"""Writes the C between Blood and the WebAssembly build of PDFium, from the declarations in pdfium.blood.

pdfium.blood gives `unsigned long` and `size_t` as `u64`, their size on Linux and macOS. They are 32 bits wide in
WebAssembly, where calling a function by other types than its own traps. So each function gets a wrapper with the types that
Blood calls it by, also `atan2f` of the C library that PDFium uses. hide_symbols.py takes the prefix `blood$` off later.

Usage: gen_shim.py src/pdf/pdfium.blood > shim.c
"""
import re
import sys

WIDTH = {"i32": "int", "u32": "unsigned", "f32": "float", "f64": "double"}


def params(text):
    return [p.strip() for p in re.findall(r"(?:[^,\[<]|\[[^\]]*\]|<[^>]*>)+", text) if p.strip()]


def main():
    source = open(sys.argv[1]).read()
    print("/* Written by wasm/gen_shim.py from pdfium.blood. */")
    print("typedef unsigned long long u64;\n")
    seen = set()
    for args, result, name in re.findall(r"^    fn \w+\((.*?)\)(?: -> (.+?))? = \"((?:FPDF|FORM_)\w+|atan2f)\";", source, re.M):
        assert name not in seen, name
        seen.add(name)
        if name == "FPDF_SaveAsCopy":  # it calls back: see save_copy.c
            continue
        outer, inner, call, before, after = [], [], [], [], []
        for i, p in enumerate(params(args)):
            by_pointer = p.startswith("@ptr ")
            p = p.removeprefix("@ptr ")
            mut = p.startswith("mut ")
            kind = p.removeprefix("mut ").split(":", 1)[1].strip()
            v = f"a{i}"
            if kind.startswith("["):
                outer.append(f"void *{v}"), inner.append("void *"), call.append(v)
                if not by_pointer:
                    outer.append(f"unsigned long {v}n"), inner.append("unsigned long"), call.append(f"{v}n")
            elif mut and kind == "u64":
                outer.append(f"u64 *{v}"), inner.append("unsigned long *"), call.append(f"&{v}l")
                before.append(f"unsigned long {v}l = (unsigned long)*{v};"), after.append(f"*{v} = {v}l;")
            elif mut:
                outer.append(f"void *{v}"), inner.append("void *"), call.append(v)
            elif kind == "u64":
                outer.append(f"u64 {v}"), inner.append("unsigned long"), call.append(f"(unsigned long){v}")
            elif kind in WIDTH:
                outer.append(f"{WIDTH[kind]} {v}"), inner.append(WIDTH[kind]), call.append(v)
            else:  # a handle, a CStr or a pointer
                outer.append(f"void *{v}"), inner.append("void *"), call.append(v)
        r = result.strip()
        if r in ("", "()"):
            ret, real = "void", "void"
        elif r == "u64":
            ret, real = "u64", "unsigned long"
        else:
            ret = real = WIDTH.get(r, "void *")
        head = ", ".join(outer) or "void"
        print(f'{real} real_{name}({", ".join(inner) or "void"}) __asm__("{name}");')
        print(f'{ret} wrap_{name}({head}) __asm__("blood${name}");')
        run = f'real_{name}({", ".join(call)});'
        body = " ".join(before + ([run] if ret == "void" else [f"{ret} r = {run}"]) + after + ([] if ret == "void" else ["return r;"]))
        print(f"{ret} wrap_{name}({head}) {{ {body} }}\n")
    assert len(seen) == len(set(re.findall(r'= "((?:FPDF|FORM_)\w+|atan2f)"', source))), "a declaration was not understood"


main()
