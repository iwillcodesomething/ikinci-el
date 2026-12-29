"""Android uygulamasının Python köprüsü (K-28).

Kotlin tarafı yalnızca bu modülün işlevlerini çağırır; analiz motoru skill'le aynıdır.
Her işlev kullanıcıya gösterilecek basit HTML döndürür (TextView için).
"""

import html as _html
from datetime import datetime
import json
import os
import sys
import re
from typing import Dict, List, Optional
from urllib.parse import urlparse

from . import eklenti, teklif, yazilis
from .ayristir import FIYAT_DESENI, metin_ayristir
from .cek import Cekici, EngelHatasi
from .cli import _kaydet
from .depo import Depo
from .kaynaklar import KAYNAKLAR, KULLANICI, kaynak_bul
from .rapor import analiz, incele, incele_markdown, markdown
from .sayfa import kartlar, satici_temizle, sonraki_sayfa

_AYAR = {"db": None, "onbellek": None}
URL_DESENI = re.compile(r"https?://[^\s<>\"']+")

KAYNAK_SECENEKLERI = ["otomatik"] + [k for k in KAYNAKLAR if k != "diger"] + ["diger"]


def baslat(veri_dizini: str, db_yolu: Optional[str] = None) -> str:
    """Uygulama ve skill (CLI, V12) aynı motoru kullanır; CLI kendi veritabanı yolunu verebilir."""
    os.makedirs(veri_dizini, exist_ok=True)
    _AYAR["db"] = db_yolu or os.path.join(veri_dizini, "ilanlar.db")
    _AYAR["onbellek"] = os.path.join(veri_dizini, "onbellek")
    try:
        bakim()
    except Exception:  # bakım uygulamanın açılmasını engellemez
        pass
    return _AYAR["db"]


ONBELLEK_OMRU_GUN = 2


def bakim(zorla: bool = False) -> Dict:
    """Günde bir kez (V10, K-70): eski önbellek dosyaları (2 günden eski; çekici zaten 6 saatten eskisini
    kullanmaz) ve 30 günden eski ziyaret kayıtları silinir. İlanlar, açıklamalar, favoriler, fiyat geçmişi kalır."""
    import time as _time
    damga = os.path.join(os.path.dirname(_AYAR["db"]), "bakim.txt")
    try:
        if not zorla and _time.time() - os.path.getmtime(damga) < 86400:
            return {"atlandi": True}
    except OSError:
        pass
    silinen = 0
    if os.path.isdir(_AYAR["onbellek"]):
        sinir = _time.time() - ONBELLEK_OMRU_GUN * 86400
        for ad in os.listdir(_AYAR["onbellek"]):
            yol = os.path.join(_AYAR["onbellek"], ad)
            try:
                if os.path.isfile(yol) and os.path.getmtime(yol) < sinir:
                    os.remove(yol)
                    silinen += 1
            except OSError:
                pass
    depo = _depo()
    try:
        z = depo.temizle()
    finally:
        depo.kapat()
    with open(damga, "w") as f:
        f.write(datetime.now().isoformat(timespec="seconds"))
    return {"onbellek": silinen, **z}


def _depo() -> Depo:
    if not _AYAR["db"]:
        raise RuntimeError("baslat() çağrılmadı")
    return Depo(_AYAR["db"])


# --- basit Markdown → HTML (TextView için) ---
def md_html(md: str) -> str:
    out = []
    for satir in md.splitlines():
        s = _html.escape(satir)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"`(.+?)`", r"<tt>\1</tt>", s)
        if s.startswith("# "):
            out.append(f"<h3>{s[2:]}</h3>")
        elif s.startswith("## "):
            out.append(f"<h4>{s[3:]}</h4>")
        elif re.match(r"^\s+- ", s):
            out.append("&nbsp;&nbsp;&nbsp;◦ " + s.strip()[2:] + "<br>")
        elif s.startswith("- "):
            out.append("• " + s[2:] + "<br>")
        elif s.strip():
            out.append(s + "<br>")
        else:
            out.append("<br>")
    return "".join(out)


def _mesaj(metin: str) -> str:
    return md_html(metin)


def paylasim_coz(metin: str) -> Dict:
    """Paylaşılan metinden bağlantıyı, kaynağı ve fiyat olup olmadığını çıkarır."""
    metin = metin or ""
    m = URL_DESENI.search(metin)
    url = m.group(0).rstrip(".,;)") if m else None
    kalan = (metin[:m.start()] + metin[m.end():]).strip() if m else metin.strip()
    return {
        "url": url,
        "kaynak": kaynak_bul(url).ad if url else None,
        "metin": kalan,
        "fiyat_var": bool(FIYAT_DESENI.search(kalan)),
    }


def _kaynak(secim: str, cozum: Dict) -> str:
    if secim and secim != "otomatik":
        return secim
    return cozum.get("kaynak") or "diger"


def _kaydet_ve_incele(hamlar: List[Dict], kaynak: str) -> str:
    depo = _depo()
    try:
        sayac = _kaydet(depo, hamlar, kaynak)
        tum = depo.ilanlar()
        fotolar = depo.foto_ozetleri()
    finally:
        depo.kapat()
    harita = {i["id"]: i for i in tum}
    sonuclar = [incele(harita[i], tum, fotolar) for i in dict.fromkeys(sayac["idler"]) if i in harita]
    if not sonuclar:
        return _mesaj("İlan okunamadı: başlık ve fiyat bulunamadı. Başlığı, fiyatı ve açıklamayı birlikte yapıştırın.")
    return md_html("\n\n".join(incele_markdown(s) for s in sonuclar))


def incele_girdi(metin: str, kaynak_secimi: str = "otomatik") -> str:
    """Paylaşılan veya yapıştırılan ilanı inceler."""
    c = paylasim_coz(metin)
    kaynak = _kaynak(kaynak_secimi, c)
    if c["fiyat_var"]:
        tek = not re.search(r"^\s*-{3,}\s*$", c["metin"], re.M)
        hamlar = metin_ayristir(c["metin"], tek_ilan=tek)
        for h in hamlar:
            h["url"] = h.get("url") or c["url"]
        return _kaydet_ve_incele(hamlar, kaynak)
    if c["url"]:
        k = kaynak_bul(c["url"])
        if k.erisim == KULLANICI or k.canli == "engelli":
            return _mesaj(
                f"**{k.ad}** bağlantısı tek başına okunamıyor. İki yol var:\n"
                f"- Ana ekrandaki **{k.ad if k.ad in ('letgo', 'sahibinden') else 'Tarayıcı'}** düğmesiyle sayfayı uygulamada açıp **Bu ilanı incele**'ye basın.\n"
                f"- Ya da ilandaki başlık, fiyat ve açıklamayı kopyalayıp buraya yapıştırın.")
        try:
            sayfa = Cekici(onbellek_dizini=_AYAR["onbellek"]).getir(c["url"])
        except EngelHatasi as e:
            return _mesaj(f"{k.ad}: {e}")
        return _kaydet_ve_incele(eklenti.ayristir(k.ad, satici_temizle(sayfa), c["url"]), k.ad)
    return _mesaj("Metinde fiyat veya bağlantı bulunamadı. İlanın başlığını, fiyatını ve açıklamasını yapıştırın.")


def ekle_girdi(metin: str, kaynak_secimi: str = "otomatik") -> str:
    """Bir veya birden çok ilanı (--- ile ayrılmış) listeye ekler."""
    c = paylasim_coz(metin)
    hamlar = metin_ayristir(metin)
    depo = _depo()
    try:
        s = _kaydet(depo, hamlar, _kaynak(kaynak_secimi, c))
    finally:
        depo.kapat()
    return _mesaj(f"{s['yeni']} yeni, {s['fiyat_degisti']} fiyatı değişen, {s['ayni']} değişmeyen ilan kaydedildi; "
                  f"{s['atlandi']} parça okunamadı (fiyat yok).")


def rapor(sorgu: str) -> str:
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        gecmis = {i["id"]: depo.gecmis(i["id"]) for i in ilanlar}
        fotolar = depo.foto_ozetleri()
    finally:
        depo.kapat()
    return md_html(markdown(analiz(ilanlar, sorgu, gecmis, fotolar)))


def getmobil_ara(sorgu: str) -> str:
    url = KAYNAKLAR["getmobil"].arama_url(sorgu)
    if not url:
        return _mesaj("Getmobil yalnızca telefonlarda çalışır; sorguya marka ve model yazın (ör. **iphone 13 128gb**).")
    try:
        sayfa = Cekici(onbellek_dizini=_AYAR["onbellek"]).getir(url)
    except EngelHatasi as e:
        return _mesaj(f"Getmobil: {e}")
    depo = _depo()
    try:
        s = _kaydet(depo, eklenti.ayristir("getmobil", sayfa, url), "getmobil")
    finally:
        depo.kapat()
    ozet = f"Getmobil: {s['yeni']} yeni, {s['fiyat_degisti']} fiyatı değişen, {s['ayni']} değişmeyen ilan.\n\n"
    return md_html(ozet) + rapor(sorgu)


# --- uygulama içi tarayıcı (K-29): yalnızca kullanıcının açtığı sayfa ---
def _html_coz(sayfa_html: str) -> str:
    """WebView evaluateJavascript sonucu JSON dizgesi olarak gelir; düz HTML de kabul edilir."""
    if sayfa_html.startswith('"'):
        try:
            return json.loads(sayfa_html)
        except ValueError:
            pass
    return sayfa_html


def sayfa_incele(sayfa_html: str, url: str) -> str:
    """Kullanıcının açtığı tek ilan sayfasını inceler."""
    k = kaynak_bul(url)
    temiz = satici_temizle(_html_coz(sayfa_html))
    hamlar = eklenti.ayristir(k.ad, temiz, url)[:1]
    for h in hamlar:  # "Başlık - sahibinden.com" gibi site ekini at
        h["baslik"] = re.sub(r"\s+[-|–]\s+[\w.-]+\.(com|net|org)(\.tr)?\s*$", "", str(h.get("baslik") or ""))
        h["url"] = h.get("url") or url
    if not hamlar:
        return _mesaj("Bu sayfada ilan bulunamadı. Bir ilanın kendi sayfasını açıp tekrar deneyin.")
    return _kaydet_ve_incele(hamlar, k.ad)


def sayfa_toplu_ekle(sayfa_html: str, url: str) -> str:
    """Kullanıcının açtığı arama sonuç sayfasındaki ilanları listeye ekler (yalnızca o sayfa)."""
    k = kaynak_bul(url)
    hamlar = kartlar(_html_coz(sayfa_html), url)
    if len(hamlar) < 2:
        return _mesaj("Bu sayfada ilan listesi bulunamadı. Arama sonuçları sayfasını açıp tekrar deneyin; "
                      "tek ilan için **Bu ilanı incele**'yi kullanın.")
    depo = _depo()
    try:
        s = _kaydet(depo, hamlar, k.ad)
    finally:
        depo.kapat()
    return _mesaj(f"{k.ad}: bu sayfadan {len(hamlar)} ilan okundu; {s['yeni']} yeni, {s['fiyat_degisti']} fiyatı değişen, "
                  f"{s['ayni']} değişmeyen. Fiyat raporu için ana ekranda modeli yazıp **Fiyat raporu**'na basın.")


def ilan_sayisi() -> int:
    depo = _depo()
    try:
        return len(depo.ilanlar())
    finally:
        depo.kapat()


# ======================= Yeni arayüz (K-33): JSON döndüren işlevler =======================
from . import teklif  # noqa: E402
from .cek import ENGEL_ISARETLERI  # noqa: E402
from .normalize import marka_bul, model_bul  # noqa: E402
from urllib.parse import quote, quote_plus, urlparse  # noqa: E402

TARAYICI_SITELERI = {
    "sahibinden": "https://www.sahibinden.com/arama?query_text={q}&pagingSize=50&sorting=price_asc",
    "letgo": "https://www.letgo.com/items/q-{slug}",
}


def _json(x) -> str:
    return json.dumps(x, ensure_ascii=False)


def _aramalar_yolu() -> str:
    return os.path.join(os.path.dirname(_AYAR["db"]), "aramalar.json")


def son_aramalar() -> str:
    try:
        with open(_aramalar_yolu(), encoding="utf-8") as f:
            return _json(json.load(f)[:8])
    except (OSError, ValueError):
        return _json([])


def aramayi_sil(sorgu: str) -> str:
    """Son aramalardan tek bir aramayı siler (K-60). Kayıtlı ilanlara, tarama sayılarına ve yedeğe dokunmaz."""
    eski = json.loads(son_aramalar())
    yeni = [s for s in eski if s.lower() != (sorgu or "").lower()]
    with open(_aramalar_yolu(), "w", encoding="utf-8") as f:
        json.dump(yeni, f, ensure_ascii=False)
    return _json(yeni)


def arama_gecmisini_temizle() -> str:
    """Son aramaların tümünü siler (K-60). Yalnızca liste; ilanlar, önbellek ve yedek olduğu gibi kalır."""
    with open(_aramalar_yolu(), "w", encoding="utf-8") as f:
        json.dump([], f)
    return _json([])


def _aramayi_kaydet(sorgu: str) -> None:
    eski = json.loads(son_aramalar())
    yeni = [sorgu] + [s for s in eski if s.lower() != sorgu.lower()]
    with open(_aramalar_yolu(), "w", encoding="utf-8") as f:
        json.dump(yeni[:8], f, ensure_ascii=False)


def _tarayici_adresleri(sorgu: str) -> Dict[str, str]:
    from .kaynaklar import _slug
    from . import istek, kriter, secenek
    urun = secenek.site_metni(sorgu)  # siteye yalnızca ürün adı gider; bütçe fiyat filtresi olur (K-93), seçeneklerin ilki aranır (K-97)
    adresler = {ad: s.format(q=quote_plus(urun), slug=quote(_slug(urun.replace("+", " plus "))))
                for ad, s in TARAYICI_SITELERI.items()}
    # Yerel fiyat hafızası yeterliyse aksesuarlar sahibinden'in kendi fiyat filtresiyle baştan dışlanır (K-39)
    alt = _fiyat_alt_siniri(urun) if _AYAR["db"] else None
    if not alt and _AYAR["db"]:
        alt = _sifir_alt_siniri(urun)
    olcut = kriter.birlestir(_kriterler(sorgu), istek.ayir(sorgu))
    ust = kriter.fiyat_ust_siniri(olcut)
    if olcut.get("butce_min"):
        alt = max(alt or 0, int(olcut["butce_min"]))
    if alt and ust and alt >= ust:
        alt = None  # bütçe öğrenilen alt sınırın altında: alt sınır bütün ilanları gizlerdi
    if alt and "sahibinden" in adresler:
        adresler["sahibinden"] = _url_param(adresler["sahibinden"], price_min=alt)
    if ust and "sahibinden" in adresler:
        # Bütçe girildiyse daha pahalı sayfalar hiç açılmaz (daha az istek, K-52)
        adresler["sahibinden"] = _url_param(adresler["sahibinden"], price_max=ust)
    return adresler


