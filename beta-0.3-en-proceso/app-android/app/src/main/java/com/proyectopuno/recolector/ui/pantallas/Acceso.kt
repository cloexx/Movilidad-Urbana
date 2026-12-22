package com.proyectopuno.recolector.ui.pantallas

import androidx.compose.foundation.Canvas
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.proyectopuno.recolector.BuildConfig
import com.proyectopuno.recolector.R
import com.proyectopuno.recolector.datos.Preferencias
import com.proyectopuno.recolector.nucleo.Formato
import com.proyectopuno.recolector.red.ClienteApi
import com.proyectopuno.recolector.ui.Aviso
import com.proyectopuno.recolector.ui.BotonPrincipal
import com.proyectopuno.recolector.ui.BotonSecundario
import com.proyectopuno.recolector.ui.Encabezado
import com.proyectopuno.recolector.ui.Etiqueta
import com.proyectopuno.recolector.ui.Icono
import com.proyectopuno.recolector.ui.Paleta
import com.proyectopuno.recolector.ui.Tarjeta
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// ==========================================================
// 1. BIENVENIDA
// ==========================================================

@Composable
fun PantallaBienvenida(alContinuar: () -> Unit) {
    val ctx = LocalContext.current
    // Animación discreta: una red de nodos que se conecta poco a poco.
    var progreso by remember { mutableFloatStateOf(0f) }
    LaunchedEffect(Unit) { while (progreso < 1f) { delay(16); progreso = (progreso + 0.012f).coerceAtMost(1f) } }
    val nodos = remember { listOf(0.12f to 0.72f, 0.3f to 0.5f, 0.52f to 0.6f, 0.7f to 0.32f, 0.88f to 0.22f, 0.36f to 0.18f, 0.66f to 0.82f, 0.86f to 0.62f) }
    val aristas = remember { listOf(0 to 1, 1 to 2, 2 to 3, 3 to 4, 1 to 5, 2 to 6, 3 to 7, 6 to 7) }

    Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.SpaceBetween) {
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Spacer(Modifier.height(24.dp))
            Etiqueta("Universidad Nacional del Altiplano · Puno", Paleta.Acento)
            Text("Puno en\nmovimiento", style = MaterialTheme.typography.displaySmall, color = Paleta.Texto, lineHeight = 40.sp)
            Text("Tus recorridos ayudan a construir un mapa vivo de la velocidad de las calles de Puno, con datos abiertos para la investigación.",
                style = MaterialTheme.typography.bodyLarge, color = Paleta.Texto2)
        }
        Canvas(Modifier.fillMaxWidth().height(240.dp)) {
            val visibles = (aristas.size * progreso).toInt()
            aristas.take(visibles).forEach { (a, b) ->
                drawLine(Paleta.Acento.copy(alpha = 0.8f), Offset(nodos[a].first * size.width, nodos[a].second * size.height),
                    Offset(nodos[b].first * size.width, nodos[b].second * size.height), strokeWidth = 5f)
            }
            nodos.forEachIndexed { i, (x, y) ->
                val activo = aristas.take(visibles).any { it.first == i || it.second == i }
                drawCircle(if (activo) Paleta.Acento else Paleta.Borde2, radius = if (activo) 13f else 9f, center = Offset(x * size.width, y * size.height))
                if (!activo) drawCircle(Paleta.Fondo, radius = 5f, center = Offset(x * size.width, y * size.height))
            }
            drawCircle(Paleta.Acento.copy(alpha = 0.15f), radius = 34f * progreso, center = Offset(nodos[4].first * size.width, nodos[4].second * size.height), style = Stroke(3f))
        }
        Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Punto(R.drawable.ic_gps, "Solo registra cuando tú inicias un recorrido")
            Punto(R.drawable.ic_escudo, "Identificador seudónimo: sin nombre ni teléfono")
            Punto(R.drawable.ic_nube, "Envío automático y seguro al servidor del proyecto")
            Spacer(Modifier.height(12.dp))
            BotonPrincipal("Comenzar", { Preferencias(ctx).bienvenidaVista = true; alContinuar() })
        }
    }
}

@Composable
private fun Punto(icono: Int, texto: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(36.dp).background(Paleta.Superficie2, RoundedCornerShape(10.dp)), contentAlignment = Alignment.Center) {
            Icono(icono, tinte = Paleta.Acento, tam = 18.dp)
        }
        Spacer(Modifier.width(12.dp))
        Text(texto, color = Paleta.Texto, style = MaterialTheme.typography.bodyMedium)
    }
}

// ==========================================================
// 2. REGISTRO / IDENTIFICACIÓN DEL PARTICIPANTE
// ==========================================================

