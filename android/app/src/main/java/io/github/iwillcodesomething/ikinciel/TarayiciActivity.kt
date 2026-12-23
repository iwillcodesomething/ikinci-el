package io.github.iwillcodesomething.ikinciel

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.webkit.CookieManager
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import org.json.JSONObject

/**
 * Uygulama içi tarayıcı (K-29, K-34). Kullanıcı siteyi kendisi gezer; doğrulama çıkarsa kendisi geçer.
 * Açılan sayfa yüklenince ekrandaki HTML okunur ve Python motoruna verilir.
 *
 * İsteğe bağlı "Otomatik gez" (varsayılan kapalı, K-34): yalnızca kullanıcı açınca önce sonuç sayfalarını
 * (50'lik, fiyata göre artan), sonra yalnızca en iyi adayların ilan sayfasını açar (K-38 istek bütçesi).
 * Hız kullanıcı seçer (10/6/4 sn; K-35); arka planda kalıcı bildirimle sürer (K-36). Engel işaretinde
 * (doğrulama sayfası, 403/429, çok yavaş yanıt) geri çekilir: durur ve artan bekleme süresi dolmadan yeniden
 * başlamaz; site başına saatlik sayfa bütçesi vardır (K-38 Faz 2);
 * doğrulama veya giriş sayfası çıkınca durur. Kullanıcının kendi isteğiyle, kendi oturumunda çalışan bir
 * tarayıcı aracı olduğu için robots.txt kontrolü yapılmaz (Ekrem'in kararı, K-34). Tarayıcı kimliği değiştirilmez,
 * tıklama/kaydırma taklidi, rastgele bekleme veya tespitten kaçma yoktur. Form doldurmaz.
 */
class TarayiciActivity : Activity() {
    companion object {
        const val ADRES = "adres"
        const val OTOMATIK_SOR = "otomatik_sor"
        const val IZLEME = "izleme"  // izleme hatırlatmasından açıldı (V4): ilk liste sayfası okununca fark çıkar
        const val CANLI = "canli"    // canlı izleme (V23, K-83): sayfa yüklenince aralık ve süre sorulur
        private val CANLI_DAKIKA = listOf(5, 10, 15, 30)
        private val CANLI_SAAT = listOf(1, 2, 4, 6) // Android 15 hedefinde veri eşitleme hizmeti günde en çok 6 saat
        private const val OKUMA_GECIKMESI = 1800L // sayfa çizilsin diye
        // Hız seçenekleri (K-35): bekleme (ms) ve oturum başına sayfa sınırı. Alt sınır 3 sn.
        private val HIZLAR = listOf(
            Triple("Yavaş: 10 sn aralık, 30 sayfa (önerilen)", 10000L, 30),
            Triple("Orta: 6 sn aralık, 50 sayfa", 6000L, 50),
            Triple("Hızlı: 4 sn aralık, 80 sayfa (engel riski daha yüksek)", 4000L, 80),
        )
        private const val SAATLIK_BUTCE = 60          // saatlik sınır açıksa: site başına bir saatte en çok sayfa
        private const val SAATLIK_SINIR_ACIK = "saatlik_sinir_acik" // varsayılan kapalı (K-57)
        private const val YAVAS_YANIT_MS = 8000L       // bundan yavaş yanıt: site yavaşlatıyor, aralık iki katına
        private const val EN_UZUN_ARALIK = 30000L
        private const val ILK_BEKLEME_DK = 30L         // engelden sonra ilk bekleme; her yeni engelde iki katı
        private const val EN_UZUN_BEKLEME_DK = 8 * 60L
        private const val YENIDEN_OKUMA_SAYISI = 6     // sayfa henüz çizilmediyse (yalnızca DOM okunur, istek yok)
        private val GIRIS = Regex("login|giris|uye-girisi|signin|oturum-ac", RegexOption.IGNORE_CASE)
    }

