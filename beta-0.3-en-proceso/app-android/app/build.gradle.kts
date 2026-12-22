plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

// URL del servidor incluida por defecto en el APK (opcional).
// Se define en gradle.properties:  puno.servidor=https://tu-dominio
// Los participantes también pueden configurarla desde la app o con el
// enlace de configuración, sin recompilar.
val servidorPorDefecto = (project.findProperty("puno.servidor") as String?) ?: "https://servidor-puno-production.up.railway.app"
val clavePorDefecto = (project.findProperty("puno.clave") as String?) ?: ""

android {
    namespace = "com.proyectopuno.recolector"
    compileSdk {
        version = release(37)
    }

    defaultConfig {
        applicationId = "com.proyectopuno.recolector"
        minSdk = 26
        targetSdk = 37
        versionCode = 3
        versionName = "0.3.0-beta-en-proceso"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        buildConfigField("String", "SERVIDOR_POR_DEFECTO", "\"$servidorPorDefecto\"")
        buildConfigField("String", "CLAVE_POR_DEFECTO", "\"$clavePorDefecto\"")
    }

    signingConfigs {
        // Firma de publicación opcional: variables de entorno PUNO_KEYSTORE,
        // PUNO_KEYSTORE_CLAVE, PUNO_KEY_ALIAS y PUNO_KEY_CLAVE (ver docs).
        val ks = System.getenv("PUNO_KEYSTORE")
        if (ks != null && file(ks).exists()) {
            create("publicacion") {
                storeFile = file(ks)
                storePassword = System.getenv("PUNO_KEYSTORE_CLAVE")
                keyAlias = System.getenv("PUNO_KEY_ALIAS")
                keyPassword = System.getenv("PUNO_KEY_CLAVE")
            }
        }
    }

    buildTypes {
        release {
            optimization {
                enable = true
                packageScope = setOf(
                    "androidx.**",
                    "kotlin.**",
                    "kotlinx.**"
                )
            }
            signingConfigs.findByName("publicacion")?.let { signingConfig = it }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)

    // Navegación entre pantallas
    implementation(libs.androidx.navigation.compose)

    // Sincronización automática en segundo plano
    implementation(libs.androidx.work.runtime.ktx)

    // GPS
    implementation(libs.play.services.location)

    // OpenStreetMap
    implementation(libs.osmdroid.android)

    // Pruebas
    testImplementation(libs.junit)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
    debugImplementation(libs.androidx.compose.ui.tooling)
}
