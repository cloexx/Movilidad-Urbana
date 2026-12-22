package com.proyectopuno.recolector.datos

import android.content.Context
import android.content.SharedPreferences
import com.proyectopuno.recolector.BuildConfig
import java.security.SecureRandom

/**
 * Configuración local del participante.
 *
 * El identificador del dispositivo es SEUDÓNIMO: se genera al azar en el
 * teléfono y no contiene IMEI, número telefónico, nombre ni modelo.
 */
class Preferencias(context: Context) {

    private val p: SharedPreferences =
        context.applicationContext.getSharedPreferences("puno_movimiento", Context.MODE_PRIVATE)

    // ---------------- Servidor ----------------
    var servidor: String
        get() = p.getString("servidor", null) ?: BuildConfig.SERVIDOR_POR_DEFECTO
        set(v) = p.edit().putString("servidor", v.trim().trimEnd('/')).apply()

    var claveProyecto: String
        get() = p.getString("clave", null) ?: BuildConfig.CLAVE_POR_DEFECTO
        set(v) = p.edit().putString("clave", v.trim()).apply()

    var token: String?
        get() = p.getString("token", null)
        set(v) = p.edit().putString("token", v).apply()

    val configurado: Boolean get() = servidor.isNotBlank() && claveProyecto.isNotBlank()

    // ---------------- Identidad seudónima ----------------
    val dispositivoId: String
        get() {
            p.getString("dispositivo", null)?.let { return it }
            val alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
            val rnd = SecureRandom()
            val id = "PM-" + (1..4).joinToString("") { alfabeto[rnd.nextInt(alfabeto.length)].toString() } +
                "-" + (1..4).joinToString("") { alfabeto[rnd.nextInt(alfabeto.length)].toString() }
            p.edit().putString("dispositivo", id).apply()
            return id
        }

    var alias: String
        get() = p.getString("alias", "") ?: ""
        set(v) = p.edit().putString("alias", v.trim()).apply()

    var codigoParticipante: String
        get() = p.getString("codigo", "") ?: ""
        set(v) = p.edit().putString("codigo", v.trim()).apply()

    var tipoVehiculo: String
        get() = p.getString("vehiculo", "auto") ?: "auto"
        set(v) = p.edit().putString("vehiculo", v).apply()

    var registrado: Boolean
        get() = p.getBoolean("registrado", false)
        set(v) = p.edit().putBoolean("registrado", v).apply()

    var bienvenidaVista: Boolean
        get() = p.getBoolean("bienvenida", false)
        set(v) = p.edit().putBoolean("bienvenida", v).apply()

    // ---------------- Consentimiento ----------------
    var consentimientoVersion: Int
        get() = p.getInt("consentimiento_version", migrarConsentimientoV1())
        set(v) = p.edit().putInt("consentimiento_version", v).apply()

    var consentimientoFecha: Long
        get() = p.getLong("consentimiento_fecha", 0L)
        set(v) = p.edit().putLong("consentimiento_fecha", v).apply()

    val consentimientoVigente: Boolean get() = consentimientoVersion >= VERSION_CONSENTIMIENTO

    // ---------------- Recolección y sincronización ----------------
    var intervaloGpsMs: Long
        get() = p.getLong("intervalo_gps", 2000L)
        set(v) = p.edit().putLong("intervalo_gps", v.coerceIn(1000L, 30_000L)).apply()

    var syncDias: Int
        get() = p.getInt("sync_dias", 7)
        set(v) = p.edit().putInt("sync_dias", v.coerceIn(1, 30)).apply()

    var retencionDias: Int
        get() = p.getInt("retencion_dias", 3)
        set(v) = p.edit().putInt("retencion_dias", v.coerceIn(0, 60)).apply()

    var soloWifi: Boolean
        get() = p.getBoolean("solo_wifi", false)
        set(v) = p.edit().putBoolean("solo_wifi", v).apply()

    var ultimoEnvioOk: Long
        get() = p.getLong("ultimo_envio_ok", 0L)
        set(v) = p.edit().putLong("ultimo_envio_ok", v).apply()

    var ultimoIntento: Long
        get() = p.getLong("ultimo_intento", 0L)
        set(v) = p.edit().putLong("ultimo_intento", v).apply()

    var ultimoResultado: String
        get() = p.getString("ultimo_resultado", "") ?: ""
        set(v) = p.edit().putString("ultimo_resultado", v).apply()

    /** Recorrido en curso (permite reanudar si Android reinicia el servicio). */
    var recorridoActivo: String?
        get() = p.getString("recorrido_activo", null)
        set(v) = p.edit().putString("recorrido_activo", v).apply()

    var modoActivo: String
        get() = p.getString("modo_activo", "auto") ?: "auto"
        set(v) = p.edit().putString("modo_activo", v).apply()

    /** Si el participante eligió otro intervalo, la política del servidor no lo cambia. */
    var intervaloPersonalizado: Boolean
        get() = p.getBoolean("intervalo_personalizado", false)
        set(v) = p.edit().putBoolean("intervalo_personalizado", v).apply()

    fun aplicarPolitica(syncDias: Int?, retencionDias: Int?, intervaloMs: Long?) {
        syncDias?.let { this.syncDias = it }
        retencionDias?.let { this.retencionDias = it }
        if (!intervaloPersonalizado) intervaloMs?.let { this.intervaloGpsMs = it }
    }

    /** La versión 1 guardaba el consentimiento en otro archivo. */
    private fun migrarConsentimientoV1(): Int = 0

    companion object {
        /** Versión 2: incluye envío automático, seudónimo y retención de 3 días. */
        const val VERSION_CONSENTIMIENTO = 2
    }
}
