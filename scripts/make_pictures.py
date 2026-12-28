#!/usr/bin/env python3
"""Make the picture files that scripts/compare_pictures.py reads: make_pictures.py OUT_DIR

Every kind that LiteParse takes, with odd and damaged ones. Needs Pillow and NumPy. The files in fixtures/pictures were
made with Pillow 13.0; another version may pack them differently."""
import io, pathlib, random, struct, sys, zlib
import numpy as np
from PIL import Image, ImageDraw

out = pathlib.Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)
W, H = 61, 47


def save(name, data): (out / name).write_bytes(data)


def packed(image, **how):
    f = io.BytesIO()
    image.save(f, **how)
    return f.getvalue()


# a page with lines, slopes and noise
def drawn(mode, size=(W, H)):
    im = Image.new("RGBA", size, (250, 240, 230, 255))
    d = ImageDraw.Draw(im)
    d.ellipse((5, 5, 40, 40), fill=(200, 30, 60, 128), outline=(0, 0, 0, 255))
    d.text((8, 20), "Abc 12", fill=(10, 20, 200, 255))
    a = np.array(im)
    a[:, size[0] - 15:, :3] = rng.integers(0, 256, (size[1], 15, 3))
    a[:8, :20, 3] = np.arange(20) * 13
    return Image.fromarray(a).convert(mode)


rgb, rgba, grey, bits, pal, cmyk = (drawn(m) for m in ("RGB", "RGBA", "L", "1", "P", "CMYK"))
la = rgba.convert("LA")
wide = rng.integers(0, 65536, (H, W, 4), dtype=np.uint16)


# --- PNG ---
def chunk(name, body): return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))


def png(width, height, depth, color, raw, *before, interlace=0, after=b"", cut=1):
    z = zlib.compress(raw)
    parts = [z[i * len(z) // cut:(i + 1) * len(z) // cut] for i in range(cut)]
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlace)) + b"".join(before) + b"".join(chunk(b"IDAT", p) for p in parts) + after + chunk(b"IEND", b"")


def rows(raw_rows, step):
    """Each row with a filter of its own."""
    done, last = b"", None
    for y, row in enumerate(raw_rows):
        row = np.frombuffer(row, np.uint8).astype(int)
        up = last if last is not None and len(last) == len(row) else np.zeros_like(row)
        left, corner = np.zeros_like(row), np.zeros_like(row)
        left[step:], corner[step:] = row[:-step], up[:-step]
        p = left + up - corner
        a, b, c = abs(p - left), abs(p - up), abs(p - corner)
        paeth = np.where((a <= b) & (a <= c), left, np.where(b <= c, up, corner))
        kind = y % 5
        guess = [0, left, up, (left + up) // 2, paeth][kind]
        done += bytes([kind]) + ((row - guess) & 255).astype(np.uint8).tobytes()
        last = row
    return done


def packed_rows(samples, depth):
    """Rows of whole bytes, from samples as numbers."""
    if depth == 16: return [r.astype(">u2").tobytes() for r in samples]
    if depth == 8: return [r.astype(np.uint8).tobytes() for r in samples]
    return [np.packbits(((r[:, None] >> np.arange(depth - 1, -1, -1)) & 1).astype(np.uint8).ravel()).tobytes() for r in samples]


PASSES = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]


