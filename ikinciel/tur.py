"""Ürün türü aramaları (K-54). Ders: "elektrikli scooter" aramasında gaz kolu parçası önerildi.

İki tür arama vardır:
- Model araması ("a7c", "iphone 17 pro max", "rtx 4070"): başlıkta model kodu aranır (teklif.eleme_nedeni).
- Tür araması ("elektrikli scooter", "oyun bilgisayarı", "robot süpürge", "bebek arabası"): model kodu yoktur.
  Burada başlıkta her kelimeyi birebir aramak yanlıştır: "Navee V50 Scooter" başlığında "elektrikli" yazmaz ama
  sahibinden'in kategori yolu "elektrikli-kickscooter"dır; "çocuk scooterı" ise yeni bir sürüm değil Türkçe ektir.

Tür aramasında her ilan için:
1. Kelimeler başlıkta Türkçe ekleriyle, eş anlamlılarıyla ya da ilanın sahibinden kategori yolunda aranır.
2. Parça / aksesuar / sarf ilanları ayıklanır (gaz kolu, beyin, şarj aleti, "scooter bataryası", filtre, kumanda…).
3. Takas ya da alım ilanları ayıklanır ("elektrikli scooter ile takas olur": satılan şey scooter değildir).
4. Alt tür bulunur (yetişkin / çocuk / hoverboard, oyun / ofis bilgisayarı, robot / dikey süpürge…): farklı alt
   türler aynı medyana girmez; tür aramasında aranan alt türün dışındakiler elenir.
5. Marka + model kümesi bulunur; her ilan kendi kümesinin medyanıyla, küme küçükse özellik sınıfıyla (motor gücü,
   inç…) kıyaslanır.
"""

import re
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from .normalize import katla

_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def k(metin: str) -> str:
    return katla(metin or "").translate(_ASCII)


# ---------------- Türkçe ekler ----------------
# Sondan atılan ekler (kök bulmak için): "bilgisayari" → "bilgisayar", "makinesi" → "makine", "scooteri" → "scooter"
EKLER = ("larindan", "lerinden", "larinin", "lerinin", "lari", "leri", "lar", "ler", "nin", "nun", "dan", "den",
         "tan", "ten", "si", "su", "yi", "yu", "i", "u")


@lru_cache(maxsize=20_000)
def kok(kelime: str) -> str:
    w = k(kelime)
    for ek in EKLER:
        if w.endswith(ek) and len(w) - len(ek) >= 4:
            return w[:-len(ek)]
    return w


def _ek_deseni(kelime: str) -> str:
    """Kök + en çok 5 harflik Türkçe ek: 'scooter' → scooter, scooteri, scooterlar, scooterlari."""
    w = kok(kelime)
    if len(w) < 4:
        return rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])"
    return rf"(?<![a-z0-9]){re.escape(w)}[a-z]{{0,5}}(?![a-z0-9])"


# ---------------- Tür sözlüğü ----------------
# Eş anlamlılar: sorgudaki kök → ilanda geçebilecek diğer yazımlar (katlanmış, ASCII)
ES_ANLAM = {
    "scooter": ["kickscooter", "kick scooter", "patinet", "e-scooter", "escooter", "skuter", "skoter", "scoter",
                "sukuter", "sukuttur", "scooterr"],
    "bisiklet": ["bike", "mtb", "bmx", "e-bike"],
    "hoverboard": ["hover board", "hooverboard", "balance scooter", "denge scooter", "kaykay"],
    "kaykay": ["skateboard", "longboard"],
    "bilgisayar": ["pc", "computer", "kasa", "sistem", "workstation"],
    "masaustu": ["pc", "kasa", "sistem", "desktop"],
    "dizustu": ["laptop", "notebook", "macbook", "ultrabook"],
    "laptop": ["notebook", "dizustu", "macbook"],
    "kulaklik": ["headphone", "headset", "earbud", "airpods", "buds", "kulak ici", "tws"],
    "hoparlor": ["speaker", "soundbar", "ses sistemi"],
    "televizyon": ["tv", "oled", "qled", "smart tv", "led tv"],
    "tv": ["televizyon", "oled", "qled"],
    "supurge": ["vacuum", "roborock", "roomba", "dyson", "dreame", "roidmi"],
    "telefon": ["iphone", "galaxy", "phone", "redmi", "xiaomi", "pixel"],
    "saat": ["watch", "smartwatch"],
    "ayakkabi": ["sneaker", "spor ayakkabi", "bot", "terlik", "cizme"],
    "kamera": ["camera", "fotograf makinesi", "gopro", "insta360"],
    "fotograf": ["kamera", "camera", "dslr", "aynasiz"],
    "konsol": ["playstation", "ps5", "ps4", "xbox", "nintendo", "switch", "steam deck"],
    "drone": ["dron", "quadcopter"],
    "koltuk": ["kanepe", "berjer", "chester"],
    "araba": ["puset", "baston", "travel sistem"],
    "puset": ["bebek arabasi", "baston"],
    "monitor": ["ekran", "display"],
    "oyuncak": ["oyun seti", "lego"],
    "makine": ["makinasi", "mak."],
    "kahve": ["espresso", "nespresso", "barista", "cappuccino", "dolce gusto", "kapsul"],
    "konsol": ["playstation", "ps5", "ps4", "xbox", "nintendo", "switch", "steam deck"],
}
# Sorguda geçince ilanda da (eş anlamlısıyla) aranan sıfatlar; diğer sıfatlar ("spor", "dağ", "deri") ilanı elemez
ZORUNLU_NITELEYICI = {"elektrikli", "kablosuz", "akilli", "sarjli"}
ES_DESEN = {
    "elektrikli": r"\b\d{2,4}\s*(w|watt)\b|\b(24|36|42|48|52|60|72)\s*v(olt)?\b|aku\w*|batarya\w*|motorlu|sarjli|e-?(bike|scooter)",
    "kablosuz": r"bluetooth|wireless|\btws\b|airpods|buds|\bbt\b|true wireless",
    "akilli": r"smart|watch|amazfit|fitbit|garmin|\bband\b",
    # Drone başlıkta çoğunlukla yalnızca seri adıyla yazılır: "Dji Neo 2 fly more combo", "MİNİ 4 pro" (K-94)
    "drone": r"\bdj[ıi]?\W+(?:mini|air|neo|flip|lito|avata|mavic|fpv(?!\W+(?:rc|goggle|gozlu|controller))|inspire|spark|phantom)|\b(?:mavic|avata|phantom)\W*\d|"
             r"\bmini\W*(?:\d\W*(?:pro|se)|se)\b|\bair\W*[23]s?\b|\bquadcopter\b|\bfimi\b|\bautel\b",
    "sarjli": r"aku\w*|batarya\w*|kablosuz|cordless|\d{2}\s*v\b",
}
# Bileşik türün genel parçası ("kahve makinesi", "koltuk takımı"): tek başına aranmaz
GENEL_BAS = {"makine", "takim", "set", "alet", "cihaz", "sistem"}
# Tür kökleri: bu kelimelerden oluşan sorgu (model kodu yoksa) tür aramasıdır
TUR_KOKLERI = set(ES_ANLAM) | {
    "kickscooter", "patinet", "kaykay", "skateboard", "longboard", "paten", "kask",
    "makine", "camasir", "bulasik", "kurutma", "kahve", "espresso", "tost", "waffle", "fritoz", "airfryer",
    "blender", "mikser", "robot", "utu", "buzdolabi", "derin", "dondurucu", "firin", "mikrodalga", "ocak", "aspirator",
    "davlumbaz", "klima", "vantilator", "isitici", "kombi", "sofben", "termosifon", "nem", "hava", "temizleyici",
    "sac", "kurutucu", "duzlestirici", "tiras", "epilator", "tartı", "tarti",
    "ekran", "karti", "islemci", "anakart", "ram", "ssd", "harddisk", "disk", "modem", "router", "yazici",
    "tarayici", "projektor", "klavye", "mouse", "fare", "mikrofon", "webcam", "drone", "tablet", "kitap",
    "okuyucu", "navigasyon", "oyuncu", "gaming",
    "masa", "sandalye", "dolap", "gardirop", "yatak", "baza", "sehpa", "kitaplik", "komodin", "unitesi", "takimi",
    "kanepe", "berjer", "puf", "halı", "hali", "kilim", "perde", "avize", "lamba", "abajur", "ayna",
    "mont", "ceket", "kaban", "elbise", "gomlek", "pantolon", "etek", "canta", "cuzdan", "sneaker", "bot",
    "bebek", "puset", "mama", "besik", "oto", "park", "yatak", "kanguru", "emzirme",
    "gitar", "piyano", "keman", "bateri", "org", "saz", "baglama", "amfi", "pedal", "mikser",
    "cadir", "uyku", "tulumu", "olta", "kamp", "dambil", "agirlik", "kosu", "bandi", "kondisyon",
    "lego", "oyuncak", "figur", "puzzle", "yapboz", "kutu", "oyunu",
    "matkap", "vidalama", "testere", "taslama", "kompresor", "jenerator", "cim", "bicme",
    "akvaryum", "kafes",
}
# Sıfat / niteleyici (tek başına tür değildir ama tür sorgusunda geçer)
NITELEYICI = {
    "elektrikli", "katlanir", "katlanabilir", "kablosuz", "kablolu", "akilli", "smart", "sarjli", "dikey", "robot",
    "cocuk", "yetiskin", "bebek", "mini", "buyuk", "kucuk", "orta", "dag", "sehir", "yol", "yaris", "oyun", "oyuncu",
    "gaming", "ofis", "is", "ev", "ikinci", "el", "sifir", "temiz", "ucuz", "uygun", "kullanilmis", "orijinal",
    "bluetooth", "wifi", "kulak", "ici", "ustu", "tam", "otomatik", "kapsul", "filtre", "turk", "kahvesi",
    "deri", "kumas", "ahsap", "metal", "cam", "tekli", "ikili", "uclu", "l", "kose", "yatakli", "erkek", "kadin",
    "kiz", "spor", "kosu", "outdoor", "su", "gecirmez", "led", "4k", "full", "hd", "curved", "kavisli",
    "torbali", "torbasiz", "islak", "kuru", "buharli", "el", "tipi", "ankastre", "solo", "set", "seti",
    "bitki", "kedi", "kopek", "akustik", "klasik", "dijital", "analog", "instant", "aksiyon", "guvenlik",
    "e", "ve", "ile", "icin", "veya", "model", "marka",
}
DOLGU = {"ikinci", "el", "2.el", "sifir", "temiz", "ucuz", "uygun", "satilik", "kullanilmis", "orijinal", "ve", "ile",
         "icin", "veya", "model", "marka"}

