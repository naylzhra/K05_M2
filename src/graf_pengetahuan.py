import re
import sys

import config

POLA_ATURAN = re.compile(r"\bR\d{2}\b")
KATA_KUNCI = [
    "pendaki", "guide", "pemandu", "porter", "trekking organizer", "asuransi",
    "overtime", "refund", "check in", "check out", "pack in", "pack out",
    "sampah", "satwa", "pelanggaran", "blacklist", "penyedia", "e tiket",
]

def _driver():
    from neo4j import GraphDatabase

    return GraphDatabase.driver(
        config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD)
    )

def aturan_dalam(teks):
    return sorted(set(POLA_ATURAN.findall(teks)))

def kata_kunci_dalam(teks):
    rendah = teks.lower().replace("-", " ")
    return [k for k in KATA_KUNCI if k in rendah]

def bangun_graf(chunks, uri=None, user=None, password=None):
    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(
        uri or config.NEO4J_URI, auth=(user or config.NEO4J_USER, password or config.NEO4J_PASSWORD)
    )
    with driver.session() as sesi:
        sesi.run("MATCH (n) DETACH DELETE n")
        sesi.run("CREATE CONSTRAINT chunk_id IF NOT EXISTS FOR (c:Chunk) REQUIRE c.id IS UNIQUE")
        for c in chunks:
            sesi.run(
                "MERGE (c:Chunk {id: $id}) SET c.sumber = $sumber",
                id=c["id"], sumber=c["sumber"],
            )
            for a in aturan_dalam(c["teks"]):
                sesi.run(
                    "MERGE (r:Aturan {id: $id}) "
                    "WITH r MATCH (c:Chunk {id: $cid}) MERGE (c)-[:MERUJUK]->(r)",
                    id=a, cid=c["id"],
                )
            for k in kata_kunci_dalam(c["teks"]):
                sesi.run(
                    "MERGE (k:KataKunci {nama: $nama}) "
                    "WITH k MATCH (c:Chunk {id: $cid}) MERGE (c)-[:MEMUAT]->(k)",
                    nama=k, cid=c["id"],
                )
    driver.close()
    print(f"Graf Neo4j dibangun untuk {len(chunks)} chunk", file=sys.stderr)

def _nyata(pertanyaan, kandidat, k):
    driver = _driver()
    hasil = []
    try:
        with driver.session() as sesi:
            for c in kandidat:
                rec = sesi.run(
                    "MATCH (c:Chunk {id: $id})-[:MERUJUK|MEMUAT]-(jembatan)-[:MERUJUK|MEMUAT]-(tetangga:Chunk) "
                    "WHERE tetangga.id <> c.id "
                    "RETURN tetangga.id AS id, count(DISTINCT jembatan) AS bobot "
                    "ORDER BY bobot DESC, id LIMIT $batas",
                    id=c["id"], batas=k,
                )
                for row in rec:
                    if row["id"] not in hasil:
                        hasil.append(row["id"])
    finally:
        driver.close()
    return hasil

def perkaya(pertanyaan, terambil, semua_chunk, k):
    if not config.NEO4J_AKTIF or len(terambil) >= k:
        return terambil
    id_terambil = {c["id"] for c in terambil}
    try:
        tetangga = _nyata(pertanyaan, terambil, k)
    except Exception as e:
        print(f"[graf_pengetahuan] dilewati: {e}", file=sys.stderr)
        return terambil

    peta = {c["id"]: c for c in semua_chunk}
    hasil = list(terambil)
    for cid in tetangga:
        if len(hasil) >= k:
            break
        if cid in id_terambil or cid not in peta:
            continue
        hasil.append(peta[cid])
        id_terambil.add(cid)
    return hasil

def statistik():
    driver = _driver()
    try:
        with driver.session() as sesi:
            return {
                r["label"]: r["n"]
                for r in sesi.run(
                    "MATCH (n) UNWIND labels(n) AS label RETURN label, count(*) AS n"
                )
            }
    finally:
        driver.close()

if __name__ == "__main__":
    import korpus

    chunks = korpus.muat_chunk()
    bangun_graf(chunks)
    print(statistik())
