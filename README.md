# K05_M2 – Sistem RAG Kepatuhan Pendakian TN Gunung Rinjani

Tugas Besar IF4070 Representasi Pengetahuan dan Penalaran, Milestone 2. Sistem retrieval-augmented generation (RAG) berbasis Qwen yang menjawab pertanyaan seputar SOP Pendakian TN Gunung Rinjani, lengkap dengan sitasi chunk, rantai penalaran yang merujuk ID aturan, dan kemampuan menolak menjawab (abstain).

## Identitas Kelompok

| | |
| --- | --- |
| Nomor kelompok | K05 |
| Anggota | 13523023 Muhammad Aufa Farabi<br>13523045 Nadhif Radityo Nugroho<br>13523079 Nayla Zahira |
| Model Qwen | qwen3:8b (8B parameter) |
| Model embedding | bge-m3 (567M parameter) |
| Tautan video | https://drive.google.com/file/d/1oqD9_QRqFg_mYMqY-urGE8j8WY3N6ruu/view?usp=sharing |

Konfigurasi: temperature 0, mode berpikir Qwen dimatikan, keluaran JSON, 5 chunk per pertanyaan. Seluruh konfigurasi ada di `src/config.py`.

## Persiapan

Kebutuhan:
- Python 3.10 atau lebih baru
- [Ollama](https://ollama.com/download)
- [SWI-Prolog](https://www.swi-prolog.org/download/stable), hanya untuk eksperimen Prolog dan verifikasi neuro-simbolik
- Neo4j, opsional, hanya untuk eksperimen retrieval berbasis graf

```bash
git clone --recurse-submodules https://github.com/naylzhra/K05_M2.git
cd K05_M2
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Jalankan Ollama di terminal terpisah, lalu unduh model:

```bash
ollama serve
ollama pull qwen3:8b
ollama pull bge-m3
```

Uji koneksi:

```bash
python src/llm.py
```

## Menjalankan Sistem

`data/chunks.jsonl` sudah tersedia di repositori. Untuk membangunnya ulang dari `data/sumber/`:

```bash
python src/korpus.py
```

Bertanya ke sistem:

```bash
python src/ask.py "pertanyaan"                              # RAG lengkap
python src/ask.py "pertanyaan" --tanpa-retrieval            # Qwen tanpa konteks
python src/ask.py "pertanyaan" --kecualikan S1_c03 S0_c01   # RAG tanpa chunk tertentu
```

Embedding chunk dihitung saat pertanyaan pertama dan disimpan di `indeks/` (tidak dimasukkan ke repositori), sehingga pertanyaan pertama lebih lama.

Antarmuka percakapan berbasis web dengan sitasi yang dapat diklik:

```bash
python src/ui.py    # http://localhost:8000
```

## Menjalankan Eksperimen

| Eksperimen | Perintah | Hasil |
| --- | --- | --- |
| Jawaban RAG dan tanpa retrieval untuk seluruh pertanyaan | `python src/evaluasi.py` | `eval/hasil_evaluasi.json` |
| Kueri `classify/2` pada basis pengetahuan Prolog Milestone 1 | `python src/prolog_eval.py` | `eval/hasil_prolog.json` |
| Tabel perbandingan tiga sistem | `python src/tabel.py` | `eval/tabel_perbandingan.json` |
| Uji faithfulness | `python src/uji_faithfulness.py` | `eval/hasil_faithfulness.json` |
| Perbandingan strategi retrieval | `python src/uji_retrieval.py` | `eval/hasil_retrieval.json` |
| Verifikasi neuro-simbolik | `python src/neurosimbolik.py` | `eval/hasil_neurosimbolik.json` |

Catatan:
- `evaluasi.py` dan `uji_faithfulness.py` melewati pertanyaan yang sudah punya hasil dan mempertahankan kolom penilaian manual, sehingga aman dijalankan ulang.
- `python src/evaluasi.py --segarkan-prolog` memperbarui kolom Prolog tanpa memanggil model bahasa.
- `python src/uji_faithfulness.py --ringkasan` hanya mencetak tabel dari hasil yang ada.
- Retrieval berbasis graf memerlukan Neo4j yang berjalan. Atur `NEO4J_URI`, `NEO4J_USER`, dan `NEO4J_PASSWORD` bila berbeda dari bawaan, lalu bangun grafnya dengan `python src/graf_pengetahuan.py`.

## Struktur

```
src/
  config.py              konfigurasi model, path, dan jumlah chunk
  llm.py                 koneksi ke Ollama, fungsi chat() dan embed()
  korpus.py              chunking berbasis struktur dokumen -> data/chunks.jsonl
  retrieval.py           retrieval hibrida BM25 + bge-m3 dengan Reciprocal Rank Fusion
  rag.py                 ambil_chunk, prompt, buat_jawaban, validasi sitasi dan ID aturan
  format_keluaran.py     validasi format keluaran (starter kit)
  ask.py                 antarmuka command line (starter kit)
  ui.py                  antarmuka percakapan berbasis web
  evaluasi.py            menjalankan seluruh pertanyaan evaluasi
  prolog_eval.py         menjalankan kueri classify/2 di basis pengetahuan Milestone 1
  nilai.py               alat bantu penilaian
  tabel.py               tabel akurasi tiga sistem
  uji_faithfulness.py    uji faithfulness dengan --kecualikan
  uji_retrieval.py       perbandingan strategi retrieval
  perluasan_kueri.py     perluasan kueri dengan ontologi Milestone 1
  graf_pengetahuan.py    graf pengetahuan Neo4j
  neurosimbolik.py       verifikasi jawaban RAG dengan Prolog
data/
  sumber/                S0 daftar aturan, S1 SOP Pendakian, S2 house rules
  ontologi/              ontologi OWL Milestone 1
  chunks.jsonl           116 chunk (id, sumber, teks)
eval/
  pertanyaan.json        33 pertanyaan evaluasi
  hasil_*.json           hasil eksperimen
doc/
  K05_M2_Laporan.pdf     laporan
milestone-1/             submodule basis pengetahuan Prolog Milestone 1
```