# Marka listesi (küme ve "marka + tür" sorgusu için). Değer: ilanda geçebilecek yazımlar.
MARKALAR = {
    "xiaomi": ["xiaomi", "mi", "mijia", "redmi"], "segway": ["segway", "ninebot"], "navee": ["navee", "nave"],
    "volta": ["volta"], "onvo": ["onvo"], "kugoo": ["kugoo", "kugo", "kukirin"], "rks": ["rks"],
    "citymate": ["citymate"], "hifree": ["hifree"], "dualtron": ["dualtron"], "kaabo": ["kaabo"],
    "inokim": ["inokim"], "apollo": ["apollo"], "eway": ["eway"], "ducati": ["ducati"], "jeep": ["jeep"],
    "fiat": ["fiat"], "globber": ["globber"], "razor": ["razor"], "corby": ["corby"], "micro": ["micro"],
    "gotrax": ["gotrax"], "iscooter": ["iscooter"], "crony": ["crony"], "hoverway": ["hoverway"],
    "kuba": ["kuba"], "bisan": ["bisan"], "salcano": ["salcano"], "carraro": ["carraro"], "kron": ["kron"],
    "trek": ["trek"], "giant": ["giant"], "specialized": ["specialized"], "cannondale": ["cannondale"],
    "scott": ["scott"], "merida": ["merida"], "bianchi": ["bianchi"], "decathlon": ["decathlon", "btwin", "oxelo",
                                                                                   "rockrider", "riverside"],
    "dyson": ["dyson"], "roborock": ["roborock"], "irobot": ["irobot", "roomba"], "dreame": ["dreame"],
    "philips": ["philips"], "arzum": ["arzum"], "fakir": ["fakir"], "karcher": ["karcher"], "tefal": ["tefal"],
    "delonghi": ["delonghi", "de'longhi"], "nespresso": ["nespresso"], "krups": ["krups"], "sage": ["sage"],
    "bosch": ["bosch"], "siemens": ["siemens"], "arcelik": ["arcelik"], "beko": ["beko"], "vestel": ["vestel"],
    "lg": ["lg"], "samsung": ["samsung", "galaxy"], "sony": ["sony"], "tcl": ["tcl"], "philco": ["philco"],
    "grundig": ["grundig"], "regal": ["regal"], "profilo": ["profilo"], "electrolux": ["electrolux"],
    "apple": ["apple", "iphone", "ipad", "macbook", "airpods"], "jbl": ["jbl"], "bose": ["bose"],
    "marshall": ["marshall"], "sennheiser": ["sennheiser"], "beats": ["beats"], "anker": ["anker", "soundcore"],
    "monster": ["monster"], "casper": ["casper"], "asus": ["asus"], "msi": ["msi"], "lenovo": ["lenovo"],
    "hp": ["hp"], "dell": ["dell", "alienware"], "acer": ["acer"], "logitech": ["logitech"],
    "canon": ["canon"], "nikon": ["nikon"], "fujifilm": ["fujifilm", "fuji"],
    "nintendo": ["nintendo"], "microsoft": ["microsoft", "xbox"], "ikea": ["ikea"], "bellona": ["bellona"],
    "istikbal": ["istikbal"], "lego": ["lego"], "chicco": ["chicco"], "joie": ["joie"], "cybex": ["cybex"],
    "kraft": ["kraft"], "babyzen": ["babyzen", "yoyo"], "maxi-cosi": ["maxi-cosi", "maxi cosi", "maxicosi"],
    "dji": ["dji"], "insta360": ["insta360", "insta 360"], "gopro": ["gopro"], "garmin": ["garmin"],
    "amazfit": ["amazfit"], "huawei": ["huawei"],
    "bugaboo": ["bugaboo"], "nike": ["nike"], "adidas": ["adidas"], "puma": ["puma"],
}
_MARKA_DESEN = [(ad, re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(y) for y in yazimlar) + r")(?![a-z0-9])"))
                for ad, yazimlar in MARKALAR.items()]


