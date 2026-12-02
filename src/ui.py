import html
import json
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import config
import korpus
from ask import jalankan

CHUNKS = {c["id"]: c for c in korpus.muat_chunk()}

def _esc(t):
    return html.escape(str(t if t is not None else ""))

HALAMAN = """<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<title>K05 RAG - Kepatuhan Pendakian TN Gunung Rinjani</title>
<style>
 body{{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:920px;margin:2rem auto;padding:0 1rem;color:#1a1a1a}}
 h1{{font-size:1.25rem}} h2{{font-size:1rem;margin:1.2rem 0 .4rem}}
 form{{display:flex;gap:.5rem;margin:1rem 0}}
 input[type=text]{{flex:1;padding:.6rem;border:1px solid #bbb;border-radius:6px;font-size:1rem}}
 button{{padding:.6rem 1rem;border:0;border-radius:6px;background:#0b5fff;color:#fff;font-size:1rem;cursor:pointer}}
 .card{{border:1px solid #ddd;border-radius:8px;padding:1rem;margin:.8rem 0;background:#fafafa}}
 .abstain{{border-left:4px solid #d33}}
 .ok{{border-left:4px solid #2a2}}
 details{{margin:.3rem 0}} summary{{cursor:pointer;color:#0b5fff}}
 .step{{border-left:3px solid #0b5fff;padding-left:.6rem;margin:.5rem 0}}
 .muted{{color:#666;font-size:.9rem}} code{{background:#eee;padding:.1rem .3rem;border-radius:3px}}
</style></head><body>
<h1>Sistem RAG Kepatuhan Pendakian TN Gunung Rinjani (K05)</h1>
<p class="muted">Model {model} &middot; embedding {embed} &middot; temperature {temp}</p>
<form action="/" method="get">
 <input type="text" name="q" placeholder="Tulis pertanyaan..." value="{q}" autofocus>
 <button type="submit">Tanya</button>
</form>
{isi}
</body></html>"""

def _render_hasil(keluaran, peringatan):
    kelas = "abstain" if keluaran.get("abstain") else "ok"
    sitasi = "".join(
        f'<details><summary>{_esc(cid)}</summary><p>{_esc(CHUNKS.get(cid, {}).get("teks", "(chunk tidak ditemukan)"))}</p></details>'
        for cid in keluaran.get("sitasi", [])
    ) or '<span class="muted">tidak ada sitasi</span>'

    langkah = "".join(
        f'<div class="step"><b>{_esc(l.get("klaim"))}</b><br>'
        f'<span class="muted">sitasi: {_esc(", ".join(l.get("sitasi") or [])) or "-"} '
        f'&middot; aturan: {_esc(l.get("aturan") or "-")}</span></div>'
        for l in keluaran.get("langkah_penalaran", [])
    ) or '<span class="muted">tidak ada langkah penalaran</span>'

    terambil = "".join(
        f'<details><summary>{_esc(cid)}</summary><p>{_esc(CHUNKS.get(cid, {}).get("teks", ""))}</p></details>'
        for cid in keluaran.get("chunk_terambil", [])
    )

    peringatan_html = ""
    if peringatan:
        peringatan_html = (
            '<div class="card abstain"><b>Peringatan validasi:</b><ul>'
            + "".join(f"<li>{_esc(p)}</li>" for p in peringatan) + "</ul></div>"
        )

    return f"""
<div class="card {kelas}">
 <h2>Jawaban</h2><p>{_esc(keluaran.get("jawaban"))}</p>
 <p class="muted">abstain: {_esc(keluaran.get("abstain"))}</p>
 <h2>Sitasi (klik untuk membuka isi chunk)</h2>{sitasi}
 <h2>Rantai penalaran</h2>{langkah}
 <h2>Chunk yang terambil</h2>{terambil}
</div>{peringatan_html}"""

class Handler(BaseHTTPRequestHandler):

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(parsed.query).get("q", [""])[0]
        isi = ""
        if q.strip():
            try:
                keluaran, peringatan = jalankan(q)
                isi = _render_hasil(keluaran, peringatan)
            except Exception as e:
                isi = f'<div class="card abstain"><b>Gagal menjalankan sistem:</b> {_esc(e)}</div>'

        halaman = HALAMAN.format(
            model=config.MODEL_LLM, embed=config.MODEL_EMBEDDING, temp=config.TEMPERATURE,
            q=_esc(q), isi=isi,
        )
        badan = halaman.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(badan)))
        self.end_headers()
        self.wfile.write(badan)

    def log_message(self, fmt, *args):
        print(f"[ui] {fmt % args}", file=sys.stderr)

def main():
    port = 8000
    print(f"Antarmuka berjalan di http://localhost:{port}", file=sys.stderr)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()

if __name__ == "__main__":
    main()
