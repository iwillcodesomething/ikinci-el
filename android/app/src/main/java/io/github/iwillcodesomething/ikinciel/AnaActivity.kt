package io.github.iwillcodesomething.ikinciel

import android.app.Activity
import android.content.Intent
import android.graphics.Typeface
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast

class AnaActivity : Activity() {
    private lateinit var girdi: EditText
    private lateinit var kaynak: Spinner
    private lateinit var sorgu: EditText
    private lateinit var sonuc: TextView
    private lateinit var bekle: ProgressBar
    private lateinit var kaydirma: ScrollView

    private val kaynaklar = listOf(
        "otomatik", "sahibinden", "letgo", "arabam", "facebook", "dolap",
        "gardrops", "hepsiburada", "n11", "getmobil", "diger"
    )

    override fun onCreate(durum: Bundle?) {
        super.onCreate(durum)
        setContentView(arayuz())
        paylasimiAl(intent)
    }

    override fun onNewIntent(yeni: Intent) {
        super.onNewIntent(yeni)
        setIntent(yeni)
        paylasimiAl(yeni)
    }

    private fun dp(x: Int) = (x * resources.displayMetrics.density).toInt()

    private fun baslik(t: String) = TextView(this).apply {
        text = t
        textSize = 17f
        setTypeface(typeface, Typeface.BOLD)
        setPadding(0, dp(18), 0, dp(4))
    }

    private fun aciklama(t: String) = TextView(this).apply {
        text = t
        textSize = 13f
        alpha = 0.75f
    }

    private fun dugme(t: String, is_: () -> Unit) = Button(this).apply {
        text = t
        isAllCaps = false
        setOnClickListener { is_() }
    }

    private fun satir(vararg gorunumler: View) = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        gorunumler.forEach { addView(it, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f)) }
    }

    private fun arayuz(): View {
        val kok = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(8), dp(16), dp(32))
        }

        kok.addView(baslik("İlan incele"))
        kok.addView(aciklama("İlan bağlantısını veya metnini (başlık, fiyat, açıklama) yapıştırın. " +
                "sahibinden ve letgo uygulamalarından Paylaş → İkinci El ile de gönderebilirsiniz."))
        girdi = EditText(this).apply {
            hint = "İlan bağlantısı veya metni"
            minLines = 4
            gravity = Gravity.TOP or Gravity.START
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
        }
        kok.addView(girdi)
        kaynak = Spinner(this).apply {
            adapter = ArrayAdapter(
                this@AnaActivity, android.R.layout.simple_spinner_dropdown_item,
                kaynaklar.map { if (it == "otomatik") "Kaynak: bağlantıdan bul" else it }
            )
        }
        kok.addView(kaynak)
        kok.addView(satir(
            dugme("İncele") { girdiyle("incele_girdi") },
            dugme("Listeye ekle") { girdiyle("ekle_girdi") }
        ))

        kok.addView(baslik("Sitede gez"))
        kok.addView(aciklama("Siteyi uygulamanın içinde kendiniz gezin; doğrulama çıkarsa kendiniz geçin. " +
                "Uygulama yalnızca açtığınız sayfayı, düğmeye bastığınızda okur; satıcı bilgisi kaydedilmez."))
        kok.addView(satir(
            dugme("sahibinden") { gez("https://www.sahibinden.com/") },
            dugme("letgo") { gez("https://www.letgo.com/") }
        ))

        kok.addView(baslik("Piyasa"))
        sorgu = EditText(this).apply {
            hint = "Model (ör. iphone 13 128gb)"
            isSingleLine = true
        }
        kok.addView(sorgu)
        kok.addView(satir(
            dugme("Getmobil'de ara") { sorguyla("getmobil_ara") },
            dugme("Fiyat raporu") { sorguyla("rapor") }
        ))

        bekle = ProgressBar(this).apply {
            isIndeterminate = true
            visibility = View.GONE
        }
        kok.addView(bekle)
        sonuc = TextView(this).apply {
            setTextIsSelectable(true)
            textSize = 15f
            setPadding(0, dp(8), 0, 0)
        }
        kok.addView(sonuc)

        kaydirma = ScrollView(this).apply {
            isFillViewport = true
            addView(kok, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        return kaydirma
    }

    private fun secili(): String = kaynaklar[kaynak.selectedItemPosition]

    private fun girdiyle(islev: String) {
        val t = girdi.text.toString().trim()
        if (t.isEmpty()) {
            Toast.makeText(this, "Önce ilan bağlantısını veya metnini yapıştırın.", Toast.LENGTH_SHORT).show()
            return
        }
        calistir(islev, t, secili())
    }

    private fun sorguyla(islev: String) {
        val s = sorgu.text.toString().trim()
        if (s.isEmpty()) {
            Toast.makeText(this, "Önce modeli yazın (ör. iphone 13 128gb).", Toast.LENGTH_SHORT).show()
            return
        }
        calistir(islev, s)
    }

    private fun calistir(islev: String, vararg arg: Any?) {
        bekle.visibility = View.VISIBLE
        sonuc.text = ""
        Motor.calistir(this, islev, *arg) { html ->
            bekle.visibility = View.GONE
            sonuc.text = Motor.html(html)
            kaydirma.post { kaydirma.smoothScrollTo(0, sonuc.top) }
        }
    }

    private fun gez(adres: String) {
        startActivity(Intent(this, TarayiciActivity::class.java).putExtra(TarayiciActivity.ADRES, adres))
    }

    private fun paylasimiAl(i: Intent?) {
        if (i?.action != Intent.ACTION_SEND || i.type?.startsWith("text/") != true) return
        val metin = listOfNotNull(
            i.getStringExtra(Intent.EXTRA_SUBJECT),
            i.getStringExtra(Intent.EXTRA_TEXT)
        ).distinct().joinToString("\n").trim()
        if (metin.isEmpty()) return
        girdi.setText(metin)
        kaynak.setSelection(0)
        calistir("incele_girdi", metin, "otomatik")
    }
}
