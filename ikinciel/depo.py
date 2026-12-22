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
CREATE TABLE IF NOT EXISTS fiyat_ozeti (
    anahtar TEXT NOT NULL,
    gun TEXT NOT NULL,
    medyan REAL,
    en_dusuk REAL,
    adet INTEGER,
    oneri REAL,
    PRIMARY KEY (anahtar, gun)
);
CREATE TABLE IF NOT EXISTS favoriler (
    ilan_id TEXT PRIMARY KEY,
    eklenme TEXT NOT NULL,
    ilk_fiyat REAL,
    sorgu TEXT
);
CREATE TABLE IF NOT EXISTS alimlar (
    ilan_id TEXT PRIMARY KEY,
    tarih TEXT NOT NULL,
    odenen REAL NOT NULL,
    sorgu TEXT,
    baslik TEXT,
    medyan REAL,
    sifir_bugunku REAL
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
            # Fotoğraf adresleri birleşir (V16): liste sayfası küçük resmi, ilan sayfası büyük resmi verir
            try:
                eski_g = json.loads(onceki.get("gorseller") or "[]")
            except ValueError:
                eski_g = []
            yeni_g = json.loads(satir["gorseller"])
            satir["gorseller"] = json.dumps((yeni_g + [g for g in eski_g if g not in yeni_g])[:12], ensure_ascii=False)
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

    def temizle(self, gun: int = 30) -> Dict[str, int]:
        """Bakım (V10, K-70): 30 günden eski ziyaret kayıtları ve sayaçları silinir; ilanlara dokunulmaz.
        "Okunamadı" sayacı (K-49) yeni ziyaretlerde yeniden başlar."""
        from datetime import timedelta
        sinir = (datetime.now(timezone.utc) - timedelta(days=gun)).isoformat(timespec="seconds")
        with self.db:
            eski = [r["url"] for r in self.db.execute("SELECT url FROM ziyaretler WHERE zaman < ?", (sinir,))]
            self.db.executemany("DELETE FROM ziyaret_sayac WHERE url=?", [(u,) for u in eski])
            self.db.execute("DELETE FROM ziyaretler WHERE zaman < ?", (sinir,))
        return {"ziyaret": len(eski)}

    def kapat(self) -> None:
        self.db.close()

    def gecmisler(self) -> Dict[str, List[Dict]]:
        """Fiyatı en az bir kez değişmiş ilanların fiyat geçmişi (eskiden yeniye)."""
        g: Dict[str, List[Dict]] = {}
        for r in self.db.execute("SELECT ilan_id, fiyat, zaman FROM fiyat_gecmisi ORDER BY zaman"):
            g.setdefault(r["ilan_id"], []).append({"fiyat": r["fiyat"], "zaman": r["zaman"]})
        return {k: v for k, v in g.items() if len(v) > 1}

    # --- Fiyat hafızası (V1, K-61): arama başına günlük özet ---
    def ozet_yaz(self, anahtar: str, gun: str, medyan, en_dusuk, adet: int, oneri) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO fiyat_ozeti VALUES (?,?,?,?,?,?)",
                            (anahtar, gun, medyan, en_dusuk, adet, oneri))

    def ozetler(self, anahtar: str) -> List[Dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT gun, medyan, en_dusuk, adet, oneri FROM fiyat_ozeti WHERE anahtar=? ORDER BY gun", (anahtar,))]

    # --- Favoriler (V3, K-63) ---
    def favori_degistir(self, ilan_id: str, sorgu: str = "") -> bool:
        """Favorideyse çıkarır (False), değilse ekler (True)."""
        with self.db:
            if self.db.execute("SELECT 1 FROM favoriler WHERE ilan_id=?", (ilan_id,)).fetchone():
                self.db.execute("DELETE FROM favoriler WHERE ilan_id=?", (ilan_id,))
                return False
            r = self.db.execute("SELECT fiyat FROM ilanlar WHERE id=?", (ilan_id,)).fetchone()
            if not r:
                raise KeyError(ilan_id)
            self.db.execute("INSERT INTO favoriler VALUES (?,?,?,?)", (ilan_id, simdi(), r["fiyat"], sorgu or None))
            return True

    def favoriler(self) -> Dict[str, Dict]:
        return {r["ilan_id"]: dict(r) for r in self.db.execute("SELECT * FROM favoriler ORDER BY eklenme")}

    # ---- alımlar (V14, K-74) ----
    def alim_kaydet(self, ilan_id: str, odenen: float, tarih: str, sorgu: str = "", baslik: str = "",
                    medyan: Optional[float] = None, sifir_bugunku: Optional[float] = None) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO alimlar VALUES (?,?,?,?,?,?,?)",
                            (ilan_id, tarih, odenen, sorgu, baslik, medyan, sifir_bugunku))

    def alim_sil(self, ilan_id: str) -> bool:
        with self.db:
            return self.db.execute("DELETE FROM alimlar WHERE ilan_id=?", (ilan_id,)).rowcount > 0

    def alimlar(self) -> List[Dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM alimlar ORDER BY tarih DESC")]

    def yedek_ek(self) -> Dict:
        """İlanların dışında yedeğe giren yerel bilgiler (fiyat geçmişi, fiyat özetleri)."""
        return {
            "fiyat_gecmisi": [dict(r) for r in self.db.execute("SELECT ilan_id, fiyat, zaman FROM fiyat_gecmisi")],
            "fiyat_ozeti": [dict(r) for r in self.db.execute("SELECT * FROM fiyat_ozeti")],
            "favoriler": [dict(r) for r in self.db.execute("SELECT * FROM favoriler")],
            "alimlar": [dict(r) for r in self.db.execute("SELECT * FROM alimlar")],
        }

    def yedek_ek_yukle(self, ek: Dict) -> None:
        with self.db:
            for r in ek.get("fiyat_gecmisi") or []:
                var = self.db.execute("SELECT 1 FROM fiyat_gecmisi WHERE ilan_id=? AND zaman=?",
                                      (r["ilan_id"], r["zaman"])).fetchone()
                if not var and self.db.execute("SELECT 1 FROM ilanlar WHERE id=?", (r["ilan_id"],)).fetchone():
                    self.db.execute("INSERT INTO fiyat_gecmisi VALUES (?,?,?)", (r["ilan_id"], r["fiyat"], r["zaman"]))
            for r in ek.get("favoriler") or []:
                if self.db.execute("SELECT 1 FROM ilanlar WHERE id=?", (r["ilan_id"],)).fetchone():
                    self.db.execute("INSERT OR IGNORE INTO favoriler VALUES (?,?,?,?)",
                                    (r["ilan_id"], r["eklenme"], r.get("ilk_fiyat"), r.get("sorgu")))
            for r in ek.get("alimlar") or []:  # V14: ilan silinmiş olsa da alım kaydı kalır
                self.db.execute("INSERT OR IGNORE INTO alimlar VALUES (?,?,?,?,?,?,?)",
                                (r["ilan_id"], r["tarih"], r["odenen"], r.get("sorgu"), r.get("baslik"),
                                 r.get("medyan"), r.get("sifir_bugunku")))
            for r in ek.get("fiyat_ozeti") or []:
                self.db.execute("INSERT OR IGNORE INTO fiyat_ozeti VALUES (?,?,?,?,?,?)",
                                (r["anahtar"], r["gun"], r.get("medyan"), r.get("en_dusuk"), r.get("adet"), r.get("oneri")))

    def ilanlar(self) -> List[Dict]:
        sonuc = []
        gecmisler = self.gecmisler()
        for r in self.db.execute("SELECT * FROM ilanlar"):
            d = dict(r)
            d["gorseller"] = json.loads(d["gorseller"] or "[]")
            if d.get("aciklama"):
                # Eski sürümlerde maskelenmeden kaydedilmiş sabit hat numaraları da gizlenir (K-59)
                d["aciklama"] = maskele(d["aciklama"])
            if d["id"] in gecmisler:
                d["fiyat_gecmisi"] = gecmisler[d["id"]]
            sonuc.append(d)
        return sonuc

    def gecmis(self, ilan_id: str) -> List[Dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT fiyat, zaman FROM fiyat_gecmisi WHERE ilan_id=? ORDER BY zaman", (ilan_id,))]