@lru_cache(maxsize=20_000)
def marka(metin_k: str) -> Optional[str]:
    """İlk geçen marka (katlanmış metin)."""
    en_iyi = None
    for ad, d in _MARKA_DESEN:
        m = d.search(metin_k)
        if m and (en_iyi is None or m.start() < en_iyi[0]):
            # "mi" tek başına yalnızca xiaomi bağlamında ("mi pro 2", "mi electric") marka sayılır
            if ad == "xiaomi" and m.group(1) == "mi" and not re.search(r"\bmi\s+(pro|electric|elektrikli|scooter|"
                                                                      r"essential|\d|band|robot|vacuum)", metin_k):
                continue
            en_iyi = (m.start(), ad)
    return en_iyi[1] if en_iyi else None


# ---------------- Sorgu çözümleme ----------------
def _kelimeler(metin: str) -> List[str]:
    return [w for w in re.split(r"[^\w.+-]+", k(metin)) if w]


@lru_cache(maxsize=256)
def sorgu_cozumle(sorgu: str) -> Dict:
    """{'tur': bool, 'kelimeler': [...] (aranacak), 'marka': str|None}. Model kodu (rakamlı kelime) varsa tür değil."""
    from .normalize import marka_bul, model_bul
    from .renk import renk_ayir
    sorgu = renk_ayir(sorgu)[1]  # "siyah elektrikli scooter" da tür aramasıdır; renk ayrıca denetlenir (K-88)
    ws = _kelimeler(sorgu)
    bos = {"tur": False, "kelimeler": [], "marka": None}
    if not ws or model_bul(sorgu, marka_bul(sorgu)):
        return bos
    aranan, marka_ad = [], None
    tur_var = False
    sayi_birim = re.compile(r"^\d+([.,]\d+)?(inc|inch|in|\"|gb|tb|kg|lt|l|w|watt|cm|mm|numara|beden|jant|v|hz)?$")
    onceki_sayi = False
    birimler = ("inc", "inch", "numara", "beden", "jant", "kg", "litre", "lt", "gb", "tb", "w", "watt", "cm", "mm", "v",
                "hz", "yas", "kisilik", "kapi", "lik", "luk")
    marka_var = any(marka(x) and x not in TUR_KOKLERI for x in ws)
    for j, w in enumerate(ws):
        if w.isdigit() and marka_var and not (j + 1 < len(ws) and ws[j + 1] in birimler):
            return bos  # "xiaomi scooter 4": markadan sonra birimsiz sayı model numarasıdır, beden/inç değil (K-87)
        if sayi_birim.match(w):
            onceki_sayi = True  # "65 inç", "42 numara", "26 jant": yapılandırma, ayrıca denetlenir
            continue
        if onceki_sayi and w in ("inc", "inch", "numara", "beden", "jant", "kg", "litre", "lt", "gb", "tb", "w", "watt", "cm", "mm", "v", "hz"):
            onceki_sayi = False
            continue
        onceki_sayi = False
        if re.search(r"\d", w):
            return bos  # model kodu: "m365", "v15", "s8"
        kw = kok(w)
        if w in DOLGU:
            continue
        mk = marka(w)
        if mk and w not in TUR_KOKLERI:
            marka_ad = marka_ad or mk
            continue
        if kw in TUR_KOKLERI or w in TUR_KOKLERI:
            tur_var = True
            aranan.append(w)
        elif w in NITELEYICI or kw in NITELEYICI:
            aranan.append(w)
        else:
            return bos  # bilinmeyen kelime ("airpods", "bravia"): model/seri adı olabilir; eski yol
    if not tur_var:
        return bos
    return {"tur": True, "kelimeler": aranan, "marka": marka_ad}


@lru_cache(maxsize=20_000)
def tur_sorgusu_mu(sorgu: str) -> bool:
    return sorgu_cozumle(sorgu or "")["tur"]


# ---------------- Eşleştirme ----------------
def url_yolu(url: str) -> str:
    """İlan adresindeki yol (kategori + başlık), katlanmış: 'vasita-elektrikli-araclar-elektrikli-kickscooter-…'."""
    m = re.search(r"/ilan/([^/?#]+)", url or "")
    return k(m.group(1)).replace("-", " ") if m else ""


def kelime_var(w: str, metin_k: str) -> bool:
    kw = kok(w)
    if re.search(_ek_deseni(w), metin_k):
        return True
    # kategori yolu ve birleşik yazım: "kickscooter" içinde "scooter", "bilgisayar masaustu" içinde "bilgisayar"
    if len(kw) >= 5 and re.search(rf"[a-z]*{re.escape(kw)}", metin_k):
        return True
    for es in ES_ANLAM.get(kw, []) + ES_ANLAM.get(w, []):
        if re.search(rf"(?<![a-z0-9]){re.escape(es)}", metin_k):
            return True
    d = ES_DESEN.get(kw) or ES_DESEN.get(w)
    return bool(d and re.search(d, metin_k))


def olumsuz(w: str, metin_k: str) -> bool:
    """'elektrikli değil', 'elektrikli olmayan', 'elektriksiz'."""
    kw = kok(w)
    if re.search(rf"(?<![a-z0-9]){re.escape(kw)}[a-z]{{0,5}}\W{{0,3}}(degil\w*|olmayan|olmuyor)\b", metin_k):
        return True
    if re.match(r".+l[iu]$", kw):
        if re.search(rf"(?<![a-z0-9]){re.escape(kw[:-2])}s[iu]z\b", metin_k):
            return True
    return False


