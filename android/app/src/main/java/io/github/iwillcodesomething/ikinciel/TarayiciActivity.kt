package io.github.iwillcodesomething.ikinciel

import android.app.Activity
import android.app.AlertDialog
import android.os.Bundle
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
import android.widget.ScrollView
import android.widget.TextView

/**
 * Uygulama içi tarayıcı (K-29). Kullanıcı siteyi kendisi gezer; doğrulama çıkarsa kendisi geçer.
 * Uygulama sayfaya tıklamaz, form doldurmaz, kendi başına sayfa açmaz; yalnızca kullanıcı
 * düğmeye bastığında ekrandaki sayfanın HTML'ini okuyup Python motoruna verir.
 */
class TarayiciActivity : Activity() {
    companion object {
        const val ADRES = "adres"
    }

    private lateinit var web: WebView
    private lateinit var bekle: ProgressBar

    private fun dp(x: Int) = (x * resources.displayMetrics.density).toInt()

    override fun onCreate(durum: Bundle?) {
        super.onCreate(durum)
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
                }
            }
        }
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true)

        bekle = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            isIndeterminate = true
            visibility = View.GONE
        }
        val alt = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            addView(dugme("Bu ilanı incele") { oku("sayfa_incele") }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            addView(dugme("Sayfadaki ilanları ekle") { oku("sayfa_toplu_ekle") }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
        val kok = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(bekle, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            addView(web, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
            addView(alt, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        setContentView(kok)

        if (durum != null) web.restoreState(durum)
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

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }

    private fun dugme(t: String, is_: () -> Unit) = Button(this).apply {
        text = t
        isAllCaps = false
        setOnClickListener { is_() }
    }

    private fun oku(islev: String) {
        val adres = web.url ?: return
        bekle.visibility = View.VISIBLE
        web.evaluateJavascript("document.documentElement.outerHTML") { html ->
            Motor.calistir(this, islev, html ?: "", adres) { sonuc ->
                bekle.visibility = View.GONE
                goster(sonuc)
            }
        }
    }

    private fun goster(html: String) {
        if (isFinishing) return
        val tv = TextView(this).apply {
            text = Motor.html(html)
            setTextIsSelectable(true)
            textSize = 15f
            setPadding(dp(20), dp(12), dp(20), dp(12))
        }
        AlertDialog.Builder(this)
            .setView(ScrollView(this).apply { addView(tv) })
            .setPositiveButton("Tamam", null)
            .show()
    }
}
