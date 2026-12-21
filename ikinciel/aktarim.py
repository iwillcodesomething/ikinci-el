"""Dışa/içe aktarım (K-37): tarama sonucunu tam ayrıntıyla JSON ve CSV olarak verir.

Amaç: tutarsız veya saçma puanları dosyayla geri getirip motoru iyileştirmek, ayrıca yedek.
Satıcı kişisel verisi zaten saklanmadığı için dosyada da yoktur (açıklamalardaki telefon/e-posta maskelidir).
"""

import csv
import io
import json
from datetime import datetime, timezone
from typing import Dict, List

from . import __version__, teklif
from .depo import ALANLAR

BICIM = "ikinci-el-disa-aktarim"


def _ham(ilan: Dict) -> Dict:
    return {a: ilan.get(a) for a in ALANLAR}


def disa_aktar(ilanlar: List[Dict], sorgu: str, kriterler: Dict = None) -> Dict:
    s = teklif.degerlendir(ilanlar, sorgu, kriterler=kriterler)
    harita = {i["id"]: i for i in ilanlar}
    kayitlar, kullanilan = [], set()
    for k in s["liste"]:
        kullanilan.add(k["id"])
        kayitlar.append({
            "ilan": _ham(harita[k["id"]]),
            "puan": k["puan"], "maddeler": k["maddeler"], "fiyat_farki_yuzde": k["fiyat_farki"],
            "persentil": k["persentil"], "supheli": k["supheli"], "oneriye_uygun": k["uygun"],
            "oneri": bool(s["oneri"] and s["oneri"]["id"] == k["id"]),
            "en_ucuz_kusursuz": bool(s["en_ucuz"] and s["en_ucuz"]["id"] == k["id"]),
            "en_iyi_set": bool(s.get("en_iyi_set") and s["en_iyi_set"]["id"] == k["id"]),
            "grup": k.get("grup"), "model_belirsiz": k.get("model_belirsiz", False),
            "aciklama_okundu": k.get("aciklama_var", False), "yapilandirma": k.get("yapilandirma"),
            "elenme_nedeni": None, "teklif_araligi": k.get("teklif_araligi"), "fiyat_dususu": k.get("fiyat_dususu"),
        })
    for e in s["elenen"]:
        if e.get("id") in harita:
            kullanilan.add(e["id"])
            kayitlar.append({"ilan": _ham(harita[e["id"]]), "puan": None, "maddeler": [],
                             "elenme_nedeni": e["neden"]})
    return {
        "bicim": BICIM,
        "bicim_surumu": 1,
        "uygulama_surumu": __version__,
        "motor": teklif.agirliklar(),
        "tarih": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sorgu": sorgu,
        "kategori": s.get("kategori"),
        "kriterler": kriterler or {},
        "kriter_ozeti": s.get("kriterler") or [],
        "istatistik": s["istatistik"],
        "kayitlar": kayitlar,
        # Yedek: bu aramaya girmeyen diğer kayıtlı ilanlar (içe aktarınca hepsi geri gelir)
        "diger_ilanlar": [_ham(i) for i in ilanlar if i["id"] not in kullanilan],
    }


def ozet_satirlari(veri: Dict) -> List[List]:
    """Tek dosyadan taramayı değerlendirmek için özet (K-56): sürüm, istekler, okunmamış aday, sıfır karşılaştırma,
    öz denetim. CSV'nin başına yazılır; JSON'da aynı bilgiler ayrı alanlarda durur."""
    t = veri.get("tarama") or {}
    teshis = veri.get("teshis") or {}
    oneri = next((k for k in veri.get("kayitlar") or [] if k.get("oneri")), None)
    sk = veri.get("sifir_karsilastirma") or {}
    en_iyi = sk.get("en_iyi") or {}
    satirlar = [
        ["ozet", "uygulama_surumu", teshis.get("uygulama_surumu") or veri.get("uygulama_surumu")],
        ["ozet", "motor_surumu", (veri.get("motor") or {}).get("motor_surumu")],
        ["ozet", "tarih", veri.get("tarih")],
        ["ozet", "sorgu", veri.get("sorgu")],
        ["ozet", "kategori", veri.get("kategori")],
        ["ozet", "tarama_kaydi", ("önceki tarama (sonra Ara'ya yeniden basıldı)" if t.get("onceki_tarama") else "bu tarama")
         if (t.get("liste_istegi") or t.get("detay_istegi")) else
         "yok: bu arama için uygulama içi tarayıcıda sayfa açılmamış ya da kayıt 1.8.4 öncesinde silinmiş"],
        ["ozet", "liste_sayfasi_istegi", t.get("liste_istegi")],
        ["ozet", "ilan_sayfasi_istegi", t.get("detay_istegi")],
        ["ozet", "gorulen_ilan", t.get("gorulen_ilan") if t.get("gorulen_ilan") is not None else t.get("gorulen")],
        ["ozet", "sitedeki_ilan", t.get("site_toplam")],
        ["ozet", "aciklamasi_okunan_ilan", sum(1 for k in veri.get("kayitlar") or [] if k.get("aciklama_okundu"))],
        ["ozet", "okunmamis_olasi_birinci", t.get("olasi_birinci_okunmadi")],
        ["ozet", "iki_kez_acilip_okunamayan", t.get("okunamayan")],
        ["ozet", "durma_nedeni", t.get("durma_nedeni")],
        ["ozet", "oneri", f"{oneri['ilan'].get('baslik')} · {oneri['ilan'].get('fiyat')} TL · {oneri.get('puan')} puan · "
                          f"açıklama {'okundu' if oneri.get('aciklama_okundu') else 'okunmadı'}" if oneri else None],
        ["ozet", "sifir_en_iyi", f"{en_iyi.get('satici') or ''}: peşin {en_iyi.get('toplam_pesin')} TL, en iyi ödeme "
                                f"{en_iyi.get('en_iyi_odeme') or ''}, bugünkü değer {en_iyi.get('etkin_maliyet')} TL"
                                if en_iyi else (sk.get("neden") or None)],
        ["ozet", "sifir_karar", sk.get("ozet") or sk.get("karar")],
        ["ozet", "kriterler", " · ".join(veri.get("kriter_ozeti") or [])],
        ["ozet", "fiyat_egilimi", (veri.get("fiyat_egilimi") or {}).get("metin")],
        ["ozet", "teklif_onerisi", ((oneri or {}).get("teklif_araligi") or {}).get("metin")],
    ]
    for d in veri.get("denetim") or []:
        satirlar.append(["denetim", d.get("seviye"), d.get("metin")])
    return satirlar


