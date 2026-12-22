package com.proyectopuno.recolector.datos

import android.content.Context
import android.location.Location
import com.proyectopuno.recolector.nucleo.Checksum
import com.proyectopuno.recolector.nucleo.EstadoSync
import com.proyectopuno.recolector.nucleo.Geo
import com.proyectopuno.recolector.nucleo.PuntoCanonico
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID

// ==========================================================
// MODELOS
// ==========================================================

data class PuntoGps(
    val lat: Double,
    val lon: Double,
    val altitud: Double?,
    val velocidad: Float?,   // m/s
    val precision: Float?,   // m
    val rumbo: Float?,       // grados
    val timestamp: Long,     // ms UTC
) {
    fun aJson(): JSONObject = JSONObject().apply {
        put("lat", lat)
        put("lon", lon)
        put("altitud", altitud ?: JSONObject.NULL)
        put("velocidad", velocidad?.toDouble() ?: JSONObject.NULL)
        put("precision_gps", precision?.toDouble() ?: JSONObject.NULL)
        put("rumbo", rumbo?.toDouble() ?: JSONObject.NULL)
        put("timestamp", timestamp)
    }

    companion object {
        fun desde(loc: Location) = PuntoGps(
            lat = loc.latitude,
            lon = loc.longitude,
            altitud = if (loc.hasAltitude()) loc.altitude else null,
            velocidad = if (loc.hasSpeed()) loc.speed else null,
            precision = if (loc.hasAccuracy()) loc.accuracy else null,
            rumbo = if (loc.hasBearing()) loc.bearing else null,
            timestamp = loc.time,
        )

        fun deJson(o: JSONObject) = PuntoGps(
            lat = o.getDouble("lat"),
            lon = o.getDouble("lon"),
            altitud = if (o.isNull("altitud")) null else o.optDouble("altitud"),
            velocidad = if (o.isNull("velocidad")) null else o.optDouble("velocidad").toFloat(),
            precision = if (o.isNull("precision_gps")) null else o.optDouble("precision_gps").toFloat(),
            rumbo = if (o.isNull("rumbo")) null else o.optDouble("rumbo").toFloat(),
            timestamp = o.getLong("timestamp"),
        )
    }
}

data class MetaRecorrido(
    val id: String,
    val inicio: Long,
    val fin: Long? = null,
    val modo: String = "auto",
    val puntos: Int = 0,
    val puntosPrecisos: Int = 0,
    val distanciaM: Double = 0.0,
    val velMediaKmh: Double? = null,
    val velMaxKmh: Double? = null,
    val precisionMediaM: Double? = null,
    val estado: EstadoSync = EstadoSync.GRABANDO,
    val intentos: Int = 0,
    val ultimoError: String? = null,
    val enviadoEn: Long? = null,
    val confirmadoEn: Long? = null,
    val eliminadoEn: Long? = null,
    val checksum: String? = null,
) {
    val duracionS: Long get() = ((fin ?: System.currentTimeMillis()) - inicio) / 1000

    fun aJson(): JSONObject = JSONObject().apply {
        put("id", id); put("inicio", inicio); put("fin", fin ?: JSONObject.NULL); put("modo", modo)
        put("puntos", puntos); put("puntos_precisos", puntosPrecisos); put("distancia_m", distanciaM)
        put("vel_media_kmh", velMediaKmh ?: JSONObject.NULL); put("vel_max_kmh", velMaxKmh ?: JSONObject.NULL)
        put("precision_media_m", precisionMediaM ?: JSONObject.NULL)
        put("estado", estado.name); put("intentos", intentos); put("ultimo_error", ultimoError ?: JSONObject.NULL)
        put("enviado_en", enviadoEn ?: JSONObject.NULL); put("confirmado_en", confirmadoEn ?: JSONObject.NULL)
        put("eliminado_en", eliminadoEn ?: JSONObject.NULL); put("checksum", checksum ?: JSONObject.NULL)
    }

    companion object {
        private fun JSONObject.largo(k: String): Long? = if (isNull(k) || !has(k)) null else getLong(k)
        private fun JSONObject.real(k: String): Double? = if (isNull(k) || !has(k)) null else getDouble(k)
        private fun JSONObject.texto(k: String): String? = if (isNull(k) || !has(k)) null else getString(k)

        fun deJson(o: JSONObject) = MetaRecorrido(
            id = o.getString("id"), inicio = o.getLong("inicio"), fin = o.largo("fin"),
            modo = o.optString("modo", "auto"), puntos = o.optInt("puntos"), puntosPrecisos = o.optInt("puntos_precisos"),
            distanciaM = o.optDouble("distancia_m", 0.0), velMediaKmh = o.real("vel_media_kmh"),
            velMaxKmh = o.real("vel_max_kmh"), precisionMediaM = o.real("precision_media_m"),
            estado = runCatching { EstadoSync.valueOf(o.getString("estado")) }.getOrDefault(EstadoSync.PENDIENTE),
            intentos = o.optInt("intentos"), ultimoError = o.texto("ultimo_error"),
            enviadoEn = o.largo("enviado_en"), confirmadoEn = o.largo("confirmado_en"),
            eliminadoEn = o.largo("eliminado_en"), checksum = o.texto("checksum"),
        )
    }
}

