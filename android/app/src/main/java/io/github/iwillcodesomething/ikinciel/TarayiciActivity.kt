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
 * ilanları ve sonraki sayfayı sırayla açar. Sayfa başına en az 6 sn bekler, oturumda en çok 40 sayfa,
 * robots.txt'e uyar; doğrulama veya giriş sayfası çıkınca durur. Tarayıcı kimliği değiştirilmez,
 * tıklama/kaydırma taklidi, rastgele bekleme veya tespitten kaçma yoktur. Form doldurmaz.
 */
class TarayiciActivity : Activity() {
    companion object {
        const val ADRES = "adres"
        private const val OKUMA_GECIKMESI = 1800L // sayfa çizilsin diye
        private const val OTOMATIK_ARALIK = 6000L // sayfalar arası sabit bekleme
        private const val OTOMATIK_SINIR = 40 // oturum başına en çok sayfa
        private val GIRIS = Regex("login|giris|uye-girisi|signin|oturum-ac", RegexOption.IGNORE_CASE)
    }

    private lateinit var web: WebView
    private lateinit var bekle: ProgressBar
    private lateinit var durum: TextView
    private val zamanlayici = Handler(Looper.getMainLooper())
    private val okuma = Runnable { oku() }
    private lateinit var otoDugme: Button
    private var otomatik = false
    private var uyariGosterildi = false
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

    override fun onPause() {
        super.onPause()
        if (otomatik) durdur("Otomatik gezme durduruldu (uygulamadan çıkıldı).")
    }

    override fun onDestroy() {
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
        if (uyariGosterildi) { otomatikBaslat(); return }
        AlertDialog.Builder(this)
            .setTitle("Otomatik gezme")
            .setMessage("Açarsanız uygulama bu sitede sonuç sayfasındaki ilanları ve sonraki sayfayı sırayla kendisi açar.\n\n" +
                "• Sayfa başına en az 6 saniye bekler, en çok 40 sayfa açar.\n" +
                "• Sitenin robots.txt kuralına uyar.\n" +
                "• Doğrulama veya giriş sayfası çıkarsa durur; doğrulamayı siz geçersiniz.\n" +
                "• Tarayıcı kimliği değiştirilmez, bot sanılmamak için hiçbir önlem alınmaz.\n\n" +
                "Site otomatik erişimi kural dışı sayabilir ve hesabınızı kısıtlayabilir; bu risk sizdedir.")
            .setPositiveButton("Aç") { _, _ -> uyariGosterildi = true; otomatikBaslat() }
            .setNegativeButton("Vazgeç", null)
            .show()
    }

    private fun otomatikBaslat() {
        val adres = web.url ?: return
        Motor.calistir(this, "otomatik_izin", adres) { sonuc ->
            val j = try { JSONObject(sonuc) } catch (e: Exception) { JSONObject() }
            if (!j.optBoolean("izin", false)) {
                durum.text = j.optString("neden", j.optString("hata", "Otomatik gezmeye izin yok."))
                return@calistir
            }
            otomatik = true
            acilanSayfa = 0
            kuyruk.clear()
            otoDugme.text = "Durdur"
            durum.text = "Otomatik gezme açık."
            oku() // bulunduğu sayfadan başla
        }
    }

    private fun durdur(mesaj: String) {
        otomatik = false
        gecisBekliyor = false
        kuyruk.clear()
        zamanlayici.removeCallbacksAndMessages(GECIS)
        if (::otoDugme.isInitialized) otoDugme.text = "Otomatik gez"
        durum.text = mesaj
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
        if (acilanSayfa >= OTOMATIK_SINIR) { durdur("Oturum sınırı doldu ($OTOMATIK_SINIR sayfa)."); return }
        var hedef: String? = null
        while (kuyruk.isNotEmpty()) {
            val x = kuyruk.removeFirst()
            if (x !in ziyaret) { hedef = x; break }
        }
        val h = hedef ?: run { durdur("Gezilecek sayfa kalmadı. ${durum.text}"); return }
        if (GIRIS.containsMatchIn(h)) { durdur("Giriş sayfasına gidilmez; otomatik gezme durdu."); return }
        gecisBekliyor = true
        Motor.calistir(this, "otomatik_izin", h) { sonuc ->
            val j = try { JSONObject(sonuc) } catch (e: Exception) { JSONObject() }
            if (!otomatik) return@calistir
            if (!j.optBoolean("izin", false)) {
                gecisBekliyor = false
                ziyaret.add(h)
                siradaki() // bu adres yasak; sıradakine geç
                return@calistir
            }
            zamanlayici.postAtTime({
                gecisBekliyor = false
                if (!otomatik) return@postAtTime
                acilanSayfa++
                durum.text = "Otomatik: $acilanSayfa/$OTOMATIK_SINIR sayfa, sırada ${kuyruk.size}."
                web.loadUrl(h)
            }, GECIS, android.os.SystemClock.uptimeMillis() + OTOMATIK_ARALIK)
        }
    }
}
