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
import java.io.File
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

    /** Python'un yazdığı JSON + CSV dosyalarını paylaş menüsüyle gönderir. */
    fun disaAktar(sorgu: String) {
        Motor.calistir(this, "disa_aktar", sorgu) { sonuc ->
            val j = JSONObject(sonuc)
            if (j.has("hata")) {
                web.evaluateJavascript("window.bilgi(${JSONObject.quote(j.getString("hata"))})", null)
                return@calistir
            }
            val dosyalar = j.getJSONArray("dosyalar")
            val uriler = ArrayList<Uri>()
            for (i in 0 until dosyalar.length()) uriler.add(DosyaSaglayici.uri(packageName, File(dosyalar.getString(i))))
            val gonder = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
                type = "*/*"
                putParcelableArrayListExtra(Intent.EXTRA_STREAM, uriler)
                putExtra(Intent.EXTRA_SUBJECT, "İkinci El sonuçları: $sorgu")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            startActivity(Intent.createChooser(gonder, "Sonucu dışa aktar"))
        }
    }

    /** Daha önce dışa aktarılan JSON'u seçtirip içe aktarır (kaldır-kur sonrası yedekten dönüş). */
    fun iceAktarBaslat() {
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("application/json", "text/plain", "application/octet-stream"))
        }, ICE_AKTAR)
    }

    @Deprecated("Basit dosya seçimi")
    override fun onActivityResult(istek: Int, sonucKodu: Int, veri: Intent?) {
        @Suppress("DEPRECATION") super.onActivityResult(istek, sonucKodu, veri)
        if (istek != ICE_AKTAR || sonucKodu != RESULT_OK) return
        val uri = veri?.data ?: return
        val metin = try {
            contentResolver.openInputStream(uri)?.use { it.readBytes().toString(Charsets.UTF_8) } ?: ""
        } catch (e: Exception) {
            ""
        }
        Motor.calistir(this, "ice_aktar", metin) { sonuc ->
            val j = JSONObject(sonuc)
            web.evaluateJavascript("window.bilgi(${JSONObject.quote(j.optString("mesaj", j.optString("hata")))}); window.yenile && window.yenile()", null)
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

    companion object {
        private const val ICE_AKTAR = 42
    }

    /** Arayüzden çağrılabilen işlevler; yalnızca bu listedekiler. */
    class Kopru(private val act: AnaActivity) {
        private val izinli = setOf("ara", "sonuc", "son_aramalar", "paylasim_isle", "kayitlari_sil", "ayar_oku", "ayar_kaydet")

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
        fun disaAktar(sorgu: String) {
            act.runOnUiThread { act.disaAktar(sorgu) }
        }

        @JavascriptInterface
        fun iceAktar() {
            act.runOnUiThread { act.iceAktarBaslat() }
        }

        @JavascriptInterface
        fun ac(adres: String) {
            act.runOnUiThread { act.gez(adres) }
        }
    }
}