// ==========================================================
// ALMACENAMIENTO LOCAL (archivos privados de la app)
// ==========================================================

class Almacen(context: Context) {

    private val carpeta = File(context.applicationContext.filesDir, "recorridos").apply { mkdirs() }
    private val subidosV1 = File(carpeta, "subidos")

    private fun puntosArchivo(id: String) = File(carpeta, "$id.jsonl")
    private fun metaArchivo(id: String) = File(carpeta, "$id.meta.json")
    private fun finV1(id: String) = File(carpeta, "$id.fin")

    fun nuevo(modo: String): MetaRecorrido = synchronized(CANDADO) {
        val m = MetaRecorrido(id = UUID.randomUUID().toString(), inicio = System.currentTimeMillis(), modo = modo)
        escribirMeta(m)
        m
    }

    fun agregarPunto(id: String, p: PuntoGps) = synchronized(CANDADO) {
        puntosArchivo(id).appendText(p.aJson().toString() + "\n")
    }

    fun meta(id: String): MetaRecorrido? = synchronized(CANDADO) {
        val f = metaArchivo(id)
        if (!f.exists()) null else runCatching { MetaRecorrido.deJson(JSONObject(f.readText())) }.getOrNull()
    }

    fun guardar(m: MetaRecorrido) = synchronized(CANDADO) { escribirMeta(m) }

    private fun escribirMeta(m: MetaRecorrido) {
        // Escritura atómica: archivo temporal + renombrado.
        val tmp = File(carpeta, "${m.id}.meta.tmp")
        tmp.writeText(m.aJson().toString())
        if (!tmp.renameTo(metaArchivo(m.id))) {
            metaArchivo(m.id).writeText(m.aJson().toString())
            tmp.delete()
        }
    }

    fun actualizar(id: String, cambio: (MetaRecorrido) -> MetaRecorrido): MetaRecorrido? = synchronized(CANDADO) {
        val m = meta(id) ?: return@synchronized null
        val n = cambio(m)
        escribirMeta(n)
        n
    }

    fun puntos(id: String): List<PuntoGps> = synchronized(CANDADO) {
        val f = puntosArchivo(id)
        if (!f.exists()) return@synchronized emptyList()
        f.readLines().filter { it.isNotBlank() }.mapNotNull { runCatching { PuntoGps.deJson(JSONObject(it)) }.getOrNull() }
    }

    fun tienePuntosLocales(id: String) = puntosArchivo(id).exists()

    fun listar(): List<MetaRecorrido> = synchronized(CANDADO) {
        carpeta.listFiles { f -> f.isFile && f.name.endsWith(".meta.json") }
            ?.mapNotNull { runCatching { MetaRecorrido.deJson(JSONObject(it.readText())) }.getOrNull() }
            ?.sortedByDescending { it.inicio } ?: emptyList()
    }

    fun pendientes(): List<MetaRecorrido> = listar().filter { it.estado.requiereEnvio }.sortedBy { it.inicio }

    /** Cierra el recorrido y calcula su resumen. Devuelve null si no tenía puntos. */
    fun finalizar(id: String, fin: Long): MetaRecorrido? = synchronized(CANDADO) {
        val m = meta(id) ?: return@synchronized null
        val pts = puntos(id)
        if (pts.isEmpty()) {
            metaArchivo(id).delete()
            puntosArchivo(id).delete()
            return@synchronized null
        }
        val n = resumir(m, pts).copy(fin = maxOf(fin, pts.last().timestamp), estado = EstadoSync.PENDIENTE)
        escribirMeta(n)
        n
    }