# ---------------- Parça / aksesuar / sarf ----------------
# Her zaman parça: başlıkta geçiyorsa ilan cihazın kendisi değildir (önünde "+", "ile", "hediye" yoksa)
GUCLU_PARCA = re.compile(
    r"\b(gimbal\W*(&|ve|ile|\+)\W*kamera\w*|yedek parca\w*|gaz kol\w*|beyin\w*|beyni|kontrol (modul\w*|unite\w*|kart\w*|cihaz\w*)|kontrolcu\w*|"
    r"controller|surucu kart\w*|ana ?kart\w*|besleme kart\w*|power board|inverter kart\w*|t-?con|led bar\w*|"
    r"led serit\w*|ekran panel\w*|lcd panel\w*|sibop\w*|valf\w*|fren (seti|balata\w*|disk\w*|kaliper\w*|kol\w*)|"
    r"balata\w*|damper\w*|elcik\w*|camurluk\w*|"
    r"sarj (aleti|aletleri|cihaz\w*|unite\w*|adaptor\w*|kablo\w*|istasyon\w*|soket\w*|dock\w*)|adaptor\w*|"
    r"kablo\w*|filtre(si|leri|ler|seti)?|hepa|toz torba\w*|yan firca\w*|ana firca\w*|firca seti|mop bez\w*|"
    r"paspas bez\w*|bez seti|conta\w*|rezistans\w*|mentese\w*|hub motor\w*|motor seti|motor kontrol\w*|"
    r"donusum kit\w*|scooter kit\w*|uyumlu|yedek (batarya\w*|aku\w*|pil\w*|lastik\w*|parca\w*)|"
    r"(on|arka) (teker\w*|jant\w*|motor\w*|amortisor\w*|far\w*|stop\w*)|ic lastik\w*|dis lastik\w*|dolgu lastik\w*|"
    r"pervane\w*|propeller\w*|transceiver|alici[- ]verici|nd ?filtre\w*|lens filtre\w*|"
    r"tubless|tubeless|tamir seti|tamir kiti|bakim kiti|kumanda (sadece|tek)|sadece (kumanda|kutu|kutusu|sarj|"
    r"batarya|ekran|kasa|kulaklik kutusu)|kutusu satilik|bos kutu)\b")
# Zayıf parça kelimeleri: yalnızca tür adından SONRA geliyorsa ya da iyelik ekiyle ("scooter bataryası") parça sayılır.
# "Onvo 12 Motor 800 watt Elektrikli Scooter" scooterın kendisidir (motor türden önce, eksiz).
ZAYIF = r"(lastik|lastig|kapag|ayag|batarya|aku|pil|far|korna|motor|kapak|kilif|canta|jant|gidon|sele|amortisor|pedal|kumanda|fan|" \
        r"ekran|kasa|parca|aparat|kapsul|demlik|teker|tekerlek|ayak|stand|kol|klavye|anakart|kart|disli|zincir|cark|" \
        r"kayis|hortum|haznesi|hazne|tank|bicak|aksesuar|ayna|mandal|kilit)"
ZAYIF_IYELIK = re.compile(rf"\b{ZAYIF}(i|u|si|su|leri|lari|ler|lar|lerı)\b")
ZAYIF_YALIN = re.compile(rf"\b{ZAYIF}(lar|ler)?\b")
OZELLIK_SONRA = re.compile(r"^\W*(yeni|yenilendi|yenilenmis|degisti|degismis|degistirildi|sifir|saglam|iyi|full|"
                           r"temiz|var|mevcut|dahil|hediye|ile|takili|takildi|orijinal|sorunsuz|guclu|cift|tek|"
                           r"\d{2,4}\s*(w|watt|wh|ah|km|v)\b)")
# "ekranı değişti", "bataryası yeni": parça satışı değil, ürünün durumu
OZELLIK_KELIME = re.compile(r"^\W*(yeni|yenilendi|yenilenmis|degisti|degismis|degistirildi|sifir|saglam|iyi|full|temiz|var|"
                            r"mevcut|takili|takildi|orijinal|orjinal|sorunsuz|kirik|catlak|cizik|sorunlu|bozuk|"
                            r"calisiyor|calismiyor|\d{2,3}\s*%|%\s*\d)")
HEDIYE_ONCE = re.compile(r"(\+|\bile\b|\bhediye\w*|\bdahil\b|\bekstra\b|\byaninda\b)\W*(\w+\W+){0,2}$")


PIL_SAGLIGI = re.compile(r"\W*(?:sagligi\W*)?(?:100|[6-9]\d)(?!\d|[.,]\d|\s*(?:mah|ah|wh|v|volt|w|watt|dk|dakika|adet|li)\b)")
PC_BILESEN = {"ekran", "kart", "anakart", "kasa", "fan", "klavye", "ayak", "stand"}
SAYI_ONCE = re.compile(r"((?<![a-z0-9])\d+([.,]\d+)?\s*(\"|inc|inch|in|cm|mm|adet|li|lu)?|cift|tek|guclu|yeni|sifir|fircasiz|"
                       r"orijinal|orjinal)\W*$")
SONDA = re.compile(rf"^(\W|\b(ve|ile|v|w|ah|wh|volt|watt|inch|inc|cm|mm|adet|takim|orijinal|orjinal|sifir|ic|dis|on|"
                   rf"arka|dolgu|sag|sol|garantili|garanti|kutulu|faturali|plus|dk|hub|sarj|"
                   rf"yeni)\b|\b[a-z]{{0,4}}\d[\w/.-]*|{ZAYIF}\w*)*$")


def parca_mi(baslik: str, sorgu_kokleri: List[str], kat: str = "genel", model_aramasi: bool = False) -> Optional[str]:
    """Başlık bir parça/aksesuar/sarf ilanıysa o kelimeyi döner. sorgu_kokleri: aranan tür kökleri ('scooter')."""
    b = " " + k(baslik) + " "
    m = GUCLU_PARCA.search(b)
    if m and not HEDIYE_ONCE.search(b[:m.start()][-30:]):
        return m.group(0).strip()
    # Tür adının son geçtiği yer (tür adı başlıkta yoksa yalnızca iyelikli zayıf kelime parça sayılır)
    son = -1
    for w in sorgu_kokleri:
        for mm in re.finditer(_ek_deseni(w), b):
            son = max(son, mm.end())
        for es in ES_ANLAM.get(kok(w), []):
            for mm in re.finditer(rf"(?<![a-z0-9]){re.escape(es)}[a-z]{{0,5}}", b):
                son = max(son, mm.end())
    if model_aramasi and re.match(r"\W*((dji|dj|dgi)\s+)?(rc\b|rc-|kumanda)", b) and \
            not any(re.search(r"^(rc|kumanda\w*|controller)$", x) for x in sorgu_kokleri):
        return "kumanda"  # "DJI rc 2 neo . neo 2 . air 3 . kumanda": ilanın kendisi kumanda (K-87)
    if model_aramasi:
        # Model aramasında ("onvo rx4") tür adı sorguda yok; başlıktaki tür adı da sayılır: "RX4 ELEKTRİKLİ SCOOTER
        # AKÜSÜ" bir parçadır (K-87)
        for mm in re.finditer(r"[a-z]+", b):
            if kok(mm.group(0)) in TUR_KOKLERI and kok(mm.group(0)) not in GENEL_BAS:
                son = max(son, mm.end())
    if son >= 0 and re.search(r"^\W*(icin|uyumlu|ile uyumlu|modellerine|modelleri icin)\b", b[son:]):
        return "uyumlu parça"  # "… elektrikli scooter için", "scooter uyumlu"
    for desen in (ZAYIF_IYELIK, ZAYIF_YALIN):
        for mm in desen.finditer(b):
            once = b[:mm.start()]
            if HEDIYE_ONCE.search(once[-30:]) or SAYI_ONCE.search(once[-12:]):
                continue  # "+ çanta", "26 jant", "çift motor": ürünle birlikte ya da özellik
            if re.match(r"pil|batarya", mm.group(0)) and PIL_SAGLIGI.match(b[mm.end():]):
                continue  # "… 1 YIL GARANTİLİ PİL 89": pil sağlığı, satılan şey değil (K-91)
            iyelik = desen is ZAYIF_IYELIK
            # "Scooter Motoru 48V", "SCOOTER AKÜSÜ 48 VOLT": tür adının hemen ardındaki iyelikli kelime parçadır
            if iyelik and son >= 0 and 0 <= mm.start() - son <= 2 and not OZELLIK_KELIME.search(b[mm.end():mm.end() + 20]):
                return mm.group(0).strip()
            if model_aramasi:
                # Başlık tür adından sonra yalın parça adıyla bitiyorsa ("Xiaomi Scooter m365 Batarya") parçadır (K-87)
                if not iyelik and son >= 0 and mm.start() >= son and SONDA.match(b[mm.end():]) and \
                        re.match(r"(batarya|aku|pil|motor|lastik|jant|kasa|kapak|kilif|canta|sarj)", mm.group(0)):
                    return mm.group(0).strip()
                continue  # model aramasında başlık ekstraları sayar ("+ 64 GB hafıza kartı"); yalnızca güçlü kanıt
            if OZELLIK_SONRA.search(b[mm.end():mm.end() + 20]):
                continue
            if kat in ("masaustu", "dizustu", "monitor", "tv") and mm.group(1) in PC_BILESEN:
                continue  # bilgisayar başlığında "ekran kartı", "kasa" donanım listesidir
            if not SONDA.match(b[mm.end():]):
                continue  # ardından başka sözcükler geliyor: kelime başlığın konusu değil
            if (son >= 0 and mm.start() >= son) or (son < 0 and iyelik):
                return mm.group(0).strip()
    return None


