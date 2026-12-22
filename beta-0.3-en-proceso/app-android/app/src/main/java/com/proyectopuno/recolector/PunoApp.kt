package com.proyectopuno.recolector

import android.app.Application
import com.proyectopuno.recolector.servicio.RecorridoService
import com.proyectopuno.recolector.sync.Planificador
import org.osmdroid.config.Configuration
import java.io.File

class PunoApp : Application() {
    override fun onCreate() {
        super.onCreate()
        // OpenStreetMap: caché de teselas en almacenamiento privado.
        val cfg = Configuration.getInstance()
        cfg.userAgentValue = "$packageName/${BuildConfig.VERSION_NAME}"
        val base = File(cacheDir, "osmdroid").apply { mkdirs() }
        cfg.osmdroidBasePath = base
        cfg.osmdroidTileCache = File(base, "tiles").apply { mkdirs() }

        RecorridoService.crearCanal(this)
        // Envío automático semanal + mantenimiento (retención de 3 días).
        Planificador.programar(this)
    }
}
