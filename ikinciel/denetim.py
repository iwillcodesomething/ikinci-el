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


def _hafiza(gb: int) -> str:
    return f"{gb // 1024} TB" if gb >= 1024 else f"{gb} GB"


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

    ist_ = s.get("istek") or {}
    if ist_.get("oneri_yok") and (ist_["elenen"] or s.get("liste")):
        ekle("bilgi", f"Aramada yazdığınız ölçüte ({' · '.join(ist_['yazilan'])}) uyan öneri yok; {ist_['elenen']} ilan bu yüzden elendi." +
             (f" {ist_['belirsiz']} ilanda aradığınız bilgi ({', '.join(ist_['belirsiz_ad'])}) yazmıyor; uyduğu doğrulanmadığı için önerilmedi."
              if ist_.get("belirsiz") else ""),
             "Ölçütü değiştirin veya yazmadan arayın.", "istek_yok")
        if not s.get("liste"):
            return d
    elif ist_.get("belirsiz") and s.get("oneri"):
        ekle("bilgi", f"{ist_['belirsiz']} ilanda aradığınız bilgi ({', '.join(ist_['belirsiz_ad'])}) yazmıyor; uyduğu doğrulanmadığı "
             "için önerilmedi, listede duruyor.", None, "olcut_belirsiz")
    if ist_.get("istenmeyen_belirsiz"):
        ekle("uyari", f"İstemediğiniz özellik ({', '.join(ist_['istenmeyen_belirsiz'])}) için önerilen ilanda bilgi yok; "
             "olmadığı doğrulanmadı.", "Almadan önce satıcıya sorun.", "istenmeyen_belirsiz")
    if ist_.get("konum_belirsiz"):
        ekle("uyari", f"Önerilen ilanın konumu okunamadı; aradığınız şehirde ({ist_['sehir']}) olduğu doğrulanmadı.",
             "Elden teslim için ilanı açıp konumuna bakın.", "konum_belirsiz")
    if s.get("secenekler"):
        from .teklif import tl_bicim
        ekle("bilgi", "Seçenekler ayrı ayrı, her biri kendi ilanlarıyla kıyaslandı. " + "; ".join(
            f"{x['sorgu']}: " + (f"{tl_bicim(x['oneri']['fiyat'])} ({x['oneri']['puan']} puan)" if x["oneri"] else "öneri yok") for x in s["secenekler"]) + ".",
             f"Siteler \"veya\" ile aramaz; yalnızca \"{s['secenekler'][0]['sorgu']}\" aranır. Diğerini de ayrıca aratın, ilanları burada birleşir.", "secenek")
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
    p = s.get("cok_pahali")
    if p:
        from .teklif import tl_bicim
        ekle("uyari", (f"Aradığınıza uyan {'tek ilan' if p['adet'] == 1 else 'ilanların en ucuzu'} {tl_bicim(p['fiyat'])}; benzer ilanların ortancası "
                       f"{tl_bicim(p['kiyas'])}. Fiyatı ortancanın %{p['fiyat_farki']} üstünde olduğu için " +
                       ("öneri yapılmadı." if not s.get("oneri") else "bu ilan önerilmedi.")),
             "Aramadaki renk, özellik ya da hafızadan birini çıkarın; ilan listede duruyor.", "cok_pahali")
    if s.get("bilinmeyen_soz"):
        sozler = ", ".join(f'"{w}"' for w in s["bilinmeyen_soz"])
        ekle("bilgi", f"Aramadaki {sozler} sözü taranan hiçbir başlıkta geçmiyor; uygun ilan bu yüzden çıkmadı.",
             "Bu sözü çıkarıp yeniden arayın. Modelin adıysa taramada o model yok.", "soz_yok")
    if s.get("renk") and not s.get("oneri") and not p:
        ekle("bilgi", f"Aranan renk ({', '.join(s['renk'])}) uygun ilanların hiçbirinde yazmıyor; bu yüzden öneri yapılmadı.",
             "Rengi yazmayan ilanlar listede duruyor; ilan açılınca rengi okunur. Rengi yazmadan da arayabilirsiniz.",
             "renk_yok")
    if s.get("ozellik_yok"):
        ekle("bilgi", f"Aranan özellik ({', '.join(s['ozellik_yok'])}) öneride yazmıyor; " + (
             "yazan ilanın fiyatı çok yüksek. " if p else "yazan ilan belirgin daha pahalı; bu bilgi aynı modelin bütün ilanlarında ortaktır. " if s.get("ozellik_pahali") else "uygun ilanlar arasında yazan da bulunamadı. ") +
             "Ürünün en iyi teklifi gösteriliyor.", "Almadan önce satıcıya sorun.", "ozellik_yok")
    if s.get("hafiza_yok") and not s.get("oneri"):
        ekle("bilgi", f"Aranan hafıza ({_hafiza(s['hafiza_yok'])}) ilanların hiçbirinde yok; başka hafızalı ilanlar elendi, bu yüzden "
             "öneri yapılmadı.", "Hafızayı yazmadan ya da başka bir hafızayla arayın.", "hafiza_yok")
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
        from .teklif import aksesuar_mi, aksesuar_sorgusu, _katla
        kokler = [w for w in tur_mod.sorgu_cozumle(s.get("sorgu") or "")["kelimeler"]
                  if tur_mod.kok(w) in tur_mod.TUR_KOKLERI]
        parca = tur_mod.parca_mi(oneri.get("baslik") or "", kokler) if s.get("tur_sorgusu") else None
        if parca or (aksesuar_mi(_katla(oneri.get("baslik") or "")) and not aksesuar_sorgusu(s.get("sorgu") or "")):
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
    if kayitsiz and "yurt dışı" not in (s.get("ozellik") or []):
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


