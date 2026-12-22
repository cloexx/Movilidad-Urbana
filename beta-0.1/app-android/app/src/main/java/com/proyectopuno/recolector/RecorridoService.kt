package com.proyectopuno.recolector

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


class RecorridoService : Service() {

    private lateinit var fused: FusedLocationProviderClient

    private lateinit var almacen: AlmacenRecorridos

    private var idRecorrido: String? = null

    private var ultimoBueno: Location? = null


    // ======================================================
    // RECEPCION DE PUNTOS GPS
    // ======================================================

    private val callback = object : LocationCallback() {

        override fun onLocationResult(result: LocationResult) {

            val id = idRecorrido ?: return

            for (loc in result.locations) {

                // Guardar el punto GPS
                almacen.agregarPunto(
                    id,
                    PuntoGps.desde(loc)
                )


                // Comprobar la precision
                val buena = loc.hasAccuracy() &&
                        loc.accuracy <= Config.PRECISION_BUENA_M


                // Calcular distancia entre puntos precisos
                val salto = if (buena) {

                    ultimoBueno?.distanceTo(loc)
                        ?.toDouble() ?: 0.0

                } else {

                    0.0
                }


                if (buena) {

                    ultimoBueno = loc
                }


                // Actualizar el estado compartido
                EstadoRecorrido.actualizar { e ->

                    e.copy(

                        distanciaM = e.distanciaM + salto,

                        puntos = e.puntos + 1,

                        precisionM = if (loc.hasAccuracy())
                            loc.accuracy else null,

                        ultimoFixMs = System.currentTimeMillis(),

                        ruta = (
                                e.ruta +
                                        (loc.latitude to loc.longitude)
                                ).takeLast(2000)
                    )
                }
            }
        }
    }


    // ======================================================
    // CREACION DEL SERVICIO
    // ======================================================

    override fun onCreate() {

        super.onCreate()

        fused = LocationServices
            .getFusedLocationProviderClient(this)

        almacen = AlmacenRecorridos(this)

        crearCanal()
    }


    // ======================================================
    // RECEPCION DE ACCIONES
    // ======================================================

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {

        when (intent?.action) {

            ACCION_INICIAR -> iniciar()

            ACCION_DETENER -> detener()

            else -> detener()
        }

        return START_NOT_STICKY
    }


    // ======================================================
    // INICIAR RECORRIDO
    // ======================================================

    private fun iniciar() {

        if (idRecorrido != null) return


        val tipo = if (
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q
        ) {

            ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION

        } else {

            0
        }


        try {

            // Activar el servicio en primer plano
            ServiceCompat.startForeground(
                this,
                NOTIF_ID,
                notificacion(),
                tipo
            )


            // Crear identificador del recorrido
            val id = almacen.nuevo()

            idRecorrido = id

            ultimoBueno = null


            // Configurar frecuencia del GPS
            val pedido = LocationRequest.Builder(

                Priority.PRIORITY_HIGH_ACCURACY,

                Config.INTERVALO_MS

            ).setMinUpdateIntervalMillis(

                Config.INTERVALO_MIN_MS

            ).build()


            // Actualizar estado inicial
            EstadoRecorrido.actualizar {

                Estado(

                    activo = true,

                    idRecorrido = id,

                    inicioMs = System.currentTimeMillis()
                )
            }


            // Solicitar actualizaciones de ubicacion
            fused.requestLocationUpdates(

                pedido,

                callback,

                Looper.getMainLooper()

            ).addOnFailureListener { error ->

                Log.e(
                    "RutaPuno",
                    "Error al solicitar ubicacion",
                    error
                )

                if (idRecorrido == id) {

                    detener()
                }
            }

        } catch (e: SecurityException) {

            Log.e(
                "RutaPuno",
                "Permiso de ubicacion no disponible",
                e
            )

            detener()

        } catch (e: IllegalStateException) {

            Log.e(
                "RutaPuno",
                "No se pudo iniciar el servicio",
                e
            )

            detener()
        }
    }


    // ======================================================
    // DETENER RECORRIDO
    // ======================================================

    private fun detener() {

        fused.removeLocationUpdates(callback)


        idRecorrido?.let {

            almacen.finalizar(
                it,
                System.currentTimeMillis()
            )
        }


        idRecorrido = null

        ultimoBueno = null


        EstadoRecorrido.actualizar {

            it.copy(

                activo = false,

                idRecorrido = null
            )
        }


        ServiceCompat.stopForeground(

            this,

            ServiceCompat.STOP_FOREGROUND_REMOVE
        )


        stopSelf()
    }


    // ======================================================
    // DESTRUCCION DEL SERVICIO
    // ======================================================

    override fun onDestroy() {

        if (idRecorrido != null) {

            fused.removeLocationUpdates(callback)

            idRecorrido?.let {

                almacen.finalizar(
                    it,
                    System.currentTimeMillis()
                )
            }

            idRecorrido = null

            ultimoBueno = null

            EstadoRecorrido.actualizar {

                it.copy(

                    activo = false,

                    idRecorrido = null
                )
            }
        }

        super.onDestroy()
    }


    override fun onBind(intent: Intent?): IBinder? = null


    // ======================================================
    // CANAL DE NOTIFICACIONES
    // ======================================================

    private fun crearCanal() {

        if (
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
        ) {

            val canal = NotificationChannel(

                CANAL,

                "Recorridos",

                NotificationManager.IMPORTANCE_LOW
            )


            canal.description =
                "Registro de recorridos GPS activos"


            getSystemService(
                NotificationManager::class.java
            ).createNotificationChannel(canal)
        }
    }


    // ======================================================
    // NOTIFICACION DEL RECORRIDO ACTIVO
    // ======================================================

    private fun notificacion(): Notification {

        val abrir = PendingIntent.getActivity(

            this,

            0,

            Intent(this, MainActivity::class.java),

            PendingIntent.FLAG_IMMUTABLE
        )


        return NotificationCompat.Builder(
            this,
            CANAL
        )

            .setContentTitle("Recorrido activo")

            .setContentText(
                "Se esta registrando tu ubicacion GPS. " +
                        "Abre la app para finalizar."
            )

            .setSmallIcon(
                android.R.drawable.ic_menu_mylocation
            )

            .setOngoing(true)

            .setContentIntent(abrir)

            .build()
    }


    // ======================================================
    // CONTROL DEL SERVICIO DESDE LA APLICACION
    // ======================================================

    companion object {

        private const val CANAL = "recorridos"

        private const val NOTIF_ID = 1

        private const val ACCION_INICIAR = "iniciar"

        private const val ACCION_DETENER = "detener"


        fun iniciar(ctx: Context) {

            ContextCompat.startForegroundService(

                ctx,

                Intent(
                    ctx,
                    RecorridoService::class.java
                ).setAction(ACCION_INICIAR)
            )
        }


        fun detener(ctx: Context) {

            ctx.startService(

                Intent(
                    ctx,
                    RecorridoService::class.java
                ).setAction(ACCION_DETENER)
            )
        }
    }
}