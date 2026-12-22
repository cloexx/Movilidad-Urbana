package com.proyectopuno.recolector.nucleo

// ==========================================================
// LÓGICA PURA (sin dependencias de Android): se prueba con JUnit
// ==========================================================

import java.security.MessageDigest
import java.util.Locale
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/** Punto mínimo para la suma de verificación. */
data class PuntoCanonico(val timestamp: Long, val lat: Double, val lon: Double)

object Checksum {

    /** Coordenada en enteros de 1e-7 grados (igual que el servidor Python). */
    fun e7(valor: Double): Long = Math.round(valor * 1e7)

    /**
     * SHA-256 de la secuencia "timestamp:lat_e7:lon_e7" unida por saltos de
     * línea. El servidor calcula la misma cadena: si coincide, el recorrido
     * quedó guardado completo y se puede confirmar.
     */
    fun de(puntos: List<PuntoCanonico>): String {
        val md = MessageDigest.getInstance("SHA-256")
        puntos.forEachIndexed { i, p ->
            if (i > 0) md.update('\n'.code.toByte())
            md.update("${p.timestamp}:${e7(p.lat)}:${e7(p.lon)}".toByteArray(Charsets.UTF_8))
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }
}

/** Estados de sincronización de un recorrido en el teléfono. */
enum class EstadoSync(val etiqueta: String) {
    GRABANDO("Grabando"),
    PENDIENTE("Pendiente de envío"),
    ENVIANDO("Enviando"),
    SIN_CONFIRMAR("Enviado, sin confirmar"),
    CONFIRMADO("Confirmado por el servidor"),
    ERROR("Error de sincronización"),
    ELIMINADO_LOCAL("Confirmado · eliminado del teléfono");

    /** Datos que todavía deben viajar al servidor. */
    val requiereEnvio: Boolean get() = this == PENDIENTE || this == SIN_CONFIRMAR || this == ERROR || this == ENVIANDO
}

object Retencion {

    const val DIA_MS = 86_400_000L

    /**
     * Un recorrido solo se elimina del teléfono si el servidor confirmó su
     * recepción hace al menos [dias] días. Pendientes, enviados sin
     * confirmar y con error NUNCA se eliminan.
     */
    fun debeEliminar(estado: EstadoSync, confirmadoEn: Long?, ahora: Long, dias: Int): Boolean {
        if (estado != EstadoSync.CONFIRMADO) return false
        if (confirmadoEn == null || confirmadoEn <= 0L) return false
        if (dias < 0) return false
        return ahora - confirmadoEn >= dias * DIA_MS
    }

    /** ¿Toca el envío automático? (cada [dias] días desde el último éxito). */
    fun tocaEnvio(ultimoEnvio: Long, ahora: Long, dias: Int): Boolean =
        ultimoEnvio <= 0L || ahora - ultimoEnvio >= dias * DIA_MS
}

object Geo {
    /** Distancia en metros (haversine). */
    fun distanciaM(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val r = 6_371_000.0
        val p1 = Math.toRadians(lat1)
        val p2 = Math.toRadians(lat2)
        val dp = Math.toRadians(lat2 - lat1)
        val dl = Math.toRadians(lon2 - lon1)
        val a = sin(dp / 2) * sin(dp / 2) + cos(p1) * cos(p2) * sin(dl / 2) * sin(dl / 2)
        return 2 * r * asin(min(1.0, sqrt(a)))
    }
}

object Formato {
    fun duracion(segundos: Long): String {
        val s = segundos.coerceAtLeast(0)
        return String.format(Locale.US, "%02d:%02d:%02d", s / 3600, s % 3600 / 60, s % 60)
    }

    fun km(metros: Double): String = String.format(Locale.US, "%.2f km", metros / 1000)

    fun velocidad(kmh: Double?): String = if (kmh == null) "—" else String.format(Locale.US, "%.1f km/h", kmh)

    /** Valida la URL del servidor: HTTPS obligatorio salvo pruebas locales. */
    fun validarServidor(url: String, permitirLocal: Boolean): String? {
        val u = url.trim().trimEnd('/')
        if (u.isEmpty()) return "Escribe la dirección del servidor"
        val local = u.startsWith("http://127.0.0.1") || u.startsWith("http://10.0.2.2") || u.startsWith("http://localhost")
        if (local && !permitirLocal) return "127.0.0.1 solo funciona en la misma computadora. Usa la dirección pública HTTPS."
        if (!u.startsWith("https://") && !local) return "La dirección debe empezar con https://"
        if (u.length < 12) return "Dirección incompleta"
        return null
    }

    /** Lee punomov://config?servidor=...&clave=... (o el texto pegado). */
    fun leerEnlace(texto: String): Pair<String, String>? {
        val t = texto.trim()
        val i = t.indexOf("punomov://config?")
        if (i < 0) return null
        val consulta = t.substring(i + "punomov://config?".length).substringBefore(' ')
        val pares = consulta.split('&').mapNotNull {
            val k = it.substringBefore('=', "")
            if (k.isEmpty()) null else k to java.net.URLDecoder.decode(it.substringAfter('='), "UTF-8")
        }.toMap()
        val servidor = pares["servidor"] ?: return null
        val clave = pares["clave"] ?: return null
        return servidor.trimEnd('/') to clave
    }
}
