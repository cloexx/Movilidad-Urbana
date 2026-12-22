package com.proyectopuno.recolector.ui.pantallas

import android.content.Intent
import android.provider.Settings
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.proyectopuno.recolector.BuildConfig
import com.proyectopuno.recolector.R
import com.proyectopuno.recolector.datos.Almacen
import com.proyectopuno.recolector.datos.Preferencias
import com.proyectopuno.recolector.nucleo.EstadoSync
import com.proyectopuno.recolector.nucleo.Retencion
import com.proyectopuno.recolector.red.ClienteApi
import com.proyectopuno.recolector.servicio.EstadoRecorrido
import com.proyectopuno.recolector.servicio.RecorridoService
import com.proyectopuno.recolector.sync.Planificador
import com.proyectopuno.recolector.sync.SyncEstado
import com.proyectopuno.recolector.sync.Sincronizador
import com.proyectopuno.recolector.ui.Aviso
import com.proyectopuno.recolector.ui.BotonPrincipal
import com.proyectopuno.recolector.ui.BotonSecundario
import com.proyectopuno.recolector.ui.Chip
import com.proyectopuno.recolector.ui.Encabezado
import com.proyectopuno.recolector.ui.Etiqueta
import com.proyectopuno.recolector.ui.FilaDato
import com.proyectopuno.recolector.ui.MapaOsm
import com.proyectopuno.recolector.ui.Metrica
import com.proyectopuno.recolector.ui.Paleta
import com.proyectopuno.recolector.ui.Tarjeta
import com.proyectopuno.recolector.ui.colorEstado
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.Locale

@Composable
private fun Filtros(opciones: List<Pair<String, String>>, actual: String, alCambiar: (String) -> Unit) {
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        opciones.forEach { (k, t) ->
            FilterChip(selected = actual == k, onClick = { alCambiar(k) }, label = { Text(t) },
                colors = FilterChipDefaults.filterChipColors(selectedContainerColor = Paleta.Acento.copy(alpha = 0.15f),
                    selectedLabelColor = Paleta.Acento, labelColor = Paleta.Texto2))
        }
    }
}

// ==========================================================
// 5. MAPA DE PUNO
// ==========================================================

@Composable
fun PantallaMapa() {
    val ctx = LocalContext.current
    val estado by EstadoRecorrido.estado.collectAsState()
    val lista = recorridosLocales()
    var periodo by remember { mutableStateOf("7") }
    val desde = when (periodo) { "1" -> System.currentTimeMillis() - Retencion.DIA_MS; "7" -> System.currentTimeMillis() - 7 * Retencion.DIA_MS; else -> 0L }
    val visibles = lista.filter { it.inicio >= desde }
    val rutas = remember(visibles.map { it.id }, estado.ruta.size) {
        val a = Almacen(ctx)
        visibles.map { m -> a.puntos(m.id).filter { (it.precision ?: 999f) <= 50f }.map { it.lat to it.lon } }.filter { it.size >= 2 } +
            listOfNotNull(estado.ruta.takeIf { estado.activo && it.size >= 2 })
    }
    Column(Modifier.fillMaxSize()) {
        Encabezado("Mapa de Puno", "Tus recorridos guardados en este teléfono")
        Column(Modifier.padding(horizontal = 20.dp)) {
            Filtros(listOf("1" to "Hoy", "7" to "Últimos 7 días", "todo" to "Todos"), periodo) { periodo = it }
        }
        MapaOsm(rutas, Modifier.fillMaxWidth().weight(1f).padding(16.dp), seguir = estado.activo, zoom = 14.5)
        Text("${rutas.size} trazados · los recorridos confirmados hace más de 3 días ya no están en el teléfono, pero sí en el servidor.",
            color = Paleta.Tenue, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(start = 20.dp, end = 20.dp, bottom = 12.dp))
    }
}

// ==========================================================
// 10. HISTORIAL
// ==========================================================

