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
        Izleme.planla(this) // izleme hatırlatmaları (V4): güncelleme ya da yeniden başlatma sonrası da kurulu kalsın
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            // Sistem yazı boyutu ayarına uyum (V17): WebView kendiliğinden izlemez
            settings.textZoom = (resources.configuration.fontScale * 100).toInt().coerceIn(85, 200)
            // confirm()/alert() WebChromeClient olmadan gösterilmez, confirm hep "hayır" döner (K-60)
            webChromeClient = android.webkit.WebChromeClient()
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
                    widgettenAc(intent)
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
        if (hazir) widgettenAc(yeni)
    }

    /** Widget'a dokunuldu: o aramanın sonucu ağa gitmeden açılır (V8). */
    private fun widgettenAc(i: Intent?) {
        val q = i?.getStringExtra(IkinciElWidget.EK_SORGU) ?: return
        i.removeExtra(IkinciElWidget.EK_SORGU)
        web.evaluateJavascript("window.modelSec && modelSec(${JSONObject.quote(q)})", null)
    }

    override fun onStop() {
        super.onStop()
        IkinciElWidget.guncelle(this) // sonuç ekranında değişen öneri ana ekrana yansısın
    }

    override fun onConfigurationChanged(yeni: android.content.res.Configuration) {
        super.onConfigurationChanged(yeni)
        // Döndürme ve tablet pencere boyutu değişiminde sayfa yeniden yüklenmez; yazı ölçeği değiştiyse uygulanır
        web.settings.textZoom = (yeni.fontScale * 100).toInt().coerceIn(85, 200)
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

    private var bekleyenDosyalar: List<File> = emptyList()

    /**
     * Dışa aktarım (K-51): Python JSON + CSV dosyalarını yazar, sonra "hangi klasöre?" diye Android'in klasör
     * seçicisi açılır (paylaş menüsü değil). Son seçilen klasör hatırlanır ve seçici orada açılır.
     */
    fun disaAktar(sorgu: String) {
        Motor.calistir(this, "disa_aktar", sorgu) { klasoreSor(it) }
    }

    /**
     * Teşhis dosyası (V11, K-71): sürüm, cihaz, ayarlar, sayılar, hatalar; ilan metni ve satıcı bilgisi yok.
     * Cihaz bilgisi buradan verilir (Python Android'i göremez), dosya dışa aktarım gibi seçilen klasöre yazılır.
     */
    fun teshisOlustur() {
        val t = getSharedPreferences("tarama", MODE_PRIVATE)
        val m = resources.displayMetrics
        val webview = try {
            if (android.os.Build.VERSION.SDK_INT >= 26) WebView.getCurrentWebViewPackage()?.versionName else null
        } catch (e: Exception) { null }
        val surum = try { packageManager.getPackageInfo(packageName, 0).versionName } catch (e: Exception) { null }
        val bildirim = android.os.Build.VERSION.SDK_INT < 33 ||
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) == android.content.pm.PackageManager.PERMISSION_GRANTED
        val cihaz = JSONObject()
            .put("uretici", android.os.Build.MANUFACTURER).put("model", android.os.Build.MODEL)
            .put("android", android.os.Build.VERSION.RELEASE).put("sdk", android.os.Build.VERSION.SDK_INT)
            .put("webview", webview).put("apk_surumu", surum)
            .put("ekran_dp", "${(m.widthPixels / m.density).toInt()}x${(m.heightPixels / m.density).toInt()}")
            .put("yazi_olcegi", resources.configuration.fontScale.toDouble())
            .put("tercih", JSONObject().put("hiz", t.getInt("hiz", 0))
                .put("saatlik_sinir", t.getBoolean("saatlik_sinir_acik", false)).put("bildirim_izni", bildirim))
        Motor.calistir(this, "teshis_dosyasi", cihaz.toString()) { klasoreSor(it) }
    }

    private fun klasoreSor(sonuc: String) {
        val j = JSONObject(sonuc)
        if (j.has("hata")) {
            web.evaluateJavascript("window.bilgi(${JSONObject.quote(j.getString("hata"))})", null)
            return
        }
        val dosyalar = j.getJSONArray("dosyalar")
        bekleyenDosyalar = (0 until dosyalar.length()).map { File(dosyalar.getString(it)) }
        val secici = Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).apply {
            addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
            sonKlasor()?.let { putExtra(android.provider.DocumentsContract.EXTRA_INITIAL_URI, it) }
        }
        try {
            startActivityForResult(secici, KLASOR_SEC)
        } catch (e: Exception) {
            bilgi("Klasör seçici açılamadı: ${e.message}")
        }
    }

    private fun ayar() = getSharedPreferences("disa_aktarim", MODE_PRIVATE)

    private fun sonKlasor(): Uri? = ayar().getString("klasor", null)?.let { Uri.parse(it) }?.takeIf { u ->
        contentResolver.persistedUriPermissions.any { it.uri == u && it.isWritePermission }
    }

    private fun klasoreYaz(agac: Uri) {
        try {
            contentResolver.takePersistableUriPermission(agac,
                Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
        } catch (e: Exception) { /* izin kalıcı olmasa da bu kez yazılır */ }
        ayar().edit().putString("klasor", agac.toString()).apply()
        val kok = android.provider.DocumentsContract.buildDocumentUriUsingTree(
            agac, android.provider.DocumentsContract.getTreeDocumentId(agac))
        var yazilan = 0
        for (f in bekleyenDosyalar) {
            val tur = if (f.name.endsWith(".csv")) "text/csv" else "application/json"
            try {
                val hedef = android.provider.DocumentsContract.createDocument(contentResolver, kok, tur, f.name) ?: continue
                contentResolver.openOutputStream(hedef, "wt")?.use { cikis -> f.inputStream().use { it.copyTo(cikis) } }
                yazilan++
            } catch (e: Exception) {
                bilgi("${f.name} yazılamadı: ${e.message}")
            }
        }
        val klasorAdi = android.provider.DocumentsContract.getTreeDocumentId(agac).substringAfter(':').ifBlank { "seçilen klasör" }
        if (yazilan > 0) bilgi("$yazilan dosya kaydedildi: $klasorAdi")
        bekleyenDosyalar = emptyList()
    }

    fun bilgiGoster(m: String) = bilgi(m)

    private fun bilgi(m: String) {
        web.evaluateJavascript("window.bilgi(${JSONObject.quote(m)})", null)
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
        if (istek == KLASOR_SEC) {
            val agac = veri?.data
            if (sonucKodu == RESULT_OK && agac != null) klasoreYaz(agac) else bilgi("Kaydetme iptal edildi.")
            return
        }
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

    fun gez(adres: String, otomatikSor: Boolean = false) {
        val u = Uri.parse(adres)
        if (u.scheme != "http" && u.scheme != "https") return
        startActivity(Intent(this, TarayiciActivity::class.java).putExtra(TarayiciActivity.ADRES, adres)
            .putExtra(TarayiciActivity.OTOMATIK_SOR, otomatikSor))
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
        private const val KLASOR_SEC = 43
    }

    /** Arayüzden çağrılabilen işlevler; yalnızca bu listedekiler. */
    class Kopru(private val act: AnaActivity) {
        private val izinli = setOf("ara", "sonuc", "son_aramalar", "paylasim_isle", "kayitlari_sil", "ayar_oku", "ayar_kaydet",
            "kriter_tanimlari", "kriter_kaydet",
            "aramayi_sil", "arama_gecmisini_temizle", "favori_degistir", "favoriler_listesi", "karsilastir",
            "izleme_ayarla", "izlemeler",
            "ayarlar_ozeti", "fiyat_hafizasini_sil", "arama_gecmisini_temizle", "satici_sorulari",
            "teslim_listesi", "teslim_isaretle", "aldim", "aldim_geri_al", "alimlar_listesi", "hedef_ayarla", "satis_fiyati", "modelleri_karsilastir",
            "canli_adresi", "fiyat_hafizasi", "fiyat_sor")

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

        /** Satıcıya sorulacaklar mesajını panoya kopyalar (V13); uygulama mesaj göndermez. */
        @JavascriptInterface
        fun kopyala(metin: String) {
            act.runOnUiThread {
                val pano = act.getSystemService(android.content.Context.CLIPBOARD_SERVICE) as android.content.ClipboardManager
                pano.setPrimaryClip(android.content.ClipData.newPlainText("Satıcıya sorular", metin))
                // Android 13+ kopyalamayı kendisi gösterir; daha eskilerde kısa bilgi
                if (android.os.Build.VERSION.SDK_INT < 33) act.bilgiGoster("Mesaj kopyalandı.")
            }
        }

        @JavascriptInterface
        fun teshisOlustur() {
            act.runOnUiThread { act.teshisOlustur() }
        }

        @JavascriptInterface
        fun iceAktar() {
            act.runOnUiThread { act.iceAktarBaslat() }
        }

        @JavascriptInterface
        fun ac(adres: String) {
            act.runOnUiThread { act.gez(adres) }
        }

        /** Açıklaması okunmamış olası birincileri açar: tarayıcı ilk adayda açılır ve otomatik gezme sorulur (K-56). */
        /** Python'un izleme listesini alır, hatırlatmaları kurar (V4, K-64); bildirim izni yoksa ister. */
        @JavascriptInterface
        fun izlemeZamanla(listeJson: String) {
            act.runOnUiThread {
                val liste = try { org.json.JSONArray(listeJson) } catch (e: Exception) { org.json.JSONArray() }
                Izleme.kaydet(act, liste)
                if (liste.length() > 0 && android.os.Build.VERSION.SDK_INT >= 33 &&
                    act.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED) {
                    act.requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 8)
                }
            }
        }

        /** İzlenen aramayı şimdi kontrol et: en yeni ilanlar sayfası açılır, okununca fark gösterilir. */
        @JavascriptInterface
        fun izlemeAc(sorgu: String, adres: String) {
            act.runOnUiThread {
                val u = Uri.parse(adres)
                if (u.scheme == "https") act.startActivity(Intent(act, TarayiciActivity::class.java)
                    .putExtra(TarayiciActivity.ADRES, adres).putExtra(TarayiciActivity.IZLEME, sorgu))
            }
        }

        /** Canlı izleme (V23, K-83): en yeni ilanlar sayfası açılır; sayfa yüklenince aralık ve süre sorulur. */
        @JavascriptInterface
        fun canliAc(sorgu: String, adres: String) {
            act.runOnUiThread {
                val u = Uri.parse(adres)
                if (u.scheme == "https") act.startActivity(Intent(act, TarayiciActivity::class.java)
                    .putExtra(TarayiciActivity.ADRES, adres).putExtra(TarayiciActivity.CANLI, sorgu))
            }
        }

        /** Ayarlar sayfası (V9): tarayıcı tercihleri (gezme hızı, saatlik sınır) ve bildirim izni. */
        @JavascriptInterface
        fun tercihOku(): String {
            val t = act.getSharedPreferences("tarama", MODE_PRIVATE)
            val izin = android.os.Build.VERSION.SDK_INT < 33 ||
                act.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) == android.content.pm.PackageManager.PERMISSION_GRANTED
            return JSONObject().put("hiz", t.getInt("hiz", 0)).put("saatlik_sinir", t.getBoolean("saatlik_sinir_acik", false))
                .put("bildirim_izni", izin).put("karsilama", t.getBoolean("karsilama", false)).toString()
        }

        @JavascriptInterface
        fun tercihYaz(json: String) {
            val j = try { JSONObject(json) } catch (e: Exception) { return }
            val e = act.getSharedPreferences("tarama", MODE_PRIVATE).edit()
            if (j.has("hiz")) e.putInt("hiz", j.optInt("hiz").coerceIn(0, 2))
            if (j.has("saatlik_sinir")) e.putBoolean("saatlik_sinir_acik", j.optBoolean("saatlik_sinir"))
            if (j.has("karsilama")) e.putBoolean("karsilama", j.optBoolean("karsilama"))
            e.apply()
        }

        @JavascriptInterface
        fun bildirimIzniIste() {
            act.runOnUiThread {
                if (android.os.Build.VERSION.SDK_INT >= 33) act.requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), 9)
            }
        }

        @JavascriptInterface
        fun adaylariAc(adres: String) {
            act.runOnUiThread { act.gez(adres, otomatikSor = true) }
        }
    }
}
