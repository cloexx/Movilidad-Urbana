package com.proyectopuno.recolector.ui.pantallas

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.LocationManager
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.proyectopuno.recolector.R
import com.proyectopuno.recolector.datos.Almacen
import com.proyectopuno.recolector.datos.MetaRecorrido
import com.proyectopuno.recolector.datos.Preferencias
import com.proyectopuno.recolector.nucleo.EstadoSync
import com.proyectopuno.recolector.nucleo.Formato
import com.proyectopuno.recolector.servicio.EstadoRecorrido
import com.proyectopuno.recolector.servicio.RecorridoService
import com.proyectopuno.recolector.sync.Planificador
import com.proyectopuno.recolector.sync.SyncEstado
import com.proyectopuno.recolector.ui.Aviso
import com.proyectopuno.recolector.ui.BotonPrincipal
import com.proyectopuno.recolector.ui.BotonSecundario
import com.proyectopuno.recolector.ui.Chip
import com.proyectopuno.recolector.ui.Encabezado
import com.proyectopuno.recolector.ui.Etiqueta
import com.proyectopuno.recolector.ui.FilaDato
import com.proyectopuno.recolector.ui.Icono
import com.proyectopuno.recolector.ui.MapaOsm
import com.proyectopuno.recolector.ui.Metrica
import com.proyectopuno.recolector.ui.Mono
import com.proyectopuno.recolector.ui.Paleta
import com.proyectopuno.recolector.ui.Pulso
import com.proyectopuno.recolector.ui.Tarjeta
import com.proyectopuno.recolector.ui.colorEstado
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private val FECHA = SimpleDateFormat("EEE d MMM · HH:mm", Locale.forLanguageTag("es-PE"))
fun fecha(ms: Long?): String = if (ms == null || ms <= 0) "—" else FECHA.format(Date(ms))

/** Lista de recorridos que se recarga cuando cambia el almacén. */
@Composable
fun recorridosLocales(): List<MetaRecorrido> {
    val ctx = LocalContext.current
    val version by SyncEstado.version.collectAsState()
    val activo by EstadoRecorrido.estado.collectAsState()
    val lista by produceState(emptyList<MetaRecorrido>(), version, activo.activo) {
        value = withContext(Dispatchers.IO) { Almacen(ctx).listar() }
    }
    return lista
}

// ==========================================================
// 4. INICIO
// ==========================================================

@Composable
fun PantallaInicio(alIniciar: () -> Unit, alVerActivo: () -> Unit, alVerRecorrido: (String) -> Unit, alVerSync: () -> Unit, alConfigurar: () -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { Preferencias(ctx) }
    val estado by EstadoRecorrido.estado.collectAsState()
    val lista = recorridosLocales()
    val pendientes = lista.count { it.estado.requiereEnvio }
    val confirmados = lista.count { it.estado == EstadoSync.CONFIRMADO || it.estado == EstadoSync.ELIMINADO_LOCAL }
    val km = lista.sumOf { it.distanciaM } / 1000

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Etiqueta("Puno en movimiento")
                Text(if (prefs.alias.isNotBlank()) "Hola, ${prefs.alias}" else "Hola, participante", style = MaterialTheme.typography.headlineMedium, color = Paleta.Texto)
            }
            Chip(prefs.dispositivoId, Paleta.Acento)
        }
        if (!prefs.configurado) {
            Tarjeta(alPulsar = alConfigurar) {
                Aviso("Falta configurar el servidor. Toca aquí o abre el enlace que te envió el equipo.")
            }
        }
        if (estado.activo) {
            Tarjeta(alPulsar = alVerActivo) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Pulso(Paleta.Acento)
                    Spacer(Modifier.width(10.dp))
                    Text("Recorrido en curso", style = MaterialTheme.typography.titleMedium, color = Paleta.Acento, modifier = Modifier.weight(1f))
                    Text("${estado.puntos} puntos", color = Paleta.Texto2, fontFamily = Mono)
                }
                Text("Toca para ver el recorrido activo o finalizarlo.", color = Paleta.Texto2, style = MaterialTheme.typography.bodySmall)
            }
        } else {
            Box(Modifier.fillMaxWidth().clip(androidx.compose.foundation.shape.RoundedCornerShape(20.dp))
                .background(Paleta.AzulProfundo).padding(20.dp)) {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text("¿Listo para salir?", style = MaterialTheme.typography.titleLarge, color = Paleta.Texto)
                    Text("Inicia un recorrido cuando estés en un vehículo. La ubicación solo se registra mientras el recorrido está activo.",
                        color = Paleta.Texto2, style = MaterialTheme.typography.bodyMedium)
                    BotonPrincipal("Iniciar recorrido", alIniciar, icono = R.drawable.ic_play)
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Metrica("Recorridos", lista.size.toString(), Modifier.weight(1f))
            Metrica("Distancia", String.format(Locale.US, "%.1f", km), Modifier.weight(1f), unidad = "km")
        }
        Tarjeta(alPulsar = alVerSync) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icono(R.drawable.ic_nube, tinte = if (pendientes > 0) Paleta.Naranja else Paleta.Verde)
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text(if (pendientes > 0) "$pendientes por enviar" else "Todo enviado", color = Paleta.Texto, style = MaterialTheme.typography.titleSmall)
                    Text("$confirmados confirmados por el servidor · último envío ${fecha(prefs.ultimoEnvioOk)}",
                        color = Paleta.Tenue, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        if (lista.isNotEmpty()) {
            Etiqueta("Últimos recorridos")
            lista.take(4).forEach { m -> FilaRecorrido(m) { alVerRecorrido(m.id) } }
        }
    }
}