def csv_metni(veri: Dict) -> str:
    cikti = io.StringIO()
    w = csv.writer(cikti, delimiter=";")
    for satir in ozet_satirlari(veri):
        w.writerow(satir)
    w.writerow([])
    w.writerow(["sira", "kaynak", "baslik", "fiyat_tl", "puan", "oneri", "grup", "aciklama_okundu", "elenme_nedeni", "fiyat_farki_yuzde",
                "persentil", "supheli", "model", "hafiza_gb", "durum", "artilar", "eksiler", "notlar",
                "aciklama", "url", "motor_surumu"])
    for n, k in enumerate(veri["kayitlar"], 1):
        i, m = k["ilan"], k.get("maddeler") or []
        bicim = lambda ms: " | ".join(f"{x['puan']:+d} {x['metin']}" for x in ms)  # noqa: E731
        w.writerow([n, i.get("kaynak"), i.get("baslik"), i.get("fiyat"), k.get("puan"),
                    "evet" if k.get("oneri") else ("en iyi set" if k.get("en_iyi_set") else ""),
                    teklif.GRUP_ADI.get(k.get("grup"), "") if k.get("grup") else "",
                    ("evet" if k.get("aciklama_okundu") else "hayır") if k.get("puan") is not None else "",
                    k.get("elenme_nedeni") or "", k.get("fiyat_farki_yuzde"),
                    k.get("persentil"), k.get("supheli"), i.get("model"), i.get("hafiza_gb"), i.get("durum"),
                    bicim([x for x in m if x["puan"] > 0]), bicim([x for x in m if x["puan"] < 0]),
                    bicim([x for x in m if x["puan"] == 0]), (i.get("aciklama") or "").replace("\n", " "),
                    i.get("url"), veri["motor"]["motor_surumu"]])
    return "\ufeff" + cikti.getvalue()  # Excel Türkçe karakterleri doğru açsın


def ilanlari_cikar(veri: Dict) -> List[Dict]:
    if not isinstance(veri, dict) or veri.get("bicim") != BICIM:
        raise ValueError("Bu dosya bir İkinci El dışa aktarımı değil.")
    ilanlar = [k["ilan"] for k in veri.get("kayitlar", []) if k.get("ilan")] + list(veri.get("diger_ilanlar", []))
    temiz = []
    for i in ilanlar:
        if not i.get("id") or not i.get("baslik") or i.get("fiyat") is None:
            continue
        i = {a: i.get(a) for a in ALANLAR}
        i["gorseller"] = i.get("gorseller") or []
        temiz.append(i)
    return temiz


def yeniden_puanla(veri: Dict) -> Dict:
    """Dışa aktarılan dosyayı güncel motorla yeniden puanlar; eski/yeni puan farklarını döner."""
    ilanlar = ilanlari_cikar(veri)
    yeni = teklif.degerlendir(ilanlar, veri.get("sorgu", ""), kriterler=veri.get("kriterler") or None)
    eski = {k["ilan"]["id"]: k.get("puan") for k in veri.get("kayitlar", [])}
    farklar = []
    for k in yeni["liste"]:
        e = eski.get(k["id"])
        if e is None or e != k["puan"]:
            farklar.append({"baslik": k["baslik"], "fiyat": k["fiyat"], "eski": e, "yeni": k["puan"]})
    return {"eski_motor": veri.get("motor", {}).get("motor_surumu"), "yeni_motor": teklif.MOTOR_SURUMU,
            "sonuc": yeni, "farklar": farklar}
