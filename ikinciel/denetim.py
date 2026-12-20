"""Tarama sonu öz denetim ve teşhis kaydı (K-47).

Öz denetim: tarama bitince tutarsızlıkları sade Türkçeyle listeler (tekrar eden sayfa, eksik görülen ilan,
okunmamış olası birinci, sıfır fiyat yok, az ilan...). Teşhis: ayrıştırılamayan sayfalardan kısa, temizlenmiş
HTML parçaları ve olaylar; dışa aktarımla tek dosyada gelir, böylece tek bir telefon denemesi yeterli olur.
Satıcı adı, telefon, e-posta ve profil bağlantıları teşhise yazılmaz.
"""

import json
import os
import re
from datetime import datetime
from typing import Dict, List, Optional

from .normalize import maskele

EN_COK_KAYIT = 12          # teşhis dosyasında en çok ayrıştırma uyarısı
PARCA_BOYU = 1500          # HTML parçası uzunluğu
EN_COK_OLAY = 40


def _yol(dizin: str) -> str:
    return os.path.join(dizin, "teshis.json")


def oku(dizin: str) -> Dict:
    try:
        with open(_yol(dizin), encoding="utf-8") as f:
            v = json.load(f)
            return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _yaz(dizin: str, veri: Dict) -> None:
    try:
        with open(_yol(dizin), "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False)
    except OSError:
        pass


def temiz_parca(html: str, boy: int = PARCA_BOYU) -> str:
    """Ayrıştırma hatasını görmek için kısa HTML parçası: script/style/svg, satıcı ve profil öğeleri, telefon ve
    e-posta çıkarılır; öznitelik olarak yalnızca class/id/data-* adları kalır."""
    from .sayfa import satici_temizle
    h = satici_temizle(html or "")
    h = re.sub(r"(?is)<(script|style|svg|noscript|head|iframe)\b.*?</\1>", " ", h)
    h = re.sub(r"(?is)<!--.*?-->", " ", h)
    # bağlantılardaki profil/mağaza adreslerini ve görsel adreslerini at
    h = re.sub(r'(?i)\s(href|src|srcset|content|value|alt|title)="[^"]*"', "", h)
    h = re.sub(r"\s+", " ", h)
    h = maskele(h)
    # gövdenin ortası en bilgilendirici kısım (üst menü ve alt bilgi atılır)
    govde = re.search(r"(?is)<body[^>]*>(.*)</body>", h)
    h = govde.group(1) if govde else h
    if len(h) > boy:
        bas = max(0, len(h) // 2 - boy // 2)
        h = h[bas:bas + boy]
    return h.strip()


def sinif_ipuclari(html: str, en_cok: int = 25) -> List[str]:
    """Sayfadaki class adlarından ilan/açıklama/fiyat/sayfalama ile ilgili olanlar (ayrıştırıcıyı güncellemek için)."""
    gorulen: Dict[str, int] = {}
    for c in re.findall(r'class="([^"]{1,120})"', html or ""):
        for ad in c.split():
            if re.search(r"desc|aciklama|açıklama|classified|ilan|price|fiyat|title|baslik|paging|page|pagination|"
                         r"sonuc|result|list|item|card", ad, re.I):
                gorulen[ad] = gorulen.get(ad, 0) + 1
    return [f"{a}×{n}" for a, n in sorted(gorulen.items(), key=lambda x: -x[1])[:en_cok]]


def ayristirma_uyarisi(dizin: str, tur: str, url: str, neden: str, html: str, ipucu: str = "") -> None:
    """Ayrıştırılamayan ya da eksik ayrıştırılan sayfa: neden, yol, class ipuçları ve kısa temiz parça."""
    from urllib.parse import urlparse
    v = oku(dizin)
    liste = v.setdefault("ayristirma", [])
    p = urlparse(url or "")
    kayit = {"zaman": datetime.now().isoformat(timespec="seconds"), "tur": tur, "neden": neden,
             "adres": p.netloc + p.path + ("?" + p.query if p.query else ""),
             "html_boyu": len(html or ""), "siniflar": sinif_ipuclari(html), "parca": temiz_parca(html)}
    if ipucu:
        kayit["ipucu"] = maskele(ipucu)[:300]
    # aynı nedenle aynı yol tekrar yazılmaz
    liste[:] = [x for x in liste if not (x.get("adres") == kayit["adres"] and x.get("neden") == neden)]
    liste.append(kayit)
    v["ayristirma"] = liste[-EN_COK_KAYIT:]
    _yaz(dizin, v)


def olay(dizin: str, tur: str, mesaj: str, url: str = "") -> None:
    """Tarayıcı olayları: doğrulama sayfası, 403/429, yavaş yükleme, bekleme (Kotlin de çağırır)."""
    from urllib.parse import urlparse
    v = oku(dizin)
    p = urlparse(url or "")
    olaylar = v.setdefault("olaylar", [])
    if olaylar and olaylar[-1].get("adres") == p.netloc + p.path and \
            olaylar[-1].get("tur") in (tur, "dogrulama", "engel") and tur in (olaylar[-1].get("tur"), "dogrulama", "engel"):
        try:
            if (datetime.now() - datetime.fromisoformat(olaylar[-1]["zaman"])).total_seconds() < 120:
                return  # aynı sayfanın yeniden okunması aynı olayı tekrar saymaz
        except (KeyError, ValueError):
            pass
    olaylar.append({"zaman": datetime.now().isoformat(timespec="seconds"), "tur": tur,
                                       "mesaj": maskele(str(mesaj))[:200], "adres": p.netloc + p.path})
    v["olaylar"] = v["olaylar"][-EN_COK_OLAY:]
    _yaz(dizin, v)


def sifirla(dizin: str) -> None:
    _yaz(dizin, {})


# ---------------- Öz denetim ----------------
def oz_denetim(s: Dict, ist: Dict, sifir_k: Optional[Dict], teshis: Optional[Dict] = None) -> List[Dict]:
    """Tarama sonucunun tutarlılığı. Her madde: seviye ("uyari" | "bilgi" | "tamam"), metin (sade Türkçe),
    ve varsa ne yapılacağı. Liste boşsa öneri kesindir."""
    d: List[Dict] = []

    def ekle(seviye, metin, oneri=None, kod=None):
        d.append({"seviye": seviye, "metin": metin, "ne_yapmali": oneri, "kod": kod})

    if not s.get("liste"):
        ekle("bilgi", "Henüz uygun ilan yok.", "sahibinden'i uygulama içinde açıp aramayı gezin.", "ilan_yok")
        return d
    if s.get("marka_sorgusu"):
        # Marka araması (K-54): drone, aksiyon kamerası, gimbal… birbiriyle kıyaslanmaz; tek öneri yok
        m = s.get("modeller") or []
        ekle("bilgi", f"Marka araması: {len(m)} model bulundu. Farklı ürünler birbiriyle kıyaslanmadı; her model kendi "
             "ilanlarıyla (combo ve paketler ayrı) kıyaslandı.", "Bir modele dokunun; o modelin en iyi teklifi çıkar.",
             "marka")
        olaylar = (teshis or {}).get("olaylar") or []
        if any(o.get("tur") in ("dogrulama", "engel") for o in olaylar):
            ekle("uyari", "Son taramada site doğrulama/engel gösterdi; otomatik gezme bekletildi.",
                 "Bekleme bitene kadar sayfaları elle gezin.", "engel")
        return d
    sayfalar = ist.get("sayfalar") or []
    if ist.get("sayfalama_hatasi"):
        ekle("uyari", "Site bazı sayfalarda aynı ilanları tekrar gösterdi; sonraki sayfalara geçilemedi.",
             "Listede en alta kadar kaydırın ya da sayfa numaralarına kendiniz dokunun; açtığınız her sayfa okunur.",
             "sayfalama")
    toplam, gorulen = ist.get("site_toplam"), len(ist.get("gorulen") or [])
    if isinstance(ist.get("gorulen"), int):
        gorulen = ist["gorulen"]
    if toplam and gorulen < 0.9 * toplam:
        ekle("uyari", f"Sitede {toplam} ilan var, {gorulen} tanesi görüldü; kalan ilanlar arasında daha iyisi olabilir.",
             "Kalan sayfaları açın; öneri ancak hepsi görülünce kesinleşir.", "eksik_ilan")
    if any(x.get("siralama_uygulandi") is False for x in sayfalar):
        ekle("bilgi", "Site fiyata göre sıralamayı uygulamadı; erken durma kapalıydı, bu yüzden tüm sayfalar okundu.",
             None, "siralama")
    olasi = len(s.get("olasi_birinci_okunmadi") or [])
    if olasi:
        ekle("uyari", f"{olasi} ilanın açıklaması okunmadı ve okununca öneriyi geçebilir.",
             "sahibinden'de Otomatik gez bunları açar ya da ilanları kendiniz açın." +
             (f" Her taramada en çok 40 ilan açılır; {olasi} adayı kesinleştirmek birkaç tarama sürer "
              "(açılan ilan bir daha açılmaz, en güçlü adaylar önce açılır)." if olasi > 40 else ""), "olasi_birinci")
    okunamayan = len(s.get("okunamayan") or [])
    if okunamayan:
        ekle("bilgi", f"{okunamayan} ilan iki kez açıldı ama açıklaması okunamadı (yayından kalkmış ya da sayfa "
             "yüklenmemiş olabilir); kesinlik hesabına katılmadı.", None, "okunamayan")
    if s.get("oneri_dogrulanmadi") and s.get("kategori") not in ("telefon", "tablet"):
        ekle("uyari", "Önerilen ilanın açıklaması henüz okunmadı.", "\"İlanı aç\" ile açın; hasar ve garanti okunur.",
             "oneri_okunmadi")
    oneri = s.get("oneri") or {}
    if oneri:
        # Öz denetim (K-54): öneri parça/aksesuar başlıklı ya da kendi grubunun yarı fiyatından ucuzsa uyar
        from . import tur as tur_mod
        from .teklif import aksesuar_mi, _katla
        kokler = [w for w in tur_mod.sorgu_cozumle(s.get("sorgu") or "")["kelimeler"]
                  if tur_mod.kok(w) in tur_mod.TUR_KOKLERI]
        parca = tur_mod.parca_mi(oneri.get("baslik") or "", kokler) if s.get("tur_sorgusu") else None
        if parca or aksesuar_mi(_katla(oneri.get("baslik") or "")):
            ekle("uyari", f"Önerilen ilanın başlığı bir parça ya da aksesuar gibi görünüyor ({parca or 'aksesuar'}).",
                 "İlanı açıp ürünün kendisi olduğunu doğrulayın.", "oneri_parca")
        if (oneri.get("fiyat_farki") or 0) <= -50:
            ekle("uyari", f"Önerilen ilan kendi grubunun medyanının %{-oneri['fiyat_farki']} altında; parça, kapora ya da "
                 "sahte ilan olabilir.", "Açıklamayı okuyun; şüphe varsa bir sonrakini seçin.", "oneri_aykiri")
    ay = s.get("ayiklanan") or {}
    if s.get("tur_sorgusu") and any(ay.values()):
        parcalar = []
        if ay.get("parca"):
            parcalar.append(f"{ay['parca']} parça/aksesuar")
        if ay.get("takas"):
            parcalar.append(f"{ay['takas']} takas/alım ilanı")
        if ay.get("alt_tur"):
            parcalar.append(f"{ay['alt_tur']} farklı tür ({s.get('aranan_alt_tur') or 'aranan tür'} dışındakiler)")
        if ay.get("fiyat"):
            parcalar.append(f"{ay['fiyat']} aşırı ucuz ilan")
        if parcalar:
            ekle("bilgi", "Ürün türü araması: " + ", ".join(parcalar) + " ayıklandı; her ilan kendi marka/modeliyle "
                 "kıyaslandı.", "Diğer türleri görmek için \"Benim için önemli\" panelinde \"Diğer türler\" "
                 "seçeneğini kullanın." if ay.get("alt_tur") else None, "tur_ayiklama")
    n = sum(1 for k in s["liste"] if not k.get("model_belirsiz") and k.get("grup") == "tek")
    if n < 8:
        ekle("bilgi", f"Yalnızca {n} uygun ilan var; ortalama fiyat az ilana dayanıyor.",
             "Daha çok sayfa açın ya da aramayı genişletin.", "az_ilan")
    kayitsiz = sum(1 for k in s["liste"] if k.get("grup") == "kayitsiz")
    if kayitsiz:
        ekle("bilgi", f"{kayitsiz} ilan yurt dışı / kayıtsız (pasaport kaydı, süresi biten ya da YD) olduğu için ayrı "
             "tutuldu; Türkiye'de kayıtlı cihazlarla kıyaslanmadı ve önerilmedi.", None, "kayitsiz")
    if s.get("kategori") in ("telefon", "tablet") and s.get("oneri") and not s["oneri"].get("aciklama_var"):
        ekle("uyari", "Açıklaması okunmuş, Türkiye'de kayıtlı bir ilan henüz yok; öneri doğrulanmadı.",
             "Otomatik gez en iyi adayları açar; kayıt durumu açıklamada okununca öneri kesinleşir.", "dogrulanmis_yok")
    belirsiz = sum(1 for k in s["liste"] if k.get("model_belirsiz"))
    if belirsiz >= 5:
        ekle("bilgi", f"{belirsiz} ilanın başlığında model yazmıyor; açıklaması okunmadan öneriye girmiyor.", None,
             "belirsiz")
    if ist.get("detay_istegi", 0) >= 40 and olasi:
        ekle("uyari", "Bu taramada açılabilecek en çok ilan sayısına (40) ulaşıldı; kalan adaylar sonraki taramada açılır.",
             "2 saat sonra yeniden tarayın.", "butce")
    if sifir_k is not None and not sifir_k.get("en_iyi"):
        ekle("bilgi", "Sıfır fiyatla karşılaştırma yapılamadı: " + (sifir_k.get("neden") or "sıfır fiyat bulunamadı."),
             None, "sifir_yok")
    olaylar = (teshis or {}).get("olaylar") or []
    engeller = [o for o in olaylar if o.get("tur") in ("dogrulama", "engel")]
    if engeller:
        ekle("uyari", f"Son taramada site {len(engeller)} kez doğrulama/engel gösterdi; otomatik gezme bekletildi.",
             "Bekleme bitene kadar sayfaları elle gezin.", "engel")
    hatalar = (teshis or {}).get("ayristirma") or []
    if hatalar:
        ekle("bilgi", f"{len(hatalar)} sayfa tam okunamadı; ayrıntısı dışa aktarımın teşhis bölümünde.", None,
             "ayristirma")
    if not any(x["seviye"] == "uyari" for x in d):
        d.insert(0, {"seviye": "tamam", "kod": "kesin", "ne_yapmali": None,
                     "metin": (f"Öneri kesin: sitedeki {toplam} ilanın {gorulen} tanesi görüldü ve okunmamış hiçbiri "
                               "öneriyi geçemez.") if toplam else
                     ("Öneri görülen ilanlar arasında kesin: okunmamış hiçbiri öneriyi geçemez. Sitenin toplam ilan "
                      "sayısı okunamadığı için tüm ilanların görüldüğü doğrulanamadı.")})
    return d
