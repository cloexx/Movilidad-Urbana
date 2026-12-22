package com.proyectopuno.recolector.red

import android.os.Build
import com.proyectopuno.recolector.BuildConfig
import com.proyectopuno.recolector.datos.Preferencias
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/** Respuesta HTTP simplificada. [codigo] = -1 si no hubo conexión. */
data class Respuesta(val codigo: Int, val cuerpo: JSONObject?, val error: String? = null) {
    val ok: Boolean get() = codigo in 200..299
    val sinConexion: Boolean get() = codigo == -1

    /** Mensaje legible para el participante. */
    fun mensaje(): String = when {
        sinConexion -> "Sin conexión con el servidor (${error ?: "red no disponible"})"
        codigo == 401 -> "Credenciales no válidas: revisa la clave del proyecto"
        codigo == 403 -> cuerpo?.optString("detail")?.takeIf { it.isNotBlank() } ?: "Acceso denegado"
        codigo == 409 -> "El servidor ya tiene otro recorrido con ese identificador"
        codigo == 413 -> "Recorrido demasiado grande"
        codigo == 422 -> "Datos rechazados: ${cuerpo?.optString("detail") ?: "formato no válido"}"
        codigo >= 500 -> "Error interno del servidor ($codigo)"
        else -> cuerpo?.optString("detail")?.takeIf { it.isNotBlank() } ?: "Respuesta HTTP $codigo"
    }
}

/** Cliente HTTPS del servidor central (sin dependencias externas). */
class ClienteApi(private val prefs: Preferencias) {

    private fun cabeceras(con: HttpURLConnection, conToken: Boolean) {
        con.setRequestProperty("X-API-Key", prefs.claveProyecto)
        con.setRequestProperty("User-Agent", "PunoEnMovimiento/${BuildConfig.VERSION_NAME}")
        if (conToken) {
            con.setRequestProperty("X-Dispositivo", prefs.dispositivoId)
            con.setRequestProperty("Authorization", "Bearer ${prefs.token ?: ""}")
        }
    }

    private fun peticion(
        metodo: String,
        ruta: String,
        cuerpo: JSONObject? = null,
        conToken: Boolean = true,
        base: String = prefs.servidor,
        timeoutLecturaMs: Int = 60_000,
    ): Respuesta {
        if (base.isBlank()) return Respuesta(-1, null, "servidor no configurado")
        var con: HttpURLConnection? = null
        return try {
            val c = (URL(base.trimEnd('/') + ruta).openConnection() as HttpURLConnection).apply {
                requestMethod = metodo
                connectTimeout = 15_000
                readTimeout = timeoutLecturaMs
                instanceFollowRedirects = false
                useCaches = false
                setRequestProperty("Accept", "application/json")
            }
            con = c
            cabeceras(c, conToken)
            if (cuerpo != null) {
                val bytes = cuerpo.toString().toByteArray(Charsets.UTF_8)
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                c.setFixedLengthStreamingMode(bytes.size)
                c.outputStream.use { it.write(bytes) }
            }
            val codigo = c.responseCode
            val flujo = if (codigo in 200..299) c.inputStream else c.errorStream
            val texto = flujo?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            Respuesta(codigo, runCatching { JSONObject(texto) }.getOrNull())
        } catch (e: IOException) {
            Respuesta(-1, null, e.message ?: e.javaClass.simpleName)
        } catch (e: IllegalArgumentException) {
            Respuesta(-1, null, "dirección no válida")
        } finally {
            con?.disconnect()
        }
    }

    fun salud(base: String = prefs.servidor) = peticion("GET", "/api/v1/salud", conToken = false, base = base)

    fun registrar(): Respuesta {
        val cuerpo = JSONObject().apply {
            put("dispositivo_id", prefs.dispositivoId)
            put("tipo_vehiculo", prefs.tipoVehiculo)
            if (prefs.alias.isNotBlank()) put("alias", prefs.alias)
            if (prefs.codigoParticipante.isNotBlank()) put("codigo_participante", prefs.codigoParticipante)
            put("version_app", BuildConfig.VERSION_NAME)
            put("android_sdk", Build.VERSION.SDK_INT)
            put("consentimiento_version", prefs.consentimientoVersion)
            put("consentimiento_fecha", prefs.consentimientoFecha)
        }
        val r = peticion("POST", "/api/v1/dispositivos/registro", cuerpo, conToken = false)
        if (r.ok) {
            r.cuerpo?.optString("token")?.takeIf { it.isNotBlank() }?.let { prefs.token = it }
            prefs.registrado = true
            aplicarPolitica(r.cuerpo?.optJSONObject("politica"))
        }
        return r
    }

    fun heartbeat(enRecorrido: Boolean, pendientes: Int, bateria: Int?): Respuesta {
        val cuerpo = JSONObject().apply {
            put("en_recorrido", enRecorrido)
            put("pendientes", pendientes)
            if (bateria != null) put("bateria", bateria)
            put("version_app", BuildConfig.VERSION_NAME)
        }
        val r = conReintentoRegistro { peticion("POST", "/api/v1/heartbeat", cuerpo, timeoutLecturaMs = 20_000) }
        if (r.ok) aplicarPolitica(r.cuerpo?.optJSONObject("politica"))
        return r
    }

    fun subir(cuerpo: JSONObject): Respuesta =
        conReintentoRegistro { peticion("POST", "/api/v1/recorridos", cuerpo, timeoutLecturaMs = 120_000) }

    fun verificar(id: String): Respuesta = conReintentoRegistro {
        peticion("GET", "/api/v1/recorridos/${URLEncoder.encode(id, "UTF-8")}/verificacion")
    }

    /** Si el token no es válido (servidor reinstalado, app reinstalada) se registra de nuevo una vez. */
    private fun conReintentoRegistro(accion: () -> Respuesta): Respuesta {
        if (prefs.token == null) {
            val reg = registrar()
            if (!reg.ok) return reg
        }
        val r = accion()
        if (r.codigo == 401) {
            val reg = registrar()
            if (!reg.ok) return reg
            return accion()
        }
        return r
    }

    private fun aplicarPolitica(p: JSONObject?) {
        if (p == null) return
        prefs.aplicarPolitica(
            p.optInt("sync_dias").takeIf { it > 0 },
            if (p.has("retencion_dias")) p.optInt("retencion_dias") else null,
            p.optLong("intervalo_gps_ms").takeIf { it > 0 },
        )
    }
}