_PARCA_ADI = re.compile(r"(batarya|pil|aku|sarj|kilif|kablo|adaptor|pervane|filtre|kordon|kayis|canta|koruyucu|kapak|kapag|"
                        r"lastik|lastig|stand(?!ar))(?!l[iu]$)[a-z]{0,6}")
_PARCA_DOLGU = {"orijinal", "orjinal", "sifir", "temiz", "tertemiz", "yeni", "garantili", "faturali", "kutulu", "hatasiz",
                "satilik", "acil", "adet", "tane", "icin", "ve", "set", "seti", "hub", "tekli", "cift", "aleti", "cihazi",
                "unitesi", "marka", "model", "kullanilmis", "az", "sorunsuz"}


def yalniz_parca_mi(baslik: str, sorgu_kelimeleri: List[str]) -> Optional[str]:
    """Başlıktan marka, aranan model ve dolgu sözcükleri çıkınca yalnızca parça adları kalıyorsa ilan parçadır:
    "DJI Neo Orijinal Batarya ve Şarj Hub Seti" (K-88). "+ çanta", "çantalı", "pil 92" ürünün kendisidir."""
    b = k(baslik)
    if re.search(r"\+|\b(ile|yaninda|hediye\w*|dahil|birlikte)\b", b):
        return None
    mk = marka(b)
    atla = set(sorgu_kelimeleri) | _PARCA_DOLGU | set(MARKALAR.get(mk or "", []))
    kalan = [w for w in re.split(r"[^\w]+", b) if w and w not in atla]
    return kalan[0] if kalan and all(_PARCA_ADI.fullmatch(w) for w in kalan) else None


# Drone aramasında ilanın kendisi kumanda ya da gözlükse: "DJI rc 2 neo . neo 2 . kumanda", "DJI Goggles N3 FPV Drone Gözlüğü" (K-94)
_DRONE_EKIPMANI = re.compile(r"\W*(?:sifir \w+ )?(?:dj\w*\W+)?(?:fpv\W+)?(rc|remote|kumanda|goggles?|googles?)(?![a-z])")


def tur_parcasi_mi(baslik: str, kokler: List[str]) -> Optional[str]:
    """Tür aramasında başlık türün adını değil modeli yazıyorsa ("DJI Neo Orijinal Batarya ve Şarj Hub Seti") parça denetimi."""
    if "drone" in kokler:
        m = _DRONE_EKIPMANI.match(k(baslik)) or \
            re.search(r"(?<![a-z+])(?:orijinal|orjinal|plus) (?:\w+ ){0,3}?(batarya|pil)(?![a-z])|\b(airdrop|air drop|aparat\w*|aparti)\b", k(baslik))
        if m:
            return next(g for g in m.groups() if g)
    return yalniz_parca_mi(baslik, list(kokler) + (kume_bilgisi(baslik)["anahtar"] or "").split())


# sahibinden kategori yolunun parça/aksesuar/sarf olduğu yerler
PARCA_YOLU = re.compile(r"^(yedek parca|ikinci el ve sifir alisveris (teknik elektronik (pil|guc kaynagi|"
                        r"devre montaj|elektronik malzeme)|[a-z ]*aksesuar(lar|lari)?\b|[a-z ]*yedek parca))")


BILESEN_YOLU = re.compile(r"^ikinci el ve sifir alisveris bilgisayar (bilesenler|donanim|ekran karti|islemci|ram|bellek|"
                          r"anakart|kasa|guc kaynagi|sogutma|depolama)")


def parca_yolu_mu(url: str, kat: str = "genel") -> bool:
    y = url_yolu(url)
    if PARCA_YOLU.search(y):
        return True
    # Bilgisayar bileşeni (ekran kartı, işlemci…) bileşen aramasında ürünün kendisidir, bilgisayar aramasında parçadır
    return kat in ("masaustu", "dizustu") and bool(BILESEN_YOLU.search(y))


# ---------------- Takas / alım ilanı ----------------
def takas_mi(baslik: str, sorgu_kokleri: List[str]) -> bool:
    """'X ile takas olur', 'sadece X takası', 'X almak için satıyorum': satılan şey aranan ürün değildir."""
    b = k(baslik)
    for w in sorgu_kokleri:
        t = _ek_deseni(w)
        if re.search(rf"{t}\W*(ile|la|le|larla|lerle)\W+(\w+\W+){{0,2}}takas", b) or \
                re.search(rf"takas\w*\W+(olur|edilir|yapilir|olunur)?\W*(\w+\W+){{0,2}}{t}\W*(ile|la|le)\b", b) or \
                re.search(rf"\bsadece\W+(\w+\W+){{0,2}}{t}", b) or \
                re.search(rf"{t}\W+(veya|ya da)\W+(\w+\W+){{0,3}}takas", b) or \
                re.search(rf"{t}\W+(almak icin|aldim|aldigim icin|alacagim icin|ile degisilir)", b):
            return True
    return False


