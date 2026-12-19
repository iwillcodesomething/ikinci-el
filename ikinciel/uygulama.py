"""Android uygulamasının Python köprüsü (K-28).

Kotlin tarafı yalnızca bu modülün işlevlerini çağırır; analiz motoru skill'le aynıdır.
Her işlev kullanıcıya gösterilecek basit HTML döndürür (TextView için).
"""

import html as _html
from datetime import datetime
import json
import os
import re
from typing import Dict, List

from . import eklenti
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


def baslat(veri_dizini: str) -> str:
    os.makedirs(veri_dizini, exist_ok=True)
    _AYAR["db"] = os.path.join(veri_dizini, "ilanlar.db")
    _AYAR["onbellek"] = os.path.join(veri_dizini, "onbellek")
    return _AYAR["db"]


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
    "sahibinden": "https://www.sahibinden.com/arama?query_text={q}",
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


def _aramayi_kaydet(sorgu: str) -> None:
    eski = json.loads(son_aramalar())
    yeni = [sorgu] + [s for s in eski if s.lower() != sorgu.lower()]
    with open(_aramalar_yolu(), "w", encoding="utf-8") as f:
        json.dump(yeni[:8], f, ensure_ascii=False)


def _tarayici_adresleri(sorgu: str) -> Dict[str, str]:
    from .kaynaklar import _slug
    return {ad: s.format(q=quote_plus(sorgu), slug=quote(_slug(sorgu.replace("+", " plus "))))
            for ad, s in TARAYICI_SITELERI.items()}


def _sonuc_paketi(sorgu: str, kaynak_durumu: List[Dict]) -> Dict:
    depo = _depo()
    try:
        ilanlar = depo.ilanlar()
    finally:
        depo.kapat()
    return {
        "sorgu": sorgu,
        "sonuc": teklif.degerlendir(ilanlar, sorgu),
        "kaynak_durumu": kaynak_durumu,
        "tarayici": _tarayici_adresleri(sorgu),
    }


def ara(sorgu: str) -> str:
    """Arka planda izinli kaynakları tarar (şimdilik Getmobil), sonra tüm kayıtlı ilanları puanlar."""
    sorgu = (sorgu or "").strip()
    if not sorgu:
        return _json({"hata": "Aranacak ürünü yazın."})
    _aramayi_kaydet(sorgu)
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


def sayfa_oku(sayfa_html: str, url: str) -> str:
    """Kullanıcının tarayıcıda açtığı sayfayı (sonuç listesi veya tek ilan) kendiliğinden okur."""
    html = _html_coz(sayfa_html or "")
    k = kaynak_bul(url)
    if _dogrulama_sayfasi_mi(html):
        return _json({"tur": "dogrulama", "mesaj": "Doğrulama sayfası: lütfen kendiniz geçin. Uygulama bu sayfaya dokunmaz."})
    hamlar = kartlar(html, url)
    tur = "liste"
    if len(hamlar) < 2:
        tur = "ilan"
        temiz = satici_temizle(html)
        hamlar = eklenti.ayristir(k.ad, temiz, url)[:1]
        for h in hamlar:
            h["baslik"] = re.sub(r"\s+[-|–]\s+[\w.-]+\.(com|net|org)(\.tr)?\s*$", "", str(h.get("baslik") or ""))
            h["url"] = url  # ilan sayfası: liste sayfasındaki aynı ilanla birleşsin
    if not hamlar:
        return _json({"tur": "bos", "eklenen": 0, "mesaj": "Bu sayfada ilan bulunamadı."})
    depo = _depo()
    try:
        s = _kaydet(depo, hamlar, k.ad)
        toplam = sum(1 for i in depo.ilanlar() if i.get("kaynak") == k.ad)
    finally:
        depo.kapat()
    okunan = s["yeni"] + s["fiyat_degisti"] + s["ayni"]
    detaylar, sonraki = [], None
    if tur == "liste":
        host = urlparse(url).netloc
        depo = _depo()
        try:
            dolu = {i["url"] for i in depo.ilanlar() if (i.get("aciklama") or "").strip() and i.get("url")}
        finally:
            depo.kapat()
        detaylar = [h["url"] for h in hamlar if h.get("url") and urlparse(h["url"]).netloc == host
                    and h["url"] not in dolu]
        sonraki = sonraki_sayfa(html, url)
        if sonraki and urlparse(sonraki).netloc != host:
            sonraki = None
    if tur == "liste":
        mesaj = f"Bu sayfadan {okunan} ilan okundu ({k.ad} toplam {toplam})."
    else:
        mesaj = "İlan ve açıklaması okundu." if okunan else "İlan okunamadı (fiyat bulunamadı)."
    return _json({"tur": tur, "eklenen": okunan, "toplam": toplam, "mesaj": mesaj,
                  "detaylar": detaylar, "sonraki_sayfa": sonraki})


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
    veri = aktarim.disa_aktar(ilanlar, sorgu or "")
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


def ice_aktar(metin: str) -> str:
    """Daha önce dışa aktarılan JSON'daki tüm ilanları geri yükler (kaldır-kur sonrası yedekten dönüş)."""
    from . import aktarim
    try:
        ilanlar = aktarim.ilanlari_cikar(json.loads(metin))
    except (ValueError, TypeError) as e:
        return _json({"hata": f"İçe aktarılamadı: {e}"})
    depo = _depo()
    try:
        sayac = {"yeni": 0, "fiyat_degisti": 0, "ayni": 0}
        for i in ilanlar:
            sayac[depo.kaydet(i)] += 1
    finally:
        depo.kapat()
    return _json({"mesaj": f"{len(ilanlar)} ilan içe aktarıldı ({sayac['yeni']} yeni)."})
