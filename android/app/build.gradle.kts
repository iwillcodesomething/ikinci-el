plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

// Sürüm, skill'in sürümünden okunur (tek kaynak: ikinciel/__init__.py).
val surum: String = Regex("__version__ = \"([^\"]+)\"")
    .find(rootProject.file("../ikinciel/__init__.py").readText())!!.groupValues[1]
val parca = surum.split(".").map { it.toInt() }

// K-30: imza anahtarı depoda tutulmaz. IMZA_DOSYASI ortam değişkeni varsa (GitHub gizli değişkeninden)
// sabit anahtarla imzalanır; yoksa derleme makinesinin hata ayıklama anahtarı kullanılır.
val imzaDosyasi: String? = System.getenv("IMZA_DOSYASI")?.takeIf { it.isNotBlank() && file(it).exists() }

android {
    namespace = "io.github.iwillcodesomething.ikinciel"
    compileSdk = 35

    defaultConfig {
        applicationId = "io.github.iwillcodesomething.ikinciel"
        minSdk = 29
        targetSdk = 34
        versionCode = parca[0] * 10000 + parca[1] * 100 + parca[2]
        versionName = surum
        ndk { abiFilters += listOf("arm64-v8a") }
    }

    signingConfigs {
        if (imzaDosyasi != null) {
            create("sabit") {
                storeFile = file(imzaDosyasi)
                // Sondaki satır sonu/boşluk (kopyala-yapıştırdan) parolayı bozmasın
                storePassword = (System.getenv("IMZA_PAROLA_SECILEN") ?: System.getenv("IMZA_PAROLASI"))?.trim()
                keyAlias = (System.getenv("IMZA_AD_SECILEN") ?: System.getenv("IMZA_TAKMA_ADI"))?.trim()
                keyPassword = (System.getenv("IMZA_PAROLA_SECILEN") ?: System.getenv("IMZA_PAROLASI"))?.trim()
            }
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            signingConfig = if (imzaDosyasi != null) signingConfigs.getByName("sabit")
                            else signingConfigs.getByName("debug")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

chaquopy {
    defaultConfig {
        version = "3.12"
        pyc { src = false }
    }
}