# ---------------- Alt türler ----------------
# (kategoriler, sorgu ailesi, varsayılan alt tür, [(ad, etiket, başlık deseni, yol deseni)])
# Sorgu ailesi eşleşirse bu alt tür seti kullanılır. Sorguda alt tür yazmıyorsa varsayılan aranır; varsayılan None
# ise alt türler elenmez, yalnızca ayrı kıyaslanır.
COCUK = ("cocuk", "çocuk ürünü", r"\bcocuk\w*|\bkids?\b|\bjunior\b|\d+\s*-\s*\d+\s*yas|\byas (arasi|icin|grubu)|"
                                  r"\b\d+\s*\+?\s*yas\b", r"hobi oyuncak|bebek cocuk|anne bebek")
ALT_TURLER = [
    ({"bisiklet"}, r"scooter|kickscooter|patinet|skuter", ("yetiskin", "yetişkin scooterı"), [
        ("denge", "hoverboard / denge / drift scooter",
         r"hover\s*-?\s*(board|way|1)\b|hooverboard|\bbalan(ce|s)\b|\bdenge\w*|\bdrift\b|\bdirift\b|\bdrilft\b|"
         r"kaykay|iboard|two-?wheel|gyro\w*|buggy|go ?kart|gauswheel|s-?max|kendinden dengeli|self balanc\w*", r""),
        ("cocuk", "çocuk scooterı",
         COCUK[2] + r"|\bcorby\b|globber|\brazor\b|\bmicro (mini|maxi)\b|\bc2( lite)?\b|ov-?kx|ev06c|gotrax cx|"
                    r"ride ?55|simate|jetson|aero g6|\bg2l\b|power ?core|power a2|\be9[05]\b|jetrider|"
                    r"\b(80|90|100|120|130|150)\s*w(att)?\b|(?<![\d.,])(4|5|6)(?:[.,]?5)?\s*(inc|inch|\")", COCUK[3]),
        ("motosiklet", "elektrikli motosiklet / moped",
         r"motosiklet|motorsiklet|\bmoped\b|\bvsm\b|plakali|ruhsatli|noter", r"elektrikli motosiklet"),
        ("bisiklet", "elektrikli bisiklet", r"\bbisiklet\w*\b(?!.*scooter)", r""),
    ]),
    ({"bisiklet"}, r"hoverboard|denge|balance|drift|kaykay", ("denge", "hoverboard / denge scooterı"), [
        ("cocuk", "çocuk ürünü", COCUK[2], r""),
    ]),
    ({"bisiklet"}, r"bisiklet|bike|mtb|bmx", ("yetiskin", "yetişkin bisikleti"), [
        ("cocuk", "çocuk bisikleti", COCUK[2] + r"|\b(12|14|16)\s*(jant|inc|\")", COCUK[3]),
        ("elektrikli", "elektrikli bisiklet", r"elektrikli|e-?bike|\b\d{3,4}\s*w(att)?\b|\b(36|48)\s*v\b", r""),
        ("scooter", "scooter", r"scooter|kickscooter|hoverboard", r"kickscooter"),
    ]),
    ({"ev_aleti"}, r"supurge", None, [
        ("robot", "robot süpürge", r"\brobot\w*|roborock|roomba|irobot|dreame (l|d|w)\d|deebot|roidmi eve|"
                                   r"s\d max|q\d+ max|lidar", r""),
        ("el", "el süpürgesi", r"el supurge\w*|el tipi|araba supurge\w*|araç supurge\w*", r""),
        ("dikey", "dikey / şarjlı süpürge", r"dikey|sarjli|kablosuz|dyson v\d+|stick|\bv(8|10|11|12|15)\b", r""),
        ("hali", "halı yıkama / ıslak-kuru", r"hali yikama|islak kuru|islak ve kuru|buharli", r""),
        ("torbali", "toz torbalı / kablolu süpürge", r"toz torbali|torbali|torbasiz|elektrikli supurge|"
                                                     r"\b\d{3,4}\s*w(att)?\b", r""),
    ]),
    ({"ev_aleti"}, r"kahve", None, [
        ("kapsul", "kapsüllü", r"kapsul\w*|nespresso|dolce gusto|tassimo|caffitaly", r""),
        ("turk", "Türk kahvesi makinesi", r"turk kahve\w*|kahvecim|telve|cezve", r""),
        ("filtre", "filtre kahve makinesi", r"filtre kahve|french press|drip|demleme", r""),
        ("espresso", "espresso / tam otomatik", r"espresso|barista|tam otomatik|cappuccino|latte|portafiltre", r""),
    ]),
    ({"ev_aleti"}, r"camasir", ("tam", "tam boy çamaşır makinesi"), [
        ("kurutma", "kurutma makinesi", r"kurutma makine\w*(?!.*camasir)|\bkurutucu\b", r""),
        ("mini", "mini / portatif", r"\bmini\b|portatif|bebek camasir|\b[2-5]\s*kg\b", r""),
    ]),
    ({"masaustu", "dizustu"}, r"oyun|gaming|oyuncu", ("oyun", "oyun bilgisayarı"), [
        ("ofis", "ofis bilgisayarı", r"\bofis\b|office|\bis (icin|bilgisayari)|ev ve ofis", r""),
    ]),
    ({"masaustu"}, r"bilgisayar|masaustu|pc", None, [
        ("oyun", "oyun bilgisayarı", r"oyun|gaming|oyuncu|\brtx\b|\bgtx\b|\brx ?\d{3,4}\b|rtx ?\d{4}|gtx ?\d{3,4}", r""),
        ("aio", "hepsi bir arada", r"all ?in ?one|hepsi bir arada|\baio\b|imac", r""),
        ("mini", "mini PC", r"mini ?pc|mac mini|\bnuc\b", r""),
    ]),
    ({"kulaklik"}, r"kulaklik", None, [
        ("kulakici", "kulak içi / TWS", r"kulak ici|\btws\b|airpods(?! max)|buds|earbud\w*|wf-?\d|true wireless", r""),
        ("kulakustu", "kulak üstü", r"kulak ustu|kafa bantli|airpods max|wh-?\d|headphone|headset|qc ?\d{2}|"
                                   r"quietcomfort", r""),
        ("cocuk", "çocuk kulaklığı", COCUK[2], r""),
    ]),
    ({"kulaklik"}, r"hoparlor|speaker|soundbar", None, [
        ("soundbar", "soundbar", r"soundbar|ses cubugu", r""),
        ("tasinabilir", "taşınabilir hoparlör", r"bluetooth|tasinabilir|portatif|flip|charge|\bgo\b|boombox", r""),
    ]),
    ({"fotograf"}, r"fotograf|kamera|camera|dslr|aynasiz", ("dijital", "dijital fotoğraf makinesi"), [
        ("aksiyon", "aksiyon kamerası", r"aksiyon|action|gopro|insta ?360|osmo action|dji action", r""),
        ("instant", "instant / anlık baskı", r"instax|polaroid|instant|anlik baski", r""),
        ("analog", "analog / film", r"analog|\bfilm\b|35 ?mm film|filmli", r""),
        ("guvenlik", "güvenlik kamerası", r"guvenlik|ip kamera|bebek kamera\w*|cctv|dvr|nvr|bekci", r""),
        ("web", "web kamerası", r"webcam|web kamera\w*", r""),
    ]),
    ({"mobilya"}, r"koltuk|kanepe", None, [
        ("ofis", "ofis / oyuncu koltuğu", r"ofis|calisma|oyuncu|gaming|yonetici|bilgisayar koltu\w*", r""),
        ("tekli", "tekli koltuk / berjer", r"\btekli\b|berjer|bergere|sallanan|puf", r""),
        ("takim", "koltuk takımı", r"takim\w*|3\s*\+\s*3|3\s*\+\s*2|\b(uclu|ikili)\b.*\b(uclu|ikili|tekli)\b", r""),
        ("cocuk", "çocuk koltuğu", COCUK[2], r""),
    ]),
    ({"giyim"}, r".", None, [
        ("cocuk", "çocuk ürünü", COCUK[2] + r"|\bbebek\w*|\b(2[0-9]|3[0-4])\s*numara", COCUK[3]),
        ("kadin", "kadın", r"\bkadin\w*|\bbayan\w*|\bwomen\b|\bwmns\b", r"kadin"),
        ("erkek", "erkek", r"\berkek\w*|\bmen\b|\bbay\b", r"erkek"),
    ]),
    ({"konsol"}, r"konsol", None, [
        ("el", "el konsolu", r"switch lite|steam deck|rog ally|legion go|psp|ps vita|el konsolu|game boy|retro el", r""),
        ("retro", "retro / mini konsol", r"retro|mini (nes|snes)|ps ?one mini|classic mini|atari|sega|game stick", r""),
    ]),
    ({"genel"}, r"bebek arabasi|puset|baston", None, [
        ("baston", "baston puset", r"baston", r""),
        ("travel", "travel sistem", r"travel|sistem|oto koltu\w*|ana kucagi", r""),
        ("ikiz", "ikiz arabası", r"ikiz", r""),
    ]),
]