@Composable
fun FilaRecorrido(m: MetaRecorrido, alPulsar: () -> Unit) {
    Tarjeta(alPulsar = alPulsar, relleno = 14.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(38.dp).clip(CircleShape).background(Paleta.Superficie2), contentAlignment = Alignment.Center) {
                Icono(R.drawable.ic_ruta, tinte = colorEstado(m.estado), tam = 18.dp)
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(fecha(m.inicio), color = Paleta.Texto, style = MaterialTheme.typography.titleSmall)
                Text("${Formato.km(m.distanciaM)} · ${Formato.duracion(m.duracionS)} · ${m.puntos} pts", color = Paleta.Tenue, fontFamily = Mono, fontSize = 12.sp)
            }
            Chip(m.estado.etiqueta.substringBefore(" ·").substringBefore(" por").substringBefore(","), colorEstado(m.estado))
        }
    }
}

// ==========================================================
// 6. INICIO DE RECORRIDO (verificaciones previas)
// ==========================================================

private fun tienePermiso(ctx: Context, p: String) = ContextCompat.checkSelfPermission(ctx, p) == PackageManager.PERMISSION_GRANTED
private fun gpsEncendido(ctx: Context) = (ctx.getSystemService(Context.LOCATION_SERVICE) as LocationManager).isProviderEnabled(LocationManager.GPS_PROVIDER)
private fun sinRestriccionBateria(ctx: Context) = (ctx.getSystemService(Context.POWER_SERVICE) as PowerManager).isIgnoringBatteryOptimizations(ctx.packageName)

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PantallaPreparar(alVolver: () -> Unit, alIniciado: () -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { Preferencias(ctx) }
    var modo by remember { mutableStateOf(prefs.tipoVehiculo) }
    var refresco by remember { mutableIntStateOf(0) }
    val ciclo = LocalLifecycleOwner.current.lifecycle
    DisposableEffect(ciclo) {
        val o = LifecycleEventObserver { _, e -> if (e == Lifecycle.Event.ON_RESUME) refresco++ }
        ciclo.addObserver(o)
        onDispose { ciclo.removeObserver(o) }
    }
    val permisos = buildList {
        add(Manifest.permission.ACCESS_FINE_LOCATION); add(Manifest.permission.ACCESS_COARSE_LOCATION)
        if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
    }.toTypedArray()
    val pedir = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { refresco++ }

    // Se recalcula en cada «refresco».
    val ubicacion = remember(refresco) { tienePermiso(ctx, Manifest.permission.ACCESS_FINE_LOCATION) }
    val notificaciones = remember(refresco) { Build.VERSION.SDK_INT < 33 || tienePermiso(ctx, Manifest.permission.POST_NOTIFICATIONS) }
    val gps = remember(refresco) { gpsEncendido(ctx) }
    val bateria = remember(refresco) { sinRestriccionBateria(ctx) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(Modifier.fillMaxSize()) {
        Encabezado("Nuevo recorrido", "Verificaciones antes de salir", alVolver)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Etiqueta("¿En qué te desplazas?")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                VEHICULOS.forEach { (k, t) ->
                    FilterChip(selected = modo == k, onClick = { modo = k }, label = { Text(t) },
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = Paleta.Acento.copy(alpha = 0.15f),
                            selectedLabelColor = Paleta.Acento, labelColor = Paleta.Texto2))
                }
            }
            Spacer(Modifier.height(4.dp))
            Etiqueta("Lista de verificación")
            Verificacion("Ubicación precisa", "Necesaria para registrar el recorrido", ubicacion, "Permitir") { pedir.launch(permisos) }
            Verificacion("Notificaciones", "Muestran que el registro está activo", notificaciones, "Permitir") { pedir.launch(permisos) }
            Verificacion("GPS encendido", "Activa la ubicación del teléfono", gps, "Abrir ajustes") {
                ctx.startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS))
            }
            Verificacion("Sin restricción de batería", "Recomendado para registrar con la pantalla apagada", bateria, "Configurar", opcional = true) {
                runCatching { ctx.startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)) }
                    .onFailure { ctx.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${ctx.packageName}"))) }
            }
            Aviso("Puedes bloquear el teléfono durante el recorrido. Por seguridad, no manipules el celular mientras conduces.", Paleta.Azul, R.drawable.ic_escudo)
            error?.let { Aviso(it, Paleta.Rojo) }
            if (!prefs.consentimientoVigente) Aviso("Debes aceptar el consentimiento informado (Ajustes → Privacidad) para registrar recorridos.", Paleta.Rojo)
        }
        Box(Modifier.padding(20.dp)) {
            BotonPrincipal("Iniciar recorrido", {
                try {
                    prefs.tipoVehiculo = modo
                    RecorridoService.iniciar(ctx, modo)
                    alIniciado()
                } catch (e: Exception) {
                    error = "No se pudo iniciar: ${e.message}"
                }
            }, habilitado = ubicacion && notificaciones && gps && prefs.consentimientoVigente, icono = R.drawable.ic_play)
        }
    }
}

