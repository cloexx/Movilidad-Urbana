package com.proyectopuno.recolector

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle

import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll

import androidx.compose.material3.*

import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView

import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

import org.osmdroid.config.Configuration
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.Polyline

import java.io.File
import java.util.Locale


// ==========================================================
// ACTIVIDAD PRINCIPAL
// ==========================================================

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {

        super.onCreate(savedInstanceState)

        // Configuracion de OpenStreetMap
        val configuracion = Configuration.getInstance()

        configuracion.userAgentValue = "$packageName/1.0"

        val carpetaMapa = File(
            cacheDir,
            "osmdroid"
        ).apply {
            mkdirs()
        }

        configuracion.osmdroidBasePath = carpetaMapa

        configuracion.osmdroidTileCache =
            File(carpetaMapa, "tiles").apply {
                mkdirs()
            }


        setContent {

            MaterialTheme {

                Surface(
                    modifier = Modifier
                        .fillMaxSize()
                        .safeDrawingPadding()
                ) {

                    App(lifecycle)
                }
            }
        }
    }
}


// ==========================================================
// CONSENTIMIENTO DEL PARTICIPANTE
// ==========================================================

object Consentimiento {

    private const val PREFS = "consentimiento"

    private const val VERSION = 1


    fun aceptado(ctx: Context): Boolean {

        return ctx.getSharedPreferences(
            PREFS,
            Context.MODE_PRIVATE
        ).getInt("version", 0) >= VERSION
    }


    fun guardar(ctx: Context) {

        ctx.getSharedPreferences(
            PREFS,
            Context.MODE_PRIVATE
        ).edit()

            .putInt("version", VERSION)

            .putLong(
                "fecha",
                System.currentTimeMillis()
            )

            .apply()
    }
}


// ==========================================================
// TEXTO DE CONSENTIMIENTO
// ==========================================================

private const val TEXTO_CONSENTIMIENTO = """
Esta aplicación forma parte de un proyecto universitario
sobre la movilidad urbana de Puno.

¿Qué información se registra?

Ubicación GPS, altitud, velocidad, precisión, rumbo,
fecha y hora durante los recorridos activos.
Al enviar los datos también se incluye el modelo
del dispositivo.

¿Para qué se registra?

Para estudiar el comportamiento de las calles,
calcular velocidades y construir conjuntos de datos
sobre la movilidad urbana.

¿Cuándo se registra?

Únicamente cuando decides iniciar un recorrido.
Puedes finalizarlo desde la aplicación.

Los recorridos se almacenan localmente y se envían
al servidor cuando presionas el botón de envío.

El mapa utiliza servicios externos de OpenStreetMap,
que reciben solicitudes de las zonas visualizadas.

Esta versión es un prototipo de desarrollo.
No debe utilizarse con participantes externos
hasta completar las medidas de privacidad,
seguridad y consentimiento del proyecto.
"""


// ==========================================================
// CONTROL DE PANTALLAS
// ==========================================================

@Composable
fun App(lifecycle: Lifecycle) {

    val ctx = LocalContext.current

    var acepto by remember {

        mutableStateOf(
            Consentimiento.aceptado(ctx)
        )
    }


    if (acepto) {

        PantallaRecorrido(lifecycle)

    } else {

        PantallaConsentimiento {

            Consentimiento.guardar(ctx)

            acepto = true
        }
    }
}


// ==========================================================
// PANTALLA DE CONSENTIMIENTO
// ==========================================================

@Composable
fun PantallaConsentimiento(
    onAceptar: () -> Unit
) {

    Column(

        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp)
            .verticalScroll(rememberScrollState()),

        verticalArrangement =
            Arrangement.spacedBy(16.dp)

    ) {

        Text(
            text = "Ruta Puno",
            style = MaterialTheme.typography.headlineLarge
        )

        Text(
            text = "Antes de empezar",
            style = MaterialTheme.typography.titleLarge
        )

        HorizontalDivider()

        Text(
            text = TEXTO_CONSENTIMIENTO.trim(),
            style = MaterialTheme.typography.bodyMedium
        )

        Button(

            onClick = onAceptar,

            modifier = Modifier.fillMaxWidth()

        ) {

            Text("Acepto participar en la prueba")
        }

        Text(
            text = "Si no aceptas, puedes cerrar la aplicación. No se iniciará ningún recorrido.",
            style = MaterialTheme.typography.bodySmall
        )
    }
}


// ==========================================================
// COMPROBACION DE PERMISOS
// ==========================================================

private fun tienePermiso(ctx: Context): Boolean {

    return ContextCompat.checkSelfPermission(

        ctx,

        Manifest.permission.ACCESS_FINE_LOCATION

    ) == PackageManager.PERMISSION_GRANTED
}


private fun tieneNotificaciones(ctx: Context): Boolean {

    return NotificationManagerCompat
        .from(ctx)
        .areNotificationsEnabled()
}


// ==========================================================
// PANTALLA PRINCIPAL DEL RECORRIDO
// ==========================================================

