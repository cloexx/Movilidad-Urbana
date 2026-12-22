package com.proyectopuno.recolector.servicio

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.location.Location
import android.os.Build
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.proyectopuno.recolector.MainActivity
import com.proyectopuno.recolector.R
import com.proyectopuno.recolector.datos.Almacen
import com.proyectopuno.recolector.datos.MetaRecorrido
import com.proyectopuno.recolector.datos.Preferencias
import com.proyectopuno.recolector.datos.PuntoGps
import com.proyectopuno.recolector.red.ClienteApi
import com.proyectopuno.recolector.sync.Planificador
import com.proyectopuno.recolector.sync.SyncEstado
import com.proyectopuno.recolector.sync.bateria
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

// ==========================================================
// ESTADO COMPARTIDO ENTRE EL SERVICIO Y LA INTERFAZ
// ==========================================================

data class Estado(
    val activo: Boolean = false,
    val idRecorrido: String? = null,
    val inicioMs: Long = 0L,
    val distanciaM: Double = 0.0,
    val puntos: Int = 0,
    val precisionM: Float? = null,
    val velocidadKmh: Float? = null,
    val altitudM: Double? = null,
    val ultimoFixMs: Long = 0L,
    val ruta: List<Pair<Double, Double>> = emptyList(),
    val ultimoFinalizado: String? = null,
) {
    fun gpsConectado(ahora: Long): Boolean =
        ultimoFixMs > 0 && ahora - ultimoFixMs < 10_000 && (precisionM ?: 999f) <= PRECISION_BUENA_M

    companion object { const val PRECISION_BUENA_M = 25f }
}

object EstadoRecorrido {
    private val _estado = MutableStateFlow(Estado())
    val estado: StateFlow<Estado> = _estado.asStateFlow()
    fun actualizar(cambio: (Estado) -> Estado) = _estado.update(cambio)
}

// ==========================================================
// SERVICIO EN PRIMER PLANO DE RECOLECCIÓN GPS
// ==========================================================

/**
 * Registra la ubicación SOLO durante un recorrido iniciado por el
 * participante. Al ser un servicio en primer plano con notificación
 * visible, sigue registrando con la pantalla apagada.
 */
class RecorridoService : Service() {

    private lateinit var fused: FusedLocationProviderClient
    private lateinit var almacen: Almacen
    private lateinit var prefs: Preferencias
    private var idRecorrido: String? = null
    private var ultimoBueno: Location? = null
    private var bloqueo: PowerManager.WakeLock? = null
    private val alcance = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private val callback = object : LocationCallback() {
        override fun onLocationResult(result: LocationResult) {
            val id = idRecorrido ?: return
            for (loc in result.locations) {
                almacen.agregarPunto(id, PuntoGps.desde(loc))
                val buena = loc.hasAccuracy() && loc.accuracy <= Estado.PRECISION_BUENA_M
                val salto = if (buena) ultimoBueno?.distanceTo(loc)?.toDouble() ?: 0.0 else 0.0
                if (buena) ultimoBueno = loc
                EstadoRecorrido.actualizar { e ->
                    e.copy(
                        distanciaM = e.distanciaM + salto,
                        puntos = e.puntos + 1,
                        precisionM = if (loc.hasAccuracy()) loc.accuracy else null,
                        velocidadKmh = if (loc.hasSpeed()) loc.speed * 3.6f else null,
                        altitudM = if (loc.hasAltitude()) loc.altitude else null,
                        ultimoFixMs = System.currentTimeMillis(),
                        ruta = (e.ruta + (loc.latitude to loc.longitude)).takeLast(3000),
                    )
                }
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        fused = LocationServices.getFusedLocationProviderClient(this)
        almacen = Almacen(this)
        prefs = Preferencias(this)
        crearCanal(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACCION_INICIAR -> iniciar(intent?.getStringExtra(EXTRA_MODO) ?: "auto", reanudar = null)
            ACCION_DETENER -> detener()
            null -> {
                // Android reinició el servicio: se reanuda el recorrido guardado.
                val pendiente = prefs.recorridoActivo
                if (pendiente != null && almacen.meta(pendiente) != null) iniciar(prefs.modoActivo, reanudar = pendiente)
                else detener()
            }
            else -> detener()
        }
        return START_STICKY
    }

    private fun iniciar(modo: String, reanudar: String?) {
        if (idRecorrido != null) return
        try {
            val tipo = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION else 0
            ServiceCompat.startForeground(this, NOTIF_ID, notificacion(), tipo)

            val meta: MetaRecorrido = reanudar?.let { almacen.meta(it) } ?: almacen.nuevo(modo)
            idRecorrido = meta.id
            prefs.recorridoActivo = meta.id
            prefs.modoActivo = modo
            ultimoBueno = null

            val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
            bloqueo = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "PunoEnMovimiento:recorrido").apply {
                setReferenceCounted(false)
                acquire(12 * 60 * 60 * 1000L)  // máximo 12 h por seguridad
            }

            val intervalo = prefs.intervaloGpsMs
            val pedido = LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, intervalo)
                .setMinUpdateIntervalMillis((intervalo / 2).coerceAtLeast(1000L))
                .setWaitForAccurateLocation(false)
                .build()

            EstadoRecorrido.actualizar {
                Estado(activo = true, idRecorrido = meta.id, inicioMs = if (reanudar != null) meta.inicio else System.currentTimeMillis())
            }

            fused.requestLocationUpdates(pedido, callback, Looper.getMainLooper()).addOnFailureListener { error ->
                Log.e(TAG, "Error al solicitar ubicación", error)
                if (idRecorrido == meta.id) detener()
            }
            latido()
        } catch (e: SecurityException) {
            Log.e(TAG, "Permiso de ubicación no disponible", e)
            detener()
        } catch (e: IllegalStateException) {
            Log.e(TAG, "No se pudo iniciar el servicio", e)
            detener()
        }
    }