@Composable
private fun Verificacion(titulo: String, detalle: String, ok: Boolean, accion: String, opcional: Boolean = false, alPulsar: () -> Unit) {
    Tarjeta(relleno = 14.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(28.dp).clip(CircleShape).background(if (ok) Paleta.Verde.copy(alpha = 0.15f) else Paleta.Superficie3), contentAlignment = Alignment.Center) {
                Icono(if (ok) R.drawable.ic_check else R.drawable.ic_alerta, tinte = if (ok) Paleta.Verde else if (opcional) Paleta.Tenue else Paleta.Naranja, tam = 16.dp)
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(titulo, color = Paleta.Texto, style = MaterialTheme.typography.titleSmall)
                Text(detalle + if (opcional) " (opcional)" else "", color = Paleta.Tenue, style = MaterialTheme.typography.bodySmall)
            }
            if (!ok) TextButton(onClick = alPulsar) { Text(accion, color = Paleta.Acento) }
        }
    }
}

// ==========================================================
// 7. RECORRIDO ACTIVO
// ==========================================================

@Composable
fun PantallaActivo(alFinalizar: () -> Unit, alSalir: () -> Unit) {
    val estado by EstadoRecorrido.estado.collectAsState()
    var ahora by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(Unit) { while (true) { ahora = System.currentTimeMillis(); delay(1000) } }

    if (!estado.activo) {
        Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.Center) {
            Text("No hay un recorrido activo", style = MaterialTheme.typography.titleLarge, color = Paleta.Texto)
            Spacer(Modifier.height(16.dp))
            BotonPrincipal("Ir al inicio", alSalir)
        }
        return
    }
    val gps = estado.gpsConectado(ahora)
    val seg = ((ahora - estado.inicioMs) / 1000).coerceAtLeast(0)

    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(20.dp, 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Pulso(if (gps) Paleta.Verde else Paleta.Naranja, 12.dp)
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text("Recorrido activo", style = MaterialTheme.typography.titleLarge, color = Paleta.Texto)
                Text(if (gps) "GPS conectado · ±${estado.precisionM?.toInt() ?: "—"} m" else "Buscando señal GPS precisa…",
                    color = if (gps) Paleta.Verde else Paleta.Naranja, style = MaterialTheme.typography.bodySmall)
            }
        }
        MapaOsm(listOf(estado.ruta), Modifier.fillMaxWidth().weight(1f).padding(horizontal = 16.dp), seguir = true, zoom = 17.0)
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(Formato.duracion(seg), fontFamily = Mono, fontSize = 44.sp, fontWeight = FontWeight.Medium, color = Paleta.Texto,
                modifier = Modifier.align(Alignment.CenterHorizontally))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Metrica("Distancia", String.format(Locale.US, "%.2f", estado.distanciaM / 1000), Modifier.weight(1f), "km", acento = true)
                Metrica("Velocidad", estado.velocidadKmh?.let { String.format(Locale.US, "%.0f", it) } ?: "—", Modifier.weight(1f), "km/h")
                Metrica("Puntos", estado.puntos.toString(), Modifier.weight(1f))
            }
            BotonPrincipal("Finalizar recorrido", alFinalizar, color = Paleta.Rojo, icono = R.drawable.ic_stop)
            Text("Puedes apagar la pantalla: el registro continúa y se muestra en la notificación.",
                color = Paleta.Tenue, style = MaterialTheme.typography.bodySmall, modifier = Modifier.align(Alignment.CenterHorizontally))
        }
    }
}

// ==========================================================
// 8. FINALIZACIÓN DEL RECORRIDO
// ==========================================================

