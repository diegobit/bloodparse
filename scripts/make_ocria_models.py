#!/usr/bin/env python3
"""Make up small models for the OCR engine ocria-nano, and pictures of pages for them.

The models are not trained. The one that finds lines looks for dark places, and the others give made-up letters for made-up
strokes, so that every part of the engine has something to do. LlamaIndex's own models have a licence that this
repository can't carry.

Usage: scripts/make_ocria_models.py OUTDIR   writes OUTDIR/NAME/ocria-nano for each of MODELS, and OUTDIR/PICTURE.pnm"""
import json, pathlib, random, struct, sys, zlib

LATIN = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" + "   -?.,|" + "аеорВтαՍท०"
CJK = "日本語文書番号東京都千代田区請求合計一二三カタナひらがな한국어서울0123456789   -"
RTL = "אבגדהוזחטיכלמנסעפצקרשת" + "ابتثجحخدذرزسشصضطظعغفقكلمنهوي" + "0123456789٠١٢    ()-.,ab"
WORLD = "अआइईउकखगघचजटडतदनपबमयरलवसह" + "กขคงจชซดตถทนบปผพมยรลวส" + "ԱԲԳԴաբգდეფ" + "०१२๑๒0123456789    -abcoe"

# what each reader's sureness starts from, in the order Latin, Chinese and others, right-to-left, world
MODELS = {
    # Latin pages, each line read once
    "latin": dict(seed=1, sure=(2.5, 0.0, 0.0, 0.0), router=(4.0, 0.0, 0.0, 0.0), router_noise=0.5),
    # lines of all scripts on a page, and a router that only knows the right way up from upside down
    "mixed": dict(seed=2, sure=(1.5, 2.0, 2.0, 2.0), router=(0.0, 0.0, 0.0, 0.0), router_noise=9.0, ways=2),
    # the router takes for Latin what others read better
    "wrong_script": dict(seed=3, sure=(0.0, 1.0, 3.0, 2.0), router=(1.0, 0.3, 0.6, 0.5), router_noise=1.0),
    # the same, but only for some lines
    "wrong_lines": dict(seed=4, sure=(1.3, 1.0, 1.2, 1.6), router=(1.2, 0.2, 0.2, 0.9), router_noise=1.0, sure_noise=3.0),
    # a page in one other script, and a reader with larger pictures and text as it stands
    "right_to_left": dict(seed=5, sure=(0.5, 0.5, 2.0, 0.5), router=(0.0, 0.0, 5.0, 0.0), router_noise=1.5, height=48, stretch=1.25),
    # sees lines as low as they are, which a page needs to be read in tiles
    "small_print": dict(seed=7, sure=(2.5, 1.5, 0.5, 1.0), router=(3.0, 0.5, 0.0, 0.5), router_noise=1.0, fine=True),
    # hardly sure of anything, so that pages are turned and read again
    "unsure": dict(seed=6, sure=(0.1, 0.1, 0.1, 0.1), router=(2.0, 0.0, 0.0, 0.0), router_noise=1.0, sure_noise=4.0, sideways=1.5),
}


def varint(n):
    out = b""
    while n > 127: out, n = out + bytes([n & 127 | 128]), n >> 7
    return out + bytes([n])


def field(number, value):
    """A field of a protocol buffer: a whole number, or bytes, a text or a message."""
    if isinstance(value, int): return varint(number << 3) + varint(value)
    if isinstance(value, str): value = value.encode()
    return varint(number << 3 | 2) + varint(len(value)) + value


def tensor(name, shape, values, whole=False):
    raw = struct.pack(f"<{len(values)}{'q' if whole else 'f'}", *values)
    return b"".join(field(1, d) for d in shape) + field(2, 7 if whole else 1) + field(8, name) + field(9, raw)


