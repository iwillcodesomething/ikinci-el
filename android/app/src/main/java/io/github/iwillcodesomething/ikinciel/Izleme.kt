package io.github.iwillcodesomething.ikinciel

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import org.json.JSONArray
import org.json.JSONObject

/**
 * Kayıtlı arama izleme (yol haritası V4, K-64). Arka planda sayfa çekilmez: zamanı gelince yalnızca yerel bildirim
 * gösterilir; kullanıcı dokununca en yeni ilanlar sayfası uygulama içi tarayıcıda açılır ve olağan biçimde okunur.
 * İzlenen aramalar SharedPreferences'ta da tutulur ki telefon yeniden başlayınca hatırlatmalar Python
 * başlatılmadan yeniden kurulabilsin.
 */
object Izleme {
    private const val TERCIH = "izleme"
    private const val ANAHTAR = "liste"
    private const val KANAL = "izleme"
    const val EK_SORGU = "izleme_sorgu"
    const val EK_ADRES = "izleme_adres"
    const val EK_SAAT = "izleme_saat"

    private fun tercih(ctx: Context) = ctx.getSharedPreferences(TERCIH, Context.MODE_PRIVATE)

    /** Python'un izleme_ayarla/izlemeler yanıtındaki listeyi saklar ve hatırlatmaları yeniden kurar. */
    fun kaydet(ctx: Context, liste: JSONArray) {
        val eski = oku(ctx)
        for (i in 0 until eski.length()) iptal(ctx, eski.getJSONObject(i).getString("sorgu"))
        tercih(ctx).edit().putString(ANAHTAR, liste.toString()).apply()
        planla(ctx)
    }

    fun oku(ctx: Context): JSONArray = try { JSONArray(tercih(ctx).getString(ANAHTAR, "[]")) } catch (e: Exception) { JSONArray() }

    fun planla(ctx: Context) {
        val liste = oku(ctx)
        for (i in 0 until liste.length()) {
            val o = liste.getJSONObject(i)
            kur(ctx, o.getString("sorgu"), o.getString("adres"), o.getInt("saat"), sonrakiZaman(ctx, o))
        }
    }

    private fun sonrakiZaman(ctx: Context, o: JSONObject): Long {
        val saatMs = o.getInt("saat") * 3_600_000L
        val son = tercih(ctx).getLong("son_" + o.getString("sorgu"), 0L)
        val simdi = System.currentTimeMillis()
        return if (son == 0L) simdi + saatMs else maxOf(simdi + 60_000L, son + saatMs)
    }

    private fun niyet(ctx: Context, sorgu: String, adres: String?, saat: Int, bayrak: Int): PendingIntent? {
        val i = Intent(ctx, IzlemeAlici::class.java).setAction("izleme:$sorgu")
        if (adres != null) i.putExtra(EK_SORGU, sorgu).putExtra(EK_ADRES, adres).putExtra(EK_SAAT, saat)
        return PendingIntent.getBroadcast(ctx, sorgu.hashCode(), i, bayrak or PendingIntent.FLAG_IMMUTABLE)
    }

    private fun kur(ctx: Context, sorgu: String, adres: String, saat: Int, zaman: Long) {
        val am = ctx.getSystemService(AlarmManager::class.java)
        val pi = niyet(ctx, sorgu, adres, saat, PendingIntent.FLAG_UPDATE_CURRENT) ?: return
        // Tam zamanlı alarm izni gerekmesin: pil dostu, birkaç dakika kayabilir
        am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, zaman, pi)
    }

    private fun iptal(ctx: Context, sorgu: String) {
        niyet(ctx, sorgu, null, 0, PendingIntent.FLAG_NO_CREATE)?.let {
            ctx.getSystemService(AlarmManager::class.java).cancel(it)
        }
    }

    /** İzleme sayfası okununca (ya da hatırlatma gelince) bir sonraki hatırlatma bu andan itibaren sayılır. */
    fun kontrolEdildi(ctx: Context, sorgu: String) {
        tercih(ctx).edit().putLong("son_$sorgu", System.currentTimeMillis()).apply()
        planla(ctx)
    }

    fun hatirlat(ctx: Context, sorgu: String, adres: String) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(KANAL, "Arama izleme", NotificationManager.IMPORTANCE_DEFAULT))
        val ac = PendingIntent.getActivity(
            ctx, sorgu.hashCode(),
            Intent(ctx, TarayiciActivity::class.java).putExtra(TarayiciActivity.ADRES, adres)
                .putExtra(TarayiciActivity.IZLEME, sorgu).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val n = Notification.Builder(ctx, KANAL)
            .setSmallIcon(android.R.drawable.ic_menu_search)
            .setContentTitle("“$sorgu” için yeni ilan kontrolü")
            .setContentText("Dokunun: en yeni ilanlar açılır ve okunur.")
            .setContentIntent(ac)
            .setAutoCancel(true)
            .build()
        try { nm.notify(1000 + (sorgu.hashCode() and 0xffff), n) } catch (e: SecurityException) { }
    }
}

class IzlemeAlici : BroadcastReceiver() {
    override fun onReceive(ctx: Context, niyet: Intent) {
        if (niyet.action == Intent.ACTION_BOOT_COMPLETED || niyet.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            Izleme.planla(ctx)
            return
        }
        val sorgu = niyet.getStringExtra(Izleme.EK_SORGU) ?: return
        val adres = niyet.getStringExtra(Izleme.EK_ADRES) ?: return
        // İzleme kapatıldıysa (listede yoksa) hatırlatma gösterilmez
        val liste = Izleme.oku(ctx)
        val var_ = (0 until liste.length()).any { liste.getJSONObject(it).getString("sorgu") == sorgu }
        if (!var_) return
        Izleme.hatirlat(ctx, sorgu, adres)
        Izleme.kontrolEdildi(ctx, sorgu)
    }
}
