package com.proyectopuno.recolector

import android.content.Context
import android.location.Location

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

import org.json.JSONArray
import org.json.JSONObject

import java.io.File
import java.io.IOException
import java.util.UUID


// ==========================================================
// CONFIGURACION GENERAL
// ==========================================================

object Config {

    const val SERVIDOR = "http://10.0.2.2:8000"

    const val API_KEY = "puno-prueba-local"

    const val INTERVALO_MS = 2000L

    const val INTERVALO_MIN_MS = 1000L

    const val PRECISION_BUENA_M = 25f
}


// ==========================================================
// MODELO DE UN PUNTO GPS
// ==========================================================

data class PuntoGps(

    val lat: Double,

    val lon: Double,

    val altitud: Double?,

    val velocidad: Float?,

    val precision: Float?,

    val rumbo: Float?,

    val timestamp: Long

) {

    // Convertir el punto GPS a JSON
    fun aJson(): JSONObject = JSONObject().apply {

        put("lat", lat)

        put("lon", lon)

        put("altitud", altitud ?: JSONObject.NULL)

        put(
            "velocidad",
            velocidad?.toDouble() ?: JSONObject.NULL
        )

        put(
            "precision_gps",
            precision?.toDouble() ?: JSONObject.NULL
        )

        put(
            "rumbo",
            rumbo?.toDouble() ?: JSONObject.NULL
        )

        put("timestamp", timestamp)
    }


    // Construir un punto GPS desde Android
    companion object {

        fun desde(loc: Location) = PuntoGps(

            lat = loc.latitude,

            lon = loc.longitude,

            altitud = if (loc.hasAltitude())
                loc.altitude else null,

            velocidad = if (loc.hasSpeed())
                loc.speed else null,

            precision = if (loc.hasAccuracy())
                loc.accuracy else null,

            rumbo = if (loc.hasBearing())
                loc.bearing else null,

            timestamp = loc.time
        )
    }
}


// ==========================================================
// ALMACENAMIENTO LOCAL DE RECORRIDOS
// ==========================================================

class AlmacenRecorridos(context: Context) {

    private val carpeta = File(
        context.filesDir,
        "recorridos"
    ).apply {
        mkdirs()
    }

    private val subidos = File(
        carpeta,
        "subidos"
    ).apply {
        mkdirs()
    }


    // Archivo de puntos GPS
    private fun puntos(id: String) =
        File(carpeta, "$id.jsonl")


    // Marca de recorrido terminado
    private fun marcaFin(id: String) =
        File(carpeta, "$id.fin")


    // Crear un identificador unico
    fun nuevo(): String =
        UUID.randomUUID().toString()


    // Guardar un punto GPS
    @Synchronized
    fun agregarPunto(id: String, p: PuntoGps) {

        puntos(id).appendText(
            p.aJson().toString() + "\n"
        )
    }


    // Finalizar un recorrido
    fun finalizar(id: String, fin: Long) {

        if (puntos(id).exists()) {

            marcaFin(id).writeText(
                fin.toString()
            )
        }
    }


    // Obtener recorridos pendientes de envio
    fun pendientes(): List<String> {

        return carpeta.listFiles { f ->

            f.isFile && f.name.endsWith(".fin")

        }?.map {

            it.name.removeSuffix(".fin")

        }?.filter {

            puntos(it).exists()

        }?.sorted() ?: emptyList()
    }


    // Recuperar recorridos interrumpidos
    fun cerrarInconclusos(activo: String?) {

        carpeta.listFiles { f ->

            f.isFile && f.name.endsWith(".jsonl")

        }?.forEach { f ->

            val id = f.name.removeSuffix(".jsonl")

            if (
                id != activo &&
                !marcaFin(id).exists()
            ) {

                marcaFin(id).writeText(
                    f.lastModified().toString()
                )
            }
        }
    }


    // Preparar el JSON para nuestro servidor FastAPI
    fun armarJson(
        id: String,
        dispositivo: String
    ): JSONObject? {

        val lineas = puntos(id)

            .takeIf { it.exists() }

            ?.readLines()

            ?.filter { it.isNotBlank() }

            ?: return null

        if (lineas.isEmpty()) {

            return null
        }

        val arreglo = JSONArray()

        lineas.forEach {

            arreglo.put(JSONObject(it))
        }

        return JSONObject().apply {

            put("id", id)

            put("dispositivo", dispositivo)

            put(
                "inicio",
                arreglo.getJSONObject(0)
                    .getLong("timestamp")
            )

            put(
                "fin",
                marcaFin(id)
                    .readText()
                    .trim()
                    .toLongOrNull()
                    ?: JSONObject.NULL
            )

            put("simulado", false)

            put("puntos", arreglo)
        }
    }


    // Archivar un recorrido enviado correctamente
    fun archivar(id: String) {

        val origen = puntos(id)

        val destino = File(
            subidos,
            "$id.jsonl"
        )

        if (origen.exists()) {

            if (!origen.renameTo(destino)) {

                throw IOException(
                    "No se pudo archivar el recorrido $id"
                )
            }
        }

        if (destino.exists()) {

            marcaFin(id).delete()
        }
    }
}


// ==========================================================
// ESTADO DEL RECORRIDO
// ==========================================================

data class Estado(

    val activo: Boolean = false,

    val idRecorrido: String? = null,

    val inicioMs: Long = 0L,

    val distanciaM: Double = 0.0,

    val puntos: Int = 0,

    val precisionM: Float? = null,

    val ultimoFixMs: Long = 0L,

    val ruta: List<Pair<Double, Double>> = emptyList()

) {

    fun gpsConectado(ahora: Long): Boolean {

        return ultimoFixMs > 0 &&

                ahora - ultimoFixMs < 10_000 &&

                (precisionM ?: 999f) <= Config.PRECISION_BUENA_M
    }
}


// ==========================================================
// ESTADO COMPARTIDO ENTRE SERVICIO E INTERFAZ
// ==========================================================

object EstadoRecorrido {

    private val _estado = MutableStateFlow(
        Estado()
    )

    val estado: StateFlow<Estado> =
        _estado.asStateFlow()

    fun actualizar(cambio: (Estado) -> Estado) {

        _estado.update(cambio)
    }
}