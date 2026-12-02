import json
import re
import sys

import config

POLA_ID_CHUNK = re.compile(r"^S\d+_c\d+$")
POLA_KODE_SUMBER = re.compile(r"^(S\d+)")
MAKS_KARAKTER = 1000
NAMA_SUMBER = {
    "S0": "Daftar Aturan Final K05",
    "S1": "SOP Pendakian TN Gunung Rinjani Revisi VI 2025",
    "S2": "House Rules K05",
}
POLA_BARIS_SIGN = [
    re.compile(r"^Dokumen ini telah ditandatangani secara elektronik"),
    re.compile(r"^yang diterbitkan oleh Balai Besar Sertifikasi Elektronik"),
    re.compile(r"^\d+\s*/\s*\d+$"),
    re.compile(r"^Powered by TCPDF"),
    re.compile(r"^\$\{ttd\}$"),
]

# BAB > huruf (A.) > romawi (IV.) > HR-xx.
POLA_BAB = re.compile(r"^BAB\s+([IVX]+)\.?$")
POLA_HURUF = re.compile(r"^([A-D])\.\s+([A-Z].{0,50})$")
POLA_ROMAWI = re.compile(r"^(I|II|III|IV|V|VI|VII|VIII|IX|X|XI)\.\s+(\S.{0,60})$")
POLA_HR = re.compile(r"^(HR-\d+)\s+(.*)$")
POLA_ITEM = re.compile(r"^(\d+)\s?\.\s*(\S.*)$")
POLA_SUBBUTIR = re.compile(r"^([a-z]\.|\d+\)|[ivx]+\.|-)\s")
JUDUL_TAMBAHAN = {
    "Kegiatan pendakian dapat dilakukan dengan ketentuan sebagai berikut :":
        ("subjudul", "Ketentuan Kegiatan Pendakian"),
    "c. Pelayanan di Kantor Balai": ("huruf", "C. Pelayanan di Kantor Balai"),
    "d. Lain-lain": ("huruf", "D. Lain-lain"),
}

def _baca_pdf(path):
    from pypdf import PdfReader
    baris = []
    for no_hal, halaman in enumerate(PdfReader(str(path)).pages, start=1):
        for b in (halaman.extract_text() or "").splitlines():
            b = re.sub(r"\s+", " ", b).strip()
            if not b or any(p.match(b) for p in POLA_BARIS_SIGN):
                continue
            baris.append((b, no_hal))
    return baris

def _gabung_baris(daftar_baris):
    teks = ""
    for b in daftar_baris:
        if not teks:
            teks = b
        elif teks.endswith("-") and not teks.endswith(" -"):
            teks += b
        elif POLA_SUBBUTIR.match(b) or POLA_ITEM.match(b):
            teks += "\n" + b
        else:
            teks += " " + b
    return teks.strip()

def _parse_struktur(baris):
    bagian = []
    jejak = {"bab": None, "huruf": None, "romawi": None, "sub": None}
    sekarang = None
    tunggu_judul_bab = None

    def mulai_bagian():
        nonlocal sekarang
        crumbs = [v for k in ("bab", "huruf", "romawi", "sub") if (v := jejak[k])]
        sekarang = {"crumbs": crumbs, "butir": [], "terakhir": 0}
        bagian.append(sekarang)

    def tambah_baris(teks, hal):
        if sekarang is None:
            mulai_bagian()
        m = POLA_ITEM.match(teks)
        nomor = int(m.group(1)) if m else None
        if nomor is not None and nomor == sekarang["terakhir"] + 1:
            sekarang["butir"].append({"nomor": nomor, "baris": [teks], "hal": {hal}})
            sekarang["terakhir"] = nomor
        else:
            if not sekarang["butir"]:
                sekarang["butir"].append({"nomor": None, "baris": [], "hal": set()})
            sekarang["butir"][-1]["baris"].append(teks)
            sekarang["butir"][-1]["hal"].add(hal)

    for teks, hal in baris:
        if tunggu_judul_bab:
            jejak.update(bab=f"BAB {tunggu_judul_bab} {teks.title()}", huruf=None, romawi=None, sub=None)
            tunggu_judul_bab = None
            mulai_bagian()
            continue
        if teks in JUDUL_TAMBAHAN:
            tingkat, nama = JUDUL_TAMBAHAN[teks]
            if tingkat == "huruf":
                jejak.update(huruf=nama, romawi=None, sub=None)
            else:
                jejak["sub"] = nama
            mulai_bagian()
            continue
        if m := POLA_BAB.match(teks):
            tunggu_judul_bab = m.group(1)
            continue
        if (m := POLA_HURUF.match(teks)) and jejak["bab"]:
            jejak.update(huruf=teks, romawi=None, sub=None)
            mulai_bagian()
            continue
        if (m := POLA_ROMAWI.match(teks)) and jejak["bab"]:
            jejak.update(romawi=teks, sub=None)
            mulai_bagian()
            continue
        if m := POLA_HR.match(teks):
            jejak.update(bab=f"{m.group(1)} {m.group(2).strip()}", huruf=None, romawi=None, sub=None)
            mulai_bagian()
            continue
        tambah_baris(teks, hal)

    return [b for b in bagian if any(bt["baris"] for bt in b["butir"])]