    private lateinit var web: WebView
    private lateinit var bekle: ProgressBar
    private lateinit var durum: TextView
    private val zamanlayici = Handler(Looper.getMainLooper())
    private val okuma = Runnable { oku() }
    private lateinit var otoDugme: Button
    private var otomatik = false
    private var ilkteSor = false
    private var izlemeSorgu: String? = null
    private var otomatikAralik = 6000L
    private var otomatikSinir = 40
    private var gecisBekliyor = false
    private var acilanSayfa = 0
    private val kuyruk = ArrayDeque<String>()
    private val ziyaret = HashSet<String>()
    private var yuklemeBaslangic = 0L
    private var yenidenOkuma = 0
    private var sayfaBaslangic = 0L
    private var sonYuklemeMs = 0L
    private val ayar by lazy { getSharedPreferences("tarama", MODE_PRIVATE) }
    // Canlı izleme (V23, K-83): yalnızca kullanıcı başlatınca; kalıcı bildirimle görünür, süre dolunca durur
    private var canliSorgu: String? = null
    private var canliAdres: String? = null
    private var canli = false
    private var canliSorulacak = false
    private var canliAralikMs = 10 * 60_000L
    private var canliBitis = 0L
    private var canliMod = "onemli"
    private var canliBekliyor = false
    private object CANLI_ZAMAN
    // Ekran kapalıyken işlemci uyursa zamanlayıcı durur ve kontroller saatlerce gecikebilir; oturum süresince
    // yalnızca işlemci uyanık tutulur (ekran değil), süre bitince kilit kendiliğinden bırakılır.
    private var canliKilit: android.os.PowerManager.WakeLock? = null

