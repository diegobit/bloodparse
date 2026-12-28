"""A stand-in for an OCR server on this machine. It doesn't read anything: what it answers is made up from the
picture's digest, so the same picture always gets the same answer.

The address says how it answers:
  /lines     results in LiteParse's own form: lines, some with corners and words
  /worker    the tuples of an EasyOCR or PaddleOCR worker, with words and angles
  /skewed    lines that all lean by the same few degrees, in LiteParse's own form
  /flaky     as /lines, but every page's first request fails with 503
  /half      every other picture, by its digest, is refused with 400
  /status/N  the status N
  /drop, /truncate, /html, /garbage  what broken servers do
  /slow/MS   as /lines, after MS milliseconds; every other request is answered at once with ?race
Each request is noted in `log`: path, picture digest, fields and headers."""
import hashlib
import json
import math
import random
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WORDS = ("Invoice total amount due payment terms net thirty days Quantity unit price description of goods 42.50 "
         "1,204.00 17% 2024-03-01 the and with from Berlin Zürich naïve 東京 請求書 счёт figure shows results "
         "| l I 0 O a x @ # page 3 of 12 REF-8841 e.g. (see above) https://example.org *note* _a_ <b> & $5").split(" ")


def form_parts(head, body):
    """The parts of a multipart body: (name parameter, file name, value) of each, in order."""
    kind = next(v for k, v in head if k.lower() == "content-type" and v.startswith("multipart/form-data"))
    boundary = kind.split("boundary=")[1].encode()
    assert body.endswith(b"\r\n--" + boundary + b"--\r\n"), "the form doesn't end as it should"
    out = []
    for part in (b"\r\n" + body)[: -len(boundary) - 8].split(b"\r\n--" + boundary + b"\r\n")[1:]:
        lines, value = part.split(b"\r\n\r\n", 1)
        out.append((lines.decode(), value))
    return out


def corners(x, y, w, h, deg):
    """The corners of a box turned clockwise about its middle, top left first."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    mx, my = x + w / 2, y + h / 2
    return [[round(mx + dx * c - dy * s, 2), round(my + dx * s + dy * c, 2)]
            for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


def bounds(p):
    return [min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p)]


def made_up_lines(png, skewed):
    """Lines of text over the page: (corners, text, confidence, words, clockwise angle)."""
    width, height = struct.unpack(">II", png[16:24])
    r = random.Random(hashlib.sha256(png).hexdigest() + str(skewed))
    lean = r.choice([-1, 1]) * r.uniform(1.5, 12) if skewed else 0
    out = []
    size = max(8, min(width, height) // r.randint(28, 60))
    y = size * 2
    while y < height - size * 2 and len(out) < 60:
        x = r.choice([size, size * 2, width * 0.3, width * 0.55])
        for _ in range(r.randint(1, 3)):
            if x > width * 0.9:
                break
            words = [r.choice(WORDS) for _ in range(r.randint(1, 7))]
            h = size * r.uniform(0.8, 1.2)
            w = min(sum(len(t) + 1 for t in words) * h * 0.5, width - x)
            turn = lean if skewed else (r.choice([90, -90, 180]) if r.random() < 0.04 else 0)
            at, boxes = x, []
            for t in words:
                ww = w * (len(t) + 1) / sum(len(t) + 1 for t in words)
                boxes.append((corners(at, y, ww * 0.95, h, 0), t))
                at += ww
            out.append((corners(x, y, w, h, turn), " ".join(words), round(r.uniform(0.02, 1), 4), boxes, turn))
            x += w + size * r.uniform(1, 6)
        y += size * r.uniform(1.2, 2.6)
    return out


def answer_lines(png, skewed=False):
    results = []
    for i, (quad, text, conf, words, turn) in enumerate(made_up_lines(png, skewed)):
        one = {"text": text, "bbox": bounds(quad), "confidence": conf}
        if turn or i % 3 == 0:
            one["polygon"] = quad
        if i % 4 == 1:
            one["polygon"] = None if not turn else quad
            one["words"] = [{"text": t, "bbox": bounds(q)} for q, t in words]
        results.append(one)
    return {"results": results}


def answer_worker(png):
    lines = made_up_lines(png, False)
    out = {"document_angle": 0, "result": [[quad, text, conf] for quad, text, conf, _, _ in lines]}
    if png[-9] % 4:  # one of the checksum's bytes
        out["words"] = [[{"bbox": q, "text": t, "confidence": conf} for q, t in words] for _, _, conf, words, _ in lines]
    if png[-9] % 3:
        out["result_meta"] = [{"r": turn} if turn else {} for *_, turn in lines]
    return out


class StandIn(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.log, self.lock, self.busy, self.most_busy = [], threading.Lock(), 0, 0
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def url(self, path):
        return f"http://127.0.0.1:{self.server_port}{path}"

    def take_log(self):
        with self.lock:
            out, self.log = self.log, []
            self.most_busy = 0
        return out

    def handle_error(self, request, client_address):
        pass  # a client that hung up


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def body(self):
        if self.headers.get("Transfer-Encoding", "").lower() != "chunked":
            return self.rfile.read(int(self.headers.get("Content-Length", 0)))
        out = b""
        while n := int(self.rfile.readline(), 16):
            out += self.rfile.read(n)
            self.rfile.readline()
        self.rfile.readline()
        return out

    def do_GET(self):
        self.reply(200, json.dumps({"results": []}).encode())

    def do_POST(self):
        s = self.server
        path = self.path.split("?")[0]
        parts = form_parts(self.headers.items(), self.body())
        png = parts[0][1]
        note = {"path": self.path, "image": hashlib.sha256(png).hexdigest(), "time": time.time(),
                "parts": [parts[0][0]] + [h + "=" + v.decode("utf-8", "replace") for h, v in parts[1:]],
                "headers": {k.lower(): v for k, v in self.headers.items()}}
        with s.lock:
            before = sum(e["image"] == note["image"] for e in s.log)
            s.log.append(note)
            count = len(s.log)
            s.busy += 1
            s.most_busy = max(s.most_busy, s.busy)
        try:
            self.answer(path, png, before, count)
        finally:
            with s.lock:
                s.busy -= 1

    def answer(self, path, png, before, count):
        if path.startswith("/status/"):
            return self.reply(int(path[8:]), b"no")
        if path.startswith("/redirect/"):
            return self.reply(int(path[10:]), b"moved", ("Location", "/lines"))
        if path == "/flaky" and before == 0:
            return self.reply(503, b"busy")
        if path == "/half" and hashlib.sha256(png).digest()[0] % 2:
            return self.reply(400, b"no")
        if path == "/drop":
            self.close_connection = True
            return self.connection.shutdown(2)
        if path == "/truncate":
            self.close_connection = True
            return self.wfile.write(b'HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n{"res')
        if path == "/garbage":
            self.close_connection = True
            return self.wfile.write(b"hello\r\n\r\n")
        if path == "/html":
            return self.reply(200, b"<html>not a server for OCR</html>")
        if path.startswith("/slow/") and not (self.path.endswith("?race") and count % 2 == 0):
            time.sleep(int(path[6:]) / 1000)
        out = answer_worker(png) if path == "/worker" else answer_lines(png, path == "/skewed")
        self.reply(200, json.dumps(out, ensure_ascii=False).encode())

    def reply(self, status, body, *headers):
        # LiteParse shows this name, and Python's differs from the usual one
        self.send_response(status, "I'm a teapot" if status == 418 else None)
        for k, v in (("Content-Length", str(len(body))), *headers):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)