@Composable
fun PantallaFinalizar(alContinuar: () -> Unit, alFinalizado: (String?) -> Unit) {
    val ctx = LocalContext.current
    val estado by EstadoRecorrido.estado.collectAsState()
    var finalizando by remember { mutableStateOf(false) }
    val seg = ((System.currentTimeMillis() - estado.inicioMs) / 1000).coerceAtLeast(0)

    LaunchedEffect(finalizando, estado.activo) {
        if (finalizando && !estado.activo) {
            delay(300)
            alFinalizado(EstadoRecorrido.estado.value.ultimoFinalizado)
        }
    }

    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Spacer(Modifier.height(24.dp))
        Text("¿Finalizar el recorrido?", style = MaterialTheme.typography.headlineMedium, color = Paleta.Texto)
        Text("Se dejará de registrar la ubicación. El recorrido se guardará en el teléfono y se enviará al servidor automáticamente.",
            color = Paleta.Texto2, style = MaterialTheme.typography.bodyMedium)
        Tarjeta {
            FilaDato("Duración", Formato.duracion(seg))
            FilaDato("Distancia", Formato.km(estado.distanciaM))
            FilaDato("Puntos GPS", estado.puntos.toString())
        }
        if (estado.puntos == 0) Aviso("Aún no se registraron puntos: si finalizas ahora no se guardará nada.")
        Spacer(Modifier.weight(1f))
        BotonPrincipal(if (finalizando) "Guardando…" else "Finalizar y guardar", {
            finalizando = true
            RecorridoService.detener(ctx)
        }, color = Paleta.Rojo, icono = R.drawable.ic_stop, habilitado = !finalizando)
        BotonSecundario("Seguir grabando", alContinuar, habilitado = !finalizando)
    }
}

// ==========================================================
// 9. RESUMEN DE DATOS RECOPILADOS
// ==========================================================

@Composable
fun PantallaResumen(id: String, alVolver: () -> Unit) {
    val ctx = LocalContext.current
    val version by SyncEstado.version.collectAsState()
    val datos by produceState<Pair<MetaRecorrido?, List<Pair<Double, Double>>>>(null to emptyList(), id, version) {
        value = withContext(Dispatchers.IO) {
            val a = Almacen(ctx)
            a.meta(id) to a.puntos(id).map { it.lat to it.lon }
        }
    }
    val (m, ruta) = datos
    Column(Modifier.fillMaxSize()) {
        Encabezado("Resumen del recorrido", m?.let { fecha(it.inicio) }, alVolver)
        if (m == null) {
            Text("Recorrido no encontrado", color = Paleta.Texto2, modifier = Modifier.padding(20.dp))
        } else Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            if (ruta.size >= 2) MapaOsm(listOf(ruta), Modifier.fillMaxWidth().height(240.dp))
            else Aviso(if (m.estado == EstadoSync.ELIMINADO_LOCAL) "Los puntos ya se eliminaron del teléfono; se conservan en el servidor." else "Sin trazado para mostrar.",
                Paleta.Azul, R.drawable.ic_escudo)
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Metrica("Distancia", String.format(Locale.US, "%.2f", m.distanciaM / 1000), Modifier.weight(1f), "km", acento = true)
                Metrica("Duración", Formato.duracion(m.duracionS), Modifier.weight(1f))
            }
            Tarjeta {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Datos recopilados", style = MaterialTheme.typography.titleMedium, color = Paleta.Texto, modifier = Modifier.weight(1f))
                    Chip(m.estado.etiqueta, colorEstado(m.estado))
                }
                FilaDato("Modo", VEHICULOS.firstOrNull { it.first == m.modo }?.second ?: m.modo)
                FilaDato("Puntos GPS", m.puntos.toString())
                FilaDato("Puntos precisos (≤ 25 m)", "${m.puntosPrecisos} (${if (m.puntos > 0) 100 * m.puntosPrecisos / m.puntos else 0} %)")
                FilaDato("Velocidad media", Formato.velocidad(m.velMediaKmh))
                FilaDato("Velocidad máxima", Formato.velocidad(m.velMaxKmh))
                FilaDato("Precisión media", m.precisionMediaM?.let { String.format(Locale.US, "%.1f m", it) } ?: "—")
                FilaDato("Intentos de envío", m.intentos.toString())
                FilaDato("Confirmado", fecha(m.confirmadoEn))
                FilaDato("Identificador", m.id.take(8) + "…")
                m.ultimoError?.let { Aviso(it, Paleta.Naranja) }
            }
            if (m.puntos > 0 && m.puntosPrecisos * 2 < m.puntos)
                Aviso("Más de la mitad de los puntos tuvo baja precisión. Para mejores datos, recorre al aire libre y espera la señal GPS antes de iniciar.")
            if (m.estado.requiereEnvio) BotonSecundario("Enviar ahora", { Planificador.enviarAhora(ctx, "manual") }, icono = R.drawable.ic_nube)
            Spacer(Modifier.height(12.dp))
        }
    }
}