val VEHICULOS = listOf("auto" to "Auto", "taxi" to "Taxi", "combi" to "Combi", "bus" to "Bus", "moto" to "Moto", "bicicleta" to "Bicicleta", "pie" to "A pie")

@Composable
fun campoColores() = OutlinedTextFieldDefaults.colors(
    focusedBorderColor = Paleta.Acento, unfocusedBorderColor = Paleta.Borde2, focusedLabelColor = Paleta.Acento,
    unfocusedLabelColor = Paleta.Texto2, cursorColor = Paleta.Acento, focusedContainerColor = Paleta.Superficie,
    unfocusedContainerColor = Paleta.Superficie)

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PantallaRegistro(alContinuar: () -> Unit, alVolver: (() -> Unit)?) {
    val ctx = LocalContext.current
    val prefs = remember { Preferencias(ctx) }
    val alcance = rememberCoroutineScope()
    var alias by remember { mutableStateOf(prefs.alias) }
    var codigo by remember { mutableStateOf(prefs.codigoParticipante) }
    var vehiculo by remember { mutableStateOf(prefs.tipoVehiculo) }
    var servidor by remember { mutableStateOf(prefs.servidor) }
    var clave by remember { mutableStateOf(prefs.claveProyecto) }
    var mensaje by remember { mutableStateOf<Pair<String, Boolean>?>(null) }
    var probando by remember { mutableStateOf(false) }

    fun guardar(): Boolean {
        val error = Formato.validarServidor(servidor, BuildConfig.DEBUG)
        if (error != null) { mensaje = error to false; return false }
        if (clave.isBlank()) { mensaje = "Falta la clave del proyecto" to false; return false }
        if (servidor.trimEnd('/') != prefs.servidor || clave != prefs.claveProyecto) prefs.token = null
        prefs.alias = alias; prefs.codigoParticipante = codigo; prefs.tipoVehiculo = vehiculo
        prefs.servidor = servidor; prefs.claveProyecto = clave
        return true
    }

    Column(Modifier.fillMaxSize()) {
        Encabezado("Identificación", "Paso 1 de 2 · participante y servidor", alVolver)
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Tarjeta {
                Etiqueta("Tu identificador seudónimo")
                Text(prefs.dispositivoId, fontSize = 22.sp, color = Paleta.Acento, fontFamily = com.proyectopuno.recolector.ui.Mono)
                Text("Generado al azar en este teléfono. Con él puedes pedir al equipo la consulta o eliminación de tus datos.",
                    style = MaterialTheme.typography.bodySmall, color = Paleta.Texto2)
            }
            OutlinedTextField(alias, { alias = it.take(40) }, label = { Text("Alias (opcional)") }, singleLine = true,
                modifier = Modifier.fillMaxWidth(), colors = campoColores(), supportingText = { Text("Solo lo ve el equipo. No uses tu nombre completo.") })
            OutlinedTextField(codigo, { codigo = it.take(20) }, label = { Text("Código de participante (opcional)") }, singleLine = true,
                modifier = Modifier.fillMaxWidth(), colors = campoColores())
            Etiqueta("Tipo de vehículo habitual")
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                VEHICULOS.forEach { (k, t) ->
                    FilterChip(selected = vehiculo == k, onClick = { vehiculo = k }, label = { Text(t) },
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = Paleta.Acento.copy(alpha = 0.15f),
                            selectedLabelColor = Paleta.Acento, labelColor = Paleta.Texto2))
                }
            }
            Spacer(Modifier.height(4.dp))
            Etiqueta("Servidor del proyecto")
            BotonSecundario("Pegar enlace de configuración", {
                val cm = ctx.getSystemService(android.content.ClipboardManager::class.java)
                val texto = cm?.primaryClip?.takeIf { it.itemCount > 0 }?.getItemAt(0)?.coerceToText(ctx)?.toString() ?: ""
                val par = Formato.leerEnlace(texto)
                if (par == null) mensaje = "El portapapeles no contiene un enlace punomov://config" to false
                else { servidor = par.first; clave = par.second; mensaje = "Datos del servidor cargados" to true }
            }, icono = R.drawable.ic_nube)
            OutlinedTextField(servidor, { servidor = it.trim() }, label = { Text("Dirección (https://…)") }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri), modifier = Modifier.fillMaxWidth(), colors = campoColores())
            OutlinedTextField(clave, { clave = it.trim() }, label = { Text("Clave del proyecto") }, singleLine = true,
                visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth(), colors = campoColores())
            BotonSecundario(if (probando) "Probando…" else "Probar conexión", {
                if (!guardar()) return@BotonSecundario
                probando = true
                alcance.launch {
                    val r = withContext(Dispatchers.IO) { ClienteApi(prefs).salud() }
                    probando = false
                    mensaje = if (r.ok) "Conexión correcta con el servidor" to true else r.mensaje() to false
                }
            }, habilitado = !probando, icono = R.drawable.ic_check)
            mensaje?.let { (t, ok) -> Aviso(t, if (ok) Paleta.Verde else Paleta.Naranja, if (ok) R.drawable.ic_check else R.drawable.ic_alerta) }
            Spacer(Modifier.height(8.dp))
        }
        Box(Modifier.padding(20.dp)) {
            BotonPrincipal("Continuar", { if (guardar()) alContinuar() })
        }
    }
}