    private fun resumir(m: MetaRecorrido, pts: List<PuntoGps>): MetaRecorrido {
        val precisos = pts.filter { (it.precision ?: 999f) <= 25f }
        var dist = 0.0
        precisos.zipWithNext { a, b -> dist += Geo.distanciaM(a.lat, a.lon, b.lat, b.lon) }
        val vels = pts.mapNotNull { it.velocidad?.toDouble()?.times(3.6) }
        val precs = pts.mapNotNull { it.precision?.toDouble() }
        return m.copy(
            puntos = pts.size, puntosPrecisos = precisos.size, distanciaM = dist,
            velMediaKmh = vels.takeIf { it.isNotEmpty() }?.average(), velMaxKmh = vels.maxOrNull(),
            precisionMediaM = precs.takeIf { it.isNotEmpty() }?.average(),
            checksum = Checksum.de(pts.map { PuntoCanonico(it.timestamp, it.lat, it.lon) }),
        )
    }

    /** Cuerpo JSON para POST /api/v1/recorridos (mismo orden que el archivo). */
    fun cuerpoEnvio(m: MetaRecorrido, versionApp: String): JSONObject? = synchronized(CANDADO) {
        val pts = puntos(m.id)
        if (pts.isEmpty()) return@synchronized null
        val arreglo = JSONArray()
        pts.forEach { arreglo.put(it.aJson()) }
        JSONObject().apply {
            put("id", m.id)
            put("inicio", pts.first().timestamp)
            put("fin", m.fin ?: pts.last().timestamp)
            put("simulado", false)
            put("modo", m.modo)
            put("version_app", versionApp)
            put("n_puntos", pts.size)
            put("checksum", Checksum.de(pts.map { PuntoCanonico(it.timestamp, it.lat, it.lon) }))
            put("puntos", arreglo)
        }
    }

    /** Borra los puntos locales; el resumen queda en el historial. */
    fun eliminarPuntosLocales(id: String) = synchronized(CANDADO) {
        val m = meta(id) ?: return@synchronized
        if (m.estado != EstadoSync.CONFIRMADO) return@synchronized   // salvaguarda
        puntosArchivo(id).delete()
        escribirMeta(m.copy(estado = EstadoSync.ELIMINADO_LOCAL, eliminadoEn = System.currentTimeMillis()))
    }

    /** Recorridos que quedaron abiertos (app cerrada a la fuerza, batería agotada…). */
    fun recuperarInconclusos(activo: String?) = synchronized(CANDADO) {
        migrarV1(activo)
        listar().filter { it.estado == EstadoSync.GRABANDO && it.id != activo }.forEach { m ->
            val pts = puntos(m.id)
            finalizar(m.id, pts.lastOrNull()?.timestamp ?: m.inicio)
        }
        // Envíos interrumpidos a mitad de camino: se verificarán antes de reenviar.
        listar().filter { it.estado == EstadoSync.ENVIANDO }.forEach { escribirMeta(it.copy(estado = EstadoSync.SIN_CONFIRMAR)) }
    }

    /** Importa recorridos guardados por la versión 1 de la app. */
    private fun migrarV1(activo: String?) {
        carpeta.listFiles { f -> f.isFile && f.name.endsWith(".jsonl") }?.forEach { f ->
            val id = f.name.removeSuffix(".jsonl")
            if (!metaArchivo(id).exists() && id != activo) {
                val pts = puntos(id)
                if (pts.isNotEmpty()) {
                    val fin = finV1(id).takeIf { it.exists() }?.readText()?.trim()?.toLongOrNull() ?: pts.last().timestamp
                    escribirMeta(resumir(MetaRecorrido(id = id, inicio = pts.first().timestamp), pts)
                        .copy(fin = fin, estado = EstadoSync.PENDIENTE))
                }
                finV1(id).delete()
            }
        }
        // Los archivados por la v1 fueron aceptados por el servidor (ok + id).
        subidosV1.listFiles { f -> f.isFile && f.name.endsWith(".jsonl") }?.forEach { f ->
            val id = f.name.removeSuffix(".jsonl")
            val aceptadoEn = f.lastModified()
            if (!metaArchivo(id).exists() && f.renameTo(puntosArchivo(id))) {
                val pts = puntos(id)
                if (pts.isNotEmpty()) {
                    escribirMeta(resumir(MetaRecorrido(id = id, inicio = pts.first().timestamp), pts)
                        .copy(fin = pts.last().timestamp, estado = EstadoSync.CONFIRMADO, confirmadoEn = aceptadoEn))
                }
            }
        }
    }

    fun espacioBytes(): Long = carpeta.walkTopDown().filter { it.isFile }.sumOf { it.length() }

    companion object {
        private val CANDADO = Any()
    }
}