@Composable
fun PantallaRecorrido(lifecycle: Lifecycle) {

    val ctx = LocalContext.current

    val estado by EstadoRecorrido.estado.collectAsState()

    val scope = rememberCoroutineScope()


    var ahora by remember {

        mutableLongStateOf(System.currentTimeMillis())
    }

    var mensaje by remember {

        mutableStateOf("")
    }

    var pendientes by remember {

        mutableIntStateOf(0)
    }

    var enviando by remember {

        mutableStateOf(false)
    }


    // Actualizar el reloj cada segundo
    LaunchedEffect(Unit) {

        while (true) {

            ahora = System.currentTimeMillis()

            delay(1000)
        }
    }


    // Actualizar cantidad de recorridos pendientes
    LaunchedEffect(estado.activo, enviando) {

        if (!enviando) {

            pendientes = withContext(Dispatchers.IO) {

                AlmacenRecorridos(ctx).pendientes().size
            }
        }
    }


    // Solicitar el inicio del servicio GPS
    fun iniciarSeguro() {

        if (enviando) return

        if (!tienePermiso(ctx)) {

            mensaje = "Se necesita el permiso de ubicación precisa."

            return
        }

        if (!tieneNotificaciones(ctx)) {

            mensaje = "Activa las notificaciones de Ruta Puno en los ajustes del celular."

            return
        }

        try {

            mensaje = ""

            RecorridoService.iniciar(ctx)

        } catch (e: Exception) {

            mensaje = "No se pudo iniciar: ${e.message}"
        }
    }


    // Permisos que solicitaremos
    val permisos = buildList {

        add(
            Manifest.permission.ACCESS_FINE_LOCATION
        )

        add(
            Manifest.permission.ACCESS_COARSE_LOCATION
        )

        if (Build.VERSION.SDK_INT >= 33) {

            add(
                Manifest.permission.POST_NOTIFICATIONS
            )
        }

    }.toTypedArray()


    val pedirPermisos =
        rememberLauncherForActivityResult(

            ActivityResultContracts.RequestMultiplePermissions()

        ) {

            iniciarSeguro()
        }


    // Tiempo transcurrido
    val segundos = if (estado.activo) {

        ((ahora - estado.inicioMs) / 1000)
            .coerceAtLeast(0L)

    } else {

        0L
    }


    val tiempo = String.format(

        Locale.US,

        "%02d:%02d:%02d",

        segundos / 3600,

        segundos % 3600 / 60,

        segundos % 60
    )


    val distancia = String.format(

        Locale.US,

        "%.2f km",

        estado.distanciaM / 1000
    )


    val gps = estado.activo &&
            estado.gpsConectado(ahora)


    Column(
        modifier = Modifier.fillMaxSize()
    ) {

        // ENCABEZADO
        Column(

            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp)

        ) {

            Text(
                text = "Ruta Puno",
                style = MaterialTheme.typography.headlineSmall
            )

            Text(
                text = "Movilidad urbana",
                style = MaterialTheme.typography.bodySmall
            )
        }


        // MAPA
        MapaOsm(

            ruta = estado.ruta,

            lifecycle = lifecycle,

            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
        )


        // CONTROLES DEL RECORRIDO
        Column(

            modifier = Modifier
                .weight(1f)
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),

            verticalArrangement =
                Arrangement.spacedBy(12.dp)

        ) {

            Text(

                text = when {

                    !estado.activo ->
                        "Recorrido detenido"

                    gps ->
                        "GPS conectado (±${estado.precisionM?.toInt()} m)"

                    else ->
                        "Buscando señal GPS..."
                },

                color = if (gps) {

                    Color(0xFF2E9E5B)

                } else {

                    MaterialTheme.colorScheme.onSurfaceVariant
                },

                style = MaterialTheme.typography.titleMedium
            )


            // TIEMPO Y DISTANCIA
            Row(

                modifier = Modifier.fillMaxWidth(),

                horizontalArrangement =
                    Arrangement.spacedBy(12.dp)

            ) {

                TarjetaDato(

                    titulo = "Tiempo",

                    valor = tiempo,

                    modifier = Modifier.weight(1f)
                )

                TarjetaDato(

                    titulo = "Distancia",

                    valor = distancia,

                    modifier = Modifier.weight(1f)
                )
            }


            // PUNTOS REGISTRADOS
            TarjetaDato(

                titulo = "Puntos GPS registrados",

                valor = estado.puntos.toString(),

                modifier = Modifier.fillMaxWidth()
            )


            // PRECISION GPS
            Text(

                text = "Precisión GPS: " +

                        (estado.precisionM?.let {

                            "${it.toInt()} m"

                        } ?: "Sin señal"),

                style = MaterialTheme.typography.bodyMedium
            )


            // BOTON INICIAR
            if (!estado.activo) {

                Button(

                    enabled = !enviando,

                    onClick = {

                        if (
                            tienePermiso(ctx) &&
                            tieneNotificaciones(ctx)
                        ) {

                            iniciarSeguro()

                        } else {

                            pedirPermisos.launch(permisos)
                        }
                    },

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Text("Iniciar recorrido")
                }

            } else {

                // BOTON FINALIZAR
                Button(

                    onClick = {

                        try {

                            RecorridoService.detener(ctx)

                            mensaje = "Recorrido finalizado."

                        } catch (e: Exception) {

                            mensaje = "Error: ${e.message}"
                        }
                    },

                    colors = ButtonDefaults.buttonColors(

                        containerColor = Color(0xFFD62839),

                        contentColor = Color.White
                    ),

                    modifier = Modifier.fillMaxWidth()

                ) {

                    Text("Finalizar recorrido")
                }
            }


            // BOTON ENVIAR
            OutlinedButton(

                enabled = !estado.activo && !enviando,

                onClick = {

                    enviando = true

                    scope.launch {

                        try {

                            mensaje = "Enviando recorridos..."

                            val resultado =
                                Subidor.subirPendientes(
                                    ctx.applicationContext
                                )


                            mensaje =
                                "Enviados: ${resultado.subidos}. " +
                                        "Fallidos: ${resultado.fallidos}" +

                                        (resultado.error?.let {

                                            "\n$it"

                                        } ?: "")

                        } catch (e: CancellationException) {

                            throw e

                        } catch (e: Exception) {

                            mensaje = "Error de envío: ${e.message}"

                        } finally {

                            enviando = false
                        }
                    }
                },

                modifier = Modifier.fillMaxWidth()

            ) {

                Text(

                    if (enviando) {

                        "Enviando..."

                    } else {

                        "Enviar recorridos pendientes ($pendientes)"
                    }
                )
            }


            // RESULTADO DE LAS OPERACIONES
            if (mensaje.isNotEmpty()) {

                Text(

                    text = mensaje,

                    style =
                        MaterialTheme.typography.bodyMedium
                )
            }


            HorizontalDivider()


            Text(

                text = "La ubicación solo se registra durante un recorrido activo.",

                style =
                    MaterialTheme.typography.bodySmall
            )
        }
    }
}


