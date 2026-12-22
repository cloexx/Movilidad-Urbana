package com.proyectopuno.recolector.ui

import androidx.annotation.DrawableRes
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import com.proyectopuno.recolector.R
import com.proyectopuno.recolector.nucleo.EstadoSync
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.Polyline
import org.osmdroid.views.overlay.TilesOverlay

@Composable
fun Icono(@DrawableRes id: Int, modifier: Modifier = Modifier, tinte: Color = Paleta.Texto2, tam: Dp = 22.dp) {
    Icon(painterResource(id), contentDescription = null, tint = tinte, modifier = modifier.size(tam))
}

@Composable
fun Tarjeta(modifier: Modifier = Modifier, relleno: Dp = 16.dp, alPulsar: (() -> Unit)? = null, contenido: @Composable ColumnScope.() -> Unit) {
    val m = modifier
        .clip(RoundedCornerShape(16.dp))
        .background(Paleta.Superficie)
        .border(1.dp, Paleta.Borde, RoundedCornerShape(16.dp))
        .let { if (alPulsar != null) it.clickable(onClick = alPulsar) else it }
        .padding(relleno)
    Column(m, verticalArrangement = Arrangement.spacedBy(8.dp), content = contenido)
}

@Composable
fun Etiqueta(texto: String, color: Color = Paleta.Tenue) {
    Text(texto.uppercase(), style = MaterialTheme.typography.labelMedium, color = color)
}

@Composable
fun Metrica(titulo: String, valor: String, modifier: Modifier = Modifier, unidad: String? = null, acento: Boolean = false) {
    Tarjeta(modifier, relleno = 14.dp) {
        Etiqueta(titulo)
        Row(verticalAlignment = Alignment.Bottom) {
            Text(valor, fontFamily = Mono, fontWeight = FontWeight.Medium, fontSize = 24.sp,
                color = if (acento) Paleta.Acento else Paleta.Texto)
            if (unidad != null) Text(" $unidad", color = Paleta.Texto2, fontSize = 13.sp, modifier = Modifier.padding(bottom = 3.dp))
        }
    }
}

@Composable
fun BotonPrincipal(texto: String, alPulsar: () -> Unit, modifier: Modifier = Modifier, @DrawableRes icono: Int? = null,
                   color: Color = Paleta.Acento, habilitado: Boolean = true) {
    Button(
        onClick = alPulsar, enabled = habilitado,
        modifier = modifier.fillMaxWidth().height(56.dp),
        shape = RoundedCornerShape(14.dp),
        colors = ButtonDefaults.buttonColors(containerColor = color, contentColor = if (color == Paleta.Rojo) Color.White else Color(0xFF04201C),
            disabledContainerColor = Paleta.Superficie3, disabledContentColor = Paleta.Tenue),
    ) {
        if (icono != null) { Icono(icono, tinte = if (color == Paleta.Rojo) Color.White else Color(0xFF04201C)); Spacer(Modifier.width(10.dp)) }
        Text(texto, style = MaterialTheme.typography.labelLarge)
    }
}

@Composable
fun BotonSecundario(texto: String, alPulsar: () -> Unit, modifier: Modifier = Modifier, habilitado: Boolean = true, @DrawableRes icono: Int? = null) {
    OutlinedButton(onClick = alPulsar, enabled = habilitado, modifier = modifier.fillMaxWidth().height(50.dp),
        shape = RoundedCornerShape(14.dp), border = BorderStroke(1.dp, Paleta.Borde2),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = Paleta.Texto)) {
        if (icono != null) { Icono(icono, tam = 18.dp); Spacer(Modifier.width(8.dp)) }
        Text(texto)
    }
}

@Composable
fun Encabezado(titulo: String, subtitulo: String? = null, alVolver: (() -> Unit)? = null, accion: (@Composable RowScope.() -> Unit)? = null) {
    Row(Modifier.fillMaxWidth().padding(start = if (alVolver != null) 4.dp else 20.dp, end = 12.dp, top = 12.dp, bottom = 8.dp),
        verticalAlignment = Alignment.CenterVertically) {
        if (alVolver != null) IconButton(onClick = alVolver) { Icono(R.drawable.ic_atras, tinte = Paleta.Texto) }
        Column(Modifier.weight(1f)) {
            Text(titulo, style = MaterialTheme.typography.headlineSmall, color = Paleta.Texto)
            if (subtitulo != null) Text(subtitulo, style = MaterialTheme.typography.bodySmall, color = Paleta.Tenue)
        }
        accion?.invoke(this)
    }
}

@Composable
fun FilaDato(etiqueta: String, valor: String, colorValor: Color = Paleta.Texto) {
    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        Text(etiqueta, color = Paleta.Texto2, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
        Text(valor, color = colorValor, fontFamily = Mono, fontSize = 13.5.sp)
    }
}