class Graph:
    """The parts of an ONNX file. `node` gives the name of what the node makes."""
    def __init__(self): self.nodes, self.values = [], []

    def const(self, shape, values, whole=False):
        name = f"c{len(self.values)}"
        self.values.append(tensor(name, shape, values, whole))
        return name

    def node(self, op, *inputs, out=None, **attributes):
        name = out or f"n{len(self.nodes)}"
        body = b"".join(field(1, i) for i in inputs) + field(2, name) + field(4, op)
        for k, v in attributes.items():
            if isinstance(v, list): a = field(1, k) + b"".join(field(8, i) for i in v) + field(20, 7)
            else: a = field(1, k) + field(3, v) + field(20, 2)
            body += field(5, a)
        self.nodes.append(body)
        return name

    def write(self, path, shape, outputs):
        def value(name, kind, dims):
            sizes = b"".join(field(1, field(1, d) if isinstance(d, int) else field(2, d)) for d in dims)
            return field(1, name) + field(2, field(1, field(1, kind) + field(2, sizes)))
        graph = b"".join(field(1, n) for n in self.nodes) + field(2, "made_up") + b"".join(field(5, v) for v in self.values)
        graph += field(11, value("x", 1, shape)) + b"".join(field(12, value(n, k, d)) for n, k, d in outputs)
        path.write_bytes(field(1, 8) + field(2, "bloodparse") + field(7, graph) + field(8, field(1, "") + field(2, 13)))


def ink(g, x): return g.node("Add", g.node("Mul", x, g.const([1], [-0.5])), g.const([1], [0.5]))


def numbers(rng, n, scale): return [round(rng.uniform(-scale, scale) * 256) / 256 for _ in range(n)]


def detector(path, fine):
    """Lines are dark places, and places up to 12 pixels beside them. If `fine`, cells are smaller, and the upper and lower
    edges of lines don't count."""
    g, k = Graph(), 2 if fine else 4
    dark = g.node("AveragePool", ink(g, g.node("ReduceMean", "x", axes=[1], keepdims=1)), kernel_shape=[k, k], strides=[k, k])
    wide = g.node("MaxPool", dark, kernel_shape=[1, 7], strides=[1, 1], pads=[0, 3, 0, 3])
    if fine: wide = g.node("Neg", g.node("MaxPool", g.node("Neg", wide), kernel_shape=[3, 1], strides=[1, 1], pads=[1, 0, 1, 0]))
    g.node("Min", g.node("Mul", wide, g.const([1], [2.5])), g.const([1], [1.0]), out="prob")
    g.write(path, ["n", 3, "h", "w"], [("prob", 1, ["n", 1, "a", "b"])])


