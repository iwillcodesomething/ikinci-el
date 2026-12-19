package io.github.iwillcodesomething.ikinciel

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject

/**
 * Ana ekran: yerel HTML arayüz (assets/arayuz). Arayüz yalnızca bu yerel sayfada çalışır;
 * dış sitelere köprü verilmez. Dış bağlantılar uygulama içi tarayıcıda açılır.
 */
class AnaActivity : Activity() {
    private lateinit var web: WebView
    private var hazir = false
    private var bekleyenPaylasim: String? = null

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(durum: Bundle?) {
        super.onCreate(durum)
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            addJavascriptInterface(Kopru(this@AnaActivity), "Motor")
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(v: WebView, istek: WebResourceRequest): Boolean {
                    val adres = istek.url.toString()
                    if (adres.startsWith("file:///android_asset/")) return false
                    gez(adres)
                    return true
                }

                override fun onPageFinished(v: WebView, adres: String?) {
                    hazir = true
                    bekleyenPaylasim?.let { paylasimGonder(it) }
                    bekleyenPaylasim = null
                }
            }
        }
        setContentView(web)
        web.loadUrl("file:///android_asset/arayuz/index.html")
        paylasimiAl(intent)
    }

    override fun onNewIntent(yeni: Intent) {
        super.onNewIntent(yeni)
        setIntent(yeni)
        paylasimiAl(yeni)
    }

    override fun onResume() {
        super.onResume()
        if (hazir) web.evaluateJavascript("window.yenile && window.yenile()", null)
    }

    @Deprecated("Geri tuşu")
    override fun onBackPressed() {
        @Suppress("DEPRECATION") super.onBackPressed()
    }

    fun cevapla(id: String, json: String) {
        runOnUiThread {
            web.evaluateJavascript("window.cevap(${JSONObject.quote(id)}, ${JSONObject.quote(json)})", null)
        }
    }

    fun gez(adres: String) {
        val u = Uri.parse(adres)
        if (u.scheme != "http" && u.scheme != "https") return
        startActivity(Intent(this, TarayiciActivity::class.java).putExtra(TarayiciActivity.ADRES, adres))
    }

    private fun paylasimGonder(metin: String) {
        web.evaluateJavascript("window.paylasim(${JSONObject.quote(metin)})", null)
    }

    private fun paylasimiAl(i: Intent?) {
        if (i?.action != Intent.ACTION_SEND || i.type?.startsWith("text/") != true) return
        val metin = listOfNotNull(
            i.getStringExtra(Intent.EXTRA_SUBJECT),
            i.getStringExtra(Intent.EXTRA_TEXT)
        ).distinct().joinToString("\n").trim()
        if (metin.isEmpty()) return
        if (hazir) paylasimGonder(metin) else bekleyenPaylasim = metin
    }

    /** Arayüzden çağrılabilen işlevler; yalnızca bu listedekiler. */
    class Kopru(private val act: AnaActivity) {
        private val izinli = setOf("ara", "sonuc", "son_aramalar", "paylasim_isle", "kayitlari_sil")

        @JavascriptInterface
        fun cagir(id: String, islev: String, argJson: String) {
            if (islev !in izinli) {
                act.cevapla(id, JSONObject().put("hata", "İzin verilmeyen işlev").toString())
                return
            }
            val dizi = JSONArray(argJson)
            val arg = Array<Any?>(dizi.length()) { dizi.opt(it)?.toString() }
            Motor.calistir(act, islev, *arg) { act.cevapla(id, it) }
        }

        @JavascriptInterface
        fun ac(adres: String) {
            act.runOnUiThread { act.gez(adres) }
        }
    }
}
