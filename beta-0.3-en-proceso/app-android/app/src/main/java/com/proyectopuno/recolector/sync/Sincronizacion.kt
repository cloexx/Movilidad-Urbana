package com.proyectopuno.recolector.sync

import android.content.Context
import android.os.BatteryManager
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.proyectopuno.recolector.BuildConfig
import com.proyectopuno.recolector.datos.Almacen
import com.proyectopuno.recolector.datos.MetaRecorrido
import com.proyectopuno.recolector.datos.Preferencias
import com.proyectopuno.recolector.nucleo.EstadoSync
import com.proyectopuno.recolector.nucleo.Retencion
import com.proyectopuno.recolector.red.ClienteApi
import com.proyectopuno.recolector.servicio.EstadoRecorrido
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.util.concurrent.TimeUnit

// ==========================================================
// ESTADO OBSERVABLE PARA LA INTERFAZ
// ==========================================================

data class EstadoSincronizacion(
    val ejecutando: Boolean = false,
    val actual: Int = 0,
    val total: Int = 0,
    val mensaje: String = "",
)

object SyncEstado {
    private val _estado = MutableStateFlow(EstadoSincronizacion())
    val estado: StateFlow<EstadoSincronizacion> = _estado.asStateFlow()
    fun publicar(e: EstadoSincronizacion) { _estado.value = e }

    /** Se incrementa cada vez que cambia el almacén local (refresca listas). */
    val version = MutableStateFlow(0L)
    fun tocar() { version.value = System.currentTimeMillis() }
}

data class ResultadoSync(
    val confirmados: Int,
    val conError: Int,
    val sinConexion: Boolean,
    val eliminadosLocal: Int,
    val pendientesRestantes: Int,
    val mensaje: String,
)

// ==========================================================
// SINCRONIZADOR
// ==========================================================

object Sincronizador {

    private val mutex = Mutex()

    suspend fun sincronizar(ctx: Context, motivo: String): ResultadoSync = withContext(Dispatchers.IO) {
        mutex.withLock { ejecutar(ctx.applicationContext, motivo) }
    }

    private fun ejecutar(ctx: Context, motivo: String): ResultadoSync {
        val prefs = Preferencias(ctx)
        val almacen = Almacen(ctx)
        val api = ClienteApi(prefs)
        val activo = if (EstadoRecorrido.estado.value.activo) prefs.recorridoActivo else null
        almacen.recuperarInconclusos(activo)

        // 1) Retención: se ejecuta incluso sin Internet.
        val eliminados = aplicarRetencion(almacen, prefs)

        if (!prefs.configurado) {
            return terminar(prefs, ResultadoSync(0, 0, false, eliminados, almacen.pendientes().size,
                "Configura la dirección del servidor en Configuración"))
        }

        val pendientes = almacen.pendientes().filter { it.id != activo }
        prefs.ultimoIntento = System.currentTimeMillis()
        if (pendientes.isEmpty()) {
            return terminar(prefs, ResultadoSync(0, 0, false, eliminados, 0, "No hay recorridos pendientes"))
        }

        var confirmados = 0
        var errores = 0
        var sinConexion = false
        pendientes.forEachIndexed { i, original ->
            SyncEstado.publicar(EstadoSincronizacion(true, i + 1, pendientes.size, "Enviando recorrido ${i + 1} de ${pendientes.size}…"))
            val anterior = original.estado
            almacen.actualizar(original.id) { it.copy(estado = EstadoSync.ENVIANDO) }
            SyncEstado.tocar()
            val meta = almacen.meta(original.id) ?: return@forEachIndexed

            // 2) Si un envío anterior pudo llegar sin respuesta, primero se verifica.
            if (anterior == EstadoSync.SIN_CONFIRMAR) {
                val v = api.verificar(meta.id)
                val cv = v.cuerpo
                if (v.ok && cv != null && cv.optBoolean("existe") && coincide(meta, cv.optString("checksum_servidor"), cv.optInt("puntos_guardados"))) {
                    confirmar(almacen, meta); confirmados++
                    return@forEachIndexed
                }
                if (v.sinConexion) {
                    sinConexion = true
                    marcar(almacen, meta, EstadoSync.SIN_CONFIRMAR, v.mensaje())
                    return@forEachIndexed
                }
            }

            // 3) Envío (idempotente en el servidor).
            val cuerpo = almacen.cuerpoEnvio(meta, BuildConfig.VERSION_NAME)
            if (cuerpo == null) {
                marcar(almacen, meta, EstadoSync.ERROR, "El recorrido no tiene puntos en el teléfono"); errores++
                return@forEachIndexed
            }
            val r = api.subir(cuerpo)
            val cr = r.cuerpo
            when {
                r.ok && cr != null && cr.optBoolean("confirmado") &&
                    coincide(meta, cr.optString("checksum_servidor"), cr.optInt("puntos_guardados")) -> {
                    confirmar(almacen, meta); confirmados++
                }
                r.ok -> { marcar(almacen, meta, EstadoSync.SIN_CONFIRMAR, "El servidor respondió pero no confirmó todos los puntos"); errores++ }
                r.sinConexion || r.codigo >= 500 || r.codigo == 429 -> {
                    sinConexion = sinConexion || r.sinConexion
                    marcar(almacen, meta, EstadoSync.SIN_CONFIRMAR, r.mensaje())
                }
                else -> { marcar(almacen, meta, EstadoSync.ERROR, r.mensaje()); errores++ }
            }
        }
        val restantes = almacen.pendientes().size
        if (confirmados > 0 && restantes == 0) prefs.ultimoEnvioOk = System.currentTimeMillis()
        val msg = buildString {
            append("$confirmados confirmados")
            if (errores > 0) append(" · $errores con error")
            if (sinConexion) append(" · sin conexión, se reintentará")
            if (restantes > 0) append(" · $restantes pendientes")
        }
        return terminar(prefs, ResultadoSync(confirmados, errores, sinConexion, eliminados, restantes, msg), motivo)
    }

