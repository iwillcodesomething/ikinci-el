package io.github.iwillcodesomething.ikinciel

import android.content.ContentValues
import android.content.Context
import android.os.Environment
import android.provider.MediaStore

/**
 * Otomatik yedek (K-43): tarama bitince tüm kayıtlı ilanlar (okunmuş açıklamalar dahil)
 * İndirilenler/ikinci-el/ikinci-el-yedek.json dosyasına yazılır. Uygulama kaldırılıp yeniden kurulsa da
 * dosya kalır; "Yedeği içe aktar" ile geri yüklenir. İzin gerekmez (MediaStore, Android 10+).
 */
object Yedek {
    private const val AD = "ikinci-el-yedek.json"
    private val KLASOR = Environment.DIRECTORY_DOWNLOADS + "/ikinci-el/"

    fun al(ctx: Context) {
        Motor.calistir(ctx, "yedek_metni") { metin ->
            if (metin.isBlank() || metin.startsWith("{\"hata\"")) return@calistir
            try { yaz(ctx, metin) } catch (e: Exception) { /* yedek alınamazsa tarama sonucu etkilenmez */ }
        }
    }

    private fun yaz(ctx: Context, metin: String) {
        val cr = ctx.contentResolver
        val koleksiyon = MediaStore.Downloads.EXTERNAL_CONTENT_URI
        var uri = cr.query(koleksiyon, arrayOf(MediaStore.MediaColumns._ID),
            "${MediaStore.MediaColumns.DISPLAY_NAME}=? AND ${MediaStore.MediaColumns.RELATIVE_PATH}=?",
            arrayOf(AD, KLASOR), null)?.use { c ->
            if (c.moveToFirst()) android.content.ContentUris.withAppendedId(koleksiyon, c.getLong(0)) else null
        }
        if (uri == null) {
            uri = cr.insert(koleksiyon, ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, AD)
                put(MediaStore.MediaColumns.MIME_TYPE, "application/json")
                put(MediaStore.MediaColumns.RELATIVE_PATH, KLASOR)
            }) ?: return
        }
        cr.openOutputStream(uri, "wt")?.use { it.write(metin.toByteArray(Charsets.UTF_8)) }
    }
}
