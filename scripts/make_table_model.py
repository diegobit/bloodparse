#!/usr/bin/env python3
"""Make up small weights for the table model (--table-model), in LiteParse's format.

The weights are not trained. A few of them are chosen so that text in rows and columns becomes a
table, and the rest are small random numbers, so that every layer has a say. LlamaIndex's own
weights have a licence that this repository can't carry.

Usage: scripts/make_table_model.py OUTDIR [NAME...]   writes OUTDIR/NAME.bin for each of MODELS
"""
import json, pathlib, random, struct, sys

# LiteParse's order: Text, Heading, Title, PageHeader, PageFooter, List, Table, Caption, Footnote, Formula, Code,
# FigureText, KeyValue
CLASSES = 13

MODELS = {
    # tables only, as few parts as there can be
    "plain": dict(seed=1),
    # what a model with everything but a picture has
    "layout": dict(seed=2, layout=True, stack_feats=True, rule_feats=True, order=True, pair_bias=True, pair_ref=True, pair_bi=True, text_feats=True, axial=2),
    "layout_noisy": dict(seed=3, layout=True, stack_feats=True, rule_feats=True, order=True, noise=0.5, axial=1, pair_ref=True),
    # models that look at the page
    "picture": dict(seed=4, layout=True, stack_feats=True, rule_feats=True, img=dict(c=4, xattn=1, fpn=False), axial=1),
    "two_scales": dict(seed=5, layout=True, rule_feats=True, order=True, pair_bias=True, img=dict(c=4, xattn=2, fpn=True)),
}