// ==========================================================
// 3. CONSENTIMIENTO INFORMADO
// ==========================================================

private val SECCIONES = listOf(
    "Propósito" to "Proyecto de investigación de la Universidad Nacional del Altiplano para estudiar la movilidad urbana de Puno: velocidad de las calles, comportamiento por días y horas, cobertura de la red vial y posibles anomalías.",
    "Qué se registra" to "Latitud, longitud, altitud, velocidad, precisión, dirección, fecha y hora, cada 2 segundos, ÚNICAMENTE mientras tú mantienes activo un recorrido. Tu teléfono se identifica con un código seudónimo aleatorio. No se registran nombre, número telefónico, contactos, IMEI ni otras aplicaciones.",
    "Envío y conservación" to "Los recorridos se guardan en el teléfono y se envían automáticamente cada 7 días (o cuando tú lo decidas) al servidor del proyecto mediante HTTPS. Tras la confirmación del servidor permanecen 3 días en el teléfono y luego se eliminan de él. Los datos pendientes de envío nunca se borran.",
    "Uso de la información" to "Los datos se procesan para obtener velocidades por tramo de calle. Los conjuntos de datos que se compartan con otros investigadores serán agregados o anonimizados: sin identificadores y sin el inicio ni el final de cada recorrido.",
    "Tus derechos (Ley N.º 29733)" to "Tu participación es voluntaria. Puedes pausar o finalizar cualquier recorrido, retirar tu consentimiento en Ajustes y solicitar el acceso, rectificación, cancelación u oposición al tratamiento de tus datos indicando tu identificador seudónimo al equipo de investigación.",
    "Seguridad" to "Comunicación cifrada (HTTPS), clave de acceso por dispositivo, panel administrativo protegido y copias de seguridad del servidor. El mapa usa teselas de OpenStreetMap, que reciben las solicitudes de las zonas visualizadas.",
)

@Composable
fun PantallaConsentimiento(alAceptar: () -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { Preferencias(ctx) }
    val alcance = rememberCoroutineScope()
    var leido by remember { mutableStateOf(false) }
    var mayor by remember { mutableStateOf(false) }
    var registrando by remember { mutableStateOf(false) }
    var aviso by remember { mutableStateOf<String?>(null) }

    Column(Modifier.fillMaxSize()) {
        Encabezado("Consentimiento informado", "Paso 2 de 2 · versión ${Preferencias.VERSION_CONSENTIMIENTO}")
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            SECCIONES.forEach { (t, d) ->
                Tarjeta {
                    Text(t, style = MaterialTheme.typography.titleMedium, color = Paleta.Texto)
                    Text(d, style = MaterialTheme.typography.bodyMedium, color = Paleta.Texto2)
                }
            }
            Fila(leido, { leido = it }, "Leí y comprendí la información anterior.")
            Fila(mayor, { mayor = it }, "Soy mayor de 18 años y acepto participar voluntariamente.")
            aviso?.let { Aviso(it) }
        }
        Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            BotonPrincipal(if (registrando) "Registrando…" else "Acepto participar", {
                prefs.consentimientoVersion = Preferencias.VERSION_CONSENTIMIENTO
                prefs.consentimientoFecha = System.currentTimeMillis()
                registrando = true
                alcance.launch {
                    val r = withContext(Dispatchers.IO) { ClienteApi(prefs).registrar() }
                    registrando = false
                    if (r.ok || r.sinConexion) {
                        // Sin Internet se registrará automáticamente en el primer envío.
                        alAceptar()
                    } else aviso = r.mensaje()
                }
            }, habilitado = leido && mayor && !registrando, icono = R.drawable.ic_check)
            Text("Si no aceptas, puedes cerrar la aplicación: no se registrará ninguna ubicación.",
                style = MaterialTheme.typography.bodySmall, color = Paleta.Tenue)
        }
    }
}

@Composable
private fun Fila(valor: Boolean, cambio: (Boolean) -> Unit, texto: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Checkbox(valor, cambio, colors = CheckboxDefaults.colors(checkedColor = Paleta.Acento, checkmarkColor = Paleta.Fondo, uncheckedColor = Paleta.Borde2))
        Text(texto, color = Paleta.Texto, style = MaterialTheme.typography.bodyMedium)
    }
}