def _pecah_butir_panjang(butir):
    teks = _gabung_baris(butir["baris"])
    if len(teks) <= MAKS_KARAKTER:
        return [teks]
    baris_teks = teks.split("\n")
    pembuka = baris_teks[0]
    if len(pembuka) > MAKS_KARAKTER // 2:
        pembuka_konteks = ""
    else:
        pembuka_konteks = pembuka + " (lanjutan)\n"
    potongan, sekarang = [], pembuka
    subjudul = None  # sub-butir pendek berakhiran ':' (mis. "b. Trekking Organizer (TO):")
    for b in baris_teks[1:]:
        m_huruf = re.match(r"^([a-z])\.\s", b)
        if subjudul and m_huruf and m_huruf.group(1) > subjudul[0]:
            subjudul = None
        if len(sekarang) + len(b) + 1 > MAKS_KARAKTER and sekarang.strip() not in ("", pembuka_konteks.strip()):
            potongan.append(sekarang)
            konteks = pembuka_konteks
            if subjudul:
                konteks += subjudul + " (lanjutan)\n"
            sekarang = konteks + b
        else:
            sekarang += "\n" + b
        if re.match(r"^[a-z]\.\s.{0,60}:$", b):
            subjudul = b
    potongan.append(sekarang)
    hasil = []
    for p in potongan:
        hasil.extend(_pecah_per_kalimat(p) if len(p) > MAKS_KARAKTER * 1.3 else [p])
    return hasil

def _pecah_per_kalimat(teks):
    kalimat = re.split(r"(?<=[.;:])\s+", teks)
    hasil, sekarang = [], ""
    for k in kalimat:
        if sekarang and len(sekarang) + len(k) + 1 > MAKS_KARAKTER:
            hasil.append(sekarang)
            sekarang = k
        else:
            sekarang = f"{sekarang} {k}".strip()
    if sekarang:
        hasil.append(sekarang)
    return hasil

def _rentang(nilai):
    nilai = sorted(nilai)
    if not nilai:
        return ""
    return str(nilai[0]) if nilai[0] == nilai[-1] else f"{nilai[0]}-{nilai[-1]}"

def _chunk_dari_bagian(kode, daftar_bagian):
    nama = NAMA_SUMBER.get(kode, kode)
    hasil = []
    for bagian in daftar_bagian:
        unit = []  # (teks, nomor_butir, halaman)
        for butir in bagian["butir"]:
            for teks in _pecah_butir_panjang(butir):
                unit.append((teks, butir["nomor"], butir["hal"]))

        kelompok, sekarang, panjang = [], [], 0
        for u in unit:
            if sekarang and panjang + len(u[0]) > MAKS_KARAKTER:
                kelompok.append(sekarang)
                sekarang, panjang = [], 0
            sekarang.append(u)
            panjang += len(u[0]) + 1
        if sekarang:
            kelompok.append(sekarang)

        for kel in kelompok:
            nomor = {u[1] for u in kel if u[1] is not None}
            halaman = set().union(*(u[2] for u in kel))
            header = [nama]
            if bagian["crumbs"]:
                header.append(" > ".join(bagian["crumbs"]))
            if nomor:
                header.append(f"angka {_rentang(nomor)}")
            if halaman:
                header.append(f"hlm. {_rentang(halaman)}")
            badan = "\n".join(u[0] for u in kel)
            hasil.append(f"[{' | '.join(header)}]\n{badan}")
    return hasil


def _chunk_pdf(kode, path):
    return _chunk_dari_bagian(kode, _parse_struktur(_baca_pdf(path)))

