"""SQLite deposu: ilanlar ve fiyat geçmişi (K-09)."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .normalize import maskele

SEMA = """
CREATE TABLE IF NOT EXISTS ilanlar (
    id TEXT PRIMARY KEY,
    kaynak TEXT NOT NULL,
    url TEXT,
    baslik TEXT NOT NULL,
    fiyat REAL NOT NULL,
    para_birimi TEXT NOT NULL,
    marka TEXT,
    model TEXT,
    hafiza_gb INTEGER,
    durum TEXT,
    yil INTEGER,
    km INTEGER,
    konum TEXT,
    aciklama TEXT,
    gorseller TEXT,
    ilan_tarihi TEXT,
    ilk_gorulme TEXT NOT NULL,
    son_gorulme TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fiyat_gecmisi (
    ilan_id TEXT NOT NULL REFERENCES ilanlar(id),
    fiyat REAL NOT NULL,
    zaman TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS foto_ozetleri (
    ilan_id TEXT NOT NULL REFERENCES ilanlar(id),
    ozet TEXT NOT NULL,
    UNIQUE(ilan_id, ozet)
);
CREATE TABLE IF NOT EXISTS ziyaretler (
    url TEXT PRIMARY KEY,
    zaman TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ziyaret_sayac (
    url TEXT PRIMARY KEY,
    sayi INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_ilan_model ON ilanlar(model);
CREATE INDEX IF NOT EXISTS ix_gecmis ON fiyat_gecmisi(ilan_id);
"""

ALANLAR = ("id", "kaynak", "url", "baslik", "fiyat", "para_birimi", "marka", "model", "hafiza_gb",
           "durum", "yil", "km", "konum", "aciklama", "gorseller", "ilan_tarihi")


def simdi() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Depo:
    def __init__(self, yol: Optional[str] = None):
        yol = yol or os.path.expanduser("~/.ikinciel/ilanlar.db")
        if yol != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(yol)), exist_ok=True)
        self.db = sqlite3.connect(yol)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SEMA)

    def kaydet(self, ilan: Dict, zaman: Optional[str] = None) -> str:
        """'yeni', 'fiyat_degisti' veya 'ayni' döner."""
        zaman = zaman or simdi()
        satir = dict(ilan)
        satir["gorseller"] = json.dumps(satir.get("gorseller") or [], ensure_ascii=False)
        eski = self.db.execute("SELECT fiyat FROM ilanlar WHERE id=?", (satir["id"],)).fetchone()
        with self.db:
            if eski is None:
                self.db.execute(
                    f"INSERT INTO ilanlar ({','.join(ALANLAR)}, ilk_gorulme, son_gorulme) "
                    f"VALUES ({','.join('?' * len(ALANLAR))}, ?, ?)",
                    [satir.get(a) for a in ALANLAR] + [zaman, zaman])
                self.db.execute("INSERT INTO fiyat_gecmisi VALUES (?,?,?)", (satir["id"], satir["fiyat"], zaman))
                return "yeni"
            # Liste sayfası açıklama/konum taşımaz: ilan sayfasından gelen dolu alanı boşla ezme.
            onceki = dict(self.db.execute("SELECT * FROM ilanlar WHERE id=?", (satir["id"],)).fetchone())
            for alan in ("aciklama", "konum", "durum", "hafiza_gb"):
                if not satir.get(alan) and onceki.get(alan):
                    satir[alan] = onceki[alan]
            guncel = [a for a in ALANLAR if a != "id"]
            self.db.execute(
                f"UPDATE ilanlar SET {','.join(a + '=?' for a in guncel)}, son_gorulme=? WHERE id=?",
                [satir.get(a) for a in guncel] + [zaman, satir["id"]])
            if abs(eski["fiyat"] - satir["fiyat"]) > 0.005:
                self.db.execute("INSERT INTO fiyat_gecmisi VALUES (?,?,?)", (satir["id"], satir["fiyat"], zaman))
                return "fiyat_degisti"
            return "ayni"

    def foto_ekle(self, ilan_id: str, ozet: str) -> None:
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO foto_ozetleri VALUES (?,?)", (ilan_id, ozet))

    def foto_ozetleri(self) -> Dict[str, List[int]]:
        sonuc: Dict[str, List[int]] = {}
        for r in self.db.execute("SELECT ilan_id, ozet FROM foto_ozetleri"):
            sonuc.setdefault(r["ilan_id"], []).append(int(r["ozet"], 16))
        return sonuc

    def ziyaret_et(self, url: str, zaman: Optional[str] = None) -> None:
        """Otomatik gezmede açılan sayfa (K-38: aynı sayfa 24 saat içinde yeniden açılmaz)."""
        zaman = zaman or simdi()
        onceki = self.db.execute("SELECT zaman FROM ziyaretler WHERE url=?", (url,)).fetchone()
        yeni_acilis = True
        if onceki:
            try:
                yeni_acilis = (datetime.fromisoformat(zaman) - datetime.fromisoformat(onceki["zaman"])).total_seconds() > 120
            except ValueError:
                pass
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO ziyaretler VALUES (?,?)", (url, zaman))
            if yeni_acilis:
                # Aynı açılışta sayfanın yeniden okunması (yükleme, kaydırma) ikinci deneme sayılmaz (K-49)
                self.db.execute("INSERT INTO ziyaret_sayac VALUES (?,1) ON CONFLICT(url) DO UPDATE SET sayi=sayi+1", (url,))

    def ziyaret_sayilari(self) -> Dict[str, int]:
        return {r["url"]: r["sayi"] for r in self.db.execute("SELECT url, sayi FROM ziyaret_sayac")}

    def son_ziyaretler(self, saat: float = 24) -> set:
        from datetime import timedelta
        sinir = (datetime.now(timezone.utc) - timedelta(hours=saat)).isoformat(timespec="seconds")
        return {r["url"] for r in self.db.execute("SELECT url FROM ziyaretler WHERE zaman >= ?", (sinir,))}

    def kapat(self) -> None:
        self.db.close()

    def ilanlar(self) -> List[Dict]:
        sonuc = []
        for r in self.db.execute("SELECT * FROM ilanlar"):
            d = dict(r)
            d["gorseller"] = json.loads(d["gorseller"] or "[]")
            if d.get("aciklama"):
                # Eski sürümlerde maskelenmeden kaydedilmiş sabit hat numaraları da gizlenir (K-59)
                d["aciklama"] = maskele(d["aciklama"])
            sonuc.append(d)
        return sonuc

    def gecmis(self, ilan_id: str) -> List[Dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT fiyat, zaman FROM fiyat_gecmisi WHERE ilan_id=? ORDER BY zaman", (ilan_id,))]
