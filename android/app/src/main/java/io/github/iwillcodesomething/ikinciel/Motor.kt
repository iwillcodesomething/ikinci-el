package io.github.iwillcodesomething.ikinciel

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.text.Html
import android.text.Spanned
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.util.concurrent.Executors

/** Gömülü Python motoru (skill ile aynı ikinciel paketi). Tüm çağrılar tek bir arka plan iş parçacığında. */
object Motor {
    private val isci = Executors.newSingleThreadExecutor()
    private val ana = Handler(Looper.getMainLooper())
    @Volatile private var modul: PyObject? = null

    private fun modul(ctx: Context): PyObject {
        modul?.let { return it }
        if (!Python.isStarted()) Python.start(AndroidPlatform(ctx))
        val m = Python.getInstance().getModule("ikinciel.uygulama")
        m.callAttr("baslat", ctx.filesDir.absolutePath)
        modul = m
        return m
    }

    fun calistir(ctx: Context, islev: String, vararg arg: Any?, sonuc: (String) -> Unit) {
        val app = ctx.applicationContext
        isci.execute {
            val metin = try {
                modul(app).callAttr("guvenli", islev, *arg).toString() // hata olursa teşhise yazılır (V11)
            } catch (e: Throwable) {
                org.json.JSONObject().put("hata", "Hata: " + (e.message ?: e.toString())).toString()
            }
            ana.post { sonuc(metin) }
        }
    }

    fun html(s: String): Spanned = Html.fromHtml(s, Html.FROM_HTML_MODE_COMPACT)
}
