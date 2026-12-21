package io.github.iwillcodesomething.ikinciel

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.widget.RemoteViews
import org.json.JSONObject
import java.io.File
import java.text.NumberFormat
import java.util.Locale

/**
 * Ana ekran widget'ı (yol haritası V8, K-68). Ağ kullanmaz, Python'u başlatmaz: motorun her sonuçta yazdığı
 * widget.json'u okur. İzlenen arama varsa onu (en son güncelleneni), yoksa son bakılan aramayı gösterir.
 */
class IkinciElWidget : AppWidgetProvider() {
    companion object {
        const val EK_SORGU = "widget_sorgu"

        /** Sonuç değişince (uygulama arka plana geçerken, izleme bitince) çağrılır. */
        fun guncelle(ctx: Context) {
            val am = AppWidgetManager.getInstance(ctx)
            val idler = am.getAppWidgetIds(ComponentName(ctx, IkinciElWidget::class.java))
            if (idler.isNotEmpty()) ciz(ctx, am, idler)
        }

        private fun secili(ctx: Context): JSONObject? {
            val f = File(ctx.filesDir, "widget.json")
            if (!f.exists()) return null
            val veri = try { JSONObject(f.readText()) } catch (e: Exception) { return null }
            val aramalar = veri.optJSONObject("aramalar") ?: return null
            var izlenen: JSONObject? = null
            for (k in aramalar.keys()) {
                val a = aramalar.getJSONObject(k)
                if (a.optBoolean("izleniyor") && (izlenen == null || a.optString("zaman") > izlenen.optString("zaman"))) izlenen = a
            }
            return izlenen ?: aramalar.optJSONObject(veri.optString("son"))
        }

        private fun tl(x: Double): String =
            NumberFormat.getIntegerInstance(Locale("tr", "TR")).format(Math.round(x)) + " TL"

        private fun ciz(ctx: Context, am: AppWidgetManager, idler: IntArray) {
            val a = secili(ctx)
            val v = RemoteViews(ctx.packageName, R.layout.widget)
            if (a == null) {
                v.setTextViewText(R.id.w_sorgu, "İkinci El")
                v.setTextViewText(R.id.w_fiyat, "Henüz tarama yok")
                v.setTextViewText(R.id.w_baslik, "Bir arama yapın; izlediğiniz arama burada görünür.")
                v.setTextViewText(R.id.w_egilim, "")
            } else {
                val sorgu = a.optString("sorgu")
                v.setTextViewText(R.id.w_sorgu, (if (a.optBoolean("izleniyor")) "İzleniyor · " else "") + sorgu)
                if (a.has("fiyat") && !a.isNull("fiyat")) {
                    v.setTextViewText(R.id.w_fiyat, tl(a.getDouble("fiyat")) + "  ·  " + a.optInt("puan") + " puan")
                    v.setTextViewText(R.id.w_baslik, a.optString("baslik"))
                } else {
                    v.setTextViewText(R.id.w_fiyat, "Öneri yok")
                    v.setTextViewText(R.id.w_baslik, "Açıklaması okunmuş uygun ilan bekleniyor.")
                }
                val yon = when (a.optString("yon")) { "dusuyor" -> "↓ "; "artiyor" -> "↑ "; else -> "" }
                val alt = listOf(a.optString("son_ozet"), a.optString("egilim"))
                    .firstOrNull { it.isNotBlank() && it != "null" } ?: ("Güncellendi: " + a.optString("zaman").replace("T", " "))
                v.setTextViewText(R.id.w_egilim, yon + alt)
                val ac = Intent(ctx, AnaActivity::class.java).putExtra(EK_SORGU, sorgu)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                v.setOnClickPendingIntent(R.id.widget_kok, PendingIntent.getActivity(
                    ctx, 77, ac, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
            }
            if (a == null) {
                v.setOnClickPendingIntent(R.id.widget_kok, PendingIntent.getActivity(
                    ctx, 78, Intent(ctx, AnaActivity::class.java), PendingIntent.FLAG_IMMUTABLE))
            }
            for (id in idler) am.updateAppWidget(id, v)
        }
    }

    override fun onUpdate(ctx: Context, am: AppWidgetManager, idler: IntArray) = ciz(ctx, am, idler)
}