    private fun dp(x: Int) = (x * resources.displayMetrics.density).toInt()

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(durumPaketi: Bundle?) {
        super.onCreate(durumPaketi)
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            // K-58: sitenin kendi düğmeleri (sahibinden "Filtrele" paneli gibi) tam tarayıcıdaki gibi çalışsın:
            // sayfanın görüntü alanı ayarı uygulanır, JS pencereleri (uyarı/onay) gösterilir, açılır pencere
            // isteği aynı sekmede açılır, konum izni sorusu takılı kalmaz (reddedilir).
            settings.useWideViewPort = true
            settings.loadWithOverviewMode = true
            settings.javaScriptCanOpenWindowsAutomatically = true
            settings.setSupportMultipleWindows(false)
            webChromeClient = object : android.webkit.WebChromeClient() {
                override fun onGeolocationPermissionsShowPrompt(
                    kaynak: String?, geri: android.webkit.GeolocationPermissions.Callback?
                ) {
                    geri?.invoke(kaynak, false, false)
                }
            }
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(v: WebView, istek: WebResourceRequest): Boolean {
                    val sema = istek.url.scheme ?: return true
                    return !(sema == "http" || sema == "https") // başka uygulamaya geçişleri açma
                }

                override fun onReceivedHttpError(v: WebView, istek: WebResourceRequest, yanit: WebResourceResponse) {
                    if ((otomatik || canli) && istek.isForMainFrame && (yanit.statusCode == 429 || yanit.statusCode == 403)) {
                        engelKaydet("Site ${yanit.statusCode} yanıtı verdi (çok fazla istek / erişim engeli).")
                    }
                }

                override fun onPageStarted(v: WebView, adres: String?, simge: android.graphics.Bitmap?) {
                    sayfaBaslangic = android.os.SystemClock.uptimeMillis()
                }

                override fun onPageFinished(v: WebView, adres: String?) {
                    if (canliSorulacak) {
                        canliSorulacak = false
                        canliSor()
                    }
                    if (ilkteSor && !otomatik) {
                        // Sonuç ekranındaki "Adayları aç": sayfa yüklenince otomatik gezme sorulur (K-56)
                        ilkteSor = false
                        otomatikSor()
                    }
                    this@TarayiciActivity.title = v.title ?: adres
                    if (sayfaBaslangic > 0) {
                        sonYuklemeMs = android.os.SystemClock.uptimeMillis() - sayfaBaslangic
                        sayfaBaslangic = 0
                    }
                    yenidenOkuma = 0
                    if (otomatik && yuklemeBaslangic > 0) {
                        val sure = android.os.SystemClock.uptimeMillis() - yuklemeBaslangic
                        yuklemeBaslangic = 0
                        if (sure > YAVAS_YANIT_MS && otomatikAralik < EN_UZUN_ARALIK) {
                            otomatikAralik = minOf(otomatikAralik * 2, EN_UZUN_ARALIK)
                            durum.text = "Site yavaş yanıt verdi (${sure / 1000} sn); aralık ${otomatikAralik / 1000} sn'ye çıkarıldı."
                        }
                    }
                    if (otomatik && adres != null && GIRIS.containsMatchIn(adres)) {
                        durdur("Site giriş istedi; otomatik gezme durdu.")
                    }
                    if (canli && adres != null && GIRIS.containsMatchIn(adres)) {
                        canliDurdur("Site giriş istedi; canlı izleme durdu.")
                    }
                    planla()
                }

                override fun doUpdateVisitedHistory(v: WebView, adres: String?, yenileme: Boolean) {
                    planla() // tek sayfalık sitelerde adres değişimi
                }
            }
        }
        // K-46: elle gezerken listede aşağı kaydırınca (mobil sitede ilanlar kaydırdıkça yüklenir) kaydırma
        // bittikten 1,5 sn sonra ekrandaki sayfa yeniden okunur. Yeni istek atılmaz; kaydırmayı uygulama yapmaz.
        web.setOnScrollChangeListener { _, _, y, _, eskiY ->
            if (!otomatik && y != eskiY) {
                zamanlayici.removeCallbacks(okuma)
                zamanlayici.postDelayed(okuma, 1500L)
            }
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true)

        bekle = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true
            visibility = View.GONE
        }
        durum = TextView(this).apply {
            text = "Filtre seçmeniz gerekmez (arama 50'lik ve ucuzdan pahalıya açılır, aksesuarlar ayıklanır); isterseniz sitenin filtresini de kullanabilirsiniz. Açtığınız sayfalar okunur."
            textSize = 13f
            setPadding(dp(12), dp(6), dp(8), dp(6))
        }
        val dugmeler = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            otoDugme = Button(this@TarayiciActivity).apply {
                text = "Otomatik gez"
                isAllCaps = false
                setOnClickListener {
                    when {
                        canli -> canliDurdur("Canlı izleme durduruldu.")
                        otomatik -> durdur("Otomatik gezme durduruldu.")
                        else -> otomatikSor()
                    }
                }
            }
            val agirlik = { LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f) }
            addView(otoDugme, agirlik())
            addView(Button(this@TarayiciActivity).apply {
                text = "Yeniden oku"
                isAllCaps = false
                setOnClickListener { yenidenOkuma = 0; oku() }
            }, agirlik())
            addView(Button(this@TarayiciActivity).apply {
                text = "Sonuçlar"
                isAllCaps = false
                setOnClickListener { finish() }
            }, agirlik())
        }
        // Durum yazısı kendi satırında: düğmelerin yanında sıkışıp harf harf kırılmasın
        val alt = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(durum, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            addView(dugmeler, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        val kok = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(bekle, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            addView(web, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
            addView(alt, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        setContentView(kok)

        ilkteSor = durumPaketi == null && intent.getBooleanExtra(OTOMATIK_SOR, false)
        izlemeSorgu = if (durumPaketi == null) intent.getStringExtra(IZLEME) else null
        canliSorgu = if (durumPaketi == null) intent.getStringExtra(CANLI) else null
        if (canliSorgu != null) { canliAdres = intent.getStringExtra(ADRES); canliSorulacak = true }
        if (durumPaketi != null) web.restoreState(durumPaketi)
        else web.loadUrl(intent.getStringExtra(ADRES) ?: "https://www.letgo.com/")
    }

    override fun onSaveInstanceState(cikis: Bundle) {
        super.onSaveInstanceState(cikis)
        web.saveState(cikis)
    }

    @Deprecated("Geri tuşu: önce tarayıcı geçmişi")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else @Suppress("DEPRECATION") super.onBackPressed()
    }

    private var onPlanda = true

    override fun onResume() {
        super.onResume()
        onPlanda = true
    }

    override fun onPause() {
        super.onPause()
        onPlanda = false // otomatik gezme arka planda sürer (K-36); bildirimden durdurulabilir
    }

    override fun onDestroy() {
        if (otomatik) durdur("Tarayıcı kapandı; otomatik gezme durdu.")
        if (canli) canliDurdur("Tarayıcı kapandı; canlı izleme durdu.")
        TaramaServisi.durdurIstegi = null
        zamanlayici.removeCallbacks(okuma)
        Yedek.al(this) // elle gezilen sayfalarda okunan açıklamalar da yedeklensin
        web.destroy()
        super.onDestroy()
    }

    private fun planla() {
        zamanlayici.removeCallbacks(okuma)
        zamanlayici.postDelayed(okuma, OKUMA_GECIKMESI)
    }

    private fun oku() {
        val adres = web.url ?: return
        if (!adres.startsWith("http")) return
        bekle.visibility = View.VISIBLE
        web.evaluateJavascript("document.documentElement.outerHTML") { html ->
            Motor.calistir(this, "sayfa_oku", html ?: "", adres, sonYuklemeMs) { sonuc ->
                bekle.visibility = View.GONE
                title = web.title ?: adres // "Bir dakika lütfen" gibi eski başlık kalmasın
                val j = try { JSONObject(sonuc) } catch (e: Exception) { JSONObject().put("mesaj", sonuc) }
                durum.text = j.optString("mesaj", j.optString("hata", ""))
                val tur = j.optString("tur")
                // Sayfa henüz çizilmediyse ya da doğrulama sürüyorsa: istek atmadan, yalnızca ekrandaki sayfayı
                // birkaç saniye sonra yeniden oku (kullanıcı doğrulamayı geçince liste kendiliğinden okunur).
                if (tur == "bos" && yenidenOkuma < YENIDEN_OKUMA_SAYISI) {
                    yenidenOkuma++
                    zamanlayici.postDelayed(okuma, 2500L)
                    return@calistir
                }
                if (tur == "dogrulama" && !otomatik && yenidenOkuma < 120) {
                    yenidenOkuma++
                    zamanlayici.postDelayed(okuma, 3000L)
                }
                if (otomatik) otomatikDevam(adres, j)
                if (canli && canliBekliyor) {
                    if (tur == "dogrulama") { canliBekliyor = false; engelKaydet("Site doğrulama sayfası gösterdi.") }
                    else if (tur == "liste") { canliBekliyor = false; canliKontrol() }
                }
                if (tur == "liste" && izlemeSorgu != null) izlemeBitir(izlemeSorgu!!)
            }
        }
    }

    /** İzleme sayfası okundu: önceki kontrolle fark; daha iyi ilan ya da yeni ilan varsa bildirim (V4, K-64). */
    private fun izlemeBitir(sorgu: String) {
        izlemeSorgu = null
        Motor.calistir(this, "izleme_tamamlandi", sorgu) { sonuc ->
            val j = try { JSONObject(sonuc) } catch (e: Exception) { return@calistir }
            if (j.has("hata")) return@calistir
            Izleme.kontrolEdildi(this, sorgu)
            Motor.calistir(this, "sonuc", sorgu) { IkinciElWidget.guncelle(this) } // widget.json yenilensin
            val metin = j.optString("metin")
            durum.text = metin
            if (j.optBoolean("daha_iyi") || j.optInt("yeni_sayisi") > 0 || j.optInt("ucuzlayan_sayisi") > 0 ||
                j.optInt("hedef_yeni") > 0) {
                TaramaServisi.sonucBildir(this, "“$sorgu” izleme sonucu", metin, AnaActivity::class.java)
            }
            AlertDialog.Builder(this).setTitle("“$sorgu” izleme").setMessage(metin).setPositiveButton("Tamam", null).show()
        }
    }

    // ---------------- Otomatik gez (K-34) ----------------

    private fun host(): String = android.net.Uri.parse(web.url ?: "").host ?: ""

    /** Engel kaydı: otomatik gezme durur; site için artan bekleme süresi başlar (30 dk, 60, 120 … en çok 8 saat). */
    private fun engelKaydet(neden: String) {
        val h = host()
        val sayi = ayar.getInt("engel_sayi_$h", 0) + 1
        val dk = minOf(ILK_BEKLEME_DK shl (sayi - 1).coerceAtMost(5), EN_UZUN_BEKLEME_DK)
        Motor.calistir(this, "olay_kaydet", "engel", "$neden Bekleme $dk dk.", web.url ?: "") { }
        ayar.edit().putInt("engel_sayi_$h", sayi)
            .putLong("engel_bitis_$h", System.currentTimeMillis() + dk * 60_000L).apply()
        if (canli) canliDurdur("Doğrulama/engel çıktı: $neden Canlı izleme durdu; bu sitede $dk dk sonra yeniden açılabilir.")
        if (otomatik) durdur("Doğrulama/engel çıktı: $neden Otomatik gezme durdu; bu sitede $dk dk sonra yeniden açılabilir. Sayfaları elle gezerseniz okunmaya devam eder.")
    }

    private fun kalanBekleme(): Long {
        val bitis = ayar.getLong("engel_bitis_${host()}", 0L)
        return ((bitis - System.currentTimeMillis()) / 60_000L).coerceAtLeast(0L)
    }

    /** Son bir saatte bu sitede otomatik açılan sayfa zamanları. */
    private fun saatlikZamanlar(): MutableList<Long> {
        val simdi = System.currentTimeMillis()
        return (ayar.getString("butce_${host()}", "") ?: "").split(',').mapNotNull { it.toLongOrNull() }
            .filter { simdi - it < 3_600_000L }.toMutableList()
    }

    private fun butceyeYaz() {
        val z = saatlikZamanlar().apply { add(System.currentTimeMillis()) }
        ayar.edit().putString("butce_${host()}", z.joinToString(",")).apply()
    }

    private fun otomatikSor() {
        if (canli) { durum.text = "Canlı izleme sürüyor; otomatik gezme için önce canlı izlemeyi durdurun."; return }
        val kalan = kalanBekleme()
        if (kalan > 0) {
            AlertDialog.Builder(this)
                .setTitle("Site yavaşlattı")
                .setMessage("Bu site son otomatik gezmede doğrulama/engel gösterdi. Engeli büyütmemek için otomatik gezme $kalan dk sonra yeniden açılabilir.\n\nBu sürede sayfaları elle gezebilirsiniz; açtığınız her sayfa okunur.")
                .setPositiveButton("Tamam", null)
                .show()
            return
        }
        // Son seçilen hız hatırlanır; Ayarlar sayfasından da değiştirilebilir (V9, K-69)
        var secim = ayar.getInt("hiz", 0).coerceIn(0, HIZLAR.size - 1)
        AlertDialog.Builder(this)
            .setTitle("Otomatik gezme")
            .setSingleChoiceItems(HIZLAR.map { it.first }.toTypedArray(), secim) { _, i -> secim = i }
            .setPositiveButton("Devam") { _, _ -> ayar.edit().putInt("hiz", secim).apply(); riskSor(secim) }
            .setNegativeButton("Vazgeç", null)
            .show()
    }

    private fun riskSor(secim: Int) {
        val (ad, aralik, sinir) = HIZLAR[secim]
        val hizli = aralik < 6000L
        // Saatlik sınır isteğe bağlı, varsayılan kapalı (K-57). Doğrulama/403/429'da geri çekilme her zaman açık.
        val saatlik = android.widget.CheckBox(this).apply {
            text = "Saatlik sınır: site başına saatte en çok $SAATLIK_BUTCE sayfa. Açmak engel riskini azaltır."
            isChecked = ayar.getBoolean(SAATLIK_SINIR_ACIK, false)
            setPadding(dp(4), dp(8), dp(4), dp(8))
        }
        val kutu = LinearLayout(this).apply { setPadding(dp(20), 0, dp(20), 0); addView(saatlik) }
        AlertDialog.Builder(this)
            .setTitle(if (hizli) "Engel riski artar" else "Otomatik gezme")
            .setView(kutu)
            .setMessage("$ad\n\nUygulama önce sonuç sayfalarını (50'lik, fiyata göre artan) açar, sonra yalnızca en iyi adayların ilan sayfasını okur. Site yavaşlatırsa ya da doğrulama gösterirse durur ve bir süre yeniden başlamaz. " +
                "Uygulamadan çıksanız da bildirimle arka planda sürer; bildirimden durdurabilirsiniz. Doğrulama veya giriş sayfası çıkarsa durur, doğrulamayı siz geçersiniz.\n\n" +
                (if (hizli) "Hızlı gezme sitenin sizi bot sanıp engelleme olasılığını artırır. " else "") +
                "Site otomatik erişimi kural dışı sayabilir ve hesabınızı kısıtlayabilir; bu risk sizdedir. Yine de açılsın mı?")
            .setPositiveButton("Aç") { _, _ ->
                ayar.edit().putBoolean(SAATLIK_SINIR_ACIK, saatlik.isChecked).apply()
                otomatikAralik = aralik
                otomatikSinir = sinir
                otomatikBaslat()
            }
            .setNegativeButton("Vazgeç", null)
            .show()
    }

    private fun otomatikBaslat() {
        if (web.url == null) return
        otomatik = true
        if (android.os.Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 7)
        }
        TaramaServisi.durdurIstegi = { runOnUiThread { durdur("Bildirimden durduruldu.") } }
        TaramaServisi.baslat(this, "Başlıyor…")
        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        acilanSayfa = 0
        kuyruk.clear()
        ziyaret.clear() // yeni otomatik tarama: önceki oturumda açılan sayfalar yeniden açılabilir (fiyatlar değişmiş olabilir)
        otoDugme.text = "Durdur"
        durum.text = "Otomatik gezme açık."
        // Arama sonucunun ilk sayfasından başlanıyorsa yeni tarama: önceki taramanın sayfa kümeleri sıfırlanır
        Motor.calistir(this, "yeni_tarama", web.url ?: "") { oku() } // bulunduğu sayfadan başla
    }

    private fun durdur(mesaj: String) {
        if (otomatik) {
            TaramaServisi.bitir(this)
            if (!onPlanda) {
                val dogrulama = mesaj.startsWith("Doğrulama") || mesaj.contains("giriş")
                TaramaServisi.sonucBildir(
                    this,
                    if (dogrulama) "Tarama durdu: doğrulama gerekiyor" else "En iyi teklif hazır",
                    if (dogrulama) "$mesaj Dokunup doğrulamayı geçin, sonra Otomatik gez'i yeniden açın."
                    else "$mesaj $acilanSayfa sayfa tarandı.",
                    if (dogrulama) TarayiciActivity::class.java else AnaActivity::class.java
                )
            }
        }
        window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val calisiyordu = otomatik
        if (calisiyordu) Yedek.al(this) // okunan açıklamalar kaldır-kur sonrası da geri yüklenebilsin
        otomatik = false
        gecisBekliyor = false
        kuyruk.clear()
        zamanlayici.removeCallbacksAndMessages(GECIS)
        if (::otoDugme.isInitialized) otoDugme.text = "Otomatik gez"
        durum.text = mesaj
        if (calisiyordu && acilanSayfa > 0 && !isFinishing && onPlanda) {
            AlertDialog.Builder(this)
                .setTitle("Tarama durdu")
                .setMessage("$mesaj\n\n$acilanSayfa sayfa açıldı. En iyi teklif sonuç ekranında hazır.")
                .setPositiveButton("Sonuçlara git") { _, _ -> finish() }
                .setNegativeButton("Burada kal", null)
                .show()
        }
    }

    private object GECIS

    private fun otomatikDevam(adres: String, j: JSONObject) {
        ziyaret.add(adres)
        when (j.optString("tur")) {
            "dogrulama" -> { engelKaydet("Site doğrulama sayfası gösterdi."); return }
            "liste", "ilan" -> {
                // Detay okununca öneri değişebilir: motor yeni olası birincileri de sıraya ekler (K-41)
                val d = j.optJSONArray("detaylar")
                if (d != null) for (i in 0 until d.length()) d.optString(i).takeIf { it.isNotBlank() && it !in ziyaret && it !in kuyruk }?.let { kuyruk.addLast(it) }
                j.optString("sonraki_sayfa").takeIf { it.isNotBlank() && it != "null" && it !in ziyaret }?.let { kuyruk.addLast(it) }
            }
        }
        siradaki()
    }

    private fun siradaki() {
        if (!otomatik || gecisBekliyor) return
        if (acilanSayfa >= otomatikSinir) { durdur("Oturum sınırı doldu ($otomatikSinir sayfa)."); return }
        var hedef: String? = null
        while (kuyruk.isNotEmpty()) {
            val x = kuyruk.removeFirst()
            if (x !in ziyaret) { hedef = x; break }
        }
        val h = hedef ?: run {
            ayar.edit().putInt("engel_sayi_${host()}", 0).apply() // engelsiz biten tarama: bekleme sayacı sıfırlanır
            durdur("Tarama bitti. ${durum.text}"); return
        }
        val zamanlar = saatlikZamanlar()
        if (ayar.getBoolean(SAATLIK_SINIR_ACIK, false) && zamanlar.size >= SAATLIK_BUTCE) {
            // Saatlik bütçe doldu: istek atmadan bekler, süre dolunca kaldığı yerden devam eder
            kuyruk.addFirst(h)
            val bekleMs = 3_600_000L - (System.currentTimeMillis() - zamanlar.min()) + 1000L
            durum.text = "Saatlik sınır ($SAATLIK_BUTCE sayfa) doldu; ${bekleMs / 60_000L + 1} dk sonra kaldığı yerden devam edecek."
            TaramaServisi.guncelle(this, durum.text.toString())
            gecisBekliyor = true
            zamanlayici.postAtTime({ gecisBekliyor = false; siradaki() }, GECIS, android.os.SystemClock.uptimeMillis() + bekleMs)
            return
        }
        if (GIRIS.containsMatchIn(h)) { durdur("Giriş sayfasına gidilmez; otomatik gezme durdu."); return }
        gecisBekliyor = true
        zamanlayici.postAtTime({
            gecisBekliyor = false
            if (!otomatik) return@postAtTime
            acilanSayfa++
            durum.text = "Otomatik: $acilanSayfa/$otomatikSinir sayfa, sırada ${kuyruk.size}."
            TaramaServisi.guncelle(this, durum.text.toString())
            butceyeYaz()
            yuklemeBaslangic = android.os.SystemClock.uptimeMillis()
            web.loadUrl(h)
        }, GECIS, android.os.SystemClock.uptimeMillis() + otomatikAralik)
    }

    // ---------------- Canlı izleme (V23, K-83) ----------------
    // Kullanıcı sonuç ekranında "Canlı izle"ye basınca bu ekran en yeni ilanlar sayfasıyla açılır. Seçilen aralıkla
    // (en az 5 dk) yalnızca o sayfa yeniden yüklenir ve okunur; seçilen süre dolunca, doğrulama/engel/giriş çıkınca
    // ya da kullanıcı durdurunca biter. Arka planda kalırsa kalıcı bildirimde görünür ve oradan durdurulur.
    // Geri çekilme (K-38) ve isteğe bağlı saatlik sınır (K-57) otomatik gezmeyle aynıdır; gizli tarama yapılmaz.

    private fun canliSor() {
        val sorgu = canliSorgu ?: return
        val kalan = kalanBekleme()
        if (kalan > 0) {
            AlertDialog.Builder(this).setTitle("Site yavaşlattı")
                .setMessage("Bu site son otomatik okumada doğrulama/engel gösterdi. Canlı izleme $kalan dk sonra başlatılabilir.")
                .setPositiveButton("Tamam", null).show()
            return
        }
        var dk = ayar.getInt("canli_dk", 1).coerceIn(0, CANLI_DAKIKA.size - 1)
        var sa = ayar.getInt("canli_saat", 1).coerceIn(0, CANLI_SAAT.size - 1)
        var hepsi = ayar.getBoolean("canli_hepsi", false)
        val kutu = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(8), dp(20), 0)
            fun baslik(t: String) = TextView(this@TarayiciActivity).apply { text = t; textSize = 14f; setPadding(0, dp(8), 0, dp(4)) }
            fun secici(ad: List<String>, sec: Int, f: (Int) -> Unit) = android.widget.Spinner(this@TarayiciActivity).apply {
                adapter = android.widget.ArrayAdapter(this@TarayiciActivity, android.R.layout.simple_spinner_dropdown_item, ad)
                setSelection(sec)
                onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
                    override fun onItemSelected(p: android.widget.AdapterView<*>?, v: View?, i: Int, id: Long) = f(i)
                    override fun onNothingSelected(p: android.widget.AdapterView<*>?) {}
                }
            }
            addView(baslik("Kontrol aralığı"))
            addView(secici(CANLI_DAKIKA.map { "$it dakikada bir" }, dk) { dk = it })
            addView(baslik("Ne kadar sürsün"))
            addView(secici(CANLI_SAAT.map { "$it saat" }, sa) { sa = it })
            addView(android.widget.CheckBox(this@TarayiciActivity).apply {
                text = "Her yeni ilanda bildir (kapalıyken yalnızca medyanın altındaki yeni ilan, hedef fiyat ve daha iyi öneri)"
                isChecked = hepsi
                setPadding(0, dp(8), 0, dp(8))
                setOnCheckedChangeListener { _, b -> hepsi = b }
            })
        }
        AlertDialog.Builder(this)
            .setTitle("“$sorgu” canlı izleme")
            .setView(kutu)
            .setMessage("Bu sayfa (en yeni ilanlar) seçtiğiniz aralıkla yeniden açılır ve okunur; yeni ya da ucuzlayan ilan çıkınca bildirim gelir. " +
                "Uygulamadan çıksanız da kalıcı bildirimle sürer, oradan durdurabilirsiniz; süre dolunca kendiliğinden durur. " +
                "Doğrulama, engel ya da giriş sayfası çıkarsa durur. Site otomatik erişimi kural dışı sayabilir; bu risk sizdedir.")
            .setPositiveButton("Başlat") { _, _ ->
                ayar.edit().putInt("canli_dk", dk).putInt("canli_saat", sa).putBoolean("canli_hepsi", hepsi).apply()
                canliBaslat(CANLI_DAKIKA[dk], CANLI_SAAT[sa], hepsi)
            }
            .setNegativeButton("Vazgeç", null)
            .show()
    }

    private fun saatYazisi(ms: Long): String =
        java.text.SimpleDateFormat("HH:mm", java.util.Locale("tr")).format(java.util.Date(ms))

    private fun canliBaslat(dakika: Int, saat: Int, hepsi: Boolean) {
        val sorgu = canliSorgu ?: return
        if (otomatik) durdur("Canlı izleme başladı; otomatik gezme durdu.")
        canli = true
        canliMod = if (hepsi) "hepsi" else "onemli"
        canliAralikMs = dakika * 60_000L
        canliBitis = System.currentTimeMillis() + saat * 3_600_000L
        if (android.os.Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 7)
        }
        TaramaServisi.durdurIstegi = { runOnUiThread { canliDurdur("Bildirimden durduruldu.") } }
        canliKilit = getSystemService(android.os.PowerManager::class.java)
            .newWakeLock(android.os.PowerManager.PARTIAL_WAKE_LOCK, "ikinciel:canli")
            .apply { setReferenceCounted(false); acquire(canliBitis - System.currentTimeMillis() + 60_000L) }
        otoDugme.text = "Canlı izlemeyi durdur"
        val metin = "Canlı izleme: “$sorgu”, $dakika dk'da bir, ${saatYazisi(canliBitis)}'e kadar."
        durum.text = metin
        TaramaServisi.baslat(this, metin)
        // İlk okuma başlangıç durumudur (bildirim çıkmaz); ekrandaki sayfa okunur, yeni istek atılmaz
        Motor.calistir(this, "canli_basla", sorgu) { canliBekliyor = true; oku() }
    }

    private fun canliKontrol() {
        val sorgu = canliSorgu ?: return
        Motor.calistir(this, "canli_kontrol", sorgu, canliMod) { sonuc ->
            if (!canli) return@calistir
            val j = try { JSONObject(sonuc) } catch (e: Exception) { JSONObject() }
            val simdi = System.currentTimeMillis()
            val ozet = if (j.optBoolean("ilk")) "Başlangıç alındı" else j.optString("metin", "")
            if (j.optBoolean("bildir")) {
                TaramaServisi.sonucBildir(this, "“$sorgu” canlı izleme", j.optString("bildirim"), AnaActivity::class.java)
                Motor.calistir(this, "sonuc", sorgu) { IkinciElWidget.guncelle(this) }
            }
            if (simdi + canliAralikMs > canliBitis) {
                canliDurdur("Canlı izleme süresi doldu. Son kontrol ${saatYazisi(simdi)}: $ozet")
                return@calistir
            }
            val sonraki = simdi + canliAralikMs
            val metin = "Canlı: son kontrol ${saatYazisi(simdi)} ($ozet). Sonraki ${saatYazisi(sonraki)}, bitiş ${saatYazisi(canliBitis)}."
            durum.text = metin
            TaramaServisi.guncelle(this, metin)
            zamanlayici.postAtTime({ canliYenile() }, CANLI_ZAMAN, android.os.SystemClock.uptimeMillis() + canliAralikMs)
        }
    }

    private fun canliYenile() {
        if (!canli) return
        val adres = canliAdres ?: web.url ?: return
        if (kalanBekleme() > 0) { canliDurdur("Site için bekleme süresi sürüyor; canlı izleme durdu."); return }
        val zamanlar = saatlikZamanlar()
        if (ayar.getBoolean(SAATLIK_SINIR_ACIK, false) && zamanlar.size >= SAATLIK_BUTCE) {
            // Saatlik sınır doldu: bu tur atlanır, bir sonraki aralıkta yeniden denenir
            durum.text = "Saatlik sınır ($SAATLIK_BUTCE sayfa) dolu; bu kontrol atlandı."
            zamanlayici.postAtTime({ canliYenile() }, CANLI_ZAMAN, android.os.SystemClock.uptimeMillis() + canliAralikMs)
            return
        }
        butceyeYaz()
        canliBekliyor = true
        web.loadUrl(adres)
    }

    private fun canliDurdur(mesaj: String) {
        if (!canli) return
        canli = false
        canliBekliyor = false
        zamanlayici.removeCallbacksAndMessages(CANLI_ZAMAN)
        canliKilit?.let { if (it.isHeld) it.release() }
        canliKilit = null
        TaramaServisi.bitir(this)
        if (!onPlanda) TaramaServisi.sonucBildir(this, "Canlı izleme durdu", mesaj,
            if (mesaj.startsWith("Doğrulama")) TarayiciActivity::class.java else AnaActivity::class.java)
        Yedek.al(this)
        if (::otoDugme.isInitialized) otoDugme.text = "Otomatik gez"
        durum.text = mesaj
    }
}