YETISKIN_KANIT = re.compile(r"\b(2[5-9]\d|[3-9]\d{2}|\d{4})\s*(w|watt)\b|\b(36|42|48|52|60|72)\s*v(olt)?\b|\bes\d\b|"
                            r"m365|\bg30\b|pro ?2\b|\bf[2-6]0\b|\bmax\b|yetiskin|\b\d{2,3}\s*kg tasima")


def _alt_tur_bilgisi(sorgu: str, kat: str):
    q = k(sorgu)
    for kats, aile, varsayilan, turler in ALT_TURLER:
        if kat in kats and re.search(aile, q):
            return varsayilan, turler
    # Bilinen alt türü olmayan aramada kategori yolu kanıt değildir: sahibinden drone'ları "hobi-oyuncak" altında tutar, her
    # gerçek drone "çocuk ürünü" diye eleniyordu (K-94)
    return ("ana", "aranan tür"), [COCUK[:3] + (r"",)]


def _alt_tur_seti(sorgu: str, kat: str):
    varsayilan, turler = _alt_tur_bilgisi(sorgu, kat)
    return (varsayilan[0] if varsayilan else None), turler


def sorgu_alt_turu(sorgu: str, kat: str) -> Optional[str]:
    """Sorgunun aradığı alt tür ('yetiskin', 'cocuk', 'robot'…) ya da None (hepsi, ayrı kıyasla)."""
    varsayilan, turler = _alt_tur_seti(sorgu, kat)
    q = k(sorgu)
    for ad, _, desen, _ in turler:
        if re.search(desen, q):
            return ad
    return varsayilan


def ilan_alt_turu(ilan: Dict, sorgu: str, kat: str) -> Optional[str]:
    """İlanın alt türü. Önce başlık; başlık tanımıyorsa kategori yolu; yine yoksa açıklamanın başı."""
    varsayilan, turler = _alt_tur_seti(sorgu, kat)
    b = k(ilan.get("baslik") or "")
    yol = url_yolu(ilan.get("url") or "")
    q = k(sorgu)
    for ad, _, desen, yol_desen in turler:
        if re.search(desen, q):
            continue  # sorgunun kendi alt türü: başlıkta yazması onu farklı yapmaz
        if re.search(desen, b):
            return ad
        if yol_desen and re.search(yol_desen, yol) and not YETISKIN_KANIT.search(b):
            # Kategori yolu ("hobi-oyuncak") zayıf kanıttır: başlıkta yetişkin ürünü belirtisi varsa (300 W, 36 V,
            # Segway ES4) yol yok sayılır; satıcı ürünü yanlış kategoriye koymuş olabilir
            return ad
    aciklama = k((ilan.get("aciklama") or "")[:300])
    for ad, _, desen, _ in turler:
        if not re.search(desen, q) and ad in ("cocuk", "denge", "motosiklet") and re.search(desen, aciklama):
            return ad
    return sorgu_alt_turu(sorgu, kat) or "ana"


def alt_tur_adi(ad: Optional[str], sorgu: str, kat: str) -> str:
    varsayilan, turler = _alt_tur_bilgisi(sorgu, kat)
    for a, etiket, _, _ in turler:
        if a == ad:
            return etiket
    if varsayilan and varsayilan[0] == ad:
        return varsayilan[1]
    return {"ana": "aranan tür", "cocuk": "çocuk ürünü"}.get(ad or "", ad or "")


# ---------------- Marka + model kümesi ----------------
KUME_DOLGU = {"mi", "electric", "elektrikli", "elektirikli", "scooter", "kickscooter", "kick", "ninebot", "akilli",
              "smart", "robot", "supurge", "supurgesi", "model", "yeni", "seri", "serisi", "series", "the",
              "sifir", "temiz", "az", "kullanilmis", "orijinal", "orjinal", "katlanabilir", "katlanir", "osmo", "osma",
              "ozmo", "dron", "drone", "drón", "kamera", "kamerasi", "aksiyon", "gimbal"}
KUME_SURUM = {"pro", "max", "lite", "plus", "ultra", "mini", "essential", "air", "sport", "s", "e", "x", "se", "go",
              "gen", "p", "t", "classic"}
# Kümeyi bitiren genel sözcükler (model adının parçası değil)
KUME_DUR = {"combo", "fly", "more", "adventure", "creator", "standard", "standart", "vlog", "paket", "set", "seti",
            "full", "ful", "kutulu", "kutusuz", "faturali", "garantili", "satilik", "acil", "sorunsuz", "temiz",
            "batarya", "kumanda", "kumandali", "ve", "ile", "icin", "gibi", "gozluk", "gozlugu", "lens", "filtre",
            "govde", "body", "kit", "sifirdan", "farksiz", "tertemiz", "ekstra", "ekstrali", "durumda", "takas",
            "single", "gb", "tb", "advanture", "flymore", "creater", "kiralik", "termal", "kameram", "seti",
            "ekransiz", "drone'u", "kumandasi", "orjinal", "aksesuar", "aksesuarlari", "dahil", "hediye", "hediyeli", "ekranli"}