def _chunk_markdown(kode, path):
    # Markdown dipecah per judul '## '. Untuk daftar aturan, satu aturan = satu chunk
    nama = NAMA_SUMBER.get(kode, kode)
    teks = path.read_text(encoding="utf-8")
    bagian = re.split(r"^## +", teks, flags=re.MULTILINE)
    hasil = []
    pembuka = bagian[0].strip()
    if pembuka:
        judul = re.sub(r"^#\s*", "", pembuka.splitlines()[0]).strip()
        isi = "\n".join(pembuka.splitlines()[1:]).strip()
        hasil.append(f"[{nama} | Pendahuluan]\n{judul}\n{isi}".strip())
    for b in bagian[1:]:
        baris = b.strip().splitlines()
        judul = baris[0].strip()
        isi = "\n".join(x for x in baris[1:] if x.strip())
        if judul.startswith("R") and judul[1:].isdigit():
            isi = f"Aturan {judul}: {isi}"
        hasil.append(f"[{nama} | {judul}]\n{isi}")
    return hasil

def _chunk_teks(kode, path):
    nama = NAMA_SUMBER.get(kode, kode)
    paragraf = [p.strip() for p in re.split(r"\n\s*\n", path.read_text(encoding="utf-8")) if p.strip()]
    return [f"[{nama}]\n{t}" for t in _pecah_per_kalimat("\n".join(paragraf))]

PEMBACA = {".pdf": _chunk_pdf, ".md": _chunk_markdown, ".txt": _chunk_teks}

def bangun_chunk(path_sumber):
    """
    Baca seluruh dokumen di folder data/sumber, lalu pecah menjadi chunk.

    Keluaran berupa list of dict dengan kolom berikut.
        id      ID chunk berformat kode sumber dan nomor chunk, misalnya "S1_c03"
        sumber  kode sumber, misalnya "S1", diambil dari awal nama berkas
        teks    isi chunk

    Strategi: chunking berbasis struktur dokumen.
      - S0 (daftar aturan, Markdown): satu aturan Rxx = satu chunk.
      - S1 (SOP, PDF): footer tanda tangan elektronik dan nomor halaman dihapus, 
        lalu pecah per bagian (BAB > A./B. > I./II. ...). Di dalam bagian,
        butir bernomor dikemas utuh ke chunk <= MAKS_KARAKTER karakter
        butir yang terlalu panjang dipecah pada batas sub-butir (a., b., ...).
      - S2 (House Rules, PDF): satu butir HR-xx = satu chunk.
    Setiap chunk diawali header breadcrumb [sumber | bab > bagian | angka | hlm.]
    """
    chunks = []
    for path in sorted(path_sumber.iterdir()):
        m = POLA_KODE_SUMBER.match(path.name)
        pembaca = PEMBACA.get(path.suffix.lower())
        if not m or not pembaca:
            continue
        kode = m.group(1)
        nomor_awal = sum(1 for c in chunks if c["sumber"] == kode)
        for i, teks in enumerate(pembaca(kode, path), start=nomor_awal + 1):
            chunks.append({"id": f"{kode}_c{i:02d}", "sumber": kode, "teks": teks})
    return chunks


def simpan_chunk(chunks, path=config.PATH_CHUNKS):
    validasi_chunk(chunks)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")


def muat_chunk(path=config.PATH_CHUNKS):
    if not path.exists():
        raise FileNotFoundError(f"{path} belum ada. Jalankan 'python src/korpus.py' terlebih dahulu.")
    with open(path, encoding="utf-8") as f:
        chunks = [json.loads(baris) for baris in f if baris.strip()]
    validasi_chunk(chunks)
    return chunks


def validasi_chunk(chunks):
    ids = set()
    for i, chunk in enumerate(chunks):
        for kolom in ("id", "sumber", "teks"):
            if kolom not in chunk:
                raise ValueError(f"Chunk ke-{i} tidak memiliki kolom '{kolom}'")
        if not POLA_ID_CHUNK.match(chunk["id"]):
            raise ValueError(f"ID chunk '{chunk['id']}' tidak sesuai format, contoh yang benar S1_c03")
        if not chunk["id"].startswith(chunk["sumber"] + "_"):
            raise ValueError(f"ID chunk '{chunk['id']}' tidak sesuai dengan sumber '{chunk['sumber']}'")
        if chunk["id"] in ids:
            raise ValueError(f"ID chunk '{chunk['id']}' muncul lebih dari sekali")
        ids.add(chunk["id"])


if __name__ == "__main__":
    chunks = bangun_chunk(config.PATH_SUMBER)
    simpan_chunk(chunks)
    print(f"{len(chunks)} chunk disimpan ke {config.PATH_CHUNKS}", file=sys.stderr)