@Composable
fun PantallaHistorial(alVer: (String) -> Unit) {
    val lista = recorridosLocales()
    var filtro by remember { mutableStateOf("todos") }
    val filtrada = lista.filter {
        when (filtro) {
            "pendientes" -> it.estado.requiereEnvio
            "confirmados" -> it.estado == EstadoSync.CONFIRMADO || it.estado == EstadoSync.ELIMINADO_LOCAL
            "errores" -> it.estado == EstadoSync.ERROR
            else -> true
        }
    }
    Column(Modifier.fillMaxSize()) {
        Encabezado("Historial", "${lista.size} recorridos · ${String.format(Locale.US, "%.1f", lista.sumOf { it.distanciaM } / 1000)} km")
        Column(Modifier.padding(horizontal = 20.dp)) {
            Filtros(listOf("todos" to "Todos", "pendientes" to "Pendientes", "confirmados" to "Confirmados", "errores" to "Errores"), filtro) { filtro = it }
        }
        if (filtrada.isEmpty()) {
            Text("No hay recorridos en esta categoría.", color = Paleta.Tenue, modifier = Modifier.padding(20.dp))
        } else LazyColumn(Modifier.fillMaxSize(), contentPadding = androidx.compose.foundation.layout.PaddingValues(20.dp, 12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(filtrada, key = { it.id }) { m -> FilaRecorrido(m) { alVer(m.id) } }
        }
    }
}

// ==========================================================
// 11. ESTADO DE SINCRONIZACIÓN
// ==========================================================

@Composable
fun PantallaSincronizacion() {
    val ctx = LocalContext.current
    val prefs = remember { Preferencias(ctx) }
    val alcance = rememberCoroutineScope()
    val sync by SyncEstado.estado.collectAsState()
    val lista = recorridosLocales()
    val ahora = System.currentTimeMillis()
    val pend = lista.filter { it.estado.requiereEnvio }
    val conf = lista.filter { it.estado == EstadoSync.CONFIRMADO }
    val elim = lista.count { it.estado == EstadoSync.ELIMINADO_LOCAL }
    val proximo = if (prefs.ultimoEnvioOk > 0) prefs.ultimoEnvioOk + prefs.syncDias * Retencion.DIA_MS else 0L

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Encabezado("Envíos al servidor", if (prefs.configurado) prefs.servidor.removePrefix("https://") else "Servidor sin configurar")
        Column(Modifier.padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Metrica("Pendientes", pend.size.toString(), Modifier.weight(1f), acento = pend.isNotEmpty())
                Metrica("Confirmados", (conf.size + elim).toString(), Modifier.weight(1f))
            }
            Tarjeta {
                FilaDato("Último envío completo", fecha(prefs.ultimoEnvioOk))
                FilaDato("Último intento", fecha(prefs.ultimoIntento))
                FilaDato("Próximo envío automático", if (proximo > 0) fecha(proximo) else "al haber conexión")
                FilaDato("Frecuencia", "cada ${prefs.syncDias} días${if (prefs.soloWifi) " · solo Wi-Fi" else ""}")
                if (prefs.ultimoResultado.isNotBlank()) Text(prefs.ultimoResultado, color = Paleta.Texto2, style = MaterialTheme.typography.bodySmall)
            }
            if (sync.ejecutando) {
                Tarjeta {
                    Text(sync.mensaje, color = Paleta.Acento)
                    LinearProgressIndicator(progress = { if (sync.total > 0) sync.actual.toFloat() / sync.total else 0f },
                        modifier = Modifier.fillMaxWidth(), color = Paleta.Acento, trackColor = Paleta.Superficie3)
                }
            }
            BotonPrincipal(if (sync.ejecutando) "Enviando…" else "Enviar ahora", {
                alcance.launch { Sincronizador.sincronizar(ctx, "manual") }
            }, habilitado = !sync.ejecutando && prefs.configurado, icono = R.drawable.ic_nube)
            Aviso("Los recorridos pendientes, los enviados sin confirmar y los que tuvieron error NUNCA se borran. " +
                "Solo se eliminan del teléfono ${prefs.retencionDias} días después de que el servidor confirma haberlos guardado completos.",
                Paleta.Azul, R.drawable.ic_escudo)
            if (pend.isNotEmpty()) {
                Etiqueta("Por enviar")
                pend.forEach { m ->
                    Tarjeta(relleno = 12.dp) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(fecha(m.inicio), color = Paleta.Texto, modifier = Modifier.weight(1f))
                            Chip(m.estado.etiqueta, colorEstado(m.estado))
                        }
                        m.ultimoError?.let { Text(it, color = Paleta.Naranja, style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }
            if (conf.isNotEmpty()) {
                Etiqueta("Confirmados en el teléfono")
                conf.forEach { m ->
                    val restante = m.confirmadoEn?.let { (it + prefs.retencionDias * Retencion.DIA_MS - ahora) / 3_600_000 } ?: 0L
                    FilaDato(fecha(m.inicio), if (restante > 0) "se borra en ${restante / 24} d ${restante % 24} h" else "se borra hoy")
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}

// ==========================================================
// 12. CONFIGURACIÓN
// ==========================================================

@Composable
fun PantallaConfiguracion(alEditarParticipante: () -> Unit, alVerConsentimiento: () -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { Preferencias(ctx) }
    val alcance = rememberCoroutineScope()
    var intervalo by remember { mutableLongStateOf(prefs.intervaloGpsMs) }
    var soloWifi by remember { mutableStateOf(prefs.soloWifi) }
    var prueba by remember { mutableStateOf<String?>(null) }
    var retirar by remember { mutableStateOf(false) }
    val lista = recorridosLocales()
    val espacio = remember(lista.size) { Almacen(ctx).espacioBytes() }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Encabezado("Configuración")
        Column(Modifier.padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Tarjeta(alPulsar = alEditarParticipante) {
                Etiqueta("Participante")
                FilaDato("Identificador seudónimo", prefs.dispositivoId, Paleta.Acento)
                FilaDato("Alias", prefs.alias.ifBlank { "—" })
                FilaDato("Vehículo", VEHICULOS.firstOrNull { it.first == prefs.tipoVehiculo }?.second ?: prefs.tipoVehiculo)
                Text("Toca para editar o cambiar el servidor", color = Paleta.Tenue, style = MaterialTheme.typography.bodySmall)
            }
            Tarjeta {
                Etiqueta("Servidor")
                Text(prefs.servidor.ifBlank { "Sin configurar" }, color = Paleta.Texto, style = MaterialTheme.typography.bodyMedium)
                FilaDato("Registrado", if (prefs.registrado) "sí" else "pendiente")
                BotonSecundario("Probar conexión", {
                    prueba = "Probando…"
                    alcance.launch {
                        val r = withContext(Dispatchers.IO) { ClienteApi(prefs).salud() }
                        prueba = if (r.ok) "Conexión correcta" else r.mensaje()
                    }
                })
                prueba?.let { Text(it, color = if (it == "Conexión correcta") Paleta.Verde else Paleta.Texto2, style = MaterialTheme.typography.bodySmall) }
            }
            Tarjeta {
                Etiqueta("Recolección GPS")
                Text("Intervalo de captura", color = Paleta.Texto)
                Filtros(listOf("1000" to "1 s", "2000" to "2 s", "5000" to "5 s", "10000" to "10 s"), intervalo.toString()) {
                    intervalo = it.toLong(); prefs.intervaloGpsMs = intervalo; prefs.intervaloPersonalizado = intervalo != 2000L
                }
                Text("2 s es el valor del estudio. Se aplica al siguiente recorrido.", color = Paleta.Tenue, style = MaterialTheme.typography.bodySmall)
                BotonSecundario("Funcionamiento con pantalla apagada", {
                    runCatching { ctx.startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)) }
                })
            }
            Tarjeta {
                Etiqueta("Sincronización y retención")
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Enviar solo con Wi-Fi", color = Paleta.Texto, modifier = Modifier.weight(1f))
                    Switch(soloWifi, { soloWifi = it; prefs.soloWifi = it; Planificador.programar(ctx) },
                        colors = SwitchDefaults.colors(checkedTrackColor = Paleta.Acento))
                }
                FilaDato("Envío automático", "cada ${prefs.syncDias} días")
                FilaDato("Borrado local tras confirmación", "${prefs.retencionDias} días")
                FilaDato("Espacio usado", String.format(Locale.US, "%.1f MB", espacio / 1_048_576.0))
                Text("Estos plazos los define el equipo de investigación desde el servidor.", color = Paleta.Tenue, style = MaterialTheme.typography.bodySmall)
            }
            Tarjeta {
                Etiqueta("Privacidad")
                BotonSecundario("Ver consentimiento informado", alVerConsentimiento)
                BotonSecundario("Retirar consentimiento", { retirar = true })
            }
            FilaDato("Versión", BuildConfig.VERSION_NAME + if (BuildConfig.DEBUG) " (debug)" else "")
            Spacer(Modifier.height(20.dp))
        }
    }
    if (retirar) AlertDialog(
        onDismissRequest = { retirar = false },
        title = { Text("Retirar consentimiento") },
        text = { Text("Se detendrá cualquier recorrido y la app dejará de registrar ubicaciones. Los datos ya enviados permanecen en el servidor: para eliminarlos, comunica tu identificador ${prefs.dispositivoId} al equipo.") },
        confirmButton = { TextButton(onClick = {
            if (EstadoRecorrido.estado.value.activo) RecorridoService.detener(ctx)
            prefs.consentimientoVersion = 0
            retirar = false
            alVerConsentimiento()
        }) { Text("Retirar", color = Paleta.Rojo) } },
        dismissButton = { TextButton(onClick = { retirar = false }) { Text("Cancelar") } },
        containerColor = Paleta.Superficie,
    )
}