    /** Heartbeat cada 5 minutos durante el recorrido (si hay Internet). */
    private fun latido() {
        alcance.launch {
            val api = ClienteApi(prefs)
            while (isActive && idRecorrido != null) {
                if (prefs.configurado) runCatching {
                    api.heartbeat(true, almacen.pendientes().size, bateria(this@RecorridoService))
                }
                delay(5 * 60 * 1000L)
            }
        }
    }

    private fun detener() {
        runCatching { fused.removeLocationUpdates(callback) }
        val id = idRecorrido
        val meta = id?.let { almacen.finalizar(it, System.currentTimeMillis()) }
        idRecorrido = null
        ultimoBueno = null
        prefs.recorridoActivo = null
        bloqueo?.let { if (it.isHeld) it.release() }
        bloqueo = null
        EstadoRecorrido.actualizar { it.copy(activo = false, idRecorrido = null, ultimoFinalizado = meta?.id ?: it.ultimoFinalizado) }
        SyncEstado.tocar()
        // Si hay Internet, se intenta enviar de inmediato; si no, queda pendiente.
        if (meta != null) Planificador.enviarAhora(this, "fin de recorrido")
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onDestroy() {
        if (idRecorrido != null) {
            runCatching { fused.removeLocationUpdates(callback) }
            // No se finaliza: si Android destruyó el servicio, START_STICKY lo
            // recreará y se reanudará el mismo recorrido (prefs.recorridoActivo).
            idRecorrido = null
            bloqueo?.let { if (it.isHeld) it.release() }
            EstadoRecorrido.actualizar { it.copy(activo = false) }
        }
        alcance.cancel()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun notificacion(): Notification {
        val abrir = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val parar = PendingIntent.getService(this, 1,
            Intent(this, RecorridoService::class.java).setAction(ACCION_DETENER), PendingIntent.FLAG_IMMUTABLE)
        return NotificationCompat.Builder(this, CANAL)
            .setContentTitle("Recorrido activo")
            .setContentText("Registrando ubicación GPS para Puno en movimiento")
            .setSmallIcon(R.drawable.ic_notificacion)
            .setColor(0xFF2DD4BF.toInt())
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setContentIntent(abrir)
            .addAction(R.drawable.ic_stop, "Finalizar", parar)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .build()
    }

    companion object {
        private const val TAG = "PunoEnMovimiento"
        const val CANAL = "recorridos"
        private const val NOTIF_ID = 1
        private const val ACCION_INICIAR = "iniciar"
        private const val ACCION_DETENER = "detener"
        private const val EXTRA_MODO = "modo"

        fun crearCanal(ctx: Context) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val canal = NotificationChannel(CANAL, "Recorridos", NotificationManager.IMPORTANCE_LOW)
                canal.description = "Aviso visible mientras se registra un recorrido GPS"
                ctx.getSystemService(NotificationManager::class.java).createNotificationChannel(canal)
            }
        }

        fun iniciar(ctx: Context, modo: String) {
            ContextCompat.startForegroundService(ctx,
                Intent(ctx, RecorridoService::class.java).setAction(ACCION_INICIAR).putExtra(EXTRA_MODO, modo))
        }

        fun detener(ctx: Context) {
            ctx.startService(Intent(ctx, RecorridoService::class.java).setAction(ACCION_DETENER))
        }
    }
}
