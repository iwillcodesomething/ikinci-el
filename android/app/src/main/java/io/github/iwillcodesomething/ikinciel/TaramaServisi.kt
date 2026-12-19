package io.github.iwillcodesomething.ikinciel

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder

/**
 * Otomatik gezme sürerken uygulama arka plandayken de süreç ayakta kalsın diye ön plan hizmeti (K-36).
 * Kullanıcıdan gizli değildir: kalıcı bildirimde ilerleme ve "Durdur" düğmesi vardır. Siteye giden
 * trafik ekran açıkkenkiyle aynıdır (aynı tarayıcı oturumu, aynı hız ve sayfa sınırı).
 */
class TaramaServisi : Service() {
    companion object {
        private const val KANAL_TARAMA = "tarama"
        private const val KANAL_SONUC = "sonuc"
        private const val NO_TARAMA = 1
        private const val NO_SONUC = 2
        private const val EYLEM_DURDUR = "durdur"
        private const val EK_METIN = "metin"

        /** TarayiciActivity bunu ayarlar; bildirimdeki "Durdur" çağırır. */
        @Volatile var durdurIstegi: (() -> Unit)? = null

        fun kanallar(ctx: Context) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel(KANAL_TARAMA, "Tarama", NotificationManager.IMPORTANCE_LOW))
            nm.createNotificationChannel(NotificationChannel(KANAL_SONUC, "Tarama sonucu", NotificationManager.IMPORTANCE_HIGH))
        }

        fun baslat(ctx: Context, metin: String) {
            ctx.startForegroundService(Intent(ctx, TaramaServisi::class.java).putExtra(EK_METIN, metin))
        }

        fun guncelle(ctx: Context, metin: String) = baslat(ctx, metin)

        fun bitir(ctx: Context) {
            ctx.stopService(Intent(ctx, TaramaServisi::class.java))
        }

        /** Tarama durunca/bitince ya da doğrulama çıkınca kullanıcıya bildirim. */
        fun sonucBildir(ctx: Context, baslik: String, metin: String, hedef: Class<*>) {
            kanallar(ctx)
            val ac = PendingIntent.getActivity(
                ctx, 0, Intent(ctx, hedef).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
            )
            val n = Notification.Builder(ctx, KANAL_SONUC)
                .setSmallIcon(android.R.drawable.stat_sys_download_done)
                .setContentTitle(baslik)
                .setContentText(metin)
                .setStyle(Notification.BigTextStyle().bigText(metin))
                .setContentIntent(ac)
                .setAutoCancel(true)
                .build()
            try {
                ctx.getSystemService(NotificationManager::class.java).notify(NO_SONUC, n)
            } catch (e: SecurityException) {
                // bildirim izni verilmemiş
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == EYLEM_DURDUR) {
            durdurIstegi?.invoke()
            stopSelf()
            return START_NOT_STICKY
        }
        kanallar(this)
        val metin = intent?.getStringExtra(EK_METIN) ?: "Otomatik gezme sürüyor"
        val ac = PendingIntent.getActivity(
            this, 1, Intent(this, TarayiciActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val durdur = PendingIntent.getService(
            this, 2, Intent(this, TaramaServisi::class.java).setAction(EYLEM_DURDUR),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val n = Notification.Builder(this, KANAL_TARAMA)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle("İkinci El ilanları tarıyor")
            .setContentText(metin)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setContentIntent(ac)
            .addAction(Notification.Action.Builder(null, "Durdur", durdur).build())
            .build()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NO_TARAMA, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            startForeground(NO_TARAMA, n)
        }
        return START_NOT_STICKY
    }
}
