package io.github.iwillcodesomething.ikinciel

import android.content.ContentProvider
import android.content.ContentValues
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import java.io.File

/**
 * Dışa aktarılan dosyaları paylaş menüsüne vermek için küçük, salt okunur sağlayıcı (K-37).
 * Yalnızca uygulamanın "disa" klasöründeki dosyalar verilir; dışa açık değildir, izin tek tek verilir.
 */
class DosyaSaglayici : ContentProvider() {
    companion object {
        fun yetki(paket: String) = "$paket.dosyalar"
        fun uri(paket: String, dosya: File): Uri = Uri.parse("content://${yetki(paket)}/${Uri.encode(dosya.name)}")
    }

    private fun dosya(uri: Uri): File {
        val ad = uri.lastPathSegment ?: throw SecurityException("ad yok")
        if (ad.contains('/') || ad.startsWith(".")) throw SecurityException("geçersiz ad")
        return File(File(context!!.filesDir, "disa"), ad)
    }

    override fun onCreate() = true

    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        if (mode != "r") throw SecurityException("salt okunur")
        return ParcelFileDescriptor.open(dosya(uri), ParcelFileDescriptor.MODE_READ_ONLY)
    }

    override fun getType(uri: Uri): String =
        if (uri.toString().endsWith(".csv")) "text/csv" else "application/json"

    override fun query(uri: Uri, p: Array<out String>?, s: String?, a: Array<out String>?, o: String?): Cursor {
        val f = dosya(uri)
        return MatrixCursor(arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE)).apply {
            addRow(arrayOf<Any>(f.name, f.length()))
        }
    }

    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun delete(uri: Uri, s: String?, a: Array<out String>?) = 0
    override fun update(uri: Uri, v: ContentValues?, s: String?, a: Array<out String>?) = 0
}