def _kriterler(sorgu: str) -> Dict:
    """Bu ürün türü için kaydedilmiş "Benim için önemli" seçimleri (K-52)."""
    from . import kategori, kriter
    if not _AYAR["db"]:
        return {}
    return kriter.oku(_dizin(), kategori.kategori_bul(yazilis.sorgu_ortak(sorgu)))


def kriter_tanimlari(sorgu: str) -> str:
    """Arayüz paneli için: bu ürün türündeki kriterler ve kayıtlı seçimler."""
    from . import kategori, kriter
    kat = kategori.kategori_bul(yazilis.sorgu_ortak(sorgu))
    return _json({"kategori": kat, "kategori_adi": kategori.KATEGORI_ADI[kat], "tanimlar": kriter.tanimlar(kat),
                  "secimler": kriter.oku(_dizin(), kat)})


def kriter_kaydet(sorgu: str, metin: str) -> str:
    """Seçimleri kaydeder ve istek atmadan yeniden puanlar."""
    from . import kategori, kriter
    try:
        gelen = json.loads(metin or "{}")
    except ValueError:
        return _json({"hata": "Geçersiz kriter"})
    kriter.kaydet(_dizin(), kategori.kategori_bul(yazilis.sorgu_ortak(sorgu)), gelen if isinstance(gelen, dict) else {})
    return _json(_sonuc_paketi(sorgu, []))