def router(path, rng, start, noise, ways=4, sideways=0.0):
    """Text is the right way up if there is more ink in its upper half."""
    g = Graph()
    cells = g.node("Flatten", g.node("AveragePool", ink(g, "x"), kernel_shape=[8, 64], strides=[8, 64]), axis=1)
    g.node("Gemm", cells, g.const([32, 4], numbers(rng, 128, noise)), g.const([4], start), out="group")
    up = [(2.0 if row < 2 else -2.0) for row in range(4) for _ in range(8)]
    bias = [0.0, sideways, 0.0, sideways] if ways == 4 else [0.0, 0.0]
    turn = [{0: u, ways // 2: -u}.get(k, 0.0) for u in up for k in range(ways)]
    g.node("Gemm", cells, g.const([32, ways], turn), g.const([ways], bias), out="flip")
    g.write(path, ["n", 1, 32, 512], [("group", 1, ["n", 4]), ("flip", 1, ["n", ways])])


def reader(path, rng, charset, sure, noise, height):
    """Each 8 columns of a line give a letter, or none if they are white. Text the right way up is read more surely."""
    g, n = Graph(), len(charset) + 1
    cells = g.node("AveragePool", ink(g, "x"), kernel_shape=[height // 4, 8], strides=[height // 4, 8])
    likely = g.node("Conv", cells, g.const([n, 1, 4, 1], [0.0] * 4 + numbers(rng, 4 * n - 4, 12.0)), g.const([n], [0.75] + [0.0] * (n - 1)))
    flat = g.const([2], [0, -1], True)
    g.node("Reshape", g.node("ArgMax", likely, axis=1, keepdims=1), flat, out="ids")
    trust = [u + v for u, v in zip((1.5, 1.5, -1.5, -1.5), numbers(rng, 4, noise))]
    g.node("Reshape", g.node("Sigmoid", g.node("Conv", cells, g.const([1, 1, 4, 1], trust), g.const([1], [sure]))), flat, out="conf")
    g.write(path, ["n", 1, height, "w"], [("ids", 7, ["n", "t"]), ("conf", 1, ["n", "t"])])


def write_models(folder):
    """Gives the folder for LITEPARSE_MODEL_DIR of each of MODELS."""
    out = {}
    for name, m in MODELS.items():
        out[name] = pathlib.Path(folder) / name
        d = out[name] / "ocria-nano"
        d.mkdir(parents=True)
        rng = random.Random(m["seed"])
        detector(d / "det.onnx", m.get("fine", False))
        router(d / "router.onnx", rng, m["router"], m["router_noise"], m.get("ways", 4), m.get("sideways", 0.0))
        for i, (group, charset) in enumerate((("latin", LATIN), ("cjk", CJK), ("rtl", RTL), ("world", WORLD))):
            height = m.get("height", 32) if group == "rtl" else 32
            reader(d / f"rec_{group}.onnx", rng, charset, m["sure"][i], m.get("sure_noise", 1.0), height)
            (d / f"rec_{group}.charset.json").write_text(json.dumps(list(charset)))
            if group == "rtl": (d / "rec_rtl.meta.json").write_text(json.dumps({"visual_rtl": True, "input_h": height, "xscale": m.get("stretch", 1.0)}))
        if name == "unsure": (d / "det.meta.json").write_text('{"thresh": 0.45, "merge": 1.5}')
    return out


class Picture:
    def __init__(self, w, h, ground=255): self.w, self.h, self.rows = w, h, [bytearray([ground]) * w for _ in range(h)]

    def fill(self, x0, y0, x1, y1, shade):
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        if x1 > x0:
            for y in range(max(0, int(y0)), min(self.h, int(y1))): self.rows[y][x0:x1] = bytes([shade]) * (x1 - x0)

    def word(self, rng, x, y, size, letters, shade=0, slope=0.0):
        """Strokes, most of them in the upper half. Gives where the word ends."""
        for _ in range(letters):
            w, top = size * rng.choice((0.4, 0.5, 0.6)), y + slope * x
            pen = max(1, size * 0.14)
            self.fill(x, top, x + pen, top + size * rng.choice((0.6, 0.8, 1.0)), shade)
            self.fill(x, top, x + w * 0.85, top + pen * 1.5, shade)
            if rng.random() < 0.5: self.fill(x, top + size * 0.4, x + w * 0.7, top + size * 0.4 + pen, shade)
            if rng.random() < 0.3: self.fill(x + w * 0.6, top, x + w * 0.6 + pen, top + size * 0.7, shade)
            x += w
        return x

    def line(self, rng, x, y, size, end, shade=0, slope=0.0):
        while True:
            letters = rng.randint(1, 9)
            if x + letters * size * 0.6 > end: return
            x = self.word(rng, x, y, size, letters, shade, slope) + size * 0.5

    def turned(self, quarters):
        """Turned to the left."""
        out = self
        for _ in range(quarters):
            p = Picture(0, 0)
            p.w, p.h = out.h, out.w
            p.rows = [bytearray(column) for column in list(zip(*out.rows))[::-1]]
            out = p
        return out

    def write(self, path, colored):
        if colored: path.write_bytes(b"P6 %d %d 255\n" % (self.w, self.h) + b"".join(bytes(v for s in r for v in (s, s, s)) for r in self.rows))
        else: path.write_bytes(b"P5 %d %d 255\n" % (self.w, self.h) + b"".join(self.rows))

    def write_pdf(self, path, dpi):
        """A PDF with this as a scan."""
        w, h = self.w * 72 / dpi, self.h * 72 / dpi
        data, draw = zlib.compress(b"".join(self.rows), 9), b"q %.3f 0 0 %.3f 0 0 cm /I Do Q" % (w, h)
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.3f %.3f] /Resources << /XObject << /I 4 0 R >> >> /Contents 5 0 R >>" % (w, h),
            b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length %d >>\nstream\n" % (self.w, self.h, len(data)) + data + b"\nendstream",
            b"<< /Length %d >>\nstream\n" % len(draw) + draw + b"\nendstream",
        ]
        out, starts = b"%PDF-1.4\n", []
        for i, o in enumerate(objects):
            starts.append(len(out))
            out += b"%d 0 obj\n" % (i + 1) + o + b"\nendobj\n"
        table = b"".join(b"%010d 00000 n \n" % s for s in starts)
        path.write_bytes(out + b"xref\n0 6\n0000000000 65535 f \n" + table + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % len(out))


def text_page(rng, w=1000, h=800, size=20, columns=1, rule=False, slope=0.0, shade=0, ground=255):
    p = Picture(w, h, ground)
    p.line(rng, 40, 30, size * 3, w - 40, shade)
    each = (w - 40) // columns
    y = 30 + size * 5
    while y < h - 2 * size - abs(slope) * w:
        for c in range(columns):
            if rng.random() < 0.9: p.line(rng, 40 + c * each + (size if rng.random() < 0.1 else 0), y, size, (c + 1) * each + size * 0.7, shade, slope)
        y += int(size * 1.7)
    if rule:
        for c in range(1, columns): p.fill(40 + c * each - 9, 30 + size * 4, 40 + c * each - 6, h - 20, shade)
    return p


def table_page(rng, w=1000, h=700):
    """Rows with a word or two, single characters, some of them faint, and drawn lines."""
    p, y = Picture(w, h), 40
    while y < h - 50:
        p.line(rng, 40, y, 22, 420)
        for x in (500, 640, 780, 900):
            kind = rng.random()
            if kind < 0.35: p.word(rng, x, y, 22, 1, rng.choice((0, 205, 215)))
            elif kind < 0.5: p.fill(x, y + 9, x + 12, y + 13, 0)
            elif kind < 0.8: p.word(rng, x, y, 22, rng.randint(2, 6))
            elif kind < 0.9: p.fill(x, y + 4, x + 5, y + 18, 210)
        if rng.random() < 0.3: p.fill(30, y + 30, w - 30, y + 32, 0)
        y += 40
    return p


def dense_page():
    """A page that is read in tiles, with lines that several of them have."""
    rng, p = random.Random(8), Picture(3300, 3000)
    p.line(rng, 100, 20, 90, 3200)
    y = 200
    while y < 2960:
        c = 0
        while c < 7:
            wide = 2 if c < 6 and rng.random() < 0.05 else 1
            p.line(rng, 30 + c * 460, y, 14, 30 + (c + wide) * 460 - 70)
            c += wide
        y += 36
    return p


def write_pictures(folder):
    """Gives the files, with whether each is for tiles or has text painted over."""
    out = {}

    def add(name, picture, colored=False, setting=""):
        out[name] = (pathlib.Path(folder) / f"{name}.pnm", setting)
        picture.write(out[name][0], colored)

    rng = random.Random(7)
    page = text_page(rng, columns=2)
    add("two_columns", page, True)
    add("upside_down", page.turned(2))
    add("on_its_left", page.turned(1))
    add("on_its_right", page.turned(3))
    add("columns_with_a_rule", text_page(rng, 1100, 700, 18, 3, True))
    add("slanted", text_page(rng, slope=0.02))
    add("light_on_dark", text_page(rng, 800, 500, shade=240, ground=20))
    add("table", table_page(rng))
    add("table_on_its_side", table_page(rng).turned(1))
    # small print, and more of the page than the first look can see
    add("small_print", text_page(rng, 2400, 1500, 14, 4))
    few = Picture(900, 1200)
    few.word(rng, 100, 100, 30, 8), few.word(rng, 300, 600, 30, 5)
    add("few_words", few)
    add("few_words_beside_own_text", few.turned(1), setting="native")
    add("few_words_on_its_side", few.turned(1))
    add("empty", Picture(300, 200))
    dense = dense_page()
    add("dense", dense)
    add("dense_in_tiles", dense, setting="tiling")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    write_models(sys.argv[1]), write_pictures(sys.argv[1])