fun colorEstado(e: EstadoSync): Color = when (e) {
    EstadoSync.CONFIRMADO, EstadoSync.ELIMINADO_LOCAL -> Paleta.Verde
    EstadoSync.PENDIENTE, EstadoSync.SIN_CONFIRMAR -> Paleta.Naranja
    EstadoSync.ENVIANDO, EstadoSync.GRABANDO -> Paleta.Acento
    EstadoSync.ERROR -> Paleta.Rojo
}

@Composable
fun Chip(texto: String, color: Color) {
    Row(Modifier.clip(RoundedCornerShape(50)).background(color.copy(alpha = 0.12f)).padding(horizontal = 10.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(6.dp).clip(CircleShape).background(color))
        Spacer(Modifier.width(6.dp))
        Text(texto, color = color, fontSize = 12.sp, fontWeight = FontWeight.Medium)
    }
}

/** Punto que late suavemente (GPS activo). */
@Composable
fun Pulso(color: Color, tam: Dp = 10.dp) {
    val t = rememberInfiniteTransition(label = "pulso")
    val a by t.animateFloat(0.35f, 1f, infiniteRepeatable(tween(900), RepeatMode.Reverse), label = "alfa")
    Box(Modifier.size(tam).alpha(a).clip(CircleShape).background(color))
}

@Composable
fun Aviso(texto: String, color: Color = Paleta.Naranja, @DrawableRes icono: Int = R.drawable.ic_alerta) {
    Surface(shape = RoundedCornerShape(12.dp), color = color.copy(alpha = 0.10f), border = BorderStroke(1.dp, color.copy(alpha = 0.35f))) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icono(icono, tinte = color, tam = 20.dp)
            Spacer(Modifier.width(10.dp))
            Text(texto, color = Paleta.Texto, style = MaterialTheme.typography.bodySmall)
        }
    }
}

val RellenoPantalla = PaddingValues(horizontal = 20.dp, vertical = 8.dp)

// ==========================================================
// MAPA OPENSTREETMAP (osmdroid, estilo oscuro)
// ==========================================================

@Composable
fun MapaOsm(
    rutas: List<List<Pair<Double, Double>>>,
    modifier: Modifier = Modifier,
    seguir: Boolean = false,
    zoom: Double = 15.5,
) {
    val ctx = LocalContext.current
    val ciclo = LocalLifecycleOwner.current.lifecycle
    val navegador = LocalUriHandler.current
    val mapa = remember {
        MapView(ctx).apply {
            setTileSource(TileSourceFactory.MAPNIK)
            setMultiTouchControls(true)
            zoomController.setVisibility(org.osmdroid.views.CustomZoomButtonsController.Visibility.NEVER)
            controller.setZoom(zoom)
            controller.setCenter(GeoPoint(-15.8402, -70.0219))
            overlayManager.tilesOverlay.setColorFilter(TilesOverlay.INVERT_COLORS)
            setBackgroundColor(android.graphics.Color.rgb(8, 13, 19))
        }
    }
    DisposableEffect(mapa, ciclo) {
        val obs = LifecycleEventObserver { _, e ->
            when (e) {
                Lifecycle.Event.ON_RESUME -> mapa.onResume()
                Lifecycle.Event.ON_PAUSE -> mapa.onPause()
                else -> Unit
            }
        }
        ciclo.addObserver(obs)
        onDispose { ciclo.removeObserver(obs); mapa.onPause(); mapa.onDetach() }
    }
    LaunchedEffect(rutas) {
        mapa.overlays.removeAll { it is Polyline }
        rutas.forEachIndexed { i, r ->
            if (r.size >= 2) {
                val linea = Polyline().apply {
                    outlinePaint.color = if (i == rutas.lastIndex && seguir) android.graphics.Color.rgb(45, 212, 191)
                        else android.graphics.Color.argb(200, 79, 140, 255)
                    outlinePaint.strokeWidth = if (i == rutas.lastIndex && seguir) 11f else 7f
                    outlinePaint.strokeCap = android.graphics.Paint.Cap.ROUND
                    setPoints(r.map { GeoPoint(it.first, it.second) })
                }
                mapa.overlays.add(linea)
            }
        }
        val ultimo = rutas.lastOrNull()?.lastOrNull()
        if (ultimo != null && (seguir || rutas.size == 1)) mapa.controller.setCenter(GeoPoint(ultimo.first, ultimo.second))
        mapa.invalidate()
    }
    Box(modifier.clip(RoundedCornerShape(16.dp)).border(1.dp, Paleta.Borde, RoundedCornerShape(16.dp))) {
        AndroidView(factory = { mapa }, modifier = Modifier.fillMaxSize())
        Text("© OpenStreetMap contributors", color = Paleta.Texto2, fontSize = 10.sp,
            modifier = Modifier.align(Alignment.BottomEnd).background(Paleta.Fondo.copy(alpha = 0.75f))
                .clickable { navegador.openUri("https://www.openstreetmap.org/copyright") }.padding(horizontal = 6.dp, vertical = 3.dp))
    }
}
