import json
import re
import sys

import config
import prolog_eval

POSITIF = {"ya", "boleh", "dapat", "diizinkan", "diperbolehkan", "sah", "valid", "benar", "memenuhi", "sesuai"}
NEGATIF = {"tidak", "bukan", "tidak boleh", "dilarang", "tidak valid", "tidak sesuai", "belum", "tidak memenuhi"}

def _arah_jawaban(keluaran):
    if keluaran.get("abstain"):
        return None
    teks = (keluaran.get("jawaban") or "").strip().lower()
    awal = re.sub(r"[^a-z ]", " ", teks).split()
    if not awal:
        return None
    dua = " ".join(awal[:2])
    if awal[0] in ("tidak", "bukan", "belum"):
        return False
    if dua in NEGATIF:
        return False
    if awal[0] in POSITIF:
        return True
    if "tidak" in awal[:4]:
        return False
    return None

def _peta_kueri(path=config.PATH_KUERI_PROLOG):
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def _pilih_kueri(pertanyaan_item, keluaran):
    qid = pertanyaan_item.get("id")
    peta = _peta_kueri()
    if qid in peta:
        return peta[qid]["individu"], peta[qid]["kelas"]
    return None, None

def verifikasi(pertanyaan_item, keluaran):
    individu, kelas = _pilih_kueri(pertanyaan_item, keluaran)
    if not individu:
        return None

    hasil_prolog = prolog_eval.classify(individu, kelas)
    if hasil_prolog.get("hasil") is None:
        return None

    arah = _arah_jawaban(keluaran)
    bertentangan = arah is not None and arah != hasil_prolog["hasil"]
    return {
        "pertanyaan_id": pertanyaan_item.get("id"),
        "kueri": f"classify({individu}, {kelas})",
        "hasil_prolog": hasil_prolog["hasil"],
        "arah_jawaban_rag": arah,
        "bertentangan": bertentangan,
        "alasan_prolog": hasil_prolog.get("alasan"),
    }

def main():
    with open(config.PATH_HASIL, encoding="utf-8") as f:
        daftar = json.load(f)

    hasil = []
    for item in daftar:
        r = verifikasi(item, item.get("rag", {}))
        if r is not None:
            hasil.append(r)
            status = "BERTENTANGAN" if r["bertentangan"] else "konsisten"
            print(f"{item['id']}: {status} (prolog={r['hasil_prolog']}, rag={r['arah_jawaban_rag']})",
                  file=sys.stderr)

    with open(config.PATH_HASIL_NEUROSIMBOLIK, "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=2)
    jumlah = sum(1 for h in hasil if h["bertentangan"])
    print(f"Verifikasi neuro-simbolik: {jumlah} bertentangan dari {len(hasil)} pertanyaan "
          f"-> {config.PATH_HASIL_NEUROSIMBOLIK}", file=sys.stderr)

if __name__ == "__main__":
    main()