def made_png(array, depth, color, *before, interlaced=False, **how):
    n = array.shape[2]
    step = max(1, n * depth // 8)
    if interlaced:
        raw = b""
        for x, y, dx, dy in PASSES:
            part = array[y::dy, x::dx]
            if part.size: raw += rows(packed_rows(part.reshape(part.shape[0], -1), depth), step)
    else: raw = rows(packed_rows(array.reshape(array.shape[0], -1), depth), step)
    return png(array.shape[1], array.shape[0], depth, color, raw, *before, interlace=int(interlaced), **how)


palette = rng.integers(0, 256, 768, dtype=np.uint8).tobytes()
eight = (wide >> 8).astype(np.uint8)
for color, n, depths in ((0, 1, (1, 2, 4, 8, 16)), (2, 3, (8, 16)), (3, 1, (1, 2, 4, 8)), (4, 2, (8, 16)), (6, 4, (8, 16))):
    for depth in depths:
        a = wide[:, :, :n] >> (16 - depth)
        plte = [chunk(b"PLTE", palette[:3 << depth])] if color == 3 else []
        save(f"png_{color}_{depth}.png", made_png(a, depth, color, *plte))
        save(f"png_{color}_{depth}_interlaced.png", made_png(a, depth, color, *plte, interlaced=True, cut=3))
for n in (1, 2, 3, 5):
    save(f"png_tiny_{n}.png", made_png(eight[:n, :n, :3], 8, 2, interlaced=True))
grey2 = wide[:, :, :1] >> 14
save("png_key_grey.png", made_png(grey2, 2, 0, chunk(b"tRNS", b"\0\2")))
save("png_key_grey_16.png", made_png(np.where(wide[:, :, :1] > 30000, 777, 5), 16, 0, chunk(b"tRNS", struct.pack(">H", 777))))
flat = np.array(rgb).copy()
save("png_key_color.png", made_png(flat, 8, 2, chunk(b"tRNS", struct.pack(">3H", 250, 240, 230))))
save("png_key_short.png", made_png(flat, 8, 2, chunk(b"tRNS", b"\0\1")))
save("png_palette_alpha.png", made_png(wide[:, :, :1] >> 14, 2, 3, chunk(b"PLTE", palette[:12]), chunk(b"tRNS", bytes([0, 128, 255]))))
save("png_palette_short.png", made_png(wide[:, :, :1] >> 12, 4, 3, chunk(b"PLTE", palette[:15])))
save("png_palette_missing.png", made_png(wide[:, :, :1] >> 12, 4, 3))
save("png_dpi.png", made_png(flat, 8, 2, chunk(b"pHYs", struct.pack(">IIB", 11811, 5906, 1))))
save("png_dpi_no_unit.png", made_png(flat, 8, 2, chunk(b"pHYs", struct.pack(">IIB", 11811, 11811, 0))))
save("png_dpi_zero.png", made_png(flat, 8, 2, chunk(b"pHYs", struct.pack(">IIB", 0, 11811, 1))))
save("png_dpi_grey_alpha.png", packed(la, format="PNG", dpi=(200, 200)))
plain = made_png(flat, 8, 2, chunk(b"tEXt", b"Title\0abc"), cut=4)
save("png_cut_in_pixels.png", plain[:len(plain) // 2])
save("png_cut_after_pixels.png", plain[:-12])
save("png_cut_in_end.png", plain[:-6])
save("png_only_start.png", plain[:20])
bad = bytearray(plain); bad[len(plain) // 2] ^= 0x55
save("png_wrong_sum.png", bytes(bad))
bad = bytearray(plain); bad[bad.index(b"Title")] ^= 1
save("png_wrong_sum_of_text.png", bytes(bad))
save("png_few_pixels.png", png(W, H, 8, 2, rows(packed_rows(flat.reshape(H, -1), 8), 3)[:-100]))
save("png_more_pixels.png", png(W, H, 8, 2, rows(packed_rows(flat.reshape(H, -1), 8), 3) + b"x" * 1000))
save("png_few_pixels_alpha.png", png(W, H, 8, 6, rows(packed_rows(eight.reshape(H, -1), 8), 4)[:-100]))
save("png_more_pixels_alpha.png", png(W, H, 8, 6, rows(packed_rows(eight.reshape(H, -1), 8), 4) + b"x" * 1000))
save("png_wrong_filter.png", png(W, H, 8, 6, (b"\7" + b"x" * 4 * W) * H))
for name, w, h, color in (("huge", 100000, 100000, 2), ("huge_alpha", 100000, 100000, 6), ("largest", 0x7FFFFFFF, 0x7FFFFFFF, 6), ("beyond", 0xFFFFFFFF, 0xFFFFFFFF, 6), ("no_width", 0, 5, 2)):
    save(f"png_{name}.png", png(w, h, 8, color, b"\0" * 1000))
save("png_named.jpg", plain)

# --- JPEG ---
for name, im, how in (("color", rgb, {}), ("color_420", rgb, {"subsampling": 2}), ("grey", grey, {}), ("progressive", rgb, {"progressive": True}), ("cmyk", cmyk, {}), ("dpi", rgb, {"dpi": (300, 150)})):
    save(f"jpeg_{name}.jpg", packed(im, format="JPEG", quality=80, **how))
jpeg = packed(rgb, format="JPEG", quality=80, dpi=(300, 300))
at = jpeg.index(b"JFIF\0")
save("jpeg_dpcm.jpg", jpeg[:at + 7] + b"\2" + struct.pack(">HH", 118, 118) + jpeg[at + 12:])
save("jpeg_no_unit.jpg", jpeg[:at + 7] + b"\0" + struct.pack(">HH", 1, 1) + jpeg[at + 12:])
save("jpeg_cut.jpg", jpeg[:len(jpeg) // 2])
save("jpeg_only_start.jpg", jpeg[:30])
save("jpeg_junk_after.jpg", jpeg + b"junk")
exif = Image.Exif(); exif[274] = 6
save("jpeg_turned.jpg", packed(rgb, format="JPEG", exif=exif))
i = next(i for i in range(len(jpeg)) if jpeg[i:i + 2] == b"\xff\xc0")
save("jpeg_huge.jpg", jpeg[:i + 5] + struct.pack(">HH", 65500, 65500) + jpeg[i + 9:])
save("jpeg_no_size.jpg", jpeg[:i + 5] + struct.pack(">HH", 0, 0) + jpeg[i + 9:])

# --- GIF, BMP, WebP ---
save("gif_plain.gif", packed(pal, format="GIF"))
save("gif_interlaced.gif", packed(pal, format="GIF", interlace=1))
save("gif_transparent.gif", packed(pal, format="GIF", transparency=pal.getpixel((0, 30))))
save("gif_frames.gif", packed(pal, format="GIF", save_all=True, append_images=[drawn("P").rotate(180)], duration=100))
gif = packed(pal, format="GIF")
save("gif_cut.gif", gif[:len(gif) // 2])
save("gif_junk_after.gif", gif + b"junk")
save("gif_wide_screen.gif", gif[:6] + struct.pack("<HH", 90, 80) + gif[10:])
save("gif_no_end.gif", gif[:-1])
save("gif_huge_screen.gif", gif[:6] + struct.pack("<HH", 65535, 65535) + gif[10:])
for name, im in (("color", rgb), ("grey", grey), ("bits", bits), ("palette", pal), ("alpha", rgba)):
    save(f"bmp_{name}.bmp", packed(im, format="BMP", dpi=(300, 300)))


def bmp(width, height, depth, compression, body, masks=b"", colors=b""):
    head = struct.pack("<IiiHHIIiiII", 40, width, height, 1, depth, compression, len(body), 0, 0, len(colors) // 4, 0) + masks + colors
    return b"BM" + struct.pack("<IHHI", 14 + len(head) + len(body), 0, 0, 14 + len(head)) + head + body


rows16 = b"".join(r.astype("<u2").tobytes() + b"\0" * (-2 * W % 4) for r in wide[:, :, 0])
save("bmp_16.bmp", bmp(W, H, 16, 0, rows16))
save("bmp_565.bmp", bmp(W, H, 16, 3, rows16, struct.pack("<III", 0xF800, 0x7E0, 0x1F)))
save("bmp_4444.bmp", b"BM" + struct.pack("<IHHI", 0, 0, 0, 70) + struct.pack("<IiiHHIIiiII4I", 56, W, H, 1, 16, 3, 0, 0, 0, 0, 0, 0xF00, 0xF0, 0xF, 0xF000) + rows16)
save("bmp_1010102.bmp", b"BM" + struct.pack("<IHHI", 0, 0, 0, 70) + struct.pack("<IiiHHIIiiII4I", 56, W, H, 1, 32, 3, 0, 0, 0, 0, 0, 0x3FF00000, 0xFFC00, 0x3FF, 0xC0000000) + wide[:, :, :2].tobytes())
save("bmp_32_plain.bmp", bmp(W, H, 32, 0, eight.tobytes()))
save("bmp_top_down.bmp", bmp(W, -H, 16, 0, rows16))
save("bmp_rle.bmp", bmp(W, 3, 8, 1, bytes([20, 5, 41, 6, 0, 0, 0, 3, 1, 2, 3, 0, 58, 9, 0, 0, 61, 8, 0, 1]), colors=b"".join(bytes([i, 2 * i, 255 - i, 0]) for i in range(16))))
b = packed(rgb, format="BMP")
save("bmp_cut.bmp", b[:len(b) // 2])
save("bmp_huge.bmp", bmp(60000, 60000, 24, 0, b"x" * 1000))
save("webp_lossless.webp", packed(rgb, format="WEBP", lossless=True))
save("webp_lossless_alpha.webp", packed(rgba, format="WEBP", lossless=True, exact=True))
save("webp_lossy.webp", packed(rgb, format="WEBP", quality=70))
save("webp_lossy_alpha.webp", packed(rgba, format="WEBP", quality=70))
save("webp_frames.webp", packed(rgba, format="WEBP", save_all=True, append_images=[rgb.convert("RGBA").rotate(180)], duration=100, lossless=True))
webp = packed(rgb, format="WEBP", quality=70)
save("webp_cut.webp", webp[:len(webp) // 2])


# --- TIFF ---
# LiteParse stops at tiles with planes of their own, and spoils some with a sample that isn't alpha, so those are only in
# tiff_tests.blood.
SIZES = {1: 1, 3: 2, 4: 4, 7: 1}


def tiff(tags, chunks, end="<", tiled=False, short=0):
    """`tags` are {number: (type, values)}; where the chunks are is added."""
    tags = dict(tags)
    tags[324 if tiled else 273] = (4, [0] * len(chunks))
    tags[325 if tiled else 279] = (4, [len(c) - short for c in chunks])
    base = 8 + 2 + 12 * len(tags) + 4
    extra = b""
    room = sum(len(v) * SIZES[t] + 3 for t, v in tags.values() if len(v) * SIZES[t] > 4)
    at, offsets = base + room, []
    for c in chunks:
        offsets.append(at)
        at += len(c)
    tags[324 if tiled else 273] = (4, offsets)
    entries = b""
    for number, (kind, values) in sorted(tags.items()):
        body = struct.pack(f"{end}{len(values)}{ {1: 'B', 3: 'H', 4: 'I', 7: 'B'}[kind]}", *values)
        if len(body) > 4:
            place, extra = base + len(extra), extra + body
            body = struct.pack(end + "I", place)
        entries += struct.pack(end + "HHI", number, kind, len(values)) + body.ljust(4, b"\0")
    return {"<": b"II", ">": b"MM"}[end] + struct.pack(end + "HI", 42, 8) + struct.pack(end + "H", len(tags)) + entries + b"\0" * 4 + extra.ljust(room, b"\0") + b"".join(chunks)


def differences(row, samples): return np.concatenate([row[:samples], row[samples:] - row[:-samples]])


def float_differences(row, samples):
    b = row.astype(">f4").view(np.uint8).reshape(-1, 4).T.ravel()
    return differences(b, samples).tobytes()



def lzw(data):
    """TIFF's LZW, which makes a code longer one code early."""
    table, codes, last = {bytes([i]): i for i in range(256)}, [(256, 9)], b""
    following, width = 258, 9
    for b in data:
        now = last + bytes([b])
        if now in table: last = now; continue
        codes.append((table[last], width))
        table[now] = following
        following += 1
        if following + 1 > 1 << width and width < 12: width += 1
        if following == 4094:
            codes.append((256, width))
            table, following, width = {bytes([i]): i for i in range(256)}, 258, 9
        last = bytes([b])
    codes += [(table[last], width)] if last else []
    # whoever reads it has added a string for the last code too
    if following + 2 > 1 << width and width < 12: width += 1
    text = "".join(format(c, f"0{w}b") for c, w in codes) + format(257, f"0{width}b")
    return int(text.ljust(-(-len(text) // 8) * 8, "0"), 2).to_bytes(-(-len(text) // 8), "big")


def packbits(data):
    done, i = b"", 0
    while i < len(data):
        n = 1
        while i + n < len(data) and n < 128 and data[i + n] == data[i]: n += 1
        if n > 1: done += bytes([257 - n, data[i]])
        else: done += bytes([0, data[i]])
        i += n
    return done


def made_tiff(array, photometric, compression=1, predictor=1, end="<", tile=None, strip=16, planar=False, extra=(), more={}, pad=True, **how):
    h, w, n = array.shape
    depth = array.dtype.itemsize * 8
    is_float = array.dtype.kind == "f"
    parts = []
    for plane in ([array[:, :, i:i + 1] for i in range(n)] if planar else [array]):
        k = plane.shape[2]
        tw, th = tile or (w, strip)
        for y in range(0, h, th):
            for x in range(0, w, tw):
                part = plane[y:y + th, x:x + tw]
                if tile: part = np.pad(part, ((0, th - part.shape[0]), (0, tw - part.shape[1]), (0, 0)), mode="edge")
                body = b""
                for row in part.reshape(part.shape[0], -1):
                    if predictor == 3: body += float_differences(row, k); continue
                    row = row.view(f"u{array.dtype.itemsize}")
                    if predictor == 2: row = differences(row, k)
                    body += row.astype(f"{end}u{array.dtype.itemsize}").tobytes()
                parts.append({1: bytes, 5: lzw, 8: zlib.compress, 32946: zlib.compress, 32773: packbits}[compression](body))
    tags = {256: (4, [w]), 257: (4, [h]), 258: (3, [depth] * n), 259: (3, [compression]), 262: (3, [photometric]), 277: (3, [n])}
    if predictor > 1: tags[317] = (3, [predictor])
    if planar: tags[284] = (3, [2])
    if extra: tags[338] = (3, list(extra))
    if is_float: tags[339] = (3, [3] * n)
    if tile: tags |= {322: (4, [tile[0]]), 323: (4, [tile[1]])}
    else: tags[278] = (4, [strip])
    return tiff(tags | more, parts, end, tiled=bool(tile), **how)


floats = (rng.random((H, W, 4)) * 1.4 - 0.2).astype(np.float32)
floats[0, 0] = [np.nan, np.inf, -np.inf, 1.0]
for end, e in (("<", "little"), (">", "big")):
    for name, comp in (("plain", 1), ("lzw", 5), ("deflate", 8), ("packbits", 32773)):
        save(f"tiff_{name}_{e}.tiff", made_tiff(np.array(rgb), 2, comp, end=end))
        save(f"tiff_16_{name}_{e}.tif", made_tiff(wide[:, :, :3], 2, comp, 2 if comp in (5, 8) else 1, end=end))
    save(f"tiff_float_{e}.tif", made_tiff(floats[:, :, :3], 2, 8, 1, end=end))
    save(f"tiff_float_differences_{e}.tif", made_tiff(floats[:, :, :3], 2, 8, 3, end=end))
    save(f"tiff_float_plain_differences_{e}.tif", made_tiff(floats, 2, 8, 2, end=end, extra=[2]))
save("tiff_old_deflate.tif", made_tiff(eight[:, :, :3], 2, 32946, 2))
save("tiff_lzw_long.tif", made_tiff(rng.integers(0, 40, (150, 130, 3), dtype=np.uint8), 2, 5, strip=150))
for n, kind, photometric in ((1, "grey", 1), (1, "white_is_zero", 0), (4, "cmyk", 5)):
    save(f"tiff_{kind}.tif", made_tiff(eight[:, :, :n], photometric, 5, 2))
    save(f"tiff_{kind}_16.tif", made_tiff(wide[:, :, :n], photometric, 8, 2, end=">"))
for name, extra in (("alpha", [2]), ("alpha_applied", [1]), ("unknown", [0])):
    save(f"tiff_rgb_{name}.tif", made_tiff(eight, 2, 8, 1, extra=extra))
    save(f"tiff_rgb_{name}_16.tif", made_tiff(wide, 2, 5, 1, extra=extra))
save("tiff_rgba_said_wrong.tif", made_tiff(eight, 2, 8))
save("tiff_grey_alpha.tif", made_tiff(eight[:, :, :2], 1, 8, extra=[2]))
save("tiff_tiles.tif", made_tiff(np.array(rgb), 2, 8, 2, tile=(16, 16)))
save("tiff_tiles_grey_16.tif", made_tiff(wide[:, :, :1], 1, 8, 2, end=">", tile=(32, 16)))
save("tiff_tiles_float.tif", made_tiff(floats[:, :, :3], 2, 8, 3, tile=(16, 32)))
save("tiff_planes.tif", made_tiff(eight[:, :, :3], 2, 5, 2, planar=True))
save("tiff_planes_alpha.tif", made_tiff(wide, 2, 8, planar=True, extra=[2], end=">"))
save("tiff_planes_cmyk.tif", made_tiff(eight, 5, 1, planar=True))
save("tiff_planes_grey.tif", made_tiff(eight[:, :, :1], 1, 5, planar=True))
save("tiff_planes_bits.tif", packed(bits, format="TIFF", tiffinfo={284: 2}))
save("tiff_palette.tif", packed(pal, format="TIFF"))
save("tiff_bits.tif", packed(bits, format="TIFF"))
page = drawn("1", (203, 160))
for name in ("group4", "group3", "tiff_ccitt"): save(f"tiff_fax_{name}.tif", packed(page, format="TIFF", compression=name))
noise = Image.fromarray((rng.random((90, 300)) > 0.5))
save("tiff_fax_noise.tif", packed(noise, format="TIFF", compression="group4"))
sparse = np.ones((120, 6000), bool); sparse[::7, 100:5000] = False; sparse[50:, 2900:2950] = False
fax = packed(Image.fromarray(sparse), format="TIFF", compression="group4", dpi=(200, 100))
save("tiff_fax_wide.tif", fax)
save("tiff_fax_white_is_zero.tif", packed(page, format="TIFF", compression="group4", tiffinfo={262: 0}))
save("tiff_jpeg.tif", packed(rgb, format="TIFF", compression="jpeg"))
save("tiff_jpeg_grey.tif", packed(grey, format="TIFF", compression="jpeg"))
body = packed(rgb, format="JPEG", quality=85)
save("tiff_jpeg_as_rgb.tif", tiff({256: (4, [W]), 257: (4, [H]), 258: (3, [8] * 3), 259: (3, [7]), 262: (3, [2]), 277: (3, [3])}, [body]))
save("tiff_jpeg_grey_whole.tif", tiff({256: (4, [W]), 257: (4, [H]), 258: (3, [8]), 259: (3, [7]), 262: (3, [1])}, [packed(grey, format="JPEG", quality=85)]))
save("tiff_cut.tif", made_tiff(np.array(rgb), 2)[:4000])
save("tiff_cut_deflate.tif", made_tiff(np.array(rgb), 2, 8)[:-300])
save("tiff_size_too_small.tif", made_tiff(np.array(rgb), 2, 1, short=100))
save("tiff_size_too_small_lzw.tif", made_tiff(np.array(rgb), 2, 5, short=100))
save("tiff_size_too_small_deflate.tif", made_tiff(np.array(rgb), 2, 8, short=100))
save("tiff_huge.tif", made_tiff(eight[:, :, :3], 2, 1, more={256: (4, [100000]), 257: (4, [100000]), 278: (4, [100000])}))
save("tiff_largest.tif", made_tiff(eight[:, :, :3], 2, 1, strip=100, more={256: (4, [0xFFFFFFFF]), 257: (4, [0xFFFFFFFF]), 278: (4, [0xFFFFFFFF])}))
save("tiff_huge_tile.tif", made_tiff(eight[:, :, :3], 2, 8, tile=(64, 48), more={322: (4, [0xFFFFFFF0]), 323: (4, [0xFFFFFFF0])}))
save("tiff_no_width.tif", made_tiff(eight[:, :, :3], 2, more={256: (4, [0])}))
save("tiff_no_strips.tif", tiff({256: (4, [W]), 257: (4, [H]), 262: (3, [2])}, []))
save("tiff_pages.tif", packed(drawn("RGB"), format="TIFF", save_all=True, append_images=[drawn("L")]))
save("tiff_dpi.tif", packed(drawn("RGB"), format="TIFF", dpi=(300, 300)))

# --- other ---
save("empty.png", b"")
save("text.png", b"This is no picture.")
save("picture_as.svg", plain)
SVG = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
save("svg_shapes.svg", (SVG + ' width="120" height="80.5"><rect x="10" y="10" width="50" height="30" fill="red" opacity="0.5"/><circle cx="70" cy="40" r="25.3" fill="none" stroke="#08f" stroke-width="3"/><path d="M5 70 Q60 20 115 70" stroke="black" fill="#0a03"/></svg>').encode())
save("svg_gradient.svg", (SVG + ' viewBox="0 0 90 60"><defs><linearGradient id="g"><stop offset="0" stop-color="#f00"/><stop offset="1" stop-color="#00f" stop-opacity="0.2"/></linearGradient><filter id="f"><feGaussianBlur stdDeviation="3"/></filter></defs><rect width="60" height="60" fill="url(#g)"/><circle cx="60" cy="30" r="15" filter="url(#f)"/></svg>').encode())
save("svg_mm.SVG", (SVG + ' width="20mm" height="1cm" viewBox="0 0 40 20"><rect width="40" height="20" fill="#eee"/><g transform="rotate(20)"><rect x="8" width="9" height="9"/></g></svg>').encode())
import base64, gzip
save("svg_picture.svg", (SVG + f' width="80" height="60"><image width="61" height="47" xlink:href="data:image/png;base64,{base64.b64encode(plain).decode()}"/></svg>').encode())
save("svg_gzip.svg", gzip.compress((SVG + ' width="9" height="9"><rect width="5" height="5"/></svg>').encode(), mtime=0))
save("svg_empty.svg", (SVG + ' width="9" height="9"/>').encode())
save("svg_small.svg", (SVG + ' width="0.2" height="0.3"><rect width="5" height="5"/></svg>').encode())
save("svg_no_size.svg", (SVG + ' width="0" height="9"/>').encode())
save("svg_damaged.svg", (SVG + ' width="9" height="9"><rect').encode())
save("svg_not_utf8.svg", b"<svg \xff\xfe\xfa>")
save("svg_bad_gzip.svg", b"\x1f\x8b\x08junk")
save("svg_no_bytes.svg", b"")