def _sifir_alt_siniri(sorgu: str):
    """İlk taramada yerel fiyat hafızası yokken alt sınır: Akakçe'deki doğrulanmış en ucuz sıfır ürünün %25'i.
    Fiyata göre artan listede ilk sayfaları dolduran kılıf ve kablolar baştan dışlanır (K-50)."""
    from . import tur, yeni_fiyat
    if tur.tur_sorgusu_mu(sorgu) or tur.marka_sorgusu_mu(sorgu):
        return None  # ürün türü aramasında tek bir sıfır ürün yok; alt sınır ucuz gerçek ürünleri kesebilir (K-54)
    fiyatlar = [t.get("toplam_pesin") or t.get("fiyat") for u in (_sifir_oku(sorgu).get("urunler") or [])
                if u.get("grup") == "tek" and yeni_fiyat.kategori_uygun(u.get("url"), sorgu)
                and yeni_fiyat._grup_ve_uygun(u.get("ad") or "", sorgu) == "tek"
                for t in (u.get("teklifler") or [])]
    fiyatlar = [f for f in fiyatlar if f]
    if not fiyatlar:
        return None
    return int(min(fiyatlar) * 0.25 // 100 * 100) or None


def _ayar_yolu() -> str:
    return os.path.join(os.path.dirname(_AYAR["db"]), "ayarlar.json")


def ayar_oku() -> str:
    from . import yeni_fiyat
    try:
        with open(_ayar_yolu(), encoding="utf-8") as f:
            kayitli = json.load(f)
    except (OSError, ValueError):
        kayitli = {}
    return _json(dict(yeni_fiyat.VARSAYILAN_AYAR, **{k: v for k, v in kayitli.items() if k in yeni_fiyat.VARSAYILAN_AYAR}))


def ayar_kaydet(metin: str) -> str:
    """Karşılaştırma varsayımları (aylık oran, garanti ayı değeri, sıfır marjı); yalnızca bilinen anahtarlar, makul aralıkta."""
    from . import yeni_fiyat
    try:
        gelen = json.loads(metin or "{}")
    except ValueError:
        return _json({"hata": "Geçersiz ayar"})
    sinirlar = {"aylik_oran": (0, 0.2), "garanti_ay_degeri": (0, 0.02), "sifir_marji": (0, 0.3)}
    mevcut = json.loads(ayar_oku())
    for k, (alt, ust) in sinirlar.items():
        if k in gelen:
            try:
                mevcut[k] = min(ust, max(alt, float(gelen[k])))
            except (TypeError, ValueError):
                pass
    with open(_ayar_yolu(), "w", encoding="utf-8") as f:
        json.dump(mevcut, f)
    return _json({"mesaj": "Varsayımlar kaydedildi.", "ayar": mevcut})


def _sifir_yolu(sorgu: str) -> str:
    from .istek import urun
    ad = re.sub(r"[^\w-]+", "-", urun(sorgu).lower()).strip("-") or "bos"
    dizin = os.path.join(os.path.dirname(_AYAR["db"]), "sifir")
    os.makedirs(dizin, exist_ok=True)
    return os.path.join(dizin, f"{ad}.json")


def _sifir_cek(sorgu: str) -> Dict:
    """Akakçe'den yeni ürün fiyatları (K-44, K-45). Kibar çekici: robots.txt, 5 sn, 6 saat önbellek.

    En çok 4 istek: arama sayfası (gövde yoksa bir kez "<sorgu> body" araması) ve doğrulanan en ucuz gövde ile kit
    ürün sayfası. Ürün adı ve adresi aranan modeli tam içermeli; ürün sayfasındaki ad yeniden doğrulanır."""
    from . import tur as _tur
    from .kategori import kategori_bul
    if kategori_bul(yazilis.sorgu_ortak(sorgu)) == "arac":  # V15: Akakçe araç satmaz; ilk sonuç rastgele bir ürün olur
        veri = {"durum": "atlandi", "urunler": [], "istek": 0, "zaman": datetime.now().isoformat(timespec="seconds"),
                "mesaj": "Araçlarda sıfır fiyatla karşılaştırma yapılmaz."}
        with open(_sifir_yolu(sorgu), "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        return veri
    from .istek import urun
    from .secenek import sorgular
    if sorgular(sorgu):
        veri = {"durum": "atlandi", "urunler": [], "istek": 0, "zaman": datetime.now().isoformat(timespec="seconds"),
                "mesaj": "Seçenekli aramada sıfır fiyatla karşılaştırma yapılmaz; tek modeli yazarak arayınca yapılır."}
        with open(_sifir_yolu(sorgu), "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        return veri
    if _tur.tur_sorgusu_mu(urun(sorgu)) or _tur.marka_sorgusu_mu(urun(sorgu)):
        # "elektrikli scooter", "dji": model yok, Akakçe'nin ilk sonucu rastgele bir ürün olur (K-54)
        veri = {"durum": "atlandi", "urunler": [], "istek": 0, "zaman": datetime.now().isoformat(timespec="seconds"),
                "mesaj": "Ürün türü ya da yalnızca marka aramasında sıfır fiyatla karşılaştırma yapılmaz; marka ve "
                         "model yazarak arayınca (ya da listeden bir modele dokununca) yapılır."}
        with open(_sifir_yolu(sorgu), "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        return veri
    from . import yeni_fiyat
    cek = Cekici(onbellek_dizini=_AYAR["onbellek"])
    istek = 0

    def ara_sayfa(q):
        nonlocal istek
        istek += 1
        return yeni_fiyat.arama_ayristir(cek.getir(yeni_fiyat.akakce_arama_url(q)))

    # Önerinin hafızası/yapılandırması (sorguda yazmıyorsa şimdiki öneriden): aynı yapılandırma önce açılır (K-48)
    from .normalize import hafiza_bul
    hedef = None
    try:
        depo = _depo()
        try:
            hedef = (teklif.degerlendir(depo.ilanlar(), sorgu, kriterler=_kriterler(sorgu)).get("oneri") or None)
        finally:
            depo.kapat()
    except Exception:
        hedef = None
    hedef_hafiza = hafiza_bul(yazilis.sorgu_ortak(sorgu)) or (hedef or {}).get("hafiza_gb")

    def eslesen(liste):
        g = {}
        for u in sorted(liste, key=lambda u: (not (hedef_hafiza and hafiza_bul(u["ad"]) == hedef_hafiza)
                                              if hedef_hafiza else False, not yeni_fiyat.yapilandirma_uyar(
                                                  u["ad"], hedef, sorgu), u["en_dusuk"])):
            slug = re.sub(r"^en-ucuz-|-fiyati,\d+\.html$", "", u["url"].rsplit("/", 1)[-1]).replace("-", " ")
            grup = yeni_fiyat._grup_ve_uygun(u["ad"], sorgu)
            if grup in ("tek", "kit") and yeni_fiyat._grup_ve_uygun(slug, sorgu) == grup and \
                    yeni_fiyat.kategori_uygun(u["url"], sorgu):
                g.setdefault(grup, []).append(u)
        return g

    try:
        arama = ara_sayfa(sorgu)
        adaylar = eslesen(arama)
        from . import kategori as _kat
        if "tek" not in adaylar and _kat.kural_acik("set", _kat.kategori_bul(yazilis.sorgu_ortak(sorgu))):
            # yalnızca fotoğraf makinesinde: gövde ürünü ayrı adla listelenir ("... Body")
            arama2 = ara_sayfa(f"{sorgu} body")
            for g, l in eslesen(arama2).items():
                adaylar.setdefault(g, []).extend(l)
            arama += arama2
    except Exception as e:  # engel, ağ hatası: sıfır katmanı olmadan devam
        veri = {"durum": "hata", "mesaj": f"Akakçe okunamadı: {str(e)[:120]}", "urunler": []}
        with open(_sifir_yolu(sorgu), "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
        return veri
    urunler, notlar = [], []
    for grup in ("tek", "kit"):
        for u in adaylar.get(grup, [])[:2]:
            if istek >= 4:
                break
            try:
                istek += 1
                d = yeni_fiyat.urun_ayristir(cek.getir(u["url"]), u["url"])
            except Exception:
                continue
            if d.get("ad") and yeni_fiyat._grup_ve_uygun(d["ad"], sorgu) != grup:
                notlar.append(f"{d['ad'][:60]} aranan ürün değil, atlandı")
                continue
            d["ad"] = d.get("ad") or u["ad"]
            d["grup"] = grup
            urunler.append(d)
            break
    if urunler:
        mesaj = f"Sıfır fiyatlar okundu: {', '.join(u['ad'] for u in urunler)}."
    elif arama:
        mesaj = (f"Akakçe'de {len(arama)} ürün çıktı ama hiçbiri aranan modelin kendisi değil "
                 f"(farklı sürüm, aksesuar ya da başka ürün); sıfır fiyat bulunamadı.")
    else:
        mesaj = "Akakçe'de bu arama için ürün bulunamadı."
    veri = {"durum": "tamam" if urunler else "bulunamadi", "mesaj": mesaj, "notlar": notlar,
            "zaman": datetime.now().isoformat(timespec="seconds"), "urunler": urunler,
            "arama_urun_sayisi": len(arama), "istek": istek,
            # Yeni nesil tespiti (V7) için arama sonuçlarındaki ürün adları; ek istek yok
            "arama_adlari": [u["ad"] for u in arama][:60]}
    with open(_sifir_yolu(sorgu), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)
    return veri


def _sifir_oku(sorgu: str) -> Dict:
    try:
        with open(_sifir_yolu(sorgu), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _sifir_karsilastir(sonuc: Dict, sifir: Dict, sorgu: str) -> Dict:
    """Karşılaştırma ya da neden yapılamadığı (sessiz boş dönmez, K-45)."""
    from . import yeni_fiyat
    if not sifir:
        return {"karar": None, "neden": "Sıfır fiyatlar henüz okunmadı; Ara'ya basınca Akakçe okunur."}
    if not sifir.get("urunler"):
        return {"karar": None, "neden": sifir.get("mesaj") or "Sıfır fiyat bulunamadı."}
    k = yeni_fiyat.karsilastir(sonuc, sifir["urunler"], sorgu, json.loads(ayar_oku()))
    if not k:
        grup = (sonuc.get("oneri") or {}).get("grup_adi", "aynı grup")
        return {"karar": None, "neden": f"Akakçe'de önerinin grubunda ({grup}) sıfır ürün bulunamadı."}
    return k


def _sonuc_paketi(sorgu: str, kaynak_durumu: List[Dict]) -> Dict:
    from . import yeni_fiyat
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        alimlar = depo.alimlar()
    finally:
        depo.kapat()
    alinan = {a["ilan_id"] for a in alimlar}
    if alinan:  # alınan ilan bir daha önerilmez (V14)
        ilanlar = [i for i in ilanlar if i["id"] not in alinan]
    from . import kalkan as _kalkan
    kalkanlar = _kalkan.bul(ilanlar, _taramalar(sorgu))
    kalkan_kayit = []
    if kalkanlar:  # yayından kalkmış ilan puanlamaya girmez (V19)
        kalkan_kayit = [{"id": i["id"], "baslik": i.get("baslik"), "fiyat": i.get("fiyat"),
                         "son_gorulme": (i.get("son_gorulme") or "")[:10], "neden": kalkanlar[i["id"]]}
                        for i in ilanlar if i["id"] in kalkanlar]
        ilanlar = [i for i in ilanlar if i["id"] not in kalkanlar]
    from . import denetim
    sonuc = _olasi_duzelt(teklif.degerlendir(ilanlar, sorgu, kriterler=_kriterler(sorgu)))
    egilim = _egilim_guncelle(sorgu, sonuc)
    sifir = _sifir_oku(sorgu)
    sifir_k = _sifir_karsilastir(sonuc, sifir, sorgu)
    sifir_egilim = _sifir_egilim_guncelle(sorgu, sifir_k)
    from . import nesil as _nesil
    nesil_notu = None if (sonuc.get("marka_sorgusu") or sonuc.get("tur_sorgusu") or sonuc.get("secenekler")) else \
        _nesil.notu(sorgu, ilanlar, sifir.get("arama_adlari"))
    # Açıklaması okunmamış olası birinciler (K-56): sonuç ekranında "Adayları aç" ile otomatik gezme bunlardan başlar
    olasi = set(sonuc.get("olasi_birinci_okunmadi") or [])
    adaylar = sorted([k for k in sonuc["liste"] if k["id"] in olasi and k.get("url")],
                     key=lambda k: (-k.get("ust_sinir", 0), -k["puan"]))
    _favori_isaretle(sonuc)
    from . import sorular as _sorular
    sorular = None
    if sonuc.get("oneri"):
        o = sonuc["oneri"]
        liste = _sorular.sorular(o, next((i for i in ilanlar if i["id"] == o["id"]), None), sonuc.get("kategori") or "genel")
        sorular = {"id": o["id"], "liste": liste, "mesaj": _sorular.mesaj(liste)}
    izl = _izleme_oku().get(_ist_anahtari(sorgu))
    _widget_yaz(sorgu, sonuc, egilim, izl)
    return {
        "izleme": {"saat": izl["saat"], "son_kontrol": izl.get("son_kontrol"),
                   "son_ozet": izl.get("son_ozet")} if izl else None,
        "sorgu": sorgu,
        "sonuc": sonuc,
        "ilk_aday": adaylar[0]["url"] if adaylar else None,
        "aday_sayisi": len(adaylar),
        "denetim": denetim.oz_denetim(sonuc, tarama_istatistigi(sorgu, onceki=True), sifir_k, denetim.oku(_dizin())),
        "sifir": sifir_k,
        "egilim": egilim,
        "sifir_egilim": sifir_egilim,
        "nesil": nesil_notu,
        "sorular": sorular,
        "hedef": _hedef_isle(sorgu, sonuc),
        "kalkan": kalkan_kayit,
        "alimlar": [dict(a, tasarruf=_alim_tasarruf(a)) for a in alimlar
                    if _ist_anahtari(a.get("sorgu") or "") == _ist_anahtari(sorgu)],
        "sifir_zaman": sifir.get("zaman"),
        "kaynak_durumu": kaynak_durumu,
        "tarayici": _tarayici_adresleri(sorgu),
    }


# ---------------- Ayarlar sayfası (V9, K-69) ----------------
def ayarlar_ozeti() -> str:
    depo = _depo()
    try:
        ilan = depo.db.execute("SELECT COUNT(*) FROM ilanlar").fetchone()[0]
        aciklamali = depo.db.execute("SELECT COUNT(*) FROM ilanlar WHERE aciklama IS NOT NULL AND aciklama != ''").fetchone()[0]
        favori = depo.db.execute("SELECT COUNT(*) FROM favoriler").fetchone()[0]
        ozet = depo.db.execute("SELECT COUNT(*) FROM fiyat_ozeti").fetchone()[0]
    finally:
        depo.kapat()
    return _json({"ayar": json.loads(ayar_oku()), "izlemeler": _izleme_listesi(_izleme_oku()),
                  "kayit": {"ilan": ilan, "aciklamali": aciklamali, "favori": favori, "fiyat_ozeti": ozet,
                            "arama": len(json.loads(son_aramalar()))}})


def fiyat_hafizasini_sil(anahtar: str = "") -> str:
    """Fiyat özetleri (eğilim) ve sıfır fiyat geçmişi silinir; ilanlar ve ilanların kendi fiyat geçmişi kalır.
    anahtar verilirse yalnızca o ürünün kayıtları (V24, K-84)."""
    depo = _depo()
    try:
        with depo.db:
            if anahtar:
                a = _ist_anahtari(anahtar)
                depo.db.execute("DELETE FROM fiyat_ozeti WHERE anahtar IN (?, ?)", (a, "sifir:" + a))
            else:
                depo.db.execute("DELETE FROM fiyat_ozeti")
    finally:
        depo.kapat()
    return _json({"mesaj": "Bu ürünün fiyat kayıtları silindi." if anahtar else "Fiyat eğilimi kayıtları silindi."})


# ---------------- Cihazdaki fiyat hafızası (V24, K-84) ----------------
def fiyat_hafizasi() -> str:
    """Cihazın hatırladığı ürünler: son medyan, en düşük, ilan sayısı, tarih, eğilim ve en iyi sıfır (ağa gitmez)."""
    from . import egilim as eg, hafiza
    from datetime import date
    depo = _depo()
    try:
        anahtarlar = [r[0] for r in depo.db.execute("SELECT DISTINCT anahtar FROM fiyat_ozeti")]
        ozetler = {a: depo.ozetler(a) for a in anahtarlar}
    finally:
        depo.kapat()
    bugun = date.today()
    kumeler: Dict[str, Dict] = {}
    for a, oz in ozetler.items():
        if a.startswith("sifir:"):
            continue
        gecerli = [z for z in oz if z.get("medyan")]
        if not gecerli:
            continue
        son = gecerli[-1]
        e = eg.hesapla(oz, bugun)
        sf = [z for z in ozetler.get("sifir:" + a, []) if z.get("medyan")]
        satir = {"anahtar": a, "gun": son["gun"], "medyan": son["medyan"], "en_dusuk": son.get("en_dusuk"),
                 "adet": son.get("adet"), "oneri": son.get("oneri"), "kayit": len(gecerli),
                 "yas_gun": (bugun - date.fromisoformat(son["gun"])).days,
                 "egilim": e.get("metin") if e.get("durum") == "tamam" else None,
                 "sifir": {"fiyat": sf[-1]["medyan"], "gun": sf[-1]["gun"]} if sf else None}
        k = hafiza.kume_anahtari(a)
        if k not in kumeler or satir["gun"] > kumeler[k]["gun"]:
            kumeler[k] = satir
    liste = sorted(kumeler.values(), key=lambda x: (x["gun"], x["anahtar"]), reverse=True)
    return _json({"urunler": liste, "adet": len(liste)})


def fiyat_sor(sorgu: str, fiyat="") -> str:
    """"Bu fiyat iyi mi?": kullanıcının gördüğü fiyatı, cihazdaki ilanlara (sonuç ekranıyla aynı hesap) ya da
    ilan azsa son fiyat kaydına göre değerlendirir. Ağa gitmez, hiçbir şey yazmaz."""
    from . import hafiza, kalkan as _kalkan
    from .normalize import fiyat_coz
    sorgu = (sorgu or "").strip()
    if not sorgu:
        return _json({"hata": "Ürünü yazın."})
    f = fiyat_coz(str(fiyat or "")) if str(fiyat or "").strip() else None
    if not f or f <= 0:
        return _json({"hata": "Fiyatı yazın (ör. 38500)."})
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        alinan = {a["ilan_id"] for a in depo.alimlar()}
        a = _ist_anahtari(sorgu)
        ozetler = depo.ozetler(a)
        if not ozetler:  # aynı ürün farklı kelime sırasıyla aranmış olabilir
            k = hafiza.kume_anahtari(a)
            for (x,) in depo.db.execute("SELECT DISTINCT anahtar FROM fiyat_ozeti"):
                if not x.startswith("sifir:") and hafiza.kume_anahtari(x) == k:
                    a, ozetler = x, depo.ozetler(x)
                    break
        sf = [z for z in depo.ozetler("sifir:" + a) if z.get("medyan")]
    finally:
        depo.kapat()
    adaylar = [i for i in ilanlar if i["id"] not in alinan]
    kalkan = _kalkan.bul(adaylar, _taramalar(sorgu))
    s = _olasi_duzelt(teklif.degerlendir([i for i in adaylar if i["id"] not in kalkan], sorgu,
                                         kriterler=_kriterler(sorgu)))
    if s.get("marka_sorgusu") or s.get("tur_sorgusu"):
        return _json({"hata": "Marka ya da tür değil, belirli bir model yazın (ör. \"Sony A7C\")."})
    son = {i["id"]: i.get("son_gorulme") for i in ilanlar}
    r = hafiza.degerlendir(float(f), s, son, ozetler, {"fiyat": sf[-1]["medyan"], "gun": sf[-1]["gun"]} if sf else None)
    return _json(dict(r, sorgu=sorgu))


# ---------------- Teşhis dosyası ve hata kaydı (V11, K-71) ----------------
def guvenli(islev: str, *arg):
    """Kotlin'in bütün motor çağrıları buradan geçer: hata olursa türü ve yeri teşhise yazılır, sonra hata
    aynen yükselir (Kotlin "Hata: …" gösterir)."""
    f = globals().get(islev)
    if islev.startswith("_") or islev == "guvenli" or not callable(f):
        raise AttributeError(f"Bilinmeyen işlev: {islev}")
    try:
        return f(*arg)
    except Exception as e:
        try:
            from . import denetim
            if _AYAR.get("db"):
                denetim.hata_kaydet(_dizin(), islev, e)
        except Exception:
            pass
        raise


TESHIS_ARAMA = 5  # teşhise girecek en son arama sayısı


def _teshis_arama(q: str, ilanlar: List[Dict]) -> Dict:
    ist = tarama_istatistigi(q, onceki=True)
    tarama = {k: v for k, v in ist.items() if isinstance(v, (int, float, bool)) or
              (isinstance(v, str) and len(v) < 200)}
    sayfalar = ist.get("sayfalar") or []
    tarama["sayfa_sayisi"] = len(sayfalar)
    tarama["siralama_uygulanmadi"] = sum(1 for x in sayfalar if isinstance(x, dict) and x.get("siralama_uygulandi") is False)
    tarama["gorulen_sayi"] = len(ist.get("gorulen") or []) if not isinstance(ist.get("gorulen"), int) else ist["gorulen"]
    d = {"sorgu": q, "tarama": tarama}
    try:
        s = _olasi_duzelt(teklif.degerlendir(ilanlar, q, kriterler=_kriterler(q)))
    except Exception as e:  # teşhis hiçbir zaman hatadan dolayı eksik çıkmasın
        d["hesap_hatasi"] = type(e).__name__
        return d
    o = s.get("oneri") or {}
    d.update({"kategori": s.get("kategori"), "uygun_ilan": len(s.get("liste") or []),
              "kesin_degil": bool(s.get("kesin_degil")), "marka_sorgusu": bool(s.get("marka_sorgusu")),
              "olasi_birinci_okunmadi": len(s.get("olasi_birinci_okunmadi") or []),
              "okunamayan": len(s.get("okunamayan") or []),
              "oneri": {"puan": o.get("puan"), "fiyat": o.get("fiyat"), "grup": o.get("grup"),
                        "aciklama_var": bool(o.get("aciklama_var")), "guven": (o.get("guven") or {}).get("seviye")}
              if o else None})
    from . import denetim
    d["oz_denetim"] = [{"seviye": x.get("seviye"), "kod": x.get("kod"), "not": x.get("metin")}
                       for x in denetim.oz_denetim(s, dict(ist), None, denetim.oku(_dizin()))]
    return d


def teshis_dosyasi(cihaz_json: str = "") -> str:
    """Sorun bildirmek için küçük dosya: sürüm, cihaz, ayarlar, sayılar, son aramaların tarama sayaçları ve öz
    denetimi, tarayıcı olayları, ayrıştırma uyarılarının yapı ipuçları, motor hataları. İlan başlığı, açıklaması,
    ilan adresi, satıcı bilgisi ve HTML parçası yazılmaz; dosya yazılmadan önce denetlenir (V11, K-71)."""
    from . import __version__, denetim
    try:
        cihaz = json.loads(cihaz_json) if cihaz_json else {}
        cihaz = cihaz if isinstance(cihaz, dict) else {}
    except ValueError:
        cihaz = {}
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        tablolar = {t: depo.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("ilanlar", "fiyat_gecmisi", "foto_ozetleri", "ziyaretler", "fiyat_ozeti", "favoriler")}
        tablolar["aciklamali"] = depo.db.execute(
            "SELECT COUNT(*) FROM ilanlar WHERE aciklama IS NOT NULL AND aciklama != ''").fetchone()[0]
    finally:
        depo.kapat()
    kaynaklar: Dict[str, int] = {}
    for i in ilanlar:
        kaynaklar[i.get("kaynak") or "?"] = kaynaklar.get(i.get("kaynak") or "?", 0) + 1
    t = denetim.oku(_dizin())
    olaylar = [{"zaman": o.get("zaman"), "tur": o.get("tur"), "mesaj": o.get("mesaj"),
                "yer": denetim.adres_genel(o.get("adres") or "")} for o in t.get("olaylar") or []]
    ayristirma = [{"zaman": a.get("zaman"), "tur": a.get("tur"), "neden": a.get("neden"),
                   "yer": denetim.adres_genel(a.get("adres") or ""), "html_boyu": a.get("html_boyu"),
                   "siniflar": a.get("siniflar")} for a in t.get("ayristirma") or []]
    try:
        db_boyu = os.path.getsize(_AYAR["db"])
    except OSError:
        db_boyu = None
    onbellek = len(os.listdir(_AYAR["onbellek"])) if _AYAR.get("onbellek") and os.path.isdir(_AYAR["onbellek"]) else 0
    try:
        with open(os.path.join(_dizin(), "bakim.txt"), encoding="utf-8") as f:
            son_bakim = f.read().strip()[:25]
    except OSError:
        son_bakim = None
    veri = {
        "tur": "ikinci-el-teshis", "olusturma": datetime.now().isoformat(timespec="seconds"),
        "uygulama_surumu": __version__, "motor_surumu": teklif.MOTOR_SURUMU,
        "python": sys.version.split()[0], "cihaz": cihaz,
        "ayar": json.loads(ayar_oku()),
        "kayit": {**tablolar, "kaynaklar": kaynaklar, "veritabani_bayt": db_boyu, "onbellek_dosyasi": onbellek,
                  "son_bakim": son_bakim},
        "izlemeler": [{"sorgu": z.get("sorgu"), "saat": z.get("saat"), "son_kontrol": z.get("son_kontrol")}
                      for z in _izleme_listesi(_izleme_oku())],
        "aramalar": [_teshis_arama(q, ilanlar) for q in json.loads(son_aramalar())[:TESHIS_ARAMA]],
        "olaylar": olaylar, "ayristirma_uyarilari": ayristirma, "hatalar": t.get("hatalar") or [],
    }
    veri = denetim.teshis_temizle(veri)
    yasak = []
    for i in ilanlar:
        yasak.append((i.get("baslik") or "")[:60])
        yasak.append((i.get("aciklama") or "")[:40])
    sorunlar = denetim.teshis_denetle(veri, yasak)
    if sorunlar:  # temizlemeden geçen bir şey kaldıysa o değer çıkarılır, dosya yine yazılır
        veri = _teshis_cikar(veri, set(x.split(":")[0] for x in sorunlar))
        sorunlar = denetim.teshis_denetle(veri, yasak)
    veri["denetim"] = {"sonuc": "geçti" if not sorunlar else "sorunlu", "sorun": len(sorunlar)}
    dizin = os.path.join(_dizin(), "disa")
    os.makedirs(dizin, exist_ok=True)
    yol = os.path.join(dizin, f"ikinci-el-teshis-{datetime.now().strftime('%Y%m%d-%H%M')}.json")
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    return _json({"dosyalar": [yol], "denetim": veri["denetim"]["sonuc"]})


def _teshis_cikar(veri, yollar: set, yol: str = "$"):
    """Denetimde sorunlu çıkan değerleri "[çıkarıldı]" yapar (yasak alanlar zaten temizlemede düşmüştür)."""
    if yol in yollar:
        return "[çıkarıldı]"
    if isinstance(veri, dict):
        return {k: _teshis_cikar(v, yollar, f"{yol}.{k}") for k, v in veri.items()}
    if isinstance(veri, list):
        return [_teshis_cikar(v, yollar, f"{yol}[{i}]") for i, v in enumerate(veri)]
    return veri


# ---------------- Ana ekran widget'ı (V8, K-68) ----------------
def _widget_yolu() -> str:
    return os.path.join(os.path.dirname(_AYAR["db"]), "widget.json")


def _widget_yaz(sorgu: str, sonuc: Dict, egilim: Dict, izl) -> None:
    """Widget Python'u başlatmadan okusun diye her sonuç hesaplanınca küçük bir özet dosyası yazılır."""
    if not sorgu or sonuc.get("marka_sorgusu"):
        return
    try:
        with open(_widget_yolu(), encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        veri = {}
    o = sonuc.get("oneri") or {}
    t = o.get("teklif_araligi") or {}
    veri.setdefault("aramalar", {})[_ist_anahtari(sorgu)] = {
        "sorgu": sorgu, "izleniyor": bool(izl),
        "baslik": o.get("baslik"), "fiyat": o.get("fiyat"), "puan": o.get("puan"),
        "teklif": [t.get("alt"), t.get("ust")] if t.get("durum") == "oner" else None,
        "yon": (egilim or {}).get("yon"), "egilim": (egilim or {}).get("metin"),
        "son_ozet": ((izl or {}).get("son_ozet") or {}).get("metin"),
        "zaman": datetime.now().isoformat(timespec="minutes")}
    veri["son"] = _ist_anahtari(sorgu)
    # en çok 20 arama tutulur
    if len(veri["aramalar"]) > 20:
        for k in sorted(veri["aramalar"], key=lambda k: veri["aramalar"][k]["zaman"])[:-20]:
            veri["aramalar"].pop(k, None)
    with open(_widget_yolu(), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)


def widget_verisi() -> str:
    """Widget'ın göstereceği arama: izlenen ilk arama, yoksa son bakılan."""
    try:
        with open(_widget_yolu(), encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        return _json({"bos": True})
    izlenen = [v for v in veri.get("aramalar", {}).values() if v.get("izleniyor")]
    secili = sorted(izlenen, key=lambda v: v["zaman"])[-1] if izlenen else veri.get("aramalar", {}).get(veri.get("son"))
    return _json(secili or {"bos": True})


# ---------------- Kayıtlı arama izleme (V4, K-64) ----------------
def _izleme_yolu() -> str:
    return os.path.join(os.path.dirname(_AYAR["db"]), "izlemeler.json")


def _izleme_oku() -> Dict:
    try:
        with open(_izleme_yolu(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _izleme_yaz(veri: Dict) -> None:
    with open(_izleme_yolu(), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)


def izleme_adresi(sorgu: str) -> str:
    """En yeni ilanlar sayfası: arama adresinin aynısı, sıralama tarihe göre (yeni önce)."""
    return _url_param(_tarayici_adresleri(sorgu)["sahibinden"], sorting="date_desc")


def _izleme_listesi(veri: Dict) -> List[Dict]:
    return [{"sorgu": v["sorgu"], "saat": v["saat"], "adres": v["adres"], "son_kontrol": v.get("son_kontrol"),
             "son_ozet": (v.get("son_ozet") or {}).get("metin")} for v in veri.values()]


def izleme_ayarla(sorgu: str, saat) -> str:
    """saat: 6, 12 ya da 24; 0 izlemeyi kapatır. Liste döner (uygulama bildirim zamanlarını buna göre kurar)."""
    from . import izleme
    sorgu = (sorgu or "").strip()
    try:
        saat = int(saat or 0)
    except (TypeError, ValueError):
        saat = 0
    veri = _izleme_oku()
    a = _ist_anahtari(sorgu)
    if not sorgu:
        return _json({"hata": "Önce bir arama yapın."})
    if saat == 0:
        veri.pop(a, None)
    elif saat not in izleme.SAATLER:
        return _json({"hata": "İzleme sıklığı 6, 12 ya da 24 saat olabilir."})
    else:
        onceki = veri.get(a) or {}
        veri[a] = dict(onceki, sorgu=sorgu, saat=saat, adres=izleme_adresi(sorgu))
    _izleme_yaz(veri)
    return _json({"izlemeler": _izleme_listesi(veri)})


def izlemeler() -> str:
    return _json({"izlemeler": _izleme_listesi(_izleme_oku())})


def _izleme_farki(sorgu: str, onceki_anlik: Optional[Dict]):
    """İzleme ve canlı izleme için ortak hesap: kalkan ilanlar düşülür, önceki anlık durumla fark, hedef."""
    from . import izleme
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
    finally:
        depo.kapat()
    from . import kalkan as _kalkan
    kalkanlar = _kalkan.bul(ilanlar, _taramalar(sorgu))
    ilanlar = [i for i in ilanlar if i["id"] not in kalkanlar]
    s = teklif.degerlendir(ilanlar, sorgu, kriterler=_kriterler(sorgu))
    simdi = izleme.anlik(s)
    ozet = izleme.fark(onceki_anlik, simdi, s)
    h = _hedef_isle(sorgu, s)
    if h and h["yeni"]:  # V20: hedefin altına yeni inen ilan bildirimin başında yazar
        ozet = dict(ozet, metin=h["metin"] + " " + ozet["metin"])
    return s, simdi, ozet, h


def izleme_tamamlandi(sorgu: str) -> str:
    """İzleme sayfası okununca: önceki kontrolle fark, yeni anlık durum kaydedilir."""
    veri = _izleme_oku()
    a = _ist_anahtari(sorgu)
    kayit = veri.get(a)
    if not kayit:
        return _json({"hata": "Bu arama izlenmiyor."})
    s, simdi, ozet, h = _izleme_farki(kayit["sorgu"], kayit.get("anlik"))
    kayit.update(anlik=simdi, son_ozet=ozet, son_kontrol=datetime.now().isoformat(timespec="minutes"))
    _izleme_yaz(veri)
    # Kotlin bildirimi bu sayılara bakar (V20 öncesinde bu alanlar yoktu, yalnızca "daha iyi öneri" bildiriliyordu)
    return _json(dict(ozet, sorgu=kayit["sorgu"], yeni_sayisi=len(ozet.get("yeni") or []),
                      ucuzlayan_sayisi=len(ozet.get("ucuzlayan") or []), hedef_yeni=len((h or {}).get("yeni") or [])))


# ---------------- Canlı izleme: en yeni ilanlar sayfasının tazeliği (V23, K-83) ----------------
def _canli_yolu() -> str:
    return os.path.join(os.path.dirname(_AYAR["db"]), "canli.json")


def _canli_oku() -> Dict:
    try:
        with open(_canli_yolu(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def canli_adresi(sorgu: str) -> str:
    """Canlı izlemede yeniden yüklenecek sayfa: aramanın en yeni ilanlar sayfası (sorting=date_desc)."""
    from . import izleme
    sorgu = (sorgu or "").strip()
    if not sorgu:
        return _json({"hata": "Önce bir arama yapın."})
    return _json({"sorgu": sorgu, "adres": izleme_adresi(sorgu), "dakikalar": list(izleme.CANLI_DAKIKALAR),
                  "saatler": list(izleme.CANLI_SAATLER)})


def canli_basla(sorgu: str) -> str:
    """Yeni canlı izleme oturumu: önceki oturumun anlık durumu silinir, ilk kontrol yalnızca başlangıç alır."""
    veri = _canli_oku()
    veri.pop(_ist_anahtari(sorgu), None)
    with open(_canli_yolu(), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)
    return _json({"tamam": True})


def canli_kontrol(sorgu: str, mod: str = "onemli") -> str:
    """Canlı izlemede en yeni ilanlar sayfası her okunduğunda: önceki kontrolle fark ve bildirim kararı.
    mod "onemli": yalnızca daha iyi öneri, hedefin altı ya da kıyas medyanının altındaki yeni/ucuzlayan ilan;
    mod "hepsi": her yeni ya da ucuzlayan ilan."""
    from . import izleme
    sorgu = (sorgu or "").strip()
    if not sorgu:
        return _json({"hata": "Arama yok."})
    veri = _canli_oku()
    a = _ist_anahtari(sorgu)
    kayit = veri.get(a) or {}
    s, simdi, ozet, h = _izleme_farki(sorgu, kayit.get("anlik"))
    karar = izleme.canli_karar(ozet, s, (h or {}).get("yeni") or [], mod)
    sayac = int(kayit.get("kontrol", 0)) + 1
    veri[a] = {"sorgu": sorgu, "anlik": simdi, "kontrol": sayac,
               "son_kontrol": datetime.now().isoformat(timespec="minutes")}
    with open(_canli_yolu(), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)
    return _json(dict(ozet, sorgu=sorgu, kontrol=sayac, bildir=karar["bildir"], bildirim=karar["metin"],
                      yeni_sayisi=len(ozet.get("yeni") or []), ucuzlayan_sayisi=len(ozet.get("ucuzlayan") or []),
                      hedef_yeni=len((h or {}).get("yeni") or [])))


# ---------------- İki modeli karşılaştırma (V22, K-82) ----------------
def _model_ozeti(sorgu: str, ilanlar: List[Dict], alinan: set) -> Dict:
    """Bir aramanın yan yana gösterilecek özeti; sonuç ekranıyla aynı hesap, ama hiçbir şey yazmaz."""
    from . import egilim as eg, kalkan as _kalkan
    adaylar = [i for i in ilanlar if i["id"] not in alinan]
    k = _kalkan.bul(adaylar, _taramalar(sorgu))
    s = _olasi_duzelt(teklif.degerlendir([i for i in adaylar if i["id"] not in k], sorgu, kriterler=_kriterler(sorgu)))
    o = s.get("oneri") or {}
    st = s.get("istatistik") or {}
    sifir = _sifir_karsilastir(s, _sifir_oku(sorgu), sorgu) if o else {}
    d = _depo()
    try:
        e = eg.hesapla(d.ozetler(_ist_anahtari(sorgu)))
    finally:
        d.kapat()
    return {"sorgu": sorgu, "kategori": s.get("kategori"), "ilan_sayisi": s.get("ilan_sayisi") or 0,
            "medyan": st.get("medyan"), "en_dusuk": st.get("en_dusuk"), "kesin_degil": bool(s.get("kesin_degil")),
            "marka_sorgusu": bool(s.get("marka_sorgusu") or s.get("tur_sorgusu")),
            "oneri": {"id": o.get("id"), "baslik": o.get("baslik"), "fiyat": o.get("fiyat"), "puan": o.get("puan"),
                      "url": o.get("url"), "teklif": o.get("teklif_araligi"), "guven": (o.get("guven") or {}).get("seviye"),
                      "garanti": " · ".join(m["metin"] for m in o.get("maddeler") or [] if m.get("tur") == "garanti") or None}
            if o else None,
            "sifir": ((sifir or {}).get("en_iyi") or {}).get("etkin_maliyet"),
            "sifir_karar": (sifir or {}).get("karar"),
            "egilim": e.get("metin") if e.get("durum") != "yok" else None}


def modelleri_karsilastir(sorgu1: str, sorgu2: str) -> str:
    """İki aramanın en iyi teklifi, medyanı, ilan sayısı, sıfır fiyatı ve eğilimi yan yana (ağa gitmez)."""
    sorgular = [(sorgu1 or "").strip(), (sorgu2 or "").strip()]
    if not all(sorgular) or _ist_anahtari(sorgular[0]) == _ist_anahtari(sorgular[1]):
        return _json({"hata": "Karşılaştırmak için iki farklı ürün yazın."})
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        alinan = {a["ilan_id"] for a in depo.alimlar()}
    finally:
        depo.kapat()
    a, b = (_model_ozeti(q, ilanlar, alinan) for q in sorgular)
    satirlar = []
    if a["oneri"] and b["oneri"]:
        fark = b["oneri"]["fiyat"] - a["oneri"]["fiyat"]
        ucuz, pahali = (a, b) if fark >= 0 else (b, a)
        satirlar.append(f"En iyi teklifler arasında {teklif.tl_bicim(abs(fark))} fark var; "
                        f"{ucuz['sorgu']} %{round(100 * abs(fark) / pahali['oneri']['fiyat'])} daha ucuz.")
    if a["medyan"] and b["medyan"]:
        satirlar.append(f"Medyanlar: {a['sorgu']} {teklif.tl_bicim(a['medyan'])}, {b['sorgu']} {teklif.tl_bicim(b['medyan'])}.")
    for x in (a, b):
        if x["ilan_sayisi"] < 8:
            satirlar.append(f"{x['sorgu']} için yalnızca {x['ilan_sayisi']} ilan var; önce o aramayı tarayın.")
        elif x["kesin_degil"]:
            satirlar.append(f"{x['sorgu']} önerisi kesin değil (okunmamış güçlü aday ya da görülmemiş ilan var).")
    return _json({"modeller": [a, b], "ozet": satirlar})


# ---------------- Ne kadara satarım (V21, K-81) ----------------
def satis_fiyati(sorgu: str, durum_json: str = "{}") -> str:
    """Kendi ürününü satarken fiyat önerisi ve ilan metni taslağı; ağa gitmez, depodaki ilanlarla."""
    from . import satis
    sorgu = (sorgu or "").strip()
    if not sorgu:
        return _json({"hata": "Satacağınız ürünü yazın."})
    try:
        durum = json.loads(durum_json or "{}")
        durum = durum if isinstance(durum, dict) else {}
    except ValueError:
        return _json({"hata": "Durum bilgisi okunamadı."})
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
    finally:
        depo.kapat()
    from . import kalkan as _kalkan
    k = _kalkan.bul(ilanlar, _taramalar(sorgu))
    s = teklif.degerlendir([i for i in ilanlar if i["id"] not in k], sorgu)  # kişisel kriterler satışta uygulanmaz
    return _json(satis.oner(s, sorgu, durum))


# ---------------- Hedef fiyat alarmı (V20, K-80) ----------------
def _hedef_yolu() -> str:
    return os.path.join(_dizin(), "hedefler.json")


def _hedefler() -> Dict:
    try:
        with open(_hedef_yolu(), encoding="utf-8") as f:
            v = json.load(f)
            return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _hedefler_yaz(v: Dict) -> None:
    with open(_hedef_yolu(), "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False)


def hedef_ayarla(sorgu: str, fiyat="", puan="") -> str:
    """Hedef fiyat (TL) ve isteğe bağlı en düşük puan; fiyat boş ya da 0 ise hedef kaldırılır."""
    from .normalize import fiyat_coz
    sorgu = (sorgu or "").strip()
    if not sorgu:
        return _json({"hata": "Önce bir arama yapın."})
    v = _hedefler()
    a = _ist_anahtari(sorgu)
    f = fiyat_coz(fiyat) if str(fiyat or "").strip() not in ("", "0") else None
    if not f:
        v.pop(a, None)
        _hedefler_yaz(v)
        return _json({"hedef": None})
    try:
        p = int(puan) if str(puan or "").strip() else None
    except ValueError:
        return _json({"hata": "Puan 0–100 arası bir sayı olmalı."})
    eski = v.get(a) or {}
    v[a] = {"sorgu": sorgu, "fiyat": round(f), "puan": p,
            # hedef değişince önceki bildirimler sıfırlanır (yeni şart, yeni haber)
            "bildirilen": eski.get("bildirilen") if eski.get("fiyat") == round(f) and eski.get("puan") == p else []}
    _hedefler_yaz(v)
    return _json({"hedef": {k: v[a][k] for k in ("sorgu", "fiyat", "puan")}})


def _hedef_isle(sorgu: str, sonuc: Dict, isaretle: bool = True) -> Optional[Dict]:
    from . import hedef as _hedef
    v = _hedefler()
    h = v.get(_ist_anahtari(sorgu))
    d = _hedef.degerlendir(sonuc, h)
    if d and d["yeni"] and isaretle:
        _hedef.isaretle(h, d["yeni"])
        _hedefler_yaz(v)
    return d


# ---------------- Favoriler ve karşılaştırma (V3, K-63) ----------------
def _favori_isaretle(sonuc: Dict) -> None:
    depo = _depo()
    try:
        fav = depo.favoriler()
    finally:
        depo.kapat()
    sonuc["favori_sayisi"] = sum(1 for k in sonuc.get("liste") or [] if k["id"] in fav)
    kartlar = list(sonuc.get("liste") or []) + [sonuc.get(a) for a in ("oneri", "en_ucuz", "en_iyi_set", "en_iyi_kayitsiz")]
    for k in kartlar:
        if k and k["id"] in fav:
            k["favori"] = True
            ilk = fav[k["id"]].get("ilk_fiyat")
            if ilk and k["fiyat"] < ilk - 0.5:
                k["favori_dusus"] = {"ilk": ilk, "son": k["fiyat"], "yuzde": round(100 * (ilk - k["fiyat"]) / ilk)}


def favori_degistir(ilan_id: str, sorgu: str = "") -> str:
    depo = _depo()
    try:
        try:
            durum = depo.favori_degistir(ilan_id, sorgu)
        except KeyError:
            return _json({"hata": "İlan bulunamadı."})
    finally:
        depo.kapat()
    return _json({"favori": durum, "id": ilan_id})


def favoriler_listesi() -> str:
    """Tüm favoriler (aramadan bağımsız): eklendiği andaki fiyat ve şimdiki fiyat."""
    depo = _depo()
    try:
        fav = depo.favoriler()
        harita = {i["id"]: i for i in depo.ilanlar() if i["id"] in fav}
    finally:
        depo.kapat()
    liste = []
    for fid, f in fav.items():
        i = harita.get(fid)
        if not i:
            continue
        ilk = f.get("ilk_fiyat") or i["fiyat"]
        liste.append({"id": fid, "baslik": i.get("baslik"), "fiyat": i["fiyat"], "ilk_fiyat": ilk,
                      "degisim_yuzde": round(100 * (i["fiyat"] - ilk) / ilk) if ilk else 0,
                      "url": i.get("url"), "sorgu": f.get("sorgu"), "eklenme": f["eklenme"][:10],
                      "son_gorulme": (i.get("son_gorulme") or "")[:10]})
    return _json({"favoriler": liste})


def satici_sorulari(ilan_id: str, sorgu: str = "") -> str:
    """Bir ilan için satıcıya sorulacaklar ve kopyalanacak mesaj (V13, K-73). Arama verilirse ilanın o aramadaki
    kartı (teklif aralığı, güven) kullanılır; yoksa ilanın kendi kategorisiyle."""
    from . import sorular as _sorular
    from .kategori import kategori_bul
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        favoriler = depo.favoriler()
    finally:
        depo.kapat()
    ilan = next((i for i in ilanlar if i["id"] == ilan_id), None)
    if not ilan:
        return _json({"hata": "İlan bulunamadı."})
    sorgu = sorgu or (favoriler.get(ilan_id) or {}).get("sorgu") or ""
    kart, kategori = None, None
    if sorgu:
        s = teklif.degerlendir(ilanlar, sorgu, kriterler=_kriterler(sorgu))
        kart = next((k for k in s["liste"] if k["id"] == ilan_id), None)
        kategori = s.get("kategori")
    kart = kart or {"id": ilan_id, "baslik": ilan.get("baslik"), "aciklama_var": bool(ilan.get("aciklama"))}
    kategori = kategori or kategori_bul(ilan.get("baslik") or "")
    liste = _sorular.sorular(kart, ilan, kategori or "genel")
    return _json({"id": ilan_id, "baslik": ilan.get("baslik"), "liste": liste, "mesaj": _sorular.mesaj(liste)})


# ---------------- Teslim kontrol listesi ve "Aldım" (V14, K-74) ----------------
def _teslim_yolu() -> str:
    return os.path.join(_dizin(), "teslim.json")


def _teslim_oku() -> Dict:
    try:
        with open(_teslim_yolu(), encoding="utf-8") as f:
            v = json.load(f)
            return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _ilan_ve_kart(ilan_id: str, sorgu: str):
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
    finally:
        depo.kapat()
    ilan = next((i for i in ilanlar if i["id"] == ilan_id), None)
    s = teklif.degerlendir(ilanlar, sorgu, kriterler=_kriterler(sorgu)) if sorgu else None
    kart = next((k for k in (s or {}).get("liste") or [] if k["id"] == ilan_id), None)
    return ilan, kart, s


def teslim_listesi(ilan_id: str, sorgu: str = "") -> str:
    from . import teslim
    from .kategori import kategori_bul
    ilan, _, s = _ilan_ve_kart(ilan_id, sorgu)
    if not ilan:
        return _json({"hata": "İlan bulunamadı."})
    kategori = (s or {}).get("kategori") or kategori_bul(ilan.get("baslik") or "")
    return _json({"id": ilan_id, "baslik": ilan.get("baslik"), "kategori": kategori,
                  "maddeler": teslim.kontrol_listesi(kategori, _teslim_oku().get(ilan_id))})


def teslim_isaretle(ilan_id: str, kod: str, durum) -> str:
    v = _teslim_oku()
    isaret = set(v.get(ilan_id) or [])
    (isaret.add if str(durum).lower() in ("1", "true", "evet") else isaret.discard)(kod)
    v[ilan_id] = sorted(isaret)
    with open(_teslim_yolu(), "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False)
    return _json({"id": ilan_id, "isaretli": v[ilan_id]})


def _alim_tasarruf(a: Dict) -> Dict:
    from . import teslim
    return teslim.tasarruf(a["odenen"], a.get("medyan"), a.get("sifir_bugunku"))


def aldim(ilan_id: str, sorgu: str = "", odenen=None) -> str:
    """Alım kaydı: ödenen fiyat (verilmezse ilanın fiyatı), o günkü kıyas medyanı ve en iyi sıfır teklifin bugünkü
    değeri saklanır; tasarruf bunlardan hesaplanır. Alınan ilan bir daha önerilmez."""
    ilan, kart, s = _ilan_ve_kart(ilan_id, sorgu)
    if not ilan:
        return _json({"hata": "İlan bulunamadı."})
    from .normalize import fiyat_coz
    tutar = fiyat_coz(odenen) if odenen not in (None, "") else ilan.get("fiyat")
    if not tutar:
        return _json({"hata": "Ödenen fiyat okunamadı."})
    medyan = (kart or {}).get("kiyas") or ((s or {}).get("istatistik") or {}).get("medyan")
    sifir_bugunku = None
    if s and kart:
        k = _sifir_karsilastir(dict(s, oneri=kart), _sifir_oku(sorgu), sorgu)
        sifir_bugunku = ((k or {}).get("en_iyi") or {}).get("etkin_maliyet")
    depo = _depo()
    try:
        depo.alim_kaydet(ilan_id, float(tutar), datetime.now().isoformat(timespec="minutes"), sorgu,
                         ilan.get("baslik") or "", medyan, sifir_bugunku)
        kayit = next(a for a in depo.alimlar() if a["ilan_id"] == ilan_id)
    finally:
        depo.kapat()
    return _json(dict(kayit, tasarruf=_alim_tasarruf(kayit)))


def aldim_geri_al(ilan_id: str) -> str:
    depo = _depo()
    try:
        silindi = depo.alim_sil(ilan_id)
    finally:
        depo.kapat()
    return _json({"silindi": silindi})


def alimlar_listesi() -> str:
    depo = _depo()
    try:
        liste = [dict(a, tasarruf=_alim_tasarruf(a)) for a in depo.alimlar()]
    finally:
        depo.kapat()
    toplam = sum(a["tasarruf"]["medyana_gore"] or 0 for a in liste)
    return _json({"alimlar": liste, "toplam_medyana_gore": toplam})


KARSILASTIRMA_EN_COK = 3


def karsilastir(idler_json: str, sorgu: str) -> str:
    """2–3 ilanı aynı aramanın puanlamasıyla yan yana koyar. Aramaya girmeyen ilan 'eksik' döner."""
    try:
        idler = [str(x) for x in json.loads(idler_json or "[]")][:KARSILASTIRMA_EN_COK]
    except ValueError:
        return _json({"hata": "Karşılaştırılacak ilanlar okunamadı."})
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
    finally:
        depo.kapat()
    s = teklif.degerlendir(ilanlar, sorgu, kriterler=_kriterler(sorgu))
    harita = {k["id"]: k for k in s["liste"]}
    elenen = {e.get("id"): e["neden"] for e in s["elenen"] if e.get("id")}
    kartlar = [harita[i] for i in idler if i in harita]
    eksik = [{"id": i, "neden": elenen.get(i, "Bu aramada yok")} for i in idler if i not in harita]
    satirlar = []
    for ad, tur in (("Garanti", "garanti"), ("Deklanşör", "shutter"), ("Pil", "pil"), ("Hasar", "hasar"),
                    ("Fiyat geçmişi", "gecmis")):
        satirlar.append({"ad": ad, "degerler": [" · ".join(m["metin"] for m in k["maddeler"] if m["tur"] == tur) or "—"
                                                for k in kartlar]})
    return _json({"sorgu": sorgu, "kartlar": kartlar, "eksik": eksik, "satirlar": satirlar,
                  "en_iyi": max(kartlar, key=lambda k: k["puan"])["id"] if kartlar else None})


def _sifir_egilim_guncelle(sorgu: str, sifir_k: Dict, bugun=None) -> Optional[Dict]:
    """En iyi sıfır teklifin bugünkü değeri günlük saklanır; eğilimi ve ikinci el öneriyle farkı (V7, K-67)."""
    from . import egilim as eg
    from datetime import date
    e = (sifir_k or {}).get("en_iyi")
    if not sorgu or not e:
        return None
    bugun = bugun or date.today()
    anahtar = "sifir:" + _ist_anahtari(sorgu)
    depo = _depo()
    try:
        depo.ozet_yaz(anahtar, bugun.isoformat(), e.get("etkin_maliyet"), e.get("toplam_pesin"), 1,
                      sifir_k.get("ikinci_el_fiyat"))
        ozetler = depo.ozetler(anahtar)
    finally:
        depo.kapat()
    sonuc = eg.hesapla(ozetler, bugun, en_az=1, ad="En iyi sıfır fiyat")
    farklar = [(o["gun"], o["medyan"] - o["oneri"]) for o in ozetler if o.get("medyan") and o.get("oneri")]
    if len(farklar) >= 2:
        (g0, f0), (g1, f1) = farklar[0], farklar[-1]
        yon = "açıldı" if f1 > f0 else "kapandı" if f1 < f0 else "değişmedi"
        sonuc["fark_metni"] = (f"Sıfır ile ikinci el öneri arasındaki fark {g0} gününden beri {yon}: "
                               f"{round(f0):,} → {round(f1):,} TL.".replace(",", "."))
    return sonuc


def _egilim_guncelle(sorgu: str, sonuc: Dict, bugun=None) -> Dict:
    """Bugünün fiyat özetini yazar ve eğilimi döner (V1, K-61). Marka/tür aramasında (farklı ürünler) yazılmaz."""
    from . import egilim as eg
    from datetime import date
    if sonuc.get("marka_sorgusu") or not sorgu:
        return {"durum": "yok", "metin": "", "gunler": []}
    bugun = bugun or date.today()
    anahtar = _ist_anahtari(sorgu)
    depo = _depo()
    try:
        oz = eg.gunluk_ozet(sonuc)
        if oz and oz["medyan"]:
            depo.ozet_yaz(anahtar, bugun.isoformat(), oz["medyan"], oz["en_dusuk"], oz["adet"], oz["oneri"])
        return eg.hesapla(depo.ozetler(anahtar), bugun)
    finally:
        depo.kapat()


def ara(sorgu: str) -> str:
    """Arka planda izinli kaynakları tarar (şimdilik Getmobil), sonra tüm kayıtlı ilanları puanlar."""
    sorgu = (sorgu or "").strip()
    if not sorgu:
        return _json({"hata": "Aranacak ürünü yazın."})
    _aramayi_kaydet(sorgu)
    tarama_sifirla(sorgu)  # Ara: yeni tarama (sayfa kümeleri ve detay bütçesi sıfırdan)
    durum = []
    url = KAYNAKLAR["getmobil"].arama_url(sorgu)
    if not url:
        durum.append({"kaynak": "getmobil", "durum": "atlandi",
                      "mesaj": "Getmobil yalnızca telefon ve tablet modellerinde aranır."})
    else:
        try:
            sayfa = Cekici(onbellek_dizini=_AYAR["onbellek"]).getir(url)
            depo = _depo()
            try:
                s = _kaydet(depo, eklenti.ayristir("getmobil", sayfa, url), "getmobil")
            finally:
                depo.kapat()
            durum.append({"kaynak": "getmobil", "durum": "tamam",
                          "mesaj": f"{s['yeni'] + s['fiyat_degisti'] + s['ayni']} ilan okundu."})
        except EngelHatasi as e:
            durum.append({"kaynak": "getmobil", "durum": "engel", "mesaj": str(e)})
    s0 = _sifir_cek(sorgu)
    durum.append({"kaynak": "akakce", "durum": s0.get("durum"), "mesaj": s0.get("mesaj")})
    for ad in TARAYICI_SITELERI:
        durum.append({"kaynak": ad, "durum": "tarayici",
                      "mesaj": "Bot koruması var; aramayı uygulama içi tarayıcıda açın, açtığınız sayfalar okunur."})
    return _json(_sonuc_paketi(sorgu, durum))


def sonuc(sorgu: str) -> str:
    """Ağa gitmeden yeniden puanlar (tarayıcıdan dönünce)."""
    return _json(_sonuc_paketi(sorgu, []))


def paylasim_isle(metin: str) -> str:
    """Paylaşılan ilanı ekler ve aynı model için sıralamada yerini gösterir."""
    c = paylasim_coz(metin)
    kaynak = c["kaynak"] or "diger"
    if not c["fiyat_var"]:
        if c["url"]:
            return _json({"tarayicida_ac": c["url"],
                          "mesaj": "Bağlantı uygulama içi tarayıcıda açılıyor; sayfa açılınca ilan okunacak."})
        return _json({"hata": "Metinde fiyat bulunamadı. Başlık, fiyat ve açıklamayı birlikte yapıştırın."})
    tek = not re.search(r"^\s*-{3,}\s*$", c["metin"], re.M)
    hamlar = metin_ayristir(c["metin"], tek_ilan=tek)
    for h in hamlar:
        h["url"] = h.get("url") or c["url"]
    depo = _depo()
    try:
        s = _kaydet(depo, hamlar, kaynak)
        ilanlar = {i["id"]: i for i in depo.ilanlar()}
    finally:
        depo.kapat()
    if not s["idler"]:
        return _json({"hata": "İlan okunamadı: başlık ve fiyat bulunamadı."})
    ilan = ilanlar.get(s["idler"][0], {})
    sorgu = (ilan.get("model") or ilan.get("baslik") or "").replace("samsung ", "").replace("apple ", "")
    if ilan.get("hafiza_gb") and ilan.get("model"):
        sorgu += f" {ilan['hafiza_gb']}gb"
    _aramayi_kaydet(sorgu)
    paket = _sonuc_paketi(sorgu, [])
    paket["vurgula"] = s["idler"][0]
    return _json(paket)


def _dogrulama_sayfasi_mi(html: str) -> bool:
    k = html[:200_000].lower()
    return any(i in k for i in ENGEL_ISARETLERI) and len(re.sub(r"<[^>]+>", "", k)) < 20_000


ACIKLAMA_IPUCU = re.compile(r"classifiedDescription|description|aciklama|açıklama|ilan-detay-aciklama|detail-?desc", re.I)
BILGI_IPUCU = re.compile(r"classifiedInfo|ilan-?bilgi|attributes|ozellik|özellik|info-?list", re.I)
DETAY_SAYISI = 10        # K-38: ilan detayı yalnızca en iyi adaylar için açılır
SAYFA_BOYUTU = 50        # sahibinden'in izin verdiği en büyük sayfa boyutu


def _dom_aciklama(html: str) -> str:
    """İlan sayfasındaki gerçek açıklama metni (meta açıklama değil) ve kısa özellik listesi."""
    from .sayfa import agac
    kok = agac(html)
    aciklama, bilgi = "", ""
    for d in kok.dugumler():
        if d.etiket in ("script", "style", "meta", "head"):
            continue
        ip = d.ipucu()
        if ACIKLAMA_IPUCU.search(ip):
            m = re.sub(r"\s+", " ", d.metin()).strip()
            if 20 <= len(m) <= 6000 and len(m) > len(aciklama):
                aciklama = m
        elif BILGI_IPUCU.search(ip) and not bilgi:
            m = re.sub(r"\s+", " ", d.metin()).strip()
            if 10 <= len(m) <= 1500:
                bilgi = m
    return "\n".join(x for x in (aciklama, bilgi) if x)


def _sorgu_url(url: str) -> str:
    """Sayfa adresindeki arama. Adreste yalnızca ürün adı vardır; kutuya yazılan ("… 50000 tl altı") son aramalardan bulunur,
    böylece tarama da aynı bütçe ve şehirle değerlendirilir (K-93)."""
    from urllib.parse import parse_qs, urlparse as _up
    q = parse_qs(_up(url).query)
    aranan = (q.get("query_text") or q.get("q") or [""])[0]
    if aranan and _AYAR["db"]:
        a = _tarama_anahtari(aranan)
        return next((s for s in json.loads(son_aramalar()) if _tarama_anahtari(s) == a), aranan)
    return aranan


def _url_param(url: str, _ezme: bool = True, **degerler) -> str:
    """Adrese parametre koyar. Tekrarlanan parametreler (ör. iki şehir filtresi: address_city=34&address_city=6)
    korunur; 1.5.1'de dict'e çevrilince biri düşüyor, filtre taramanın ortasında değişiyordu (K-51).
    _ezme=False: adreste zaten olan parametreye dokunulmaz."""
    from urllib.parse import parse_qsl, urlencode, urlparse as _up, urlunparse
    p = _up(url)
    q = parse_qsl(p.query, keep_blank_values=True)
    mevcut = {k for k, _ in q}
    for k, v in degerler.items():
        if v is None or (not _ezme and k in mevcut):
            continue
        q = [(a, b) for a, b in q if a != k] + [(k, str(v))]
    return urlunparse(p._replace(query=urlencode(q)))


def _url_param_deger(url: str, ad: str):
    from urllib.parse import parse_qs, urlparse as _up
    v = parse_qs(_up(url).query).get(ad)
    return v[0] if v else None


def _sahibinden_sonraki(url: str, kart_sayisi: int, yeni: int, fiyat_alt: int = None) -> str:
    """sahibinden aramasında sonraki sayfa: sayfa boyutu 50, pagingOffset ilerler, öğrenilen fiyat alt sınırı eklenir."""
    from urllib.parse import parse_qs, urlparse as _up
    if "query_text" not in _up(url).query or kart_sayisi < 20 or yeni == 0:
        return None
    q = parse_qs(_up(url).query)
    ofset = int((q.get("pagingOffset") or ["0"])[0] or 0)
    boyut = int((q.get("pagingSize") or [str(SAYFA_BOYUTU)])[0] or SAYFA_BOYUTU)
    return _url_param(url, pagingOffset=ofset + boyut, pagingSize=boyut,
                      price_min=fiyat_alt if fiyat_alt and "price_min" not in q else None)


DETAY_BUTCESI = 40        # bir taramada en çok ilan sayfası: olası birinci kalmayana kadar açılır, bu sert sınırdır (K-42, K-43)


OKUNAMADI_DENEME = 2      # açıklaması iki açılışta da okunamayan ilan "okunamadı" sayılır (yayından kalkmış olabilir)


def _okunamayanlar(s: Dict, sayilar: Dict[str, int]) -> List[str]:
    """Olası birinciler içinde iki kez açılıp açıklaması okunamayanlar; olası listesinden çıkarılıp ayrı bildirilir."""
    harita = {k["id"]: k for k in s["liste"]}
    return [i for i in s.get("olasi_birinci_okunmadi") or []
            if sayilar.get(harita[i].get("url") or "", 0) >= OKUNAMADI_DENEME]


def _olasi_duzelt(s: Dict) -> Dict:
    depo = _depo()
    try:
        sayilar = depo.ziyaret_sayilari()
    finally:
        depo.kapat()
    okunamayan = set(_okunamayanlar(s, sayilar))
    s["okunamayan"] = sorted(okunamayan)
    # K-46: öneri ancak sitedeki ilanların hepsi görüldüyse kesin sayılır
    ist = tarama_istatistigi(s.get("sorgu") or "", onceki=True)
    gorulen, toplam = len(ist.get("gorulen") or []), ist.get("site_toplam")
    s["gorulen_ilan"], s["site_toplam"] = gorulen, toplam
    if ist.get("sayfalama_hatasi") or (toplam and gorulen < 0.9 * toplam):
        s["kesin_degil"] = (f"Sitede {toplam} ilan var, {gorulen} tanesi görüldü; " if toplam else "") + \
            ("sayfalama çalışmadığı için kalanlar okunmadı. " if ist.get("sayfalama_hatasi") else "") + \
            "Öneri görülen ilanlar arasında en iyisi; kesin değil."
    s["olasi_birinci_okunmadi"] = [i for i in s.get("olasi_birinci_okunmadi") or [] if i not in okunamayan]
    return s


def _detay_sirasi(sorgu: str, host: str, adet: int = DETAY_SAYISI) -> List[str]:
    """Detayı okunmadan önerilemeyecek ilanlar (K-41, sınır hesabı):
    önce öneri, en iyi set ve en ucuz ilan; sonra detay okununca kendi grubunda birinci olabilecekler
    (puan + 30 ≥ grubun en iyisi); modeli başlıkta olmayanlar da (fiyatı uygunsa) açılır. Son 24 saatte açılanlar atlanır."""
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
        acilan = depo.son_ziyaretler(24)
        sayilar = depo.ziyaret_sayilari()
    finally:
        depo.kapat()
    s = teklif.degerlendir(ilanlar, sorgu, kriterler=_kriterler(sorgu))
    # Açılıp açıklaması okunamayan ilan (sayfa geç yüklendi, doğrulama araya girdi) bir kez daha denenir
    aciklamali = {i["url"] for i in ilanlar if (i.get("aciklama") or "").strip() and i.get("url")}
    acilan = {u for u in acilan if u in aciklamali or sayilar.get(u, 0) >= OKUNAMADI_DENEME}
    harcanan = tarama_istatistigi(sorgu).get("detay_istegi", 0)
    adet = max(0, min(adet, DETAY_BUTCESI - harcanan))
    if not adet:
        return []

    def acilabilir(k):
        return (k and not k["aciklama_var"] and k.get("url") and urlparse(k["url"]).netloc == host
                and k["url"] not in acilan)

    # Önce öneri, en iyi kit set ve en ucuz; sonra okununca grubunun en iyisini geçebilecekler (üst sınırı yüksek olan önce)
    olasi = set(s.get("olasi_birinci_okunmadi") or [])
    sira: List[str] = []
    for k in (s.get("oneri"), s.get("en_iyi_set"), s.get("en_ucuz")):
        if acilabilir(k) and k["url"] not in sira:
            sira.append(k["url"])
    for k in sorted(s["liste"], key=lambda k: (-k.get("ust_sinir", 0), -k["puan"])):
        if k["id"] in olasi and acilabilir(k) and k["url"] not in sira:
            sira.append(k["url"])
    return sira[:adet]


def _fiyat_alt_siniri(sorgu: str) -> int:
    """Aranan ürünün liste fiyatlarından öğrenilen alt sınır (medyanın %30'u): aksesuarları baştan dışlar."""
    depo = _depo()
    try:
        s = teklif.degerlendir(depo.ilanlar(), sorgu)
    finally:
        depo.kapat()
    st = s.get("istatistik")
    if not st or s["ilan_sayisi"] < 8:
        return None
    return int(st["medyan"] * teklif.DUSUK_FIYAT_ORANI // 100 * 100)


def _dizin() -> str:
    return os.path.dirname(_AYAR["db"])


def olay_kaydet(tur: str, mesaj: str, url: str = "") -> str:
    """Tarayıcı olayı (403/429, bekleme, yavaş yükleme); Kotlin çağırır, teşhise yazılır (K-47)."""
    from . import denetim
    denetim.olay(_dizin(), tur, mesaj, url)
    return _json({"tamam": True})


def sayfa_oku(sayfa_html: str, url: str, sure_ms: int = 0) -> str:
    """Kullanıcının tarayıcıda açtığı sayfayı (sonuç listesi veya tek ilan) kendiliğinden okur.
    sure_ms: sayfanın yüklenme süresi (tarayıcıdan; teşhis için)."""
    from . import denetim
    html = _html_coz(sayfa_html or "")
    k = kaynak_bul(url)
    try:
        sure_ms = int(sure_ms or 0)
    except (TypeError, ValueError):
        sure_ms = 0
    if sure_ms > 8000:
        denetim.olay(_dizin(), "yavas", f"Sayfa {sure_ms // 1000} sn'de yüklendi", url)
    if _dogrulama_sayfasi_mi(html):
        denetim.olay(_dizin(), "dogrulama", "Site doğrulama sayfası gösterdi", url)
        return _json({"tur": "dogrulama", "mesaj": "Doğrulama sayfası: lütfen kendiniz geçin. Uygulama bu sayfaya dokunmaz."})
    # İlan sayfası adresinden tanınır: sahibinden ilan sayfasındaki "benzer ilanlar" şeridi liste sanılmasın (K-41)
    ilan_adresi = bool(re.search(r"/ilan/[^?#]+|/item/[^?#]+", urlparse(url).path))
    hamlar = [] if ilan_adresi else kartlar(html, url)
    tur = "liste"
    if ilan_adresi or len(hamlar) < 2:
        tur = "ilan"
        temiz = satici_temizle(html)
        hamlar = eklenti.ayristir(k.ad, temiz, url)[:1]
        dom = _dom_aciklama(temiz)
        for h in hamlar:
            h["baslik"] = re.sub(r"\s+[-|–]\s+[\w.-]+\.(com|net|org)(\.tr)?\s*$", "", str(h.get("baslik") or ""))
            h["url"] = url  # ilan sayfası: liste sayfasındaki aynı ilanla birleşsin
            if teklif.META_ACIKLAMA.search(h.get("aciklama") or ""):
                h["aciklama"] = ""  # sitenin meta açıklaması, ilan açıklaması değil
            if dom and len(dom) > len(h.get("aciklama") or ""):
                h["aciklama"] = dom
            if not (h.get("aciklama") or "").strip() and len(html) > 20000:
                denetim.ayristirma_uyarisi(_dizin(), "ilan", url, "İlan açıklaması bulunamadı", html)
        if not hamlar and len(html) > 20000:
            denetim.ayristirma_uyarisi(_dizin(), "ilan" if ilan_adresi else "liste", url,
                                       "Başlık ve fiyat bulunamadı", html)
    if not hamlar:
        return _json({"tur": "bos", "eklenen": 0, "mesaj": "Bu sayfada henüz ilan görünmüyor; sayfa yüklenince yeniden okunacak."})
    depo = _depo()
    try:
        s = _kaydet(depo, hamlar, k.ad)
        toplam = sum(1 for i in depo.ilanlar() if i.get("kaynak") == k.ad)
    finally:
        depo.kapat()
    okunan = s["yeni"] + s["fiyat_degisti"] + s["ayni"]
    depo = _depo()
    try:
        depo.ziyaret_et(url)
    finally:
        depo.kapat()
    detaylar, sonraki = [], None
    if tur == "liste":
        # K-38 istek bütçesi: önce yalnızca liste sayfaları (başlık/fiyat orada); ilan detayı sonra ve yalnızca
        # en iyi DETAY_SAYISI aday için açılır.
        host = urlparse(url).netloc
        sorgu = _sorgu_url(url)
        alt = _fiyat_alt_siniri(sorgu) if (sorgu and k.ad == "sahibinden") else None
        sonraki = sonraki_sayfa(html, url)
        if sonraki and urlparse(sonraki).netloc != host:
            sonraki = None
        durma = None
        # K-46: sayfalama doğrulaması. Önceki bir sayfayla büyük ölçüde aynı ilanları gösteren sayfa, sitenin sayfa
        # parametresini uygulamadığını gösterir; "liste bitti" değil, sayfalama hatasıdır.
        kimlikler = sorted({_ilan_no(h.get("url")) for h in hamlar if h.get("url")} - {None})
        sayfalama_hatasi = False
        if sorgu and kimlikler:
            kumeler = tarama_istatistigi(sorgu).get("sayfa_kumeleri") or {}
            if isinstance(kumeler, list):
                kumeler = {}
            bu = _sayfa_anahtari(url)
            for adres, onceki in kumeler.items():
                # Aynı sayfanın yeniden okunması (yükleme, kaydırma) tekrar sayılmaz; yalnızca başka bir sayfa adresi
                if adres != bu and len(kimlikler) >= 5 and len(set(onceki) & set(kimlikler)) >= 0.8 * len(kimlikler):
                    sayfalama_hatasi = True
                    durma = ("Sayfalama çalışmadı: bu sayfa önceki bir sayfayla aynı ilanları gösterdi (site sayfa "
                             "parametresini uygulamadı); kalan ilanlar için listede aşağı inip sonraki sayfayı siz açın")
                    break
        siralama_yok = bool(sorgu) and "price_asc" in url and _siralama_uygulanmadi(sorgu, hamlar)
        if not durma and k.ad == "sahibinden" and sorgu and "price_asc" in url and not siralama_yok:
            durma = _erken_durma(sorgu, hamlar, k.ad)
        if not durma and siralama_yok and \
                len(tarama_istatistigi(sorgu).get("sayfalar") or []) + 1 >= SIRASIZ_SAYFA_SINIRI:
            durma = (f"Site fiyata göre sıralamayı uygulamadı; erken durma kapalıydı ve {SIRASIZ_SAYFA_SINIRI} "
                     "sayfa okundu (sınır)")
        if durma:
            sonraki = None
        elif k.ad == "sahibinden":
            if sonraki:
                # Sitenin "sonraki" bağlantısı sıralama parametresini düşürebilir: fiyata göre artan sıra korunur (K-43)
                # Fiyat alt sınırı taramanın ortasında değişmez: bulunulan sayfadaki değer korunur (değişirse
                # pagingOffset başka bir listeye uygulanır, ilan atlanır ya da tekrarlanır; K-51)
                alt_bu = _url_param_deger(url, "price_min")
                sonraki = _url_param(sonraki, pagingSize=SAYFA_BOYUTU,
                                     sorting="price_asc" if "price_asc" in url else None)
                sonraki = _url_param(sonraki, price_min=alt_bu) if alt_bu else _url_param(sonraki, _ezme=False,
                                                                                         price_min=alt)
            else:
                # Sayfada yeni ilan olmaması bitiş sayılmaz (aynı gün ikinci taramada ilanlar zaten kayıtlı);
                # bitiş: sayfa dolu değilse ya da sayfalama hatası (K-49)
                sonraki = _sahibinden_sonraki(url, len(hamlar), 1, alt)
            if sonraki:
                # Döngü önleme yalnızca bu taramada okunan sayfalarla: 24 saat içinde açılan sayfa yeni taramada
                # yeniden açılabilir (eskiden ikinci taramada 1. sayfadan sonra duruyordu) (K-49)
                okunan_sayfalar = tarama_istatistigi(sorgu).get("sayfa_kumeleri") or {} if sorgu else {}
                if isinstance(okunan_sayfalar, dict) and _sayfa_anahtari(sonraki) in okunan_sayfalar:
                    sonraki = None
        if not sonraki and sorgu:
            detaylar = _detay_sirasi(sorgu, host, adet=DETAY_BUTCESI)
        site_toplam = _site_toplam(html)
        if sorgu and site_toplam is None:
            denetim.ayristirma_uyarisi(_dizin(), "liste", url, "Sitenin toplam ilan sayısı okunamadı", html,
                                       ipucu=_toplam_ipucu(html))
        if len(kimlikler) < 0.8 * len(hamlar):
            denetim.ayristirma_uyarisi(_dizin(), "liste", url,
                                       f"{len(hamlar)} ilan kartından {len(kimlikler)} tanesinin ilan numarası okundu", html)
        if sorgu:
            fiyatlar = _aday_fiyatlari(sorgu, hamlar)
            sayfa_ozeti = {"siralama_istendi": "price_asc" in url, "aday": len(fiyatlar),
                           "en_dusuk": min(fiyatlar) if fiyatlar else None, "en_yuksek": max(fiyatlar) if fiyatlar else None}
            sayfa_ozeti["siralama_uygulandi"] = not siralama_yok if "price_asc" in url else None
            bitis = None
            if not durma and not sonraki:
                bitis = "Liste sayfaları bitti"
                if siralama_yok:
                    bitis += ("; site fiyata göre sıralamayı uygulamadı, bu yüzden erken durma kapalıydı ve "
                              "bütün sayfalar okundu")
            sayfa_ozeti["ilan"] = len(kimlikler)
            sayfa_ozeti["kart"] = len(hamlar)
            sayfa_ozeti["yukleme_ms"] = sure_ms or None
            sayfa_ozeti["zaman"] = datetime.now().isoformat(timespec="seconds")
            sayfa_ozeti["adres"] = urlparse(url).path + ("?" + urlparse(url).query if urlparse(url).query else "")
            _istatistik_ekle(sorgu, liste=1, ilan=okunan, durma=durma or bitis, sayfa=sayfa_ozeti,
                             kimlikler=kimlikler, sayfa_anahtari=_sayfa_anahtari(url), sayfalama_hatasi=sayfalama_hatasi,
                             site_toplam=site_toplam, baglantilar=_sayfalama_baglantilari(html, url))
    elif tur == "ilan":
        _istatistik_ekle(None, detay=1)
        # Detay okununca öneri değişmiş olabilir: yeni öneri ve olası birinciler de okunmadıysa sıraya girer
        son = _son_sorgu()
        if son:
            # Tüm olası birinciler döner; uygulama kuyruğunda olanları atlar (yalnızca ilk 3'ü dönünce kuyruk büyümüyordu)
            detaylar = _detay_sirasi(son, urlparse(url).netloc, adet=DETAY_BUTCESI)
    if tur == "liste":
        mesaj = f"Bu sayfadan {okunan} ilan okundu ({k.ad} toplam {toplam})."
    else:
        mesaj = "İlan ve açıklaması okundu." if okunan else "İlan okunamadı (fiyat bulunamadı)."
    if tur == "liste" and locals().get("durma"):
        mesaj += f" {durma}."
    if detaylar:
        mesaj += f" Şimdi en iyi {len(detaylar)} adayın açıklaması okunacak."
    return _json({"tur": tur, "eklenen": okunan, "yeni": s["yeni"], "toplam": toplam, "mesaj": mesaj,
                  "detaylar": detaylar, "sonraki_sayfa": sonraki})


ERKEN_DURMA_KATSAYI = 1.15  # fiyata göre artan listede medyanın %15 üstüne geçilince sayfalama durur


SIRASIZ_SAYFA_SINIRI = 10   # sıralama uygulanmıyorsa erken durma kapanır; en çok bu kadar liste sayfası okunur


def _siralama_uygulanmadi(sorgu: str, hamlar: List[Dict]) -> bool:
    """Fiyata göre artan sıralama istendi ama site uygulamadı mı (K-46)?
    Sayfa içinde: vitrin ilanları (ilk 3) dışındaki fiyatların çoğu artan sırada değilse.
    Sayfalar arasında: bir sayfanın en ucuz adayı öncekinin en ucuzundan belirgin ucuzsa."""
    fiyatlar = [teklif.normalize_fiyat(h) for h in hamlar[3:]]
    fiyatlar = [f for f in fiyatlar if f]
    if len(fiyatlar) >= 8:
        artan = sum(1 for a, b in zip(fiyatlar, fiyatlar[1:]) if b >= a * 0.99)
        if artan < 0.7 * (len(fiyatlar) - 1):
            return True
    bu = _aday_fiyatlari(sorgu, hamlar)
    onceki = [x for x in tarama_istatistigi(sorgu).get("sayfalar") or [] if x.get("en_dusuk")]
    if bu and onceki and any(x.get("siralama_uygulandi") is False for x in onceki):
        return True
    if bu and onceki and min(bu) < onceki[-1]["en_dusuk"] * 0.97:
        return True
    return False


def _aday_fiyatlari(sorgu: str, hamlar: List[Dict], alt: float = 0) -> List[float]:
    """Sayfadaki, aranan ürünün gövde/tek ürün ilanlarının fiyatları. Aksesuar, II, kapora ya da kit fiyatı
    "bu sayfa hâlâ ucuz" sanılıp erken durmayı engellemesin (K-43)."""
    adaylar = []
    for h in hamlar:
        f = teklif.normalize_fiyat(h)
        if not f or f < alt:
            continue
        neden = teklif.eleme_nedeni({"baslik": h.get("baslik") or "", "model": None}, sorgu)
        if neden and neden != teklif.BELIRSIZ:
            continue
        if teklif.set_turu(h.get("baslik") or "") != "tek":
            continue
        from . import kategori as _kat
        if _kat.kategori_bul(yazilis.sorgu_ortak(sorgu)) != "genel" and _kat.aksesuar_yolu_mu(teklif.kategori(h)):
            continue
        adaylar.append((f, teklif.kategori(h)))
    # K-46: sayfanın baskın kategorisi dışındakiler (ör. monitör standı) ve medyanın %30'unun altı aday sayılmaz
    sayac: Dict[str, int] = {}
    for _, k in adaylar:
        if k:
            sayac[k] = sayac.get(k, 0) + 1
    if sayac:
        baskin = max(sayac, key=sayac.get)
        if sayac[baskin] >= 0.6 * sum(sayac.values()):
            adaylar = [(f, k) for f, k in adaylar if not k or k == baskin]
    fiyatlar = sorted(f for f, _ in adaylar)
    if len(fiyatlar) >= 5:
        medyan = fiyatlar[len(fiyatlar) // 2]
        fiyatlar = [f for f in fiyatlar if f >= 0.3 * medyan]
    return fiyatlar


def _erken_durma(sorgu: str, sayfa_hamlari: List[Dict], kaynak: str) -> str:
    """Branch-and-bound: okunmamış daha pahalı ilanlar detayla en iyi durumda bile birinciyi geçemiyorsa dur."""
    depo = _depo()
    try:
        s = teklif.degerlendir(depo.ilanlar(), sorgu, kriterler=_kriterler(sorgu))
    finally:
        depo.kapat()
    st = s.get("istatistik")
    if not st or s["ilan_sayisi"] < 8 or not s.get("oneri"):
        return None
    sayfa = _aday_fiyatlari(sorgu, sayfa_hamlari, st["medyan"] * teklif.DUSUK_FIYAT_ORANI)
    if not sayfa:
        return None
    en_ucuz_bu_sayfa = min(sayfa)
    esik = st["medyan"] * ERKEN_DURMA_KATSAYI
    # Bu sayfanın en ucuz ilanı eşiği geçtiyse, sonraki sayfalar daha da pahalıdır (artan sıralama).
    fark = (en_ucuz_bu_sayfa - st["medyan"]) / st["medyan"]
    ust_sinir = teklif.TABAN + max(-25, min(30, -fark * 100)) + teklif.en_cok_arti(sorgu)
    if en_ucuz_bu_sayfa > esik and ust_sinir < s["oneri"]["puan"]:
        return (f"Fiyat {teklif.tl_bicim(esik)} eşiğini geçti; daha pahalı ilanlar en iyi durumda bile "
                f"{round(ust_sinir)} puanı aşamaz (öneri {s['oneri']['puan']}), okunmadı")
    return None


def _istatistik_yolu() -> str:
    return os.path.join(os.path.dirname(_AYAR["db"]), "taramalar.json")


def _ilan_no(url):
    """İlan numarası (sahibinden adresinin sonundaki sayı) ya da adresin kendisi."""
    if not url:
        return None
    m = re.search(r"-(\d{6,12})(?:/detay)?/?$", urlparse(url).path)
    return m.group(1) if m else urlparse(url).path


def _sayfa_anahtari(url: str) -> str:
    """Bir liste sayfasının kimliği: yol + sıralı sorgu parametreleri (sayfa/sıralama dahil)."""
    p = urlparse(url)
    # Fiyat alt sınırı ve sayfa boyutu sayfanın kimliğini değiştirmez (döngü önleme; aynı sayfa iki kez açılmasın)
    parcalar = sorted(x for x in p.query.split("&") if x and not x.startswith(("price_min=", "pagingSize=")))
    return p.path + "?" + "&".join(parcalar) if parcalar else p.path


def _site_toplam(html: str):
    """Sitenin gösterdiği toplam ilan sayısı: mobilde "83 ilan", masaüstünde "aramanızda 83 ilan bulundu"."""
    sayi = r"(\d{1,3}(?:\.\d{3})+|\d+)"
    etiket = r"\s*(?:<[^>]+>\s*)*"
    for desen in (r"aramanızda" + etiket + sayi + etiket + r"ilan",
                  sayi + etiket + r"ilan" + etiket + r"bulundu",
                  r"için" + etiket + sayi + etiket + r"(?:ilan|sonuç)",
                  r"(?:search-header-title|with-classified-count)[^>]*>" + r"[^<]{0,80}?" + etiket + r"\(?" + sayi + etiket +
                  r"(?:ilan|sonuç)",
                  r">\s*" + sayi + r"\s*ilan\s*(?:bulundu\s*)?<"):
        m = re.search(desen, html, re.I)
        if m:
            return int(m.group(1).replace(".", ""))
    return None


def _toplam_ipucu(html: str) -> str:
    """Toplam ilan sayısı okunamadıysa teşhis için başlık alanının düz metni (kişisel veri içermez)."""
    for ad in ("search-header-title", "with-classified-count", "result-text", "search-result-count", "aramanızda"):
        i = html.find(ad)
        if i >= 0:
            parca = re.sub(r"<[^>]+>", " ", html[i:i + 1200])
            return re.sub(r"\s+", " ", parca)[:300]
    return ""


def _sayfalama_baglantilari(html: str, url: str) -> List[str]:
    """Tanı için: sayfadaki sayfalama/sıralama bağlantıları (yalnızca yol ve sorgu; kişisel veri yok)."""
    sonuc = []
    for href in re.findall(r'href="([^"#]+)"', html):
        h = _html.unescape(href)
        if re.search(r"paging|page=|sayfa=|offset|sorting|siralama", h, re.I):
            p = urlparse(h)
            yol = p.path + ("?" + p.query if p.query else "")
            if yol not in sonuc:
                sonuc.append(yol)
        if len(sonuc) >= 12:
            break
    return sonuc


def _istatistik_ekle(sorgu, liste: int = 0, detay: int = 0, ilan: int = 0, durma: str = None,
                     sayfa: Dict = None, kimlikler: List[str] = None, sayfa_anahtari: str = None,
                     sayfalama_hatasi: bool = False,
                     site_toplam: int = None, baglantilar: List[str] = None) -> None:
    """K-39 ölçüm: arama başına istek sayısı, okunan ilan ve durma nedeni (dışa aktarıma eklenir)."""
    try:
        with open(_istatistik_yolu(), encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        veri = {"son_sorgu": None, "aramalar": {}}
    sorgu = sorgu or veri.get("son_sorgu")
    if not sorgu:
        return
    veri["son_sorgu"] = sorgu
    eski = _ist_bul(veri["aramalar"], sorgu)
    sorgu = _tarama_anahtari(sorgu)
    if eski and eski != sorgu:
        veri["aramalar"][sorgu] = veri["aramalar"].pop(eski)
    a = veri["aramalar"].get(sorgu)
    if a and a.get("son"):
        # 2 saatten eski kayıt önceki taramaya aittir: sayaçlar (ve detay bütçesi) yeni tarama için sıfırlanır
        try:
            if (datetime.now() - datetime.fromisoformat(a["son"])).total_seconds() > 7200:
                veri.setdefault("onceki", {})[sorgu] = a
                a = None
        except ValueError:
            a = None
    if not a:
        a = veri["aramalar"][sorgu] = {"liste_istegi": 0, "detay_istegi": 0, "okunan_ilan": 0, "durma_nedeni": None,
                                       "baslangic": datetime.now().isoformat(timespec="seconds")}
        from . import denetim
        denetim.sifirla(_dizin())  # yeni tarama: önceki taramanın teşhis kayıtları silinir
    son_sayfa = (a.get("sayfalar") or [{}])[-1]
    if sayfa and sayfa.get("adres") and son_sayfa.get("adres") == sayfa.get("adres"):
        liste = 0                      # aynı sayfa yeniden okundu (yeni istek yok)
    a["liste_istegi"] += liste
    a["detay_istegi"] += detay
    a["okunan_ilan"] += ilan
    if durma:
        a["durma_nedeni"] = durma
    if sayfa:
        sayfalar = a.setdefault("sayfalar", [])
        if sayfalar and sayfa.get("adres") and sayfalar[-1].get("adres") == sayfa.get("adres"):
            sayfalar[-1] = sayfa          # aynı sayfanın yeniden okunması: özet güncellenir, yeni sayfa sayılmaz
        else:
            sayfalar.append(sayfa)
    if kimlikler:
        kumeler = a.get("sayfa_kumeleri")
        if not isinstance(kumeler, dict):
            kumeler = a["sayfa_kumeleri"] = {}
        anahtar = sayfa_anahtari or str(len(kumeler))
        kumeler[anahtar] = sorted(set(kumeler.get(anahtar) or []) | set(kimlikler))
        a["gorulen"] = sorted(set(a.get("gorulen") or []) | set(kimlikler))
    if sayfalama_hatasi:
        a["sayfalama_hatasi"] = True
    if site_toplam:
        a["site_toplam"] = max(site_toplam, a.get("site_toplam") or 0)
    if baglantilar and not a.get("sayfalama_baglantilari"):
        a["sayfalama_baglantilari"] = baglantilar
    a["son"] = datetime.now().isoformat(timespec="seconds")
    with open(_istatistik_yolu(), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)


def tarama_sifirla(sorgu: str) -> None:
    """Yeni tarama başlıyor: bu sorgunun sayaçları, okunan sayfa kümeleri ve teşhis kayıtları silinir (K-49)."""
    from . import denetim
    try:
        with open(_istatistik_yolu(), encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        veri = {"son_sorgu": None, "aramalar": {}}
    aramalar = veri.setdefault("aramalar", {})
    k = _ist_bul(aramalar, sorgu)
    eski = aramalar.pop(k, None) if k else None
    if eski and (eski.get("liste_istegi") or eski.get("detay_istegi")):
        # Ara'ya yeniden basmak (ya da son aramalardan seçmek) önceki taramanın sayılarını silmez: dışa aktarım
        # yeni tarama başlayana kadar onları gösterir (K-59)
        veri.setdefault("onceki", {})[_tarama_anahtari(sorgu)] = eski
    veri["son_sorgu"] = sorgu
    with open(_istatistik_yolu(), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False)
    denetim.sifirla(_dizin())


def yeni_tarama(url: str) -> str:
    """Otomatik gezme başlarken (Kotlin): arama sonucunun ilk sayfasından başlanıyorsa yeni tarama sayılır."""
    from urllib.parse import parse_qs
    q = parse_qs(urlparse(url or "").query)
    sorgu = _sorgu_url(url or "")
    if sorgu and int((q.get("pagingOffset") or ["0"])[0] or 0) == 0:
        tarama_sifirla(sorgu)
        return _json({"sifirlandi": True})
    return _json({"sifirlandi": False})


def _son_sorgu() -> str:
    try:
        with open(_istatistik_yolu(), encoding="utf-8") as f:
            return json.load(f).get("son_sorgu") or ""
    except (OSError, ValueError):
        return ""


def _ist_anahtari(sorgu: str) -> str:
    """Tarama sayaçlarının anahtarı: arama kutusundaki "A7C" ile sahibinden adresindeki "a7c" aynı aramadır (K-59)."""
    from .normalize import katla
    return re.sub(r"\s+", " ", katla(sorgu or "")).strip()


def _tarama_anahtari(sorgu: str) -> str:
    """Tarama sayaçları ürünündür: "a7c 40 bin altı" araması sitede "a7c" olarak taranır (K-93)."""
    from .istek import urun
    return _ist_anahtari(urun(sorgu))


def _ist_bul(aramalar: Dict, sorgu: str):
    """Anahtar eski sürümlerde yazıldığı gibi ("A7C") de olabilir."""
    a = _tarama_anahtari(sorgu)
    if a in aramalar:
        return a
    return next((k for k in aramalar if _tarama_anahtari(k) == a), None)


def _taramalar(sorgu: str) -> List[Dict]:
    """Aramanın şimdiki ve bir önceki taramasının sayaçları (V19: tam tarama ikisinden birinde olabilir)."""
    try:
        with open(_istatistik_yolu(), encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for bolum in ("aramalar", "onceki"):
        d = veri.get(bolum) or {}
        k = _ist_bul(d, sorgu)
        if k and d.get(k):
            out.append(d[k])
    return out


def tarama_istatistigi(sorgu: str, onceki: bool = False) -> Dict:
    """Bu aramanın tarama sayaçları. onceki=True: şimdiki taramada henüz istek yoksa (Ara'ya yeniden basıldı) bir önceki
    taramanınkiler döner; dışa aktarım ve kesinlik bunu kullanır, detay bütçesi kullanmaz (K-59)."""
    try:
        with open(_istatistik_yolu(), encoding="utf-8") as f:
            veri = json.load(f)
    except (OSError, ValueError):
        return {}
    aramalar = veri.get("aramalar", {})
    k = _ist_bul(aramalar, sorgu)
    simdi = (aramalar.get(k) if k else None) or {}
    if onceki and not (simdi.get("liste_istegi") or simdi.get("detay_istegi")):
        oncekiler = veri.get("onceki", {})
        k2 = _ist_bul(oncekiler, sorgu)
        if k2 and oncekiler.get(k2):
            return dict(oncekiler[k2], onceki_tarama=True)
    return simdi


def _ziyaretler() -> set:
    depo = _depo()
    try:
        return depo.son_ziyaretler(24)
    finally:
        depo.kapat()


def kayitlari_sil() -> str:
    depo = _depo()
    try:
        with depo.db:
            for t in ("ilanlar", "fiyat_gecmisi", "foto_ozetleri"):
                depo.db.execute(f"DELETE FROM {t}")
    finally:
        depo.kapat()
    return _json({"mesaj": "Kayıtlı ilanlar silindi."})


# ---------------- Dışa / içe aktarım (K-37) ----------------
def disa_aktar(sorgu: str) -> str:
    """Sonucu JSON + CSV dosyası olarak yazar; Kotlin paylaş menüsüyle gönderir."""
    from . import aktarim
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
    finally:
        depo.kapat()
    if not ilanlar:
        return _json({"hata": "Dışa aktarılacak kayıt yok."})
    kr = _kriterler(sorgu or "")
    veri = aktarim.disa_aktar(ilanlar, sorgu or "", kriterler=kr)
    from . import yeni_fiyat
    sifir = _sifir_oku(sorgu or "")
    veri["sifir_karsilastirma"] = _sifir_karsilastir(teklif.degerlendir(ilanlar, sorgu or "", kriterler=kr), sifir,
                                                     sorgu or "")
    veri["sifir_ham"] = sifir or None
    from . import egilim as eg
    _d = _depo()
    try:
        veri["fiyat_egilimi"] = eg.hesapla(_d.ozetler(_ist_anahtari(sorgu or ""))) if sorgu else None
    finally:
        _d.kapat()
    veri["tarama"] = dict(tarama_istatistigi(sorgu or "", onceki=True))
    s = teklif.degerlendir(ilanlar, sorgu or "", kriterler=kr)
    if veri["tarama"].get("durma_nedeni") and s.get("oneri"):
        # Durma nedeni tarama sırasında yazıldı; önerinin güncel puanını göster
        veri["tarama"]["durma_nedeni"] = re.sub(r"\(öneri \d+\)", f"(öneri {s['oneri']['puan']})", veri["tarama"]["durma_nedeni"])
    s = _olasi_duzelt(s)
    veri["tarama"]["olasi_birinci_okunmadi"] = len(s.get("olasi_birinci_okunmadi") or [])
    veri["tarama"]["okunamayan"] = len(s.get("okunamayan") or [])
    veri["tarama"]["gorulen_ilan"] = s.get("gorulen_ilan")
    veri["tarama"]["kesin_degil"] = s.get("kesin_degil")
    # Teşhis paketi (K-47): tek dosyadan düzeltilebilsin diye sayfa kimlik kümeleri, kullanılan adresler ve
    # parametreler, süreler, olaylar, ayrıştırma uyarıları (temizlenmiş kısa HTML parçalarıyla)
    from . import __version__, denetim
    t = veri["tarama"]
    veri["teshis"] = {"uygulama_surumu": __version__, "sayfa_kumeleri": t.pop("sayfa_kumeleri", None),
                      "sayfalama_baglantilari": t.pop("sayfalama_baglantilari", None), **denetim.oku(_dizin())}
    t["gorulen"] = len(t.get("gorulen") or [])
    veri["denetim"] = denetim.oz_denetim(s, dict(tarama_istatistigi(sorgu or "", onceki=True)), veri["sifir_karsilastirma"],
                                         denetim.oku(_dizin()))
    dizin = os.path.join(os.path.dirname(_AYAR["db"]), "disa")
    os.makedirs(dizin, exist_ok=True)
    ad = re.sub(r"[^\w-]+", "-", (sorgu or "tum-kayitlar").lower()).strip("-") or "tum-kayitlar"
    zaman = datetime.now().strftime("%Y%m%d-%H%M")
    yol_json = os.path.join(dizin, f"ikinci-el-{ad}-{zaman}.json")
    yol_csv = os.path.join(dizin, f"ikinci-el-{ad}-{zaman}.csv")
    with open(yol_json, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    with open(yol_csv, "w", encoding="utf-8", newline="") as f:
        f.write(aktarim.csv_metni(veri))
    return _json({"dosyalar": [yol_json, yol_csv], "kayit": len(veri["kayitlar"]) + len(veri["diger_ilanlar"])})


def yedek_metni() -> str:
    """Tüm kayıtlı ilanların (açıklamalar dahil) yedeği; uygulama bunu İndirilenler/ikinci-el klasörüne yazar.
    Geçici imzalı sürümde güncelleme için kaldır-kur gerekince okunmuş açıklamalar kaybolmasın (K-43)."""
    from . import aktarim
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
    finally:
        depo.kapat()
    if not ilanlar:
        return ""
    veri = aktarim.disa_aktar(ilanlar, "")
    depo = _depo()
    try:
        veri["yerel"] = depo.yedek_ek()  # fiyat geçmişi ve fiyat özetleri (V1, K-61)
    finally:
        depo.kapat()
    return json.dumps(veri, ensure_ascii=False)


def ice_aktar(metin: str) -> str:
    """Daha önce dışa aktarılan JSON'daki tüm ilanları geri yükler (kaldır-kur sonrası yedekten dönüş)."""
    from . import aktarim
    try:
        veri = json.loads(metin)
        ilanlar = aktarim.ilanlari_cikar(veri)
    except (ValueError, TypeError) as e:
        return _json({"hata": f"İçe aktarılamadı: {e}"})
    depo = _depo()
    try:
        sayac = {"yeni": 0, "fiyat_degisti": 0, "ayni": 0}
        for i in ilanlar:
            sayac[depo.kaydet(i)] += 1
        if isinstance(veri, dict) and isinstance(veri.get("yerel"), dict):
            depo.yedek_ek_yukle(veri["yerel"])
    finally:
        depo.kapat()
    return _json({"mesaj": f"{len(ilanlar)} ilan içe aktarıldı ({sayac['yeni']} yeni)."})
