import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import config

SWIPL = shutil.which("swipl") or r"C:\Program Files\swipl\bin\swipl.exe"

TEMPLATE = """\
:- consult('{main}').
:- initialization(main, main).

main :-
    ( classify({individu}, {kelas}) -> Hasil = true ; Hasil = false ),
    format("HASIL:~w~n", [Hasil]),
    ( Hasil == true ->
        ( catch(explain(classify({individu}, {kelas}), Bukti), _, fail)
        -> true ; Bukti = tidak_ada_bukti ),
        format("BUKTI:~w~n", [Bukti])
    ;   ( catch(why_not(classify({individu}, {kelas}), Alasan), _, fail)
        -> format("ALASAN:~w~n", [Alasan]) ; true )
    ),
    halt.
"""

def _jalankan(naskah, timeout=60):
    with tempfile.NamedTemporaryFile("w", suffix=".pl", delete=False, encoding="utf-8") as f:
        f.write(naskah)
        path = f.name
    try:
        proses = subprocess.run(
            [SWIPL, "-q", "-t", "halt", path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proses.stdout + proses.stderr
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass

def classify(individu, kelas, main_pl=config.PATH_PL):
    naskah = TEMPLATE.format(main=str(main_pl).replace("\\", "/"), individu=individu, kelas=kelas)
    keluaran = _jalankan(naskah)

    hasil = re.search(r"HASIL:(true|false)", keluaran)
    if not hasil:
        return {"hasil": None, "bukti": None, "alasan": None, "galat": keluaran.strip()[:500]}

    benar = hasil.group(1) == "true"
    bukti = re.search(r"BUKTI:(.+)", keluaran)
    alasan = re.search(r"ALASAN:(.+)", keluaran)
    return {
        "hasil": benar,
        "bukti": bukti.group(1).strip() if bukti else None,
        "alasan": alasan.group(1).strip() if alasan else None,
        "galat": None,
    }

def muat_kueri(path=config.PATH_KUERI_PROLOG):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def jalankan_eksperimen(path_kueri=config.PATH_KUERI_PROLOG, path_hasil=config.PATH_HASIL_PROLOG):
    kueri = muat_kueri(path_kueri)
    hasil = {}
    for qid, q in kueri.items():
        print(f"[prolog] {qid}: classify({q['individu']}, {q['kelas']})", file=sys.stderr)
        r = classify(q["individu"], q["kelas"])
        hasil[qid] = {**q, **r}

    path_hasil.parent.mkdir(parents=True, exist_ok=True)
    with open(path_hasil, "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=2)
    print(f"Hasil Prolog disimpan ke {path_hasil}", file=sys.stderr)
    return hasil

if __name__ == "__main__":
    jalankan_eksperimen()