    private fun coincide(meta: MetaRecorrido, checksumServidor: String?, puntosServidor: Int): Boolean =
        meta.checksum != null && meta.checksum == checksumServidor && meta.puntos == puntosServidor

    private fun confirmar(almacen: Almacen, meta: MetaRecorrido) {
        almacen.actualizar(meta.id) {
            it.copy(estado = EstadoSync.CONFIRMADO, confirmadoEn = System.currentTimeMillis(),
                enviadoEn = System.currentTimeMillis(), intentos = it.intentos + 1, ultimoError = null)
        }
        SyncEstado.tocar()
    }

    private fun marcar(almacen: Almacen, meta: MetaRecorrido, estado: EstadoSync, error: String) {
        almacen.actualizar(meta.id) {
            it.copy(estado = estado, ultimoError = error, intentos = it.intentos + 1, enviadoEn = System.currentTimeMillis())
        }
        SyncEstado.tocar()
    }

    /** Elimina del teléfono los puntos confirmados hace más de N días. */
    fun aplicarRetencion(almacen: Almacen, prefs: Preferencias): Int {
        val ahora = System.currentTimeMillis()
        var n = 0
        almacen.listar().filter { Retencion.debeEliminar(it.estado, it.confirmadoEn, ahora, prefs.retencionDias) }.forEach {
            almacen.eliminarPuntosLocales(it.id); n++
        }
        if (n > 0) SyncEstado.tocar()
        return n
    }

    private fun terminar(prefs: Preferencias, r: ResultadoSync, motivo: String = ""): ResultadoSync {
        prefs.ultimoResultado = r.mensaje + if (motivo.isNotBlank()) " ($motivo)" else ""
        SyncEstado.publicar(EstadoSincronizacion(false, 0, 0, r.mensaje))
        SyncEstado.tocar()
        return r
    }
}

// ==========================================================
// TRABAJOS EN SEGUNDO PLANO (WorkManager)
// ==========================================================

class TrabajoSync(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result {
        val motivo = inputData.getString("motivo") ?: "automático"
        val r = Sincronizador.sincronizar(applicationContext, motivo)
        // Sin conexión o error temporal: WorkManager reintenta cuando vuelva la red.
        return if (r.sinConexion && r.pendientesRestantes > 0 && runAttemptCount < 20) Result.retry() else Result.success()
    }
}

class TrabajoMantenimiento(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val prefs = Preferencias(applicationContext)
        val almacen = Almacen(applicationContext)
        val activo = if (EstadoRecorrido.estado.value.activo) prefs.recorridoActivo else null
        almacen.recuperarInconclusos(activo)
        Sincronizador.aplicarRetencion(almacen, prefs)
        val pendientes = almacen.pendientes().size
        if (pendientes > 0 && Retencion.tocaEnvio(prefs.ultimoEnvioOk, System.currentTimeMillis(), prefs.syncDias)) {
            Planificador.enviarAhora(applicationContext, "semanal")
        }
        if (prefs.configurado) {
            ClienteApi(prefs).heartbeat(EstadoRecorrido.estado.value.activo, pendientes, bateria(applicationContext))
        }
        Result.success()
    }
}

fun bateria(ctx: Context): Int? {
    val bm = ctx.getSystemService(Context.BATTERY_SERVICE) as? BatteryManager ?: return null
    val nivel = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
    return if (nivel in 0..100) nivel else null
}

object Planificador {

    private fun restricciones(prefs: Preferencias) = Constraints.Builder()
        .setRequiredNetworkType(if (prefs.soloWifi) NetworkType.UNMETERED else NetworkType.CONNECTED)
        .build()

    /** Programa el envío automático cada N días y el mantenimiento diario. */
    fun programar(ctx: Context) {
        val prefs = Preferencias(ctx)
        val wm = WorkManager.getInstance(ctx)
        val sync = PeriodicWorkRequestBuilder<TrabajoSync>(prefs.syncDias.toLong(), TimeUnit.DAYS)
            .setConstraints(restricciones(prefs))
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 15, TimeUnit.MINUTES)
            .addTag("sync")
            .build()
        wm.enqueueUniquePeriodicWork("sync_periodico", ExistingPeriodicWorkPolicy.UPDATE, sync)
        val mant = PeriodicWorkRequestBuilder<TrabajoMantenimiento>(12, TimeUnit.HOURS)
            .addTag("mantenimiento")
            .build()
        wm.enqueueUniquePeriodicWork("mantenimiento", ExistingPeriodicWorkPolicy.KEEP, mant)
    }

    /** Envío inmediato (botón «Enviar ahora» o fin de un recorrido con conexión). */
    fun enviarAhora(ctx: Context, motivo: String = "manual") {
        val prefs = Preferencias(ctx)
        val req = OneTimeWorkRequestBuilder<TrabajoSync>()
            .setConstraints(restricciones(prefs))
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 1, TimeUnit.MINUTES)
            .setInputData(androidx.work.workDataOf("motivo" to motivo))
            .addTag("sync")
            .build()
        WorkManager.getInstance(ctx).enqueueUniqueWork("sync_ahora", ExistingWorkPolicy.REPLACE, req)
    }
}