def make(seed, d=16, layers=2, heads=2, pair_d=4, noise=0.15, layout=False, stack_feats=False, rule_feats=False, order=False,
         pair_bias=False, pair_ref=False, pair_bi=False, text_feats=False, axial=0, img=None):
    rng = random.Random(seed)
    tensors = {}

    def add(name, shape, scale=noise, at=(), mean=0.0):
        """Random numbers, whole 1/1024ths so that every computer makes the same, but for those of `at`."""
        n = 1
        for s in shape: n *= s
        v = [round((mean + rng.uniform(-scale, scale)) * 1024) / 1024 for _ in range(n)]
        for (r, c), x in dict(at).items():
            v[r * shape[1] + c if len(shape) > 1 else r] = x
        tensors[name] = (list(shape), v)

    def linear(name, ins, outs, scale=noise, at=(), bias=()):
        add(f"{name}.weight", (outs, ins), scale, at)
        add(f"{name}.bias", (outs,), scale, {(k, 0): x for k, x in dict(bias).items()})

    def norm(name, n):
        add(f"{name}.weight", (n,), noise, mean=1.0)
        add(f"{name}.bias", (n,))

    def attention(name, n):
        add(f"{name}.in_proj_weight", (3 * n, n))
        add(f"{name}.in_proj_bias", (3 * n,))
        linear(f"{name}.out_proj", n, n)

    feat_dim = 68 + (76 if text_feats else 0)
    fin = feat_dim - 2
    # the first numbers of a unit: 8 its height, 11 its digits, 14 a number, 15 ends a sentence, 16 units on
    # its line, 17 and 18 the space beside it, 19 bold, 6 and 7 its place down the page
    picks = [14, 16, 17, 18, 19, 8, 7, 9]
    linear("inp.0", fin, d, 0.02, {(k, f): 1.0 for k, f in enumerate(picks)}, {k: 0.0 for k in range(len(picks))})
    linear("inp.2", d, d, 0.02, {(k, k): 1.0 for k in range(len(picks))})
    # in a table: a number, or others on the line with a gap; in its header: bold
    linear("node", d, 2, 0.05, {(0, 0): 2.0, (0, 1): 9.0, (0, 7): -2.0, (1, 4): 4.0, (1, 0): -2.0}, {0: -2.0, 1: -1.0})
    pairs = 5 if layout else 4
    linear("qk", d, 2 * pairs * pair_d, noise)
    geo = 8 + (5 if stack_feats else 0) + (2 if rule_feats else 0)
    # 0 the distance down, 1 across, 2 how far they overlap across, 3 down
    linear("pair_geo", geo, pairs, 0.05, {
        (0, 0): -10.0, (0, 1): -2.0, (0, 6): 1.0,
        (1, 3): 60.0, (1, 0): -4.0,
        (2, 2): 100.0,
        (3, 2): 30.0, (3, 3): 30.0, (3, 0): -30.0,
        **({(4, 0): -40.0, (4, 1): -4.0, (4, 7): 3.0} if layout else {}),
    }, {0: 4.0, 1: -4.0, 2: -1.0, 3: -5.0, **({4: 3.0} if layout else {})})
    if layout:
        # headings are big or bold, footers low, long text is text
        linear("cls", d, CLASSES, 0.05, {(0, 7): 5.0, (1, 5): 1.5, (1, 4): 3.0, (2, 5): 2.0, (2, 4): 1.0, (4, 6): 3.0, (6, 1): 8.0, (6, 0): 2.0, (3, 6): -4.0,
                                         (5, 7): 3.0, (5, 6): 1.0, (7, 7): 2.0},
               {0: 0.0, 1: -2.0, 2: -3.0, 4: -3.0, 6: -2.5, 3: 0.0})
    if order:
        linear("ord_qk", d, 2 * pair_d, noise)
        linear("ord_geo", geo, 1, 0.05, {(0, 5): -4.0, (0, 4): -2.0}, {0: 0.0})
    if pair_bias:
        linear("attn_geo.0", geo, 8)
        linear("attn_geo.2", 8, layers * heads)
    if pair_ref:
        w = 6
        linear("pair_ref.inp.0", pairs + geo, w)
        norm("pair_ref.inp.1", w)
        for b in range(2):
            for end in ["", "_in"] if pair_bi else [""]:
                p = f"pair_ref.blocks.{b}"
                norm(f"{p}.norm1{end}", w)
                linear(f"{p}.proj_a{end}", w, 2 * w)
                linear(f"{p}.proj_b{end}", w, 2 * w)
                norm(f"{p}.norm_t{end}", w)
                linear(f"{p}.out_proj{end}", w, w)
                linear(f"{p}.out_gate{end}", w, w)
            norm(f"{p}.norm2", w)
            linear(f"{p}.mlp.0", w, 2 * w)
            linear(f"{p}.mlp.2", 2 * w, w)
        norm("pair_ref.norm", w)
        linear("pair_ref.out", w, pairs)
    for i in range(layers):
        p = f"enc.layers.{i}"
        attention(f"{p}.self_attn", d)
        linear(f"{p}.linear1", d, 2 * d)
        linear(f"{p}.linear2", 2 * d, d)
        norm(f"{p}.norm1", d)
        norm(f"{p}.norm2", d)
    if axial:
        # 7 more numbers a cell: whether it has text, and its place and size
        linear("axial.cell_proj", d + 7, d, noise, {(0, d): 1.0, (1, d + 2): 2.0})
        for b in range(axial):
            p = f"axial.blocks.{b}"
            for k in ("rn", "cn", "fn"): norm(f"{p}.{k}", d)
            for k in ("ra", "ca"): attention(f"{p}.{k}", d)
            linear(f"{p}.ff.0", d, 2 * d)
            linear(f"{p}.ff.2", 2 * d, d)
        # cells to join are next to an empty one; headers are at the top
        linear("axial.merge_r", 2 * d, 1, 0.2, {(0, d): -3.0}, {0: 0.5})
        linear("axial.merge_d", 2 * d, 1, 0.2, {(0, d): -3.0}, {0: 0.0})
        linear("axial.hdr", d, 1, 0.2, {(0, 1): -4.0}, {0: 1.0})
    if img:
        c = img["c"]

        def conv(name, norm_name, outs, ins, size):
            add(f"{name}.weight", (outs, ins, size, size), 1.0 / size)
            norm(norm_name, outs)
            add(f"{norm_name}.running_mean", (outs,))
            add(f"{norm_name}.running_var", (outs,), mean=0.5)

        def split_conv(name, ins, outs):
            conv(f"{name}.0", f"{name}.1", ins, 1, 3)
            conv(f"{name}.3", f"{name}.4", outs, ins, 1)

        if img["fpn"]:
            conv("img.s2.0", "img.s2.1", 3, 1, 3)
            split_conv("img.s4", 3, 4)
            split_conv("img.s8.0", 4, c)
            split_conv("img.s8.1", c, c)
            # LiteParse takes 96 for granted
            split_conv("img.s16.0", c, 96)
            split_conv("img.s16.1", 96, 96)
            add("img.lat16.weight", (c, 96, 1, 1), 0.1)
            add("img.strip_h.weight", (2, c, 1, 1), 0.4)
            add("img.strip_v.weight", (2, c, 1, 1), 0.4)
            split_conv("img.fuse", c + 4, c)
        else:
            conv("img.cnn.0", "img.cnn.1", 3, 1, 8)
            conv("img.cnn.3.0", "img.cnn.3.1", 3, 3, 3)
            conv("img.cnn.4.0", "img.cnn.4.1", c, 3, 3)
            conv("img.cnn.5.0", "img.cnn.5.1", c, c, 3)
        linear("img.unit.0", 12 * c, d)
        linear("img.unit.2", d, d)
        for i in range(img["xattn"]):
            attention(f"img.attn.{i}", d)
            norm(f"img.norm.{i}", d)
        if img["xattn"]: linear("img.tok", 96 if img["fpn"] else c, d)
    cfg = dict(d=d, layers=layers, heads=heads, pair_d=pair_d, stack_feats=stack_feats, rule_feats=rule_feats, layout=layout,
               n_cls=CLASSES if layout else 0, pair_bias=pair_bias, pair_ref=pair_ref, pair_bi=pair_bi, text_feats=text_feats)
    if img: cfg["img"] = {**img, "side": 1024}
    entries, data = [], []
    for name, (shape, v) in tensors.items():
        entries.append(dict(name=name, shape=shape, offset=len(data)))
        data += v
    header = json.dumps(dict(cfg=cfg, feat_dim=feat_dim, tensors=entries)).encode()
    return b"TNET" + struct.pack("<I", len(header)) + header + struct.pack(f"<{len(data)}f", *data)


def write(directory, names=None):
    """Writes the models and returns their paths by name."""
    out = {name: pathlib.Path(directory) / f"{name}.bin" for name in names or MODELS}
    for name, path in out.items(): path.write_bytes(make(**MODELS[name]))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    for path in write(sys.argv[1], sys.argv[2:]).values(): print(path)
