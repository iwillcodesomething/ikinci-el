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
 * İsteğe bağlı "Otomatik gez" (varsayılan kapalı, K-34): yalnızca kullanıcı açınca, sonuç sayfasındaki
 * ilanları ve sonraki sayfayı sırayla açar. Hız kullanıcı seçer (6/4/3 sn, 40/70/120 sayfa; K-35); arka planda
 * kalıcı bildirimle sürer (K-36);
 * doğrulama veya giriş sayfası çıkınca durur. Kullanıcının kendi isteğiyle, kendi oturumunda çalışan bir
 * tarayıcı aracı olduğu için robots.txt kontrolü yapılmaz (Ekrem'in kararı, K-34). Tarayıcı kimliği değiştirilmez,
 * tıklama/kaydırma taklidi, rastgele bekleme veya tespitten kaçma yoktur. Form doldurmaz.
 */
class TarayiciActivity : Activity() {
    companion object {
        const val ADRES = "adres"
        private const val OKUMA_GECIKMESI = 1800L // sayfa çizilsin diye
        // Hız seçenekleri (K-35): bekleme (ms) ve oturum başına sayfa sınırı. Alt sınır 3 sn.
        private val HIZLAR = listOf(
            Triple("Yavaş: 6 sn aralık, 40 sayfa", 6000L, 40),
            Triple("Orta: 4 sn aralık, 70 sayfa", 4000L, 70),
            Triple("Hızlı: 3 sn aralık, 120 sayfa (engel riski daha yüksek)", 3000L, 120),
        )
        private val GIRIS = Regex("login|giris|uye-girisi|signin|oturum-ac", RegexOption.IGNORE_CASE)
    }

    private lateinit var web: WebView
    private lateinit var bekle: ProgressBar
    private lateinit var durum: TextView
    private val zamanlayici = Handler(Looper.getMainLooper())
    private val okuma = Runnable { oku() }
    private lateinit var otoDugme: Button
    private var otomatik = false
    private var otomatikAralik = 6000L
    private var otomatikSinir = 40
    private var gecisBekliyor = false
    private var acilanSayfa = 0
    private val kuyruk = ArrayDeque<String>()
    private val ziyaret = HashSet<String>()

    private fun dp(x: Int) = (x * resources.displayMetrics.density).toInt()

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(durumPaketi: Bundle?) {
        super.onCreate(durumPaketi)
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(v: WebView, istek: WebResourceRequest): Boolean {
                    val sema = istek.url.scheme ?: return true
                    return !(sema == "http" || sema == "https") // başka uygulamaya geçişleri açma
                }

                override fun onPageFinished(v: WebView, adres: String?) {
                    this@TarayiciActivity.title = v.title ?: adres
                    if (otomatik && adres != null && GIRIS.containsMatchIn(adres)) {
                        durdur("Site giriş istedi; otomatik gezme durdu.")
                    }
                    planla()
                }

                override fun doUpdateVisitedHistory(v: WebView, adres: String?, yenileme: Boolean) {
                    planla() // tek sayfalık sitelerde adres değişimi
                }
            }
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true)

        bekle = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true
            visibility = View.GONE
        }
        durum = TextView(this).apply {
            text = "Sonuç veya ilan sayfası açın; sayfa okunacak."
            textSize = 13f
            setPadding(dp(12), dp(6), dp(8), dp(6))
        }
        val alt = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            addView(durum, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            otoDugme = Button(this@TarayiciActivity).apply {
                text = "Otomatik gez"
                isAllCaps = false
                setOnClickListener { if (otomatik) durdur("Otomatik gezme durduruldu.") else otomatikSor() }
            }
            addView(otoDugme)
            addView(Button(this@TarayiciActivity).apply {
                text = "Yeniden oku"
                isAllCaps = false
                setOnClickListener { oku() }
            })
            addView(Button(this@TarayiciActivity).apply {
                text = "Sonuçlar"
                isAllCaps = false
                setOnClickListener { finish() }
            })
        }
        val kok = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(bekle, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            addView(web, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
            addView(alt, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        setContentView(kok)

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
        TaramaServisi.durdurIstegi = null
        zamanlayici.removeCallbacks(okuma)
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
            Motor.calistir(this, "sayfa_oku", html ?: "", adres) { sonuc ->
                bekle.visibility = View.GONE
                val j = try { JSONObject(sonuc) } catch (e: Exception) { JSONObject().put("mesaj", sonuc) }
                durum.text = j.optString("mesaj", j.optString("hata", ""))
                if (otomatik) otomatikDevam(adres, j)
            }
        }
    }

    // ---------------- Otomatik gez (K-34) ----------------

    private fun otomatikSor() {
        var secim = 0
        AlertDialog.Builder(this)
            .setTitle("Otomatik gezme")
            .setSingleChoiceItems(HIZLAR.map { it.first }.toTypedArray(), 0) { _, i -> secim = i }
            .setPositiveButton("Devam") { _, _ -> riskSor(secim) }
            .setNegativeButton("Vazgeç", null)
            .show()
    }

    private fun riskSor(secim: Int) {
        val (ad, aralik, sinir) = HIZLAR[secim]
        val hizli = aralik < 6000L
        AlertDialog.Builder(this)
            .setTitle(if (hizli) "Engel riski artar" else "Otomatik gezme")
            .setMessage("$ad\n\nUygulama bu sitede sonuç sayfasındaki ilanları ve sonraki sayfayı sırayla kendisi açar. " +
                "Uygulamadan çıksanız da bildirimle arka planda sürer; bildirimden durdurabilirsiniz. Doğrulama veya giriş sayfası çıkarsa durur, doğrulamayı siz geçersiniz.\n\n" +
                (if (hizli) "Hızlı gezme sitenin sizi bot sanıp engelleme olasılığını artırır. " else "") +
                "Site otomatik erişimi kural dışı sayabilir ve hesabınızı kısıtlayabilir; bu risk sizdedir. Yine de açılsın mı?")
            .setPositiveButton("Aç") { _, _ ->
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
        otoDugme.text = "Durdur"
        durum.text = "Otomatik gezme açık."
        oku() // bulunduğu sayfadan başla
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
            "dogrulama" -> { durdur("Doğrulama çıktı; otomatik gezme durdu. Geçtikten sonra yeniden açabilirsiniz."); return }
            "liste" -> {
                val d = j.optJSONArray("detaylar")
                if (d != null) for (i in 0 until d.length()) d.optString(i).takeIf { it.isNotBlank() && it !in ziyaret }?.let { kuyruk.addLast(it) }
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
        val h = hedef ?: run { durdur("Gezilecek sayfa kalmadı. ${durum.text}"); return }
        if (GIRIS.containsMatchIn(h)) { durdur("Giriş sayfasına gidilmez; otomatik gezme durdu."); return }
        gecisBekliyor = true
        zamanlayici.postAtTime({
            gecisBekliyor = false
            if (!otomatik) return@postAtTime
            acilanSayfa++
            durum.text = "Otomatik: $acilanSayfa/$otomatikSinir sayfa, sırada ${kuyruk.size}."
            TaramaServisi.guncelle(this, durum.text.toString())
            web.loadUrl(h)
        }, GECIS, android.os.SystemClock.uptimeMillis() + otomatikAralik)
    }
}