// ==========================================================
// COMPONENTE PARA MOSTRAR DATOS
// ==========================================================

@Composable
fun TarjetaDato(

    titulo: String,

    valor: String,

    modifier: Modifier = Modifier

) {

    Card(
        modifier = modifier
    ) {

        Column(

            modifier = Modifier.padding(12.dp),

            verticalArrangement =
                Arrangement.spacedBy(4.dp)

        ) {

            Text(

                text = titulo,

                style =
                    MaterialTheme.typography.labelMedium
            )

            Text(

                text = valor,

                style =
                    MaterialTheme.typography.titleLarge
            )
        }
    }
}


// ==========================================================
// MAPA DE OPENSTREETMAP
// ==========================================================

@Composable
fun MapaOsm(

    ruta: List<Pair<Double, Double>>,

    lifecycle: Lifecycle,

    modifier: Modifier

) {

    val ctx = LocalContext.current

    val navegador = LocalUriHandler.current


    // Crear el mapa una sola vez
    val mapa = remember {

        MapView(ctx).apply {

            setTileSource(
                TileSourceFactory.MAPNIK
            )

            setMultiTouchControls(true)

            controller.setZoom(16.0)

            // Ubicacion inicial: Puno
            controller.setCenter(

                GeoPoint(
                    -15.8402,
                    -70.0219
                )
            )
        }
    }


    // Crear la linea del recorrido
    val linea = remember(mapa) {

        Polyline().apply {

            outlinePaint.color =
                android.graphics.Color.rgb(
                    11,
                    60,
                    93
                )

            outlinePaint.strokeWidth = 10f

            mapa.overlays.add(this)
        }
    }


    // Administrar el ciclo de vida del mapa
    DisposableEffect(mapa, lifecycle) {

        val observador = LifecycleEventObserver { _, evento ->

            when (evento) {

                Lifecycle.Event.ON_RESUME ->
                    mapa.onResume()

                Lifecycle.Event.ON_PAUSE ->
                    mapa.onPause()

                else -> Unit
            }
        }

        lifecycle.addObserver(observador)

        onDispose {

            lifecycle.removeObserver(observador)

            mapa.onPause()

            mapa.onDetach()
        }
    }


    // Actualizar la linea cuando llegan nuevos puntos
    LaunchedEffect(ruta, mapa) {

        val puntos = ruta.map {

            GeoPoint(
                it.first,
                it.second
            )
        }

        linea.setPoints(puntos)

        puntos.lastOrNull()?.let {

            mapa.controller.setCenter(it)
        }

        mapa.invalidate()
    }


    // Mostrar el mapa dentro de Compose
    Box(modifier = modifier) {

        AndroidView(

            factory = { mapa },

            modifier = Modifier.fillMaxSize()
        )


        // Atribucion de OpenStreetMap
        Surface(

            modifier = Modifier
                .align(Alignment.BottomEnd)
                .clickable {

                    navegador.openUri(
                        "https://www.openstreetmap.org/copyright"
                    )
                },

            color = Color.White.copy(alpha = 0.9f)

        ) {

            Text(

                text = "© OpenStreetMap contributors",

                color = Color.Black,

                style = MaterialTheme.typography.labelSmall,

                modifier = Modifier.padding(4.dp)
            )
        }
    }
}