# ---------------- Motor hataları ve teşhis dosyası (V11, K-71) ----------------
EN_COK_HATA = 20


def hata_kaydet(dizin: str, islev: str, hata: BaseException) -> None:
    """Köprü çağrısında yakalanan hata: türü, işlev adı ve son altı çağrı yeri (dosya adı, satır, işlev). Hata
    mesajı yazılmaz; mesaj ilan metninden parça taşıyabilir. Aynı yerdeki aynı hata tek kayıtta sayılır."""
    import traceback
    kareler = [f"{os.path.basename(k.filename)}:{k.lineno} {k.name}"
               for k in traceback.extract_tb(hata.__traceback__)][-6:]
    simdi = datetime.now().isoformat(timespec="seconds")
    v = oku(dizin)
    liste = v.setdefault("hatalar", [])
    for x in liste:
        if x.get("islev") == islev and x.get("tur") == type(hata).__name__ and x.get("yer", [])[-1:] == kareler[-1:]:
            x["adet"] = int(x.get("adet") or 1) + 1
            x["son"] = simdi
            break
    else:
        liste.append({"zaman": simdi, "son": simdi, "islev": str(islev)[:60], "tur": type(hata).__name__,
                      "yer": kareler, "adet": 1})
    v["hatalar"] = liste[-EN_COK_HATA:]
    _yaz(dizin, v)


def adres_genel(adres: str) -> str:
    """Teşhis için adresin genel hali: alan adı ve ilk yol parçası; ilan sayfası yalnızca "/ilan/…" olur
    (ilan adresinin geri kalanı başlığı taşır)."""
    from urllib.parse import urlparse
    a = str(adres or "")
    p = urlparse(a if "//" in a else "//" + a)
    parca = [x for x in (p.path or "").split("/") if x]
    if not parca:
        return p.netloc
    if parca[0] in ("ilan", "listing") or re.search(r"\d{6,}", parca[0]):
        return f"{p.netloc}/{parca[0] if parca[0] in ('ilan', 'listing') else '…'}/…"
    return f"{p.netloc}/{parca[0][:60]}" + ("/…" if len(parca) > 1 else "")


YASAK_ANAHTARLAR = {"parca", "ipucu", "aciklama", "baslik", "satici", "telefon", "html", "metin", "url", "link",
                    "adres_tam", "kayitlar", "diger_ilanlar", "foto", "fotolar", "resim", "kimden", "konum",
                    "ilce", "il", "ozellikler", "sayfa_kumeleri", "sayfalama_baglantilari", "gorulen"}
EN_UZUN_METIN = 300
_TELEFON = re.compile(r"(?:\+?90[\s-]?|0)?5\d{2}[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}")
_SABIT = re.compile(r"(?:\+?90[\s-]?|0)[2-4]\d{2}[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}")
_EPOSTA = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_ADRES = re.compile(r"(?:https?://)?(?:[\w-]+\.)+(?:com|net|org|tr|io)(?:\.tr)?(?:/[^\s\"']*)?", re.I)


def teshis_temizle(veri):
    """Teşhis verisinden ilan metni ve kişisel veri taşıyabilecek her şeyi çıkarır: yasak anahtarlar düşer,
    adresler genelleşir, telefon/e-posta maskelenir, uzun metin kısaltılır."""
    if isinstance(veri, dict):
        return {k: teshis_temizle(v) for k, v in veri.items() if str(k).lower() not in YASAK_ANAHTARLAR}
    if isinstance(veri, (list, tuple)):
        return [teshis_temizle(x) for x in veri]
    if isinstance(veri, str):
        s = maskele(veri)
        s = _ADRES.sub(lambda m: adres_genel(m.group(0)), s)
        return s if len(s) <= EN_UZUN_METIN else s[:EN_UZUN_METIN] + "…"
    return veri


def teshis_denetle(veri, yasak_metinler=()) -> List[str]:
    """Teşhis dosyası yazılmadan önceki son kontrol. Bulunan her sorun "yol: neden" olarak döner; boşsa geçti.
    yasak_metinler: depodaki ilan başlıkları ve açıklama başları (dosyada geçmemeli)."""
    sorunlar: List[str] = []
    yasak = [y for y in (str(x).strip() for x in yasak_metinler) if len(y) >= 15]

    def gez(x, yol):
        if isinstance(x, dict):
            for k, v in x.items():
                if str(k).lower() in YASAK_ANAHTARLAR:
                    sorunlar.append(f"{yol}.{k}: yasak alan")
                gez(v, f"{yol}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                gez(v, f"{yol}[{i}]")
        elif isinstance(x, str):
            if len(x) > EN_UZUN_METIN + 1:
                sorunlar.append(f"{yol}: uzun metin")
            if _TELEFON.search(x) or _SABIT.search(x):
                sorunlar.append(f"{yol}: telefon")
            if _EPOSTA.search(x):
                sorunlar.append(f"{yol}: e-posta")
            if re.search(r"/(?:ilan|listing)/[\w%-]{3,}", x):
                sorunlar.append(f"{yol}: ilan adresi")
            for y in yasak:
                if y in x:
                    sorunlar.append(f"{yol}: ilan metni")
                    break

    gez(veri, "$")
    return sorunlar
