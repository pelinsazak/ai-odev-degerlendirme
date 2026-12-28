"""Olcum betikleri (sahte puanla, ayri surecte: gecici veritabani ortami karismasin)."""
import csv
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def _calistir(arac, *ek):
    return subprocess.run(
        [sys.executable, "-m", f"tools.{arac}", "--sahte", *map(str, ek)],
        cwd=BACKEND, capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )


def _mohler_csv(yol):
    with open(yol, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "question", "instructor_answer", "student_answer",
                    "score_grader_1", "score_grader_2", "score_avg"])
        for sinav, kat in (("E01", 1), ("E11", 2)):  # E11: hakemler 0-10 olceginde
            for q in (1, 2):
                for n in range(6):
                    w.writerow([f"{sinav}.Q0{q}.A{n:02}", f"Soru {sinav} {q}?", f"Anahtar {q}",
                                f"cevap {sinav} {q} {n}<br>", n * kat if n < 6 else 0, 5 * kat, (n + 5) / 2])


def test_mohler_olcumu_puanlari_dogru_eslestirir_ve_surer(tmp_path):
    _mohler_csv(tmp_path / "m.csv")
    cikti = tmp_path / "s.csv"
    komut = ("mohler_olcum", "--csv", tmp_path / "m.csv", "--sorular", 4, "--ogrenci", 3, "--cikti", cikti)
    ilk = _calistir(*komut)
    assert ilk.returncode == 0, ilk.stderr
    with open(cikti, encoding="utf-8-sig") as f:
        satirlar = list(csv.DictReader(f))
    assert len(satirlar) == 12 and len({s["mohler_id"] for s in satirlar}) == 12
    for s in satirlar:
        n = int(s["mohler_id"][-2:])
        assert float(s["insan"]) == (n + 5) / 2
        assert (float(s["hakem1"]), float(s["hakem2"])) == (n, 5)  # 0-5 olcegine indirildi
        assert "<br>" not in s["cevap"] and s["cevap"].endswith(str(n))
        assert float(s["yz"]) == int(s["soru_no"]) % 3

    ikinci = _calistir(*komut)
    assert "3/3 ogrenci hazir" in ikinci.stdout and "puanlatiliyor" not in ikinci.stdout

    farkli = _calistir(*komut, "--seed", 1)
    assert farkli.returncode != 0 and "farkli bir --cikti" in farkli.stderr


def test_scientsbank_olcumu_calisir(tmp_path):
    r = _calistir("scientsbank_olcum", "--cikti", tmp_path / "s.csv")
    assert r.returncode == 0, r.stderr
    assert "Etiketli cevap: 30" in r.stdout and "Makro F1" in r.stdout