def kume_bilgisi(baslik: str) -> Dict:
    """{'marka', 'anahtar', 'ad'}: 'DJİ OSMO ACTİON 4 ADVENTURE COMBO' → anahtar 'dji action 4', ad 'DJI Osmo Action 4'.
    'XİAOMİ MI PRO 2' ile 'xiaomi mi pro2' aynı anahtar. Model yoksa anahtar None."""
    b = k(baslik)
    mk = marka(b)
    if not mk:
        return {"marka": None, "anahtar": None, "ad": None}
    m = None
    for yazim in MARKALAR[mk]:
        m = re.search(rf"(?<![a-z0-9]){re.escape(yazim)}(?![a-z0-9])", b)
        if m:
            break
    if not m:
        return {"marka": mk, "anahtar": None, "ad": None}
    sonra = [KUME_DUZELT.get(w, w) for w in re.split(r"[^\w]+", re.sub(r"(?<=\w) ?\(.*", "", b[m.end():])) if w][:6]
    parcalar, gorunen = [], []
    for w in sonra:
        if w in KUME_DUR:
            break
        if w in KUME_DOLGU or w in MARKALAR.get(mk, []):
            if parcalar:
                sira = sonra.index(w)
                if sira + 1 < len(sonra) and re.search(r"\d", sonra[sira + 1]) and not any(
                        re.search(r"\d", p) for p in parcalar):
                    continue  # "Mavic dron 4 Pro": arada genel sözcük
                break
            if w in ("osmo", "ninebot", "mi"):
                gorunen.append(w)
            continue
        if re.search(r"\d", w) and len(w) <= 8:
            sira = sonra.index(w)
            birim_sonra = sira + 1 < len(sonra) and sonra[sira + 1] in ("gb", "tb", "w", "watt", "km", "mah", "dk", "mp",
                                                                       "v", "volt", "ah", "wh", "kg", "cm", "inc")
            if re.fullmatch(r"\d+(w|watt|km|kmh|v|ah|wh|cm|inc|inch|gb|tb|kg|mah|dk|mp|k)", w) or \
                    (w.isdigit() and any(re.search(r"\d", p) for p in parcalar)) or (w.isdigit() and birim_sonra):
                break  # "700 W", "25 km/h", "128 gb": özellik, model değil
            parcalar.append(w)
            gorunen.append(w)
        elif re.fullmatch(r"[a-z]+", w) and len(w) <= 10 and len(parcalar) < 3:
            parcalar.append(w)
            gorunen.append(w)
        else:
            break
        if len(parcalar) == 3 or (re.search(r"\d", w) and len(parcalar) >= 1 and w == parcalar[-1] and
                                  not re.fullmatch(r"\d+", w) and len(parcalar) >= 2):
            break
    # rakamsız ad yalnızca sürüm sözcüklerinden oluşuyorsa ("pro", "lite") model değildir
    while parcalar and not re.search(r"\d", parcalar[-1]) and parcalar[-1] in KUME_SURUM and \
            not any(re.search(r"\d", p) for p in parcalar):
        parcalar.pop()
    if not parcalar or (not any(re.search(r"\d", p) for p in parcalar) and
                        (parcalar[0] in KUME_SURUM and len(parcalar) == 1 or len(parcalar[0]) < 3)):
        return {"marka": mk, "anahtar": None, "ad": None}
    # "pro 2", "pro2", "2 pro" aynı model: harf ve rakam parçaları sıralanır
    jetonlar = sorted((str(int(t)) if t.isdigit() else t for t in re.findall(r"[a-z]+|\d+", " ".join(parcalar))),
                      key=lambda t: (t.isdigit(), t))
    ad = " ".join(w.upper() if re.search(r"\d", w) and len(w) <= 4 else w.capitalize() for w in gorunen)
    return {"marka": mk, "anahtar": f"{mk} {' '.join(jetonlar)}", "ad": f"{MARKA_ADI.get(mk, mk.capitalize())} {ad}"}


KUME_DUZELT = {"aciton": "action", "actin": "action", "googles": "goggles", "gogles": "goggles", "mavik": "mavic",
               "avatar": "avata"}
MARKA_ADI = {"dji": "DJI", "lg": "LG", "hp": "HP", "msi": "MSI", "rks": "RKS", "jbl": "JBL", "tcl": "TCL"}


def kume_bul(baslik: str) -> Tuple[Optional[str], Optional[str]]:
    b = kume_bilgisi(baslik)
    return b["marka"], b["anahtar"]


@lru_cache(maxsize=20_000)
def marka_sorgusu_mu(sorgu: str) -> Optional[str]:
    """Sorgu yalnızca bir markaysa ('dji', 'xiaomi', 'dyson') o marka; değilse None (K-54)."""
    from .renk import renk_ayir
    ws = [w for w in _kelimeler(renk_ayir(sorgu)[1]) if w not in DOLGU]
    if not ws or len(ws) > 2:
        return None
    mk = marka(" ".join(ws))
    if not mk:
        return None
    yazimlar = set(MARKALAR[mk])
    return mk if all(w in yazimlar for w in ws) else None


def guc_sinifi(metin: str) -> Optional[str]:
    """Motor gücü sınıfı (özellik tabanlı yedek kıyas): '≤250 W', '251–500 W', '501–1000 W', '1000 W üstü'."""
    m = re.search(r"(?<![\d.])(\d{2,4})\s*(w|watt|what|wat)\b", k(metin))
    if not m:
        return None
    w = int(m.group(1))
    if w < 50:
        return None
    if w <= 250:
        return "≤250 W"
    if w <= 500:
        return "251–500 W"
    if w <= 1000:
        return "501–1000 W"
    return "1000 W üstü"


_WATT = re.compile(r"(?<![\d.,])(\d{2,4}|\d\.\d{3})\s*(?:w|watt|what|wat|vat)(?:'?l[iu]k)?(?![a-z0-9])")


def guc_watt(ilan: Dict) -> Optional[int]:
    """İlanda yazan güç (watt). Önce başlık; yoksa açıklamada "motor/güç" sözünün yanındaki sayı, o da yoksa en büyüğü (K-95)."""
    def sayilar(t, desen=_WATT):
        return [(int(m.group(1).replace(".", "")), t[max(0, m.start() - 25):m.end() + 25]) for m in desen.finditer(t)]
    baslik = sayilar(k(ilan.get("baslik") or ""))
    if baslik:
        return max(n for n, _ in baslik)
    ac = sayilar(k(ilan.get("aciklama") or ""))
    yakin = [n for n, cevre in ac if re.search(r"motor|guc", cevre)]
    return max(yakin or [n for n, _ in ac], default=None)


def menzil(metin: str) -> Optional[int]:
    t = k(metin)
    m = re.search(r"menzil\w*\W{0,3}(\d{1,3})\s*km|(\d{1,3})\s*km\W{0,3}(menzil|gidiyor|gider|yol)", t)
    if m:
        return int(m.group(1) or m.group(2))
    return None
