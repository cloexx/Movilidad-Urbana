package com.proyectopuno.recolector

import android.content.Intent
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.proyectopuno.recolector.datos.Preferencias
import com.proyectopuno.recolector.nucleo.Formato
import com.proyectopuno.recolector.servicio.EstadoRecorrido
import com.proyectopuno.recolector.ui.Icono
import com.proyectopuno.recolector.ui.Paleta
import com.proyectopuno.recolector.ui.TemaPuno
import com.proyectopuno.recolector.ui.pantallas.PantallaActivo
import com.proyectopuno.recolector.ui.pantallas.PantallaBienvenida
import com.proyectopuno.recolector.ui.pantallas.PantallaConfiguracion
import com.proyectopuno.recolector.ui.pantallas.PantallaConsentimiento
import com.proyectopuno.recolector.ui.pantallas.PantallaFinalizar
import com.proyectopuno.recolector.ui.pantallas.PantallaHistorial
import com.proyectopuno.recolector.ui.pantallas.PantallaInicio
import com.proyectopuno.recolector.ui.pantallas.PantallaMapa
import com.proyectopuno.recolector.ui.pantallas.PantallaPreparar
import com.proyectopuno.recolector.ui.pantallas.PantallaRegistro
import com.proyectopuno.recolector.ui.pantallas.PantallaResumen
import com.proyectopuno.recolector.ui.pantallas.PantallaSincronizacion

object Rutas {
    const val BIENVENIDA = "bienvenida"
    const val REGISTRO = "registro"
    const val CONSENTIMIENTO = "consentimiento"
    const val INICIO = "inicio"
    const val MAPA = "mapa"
    const val PREPARAR = "preparar"
    const val ACTIVO = "activo"
    const val FINALIZAR = "finalizar"
    const val RESUMEN = "resumen/{id}"
    const val HISTORIAL = "historial"
    const val SYNC = "sincronizacion"
    const val AJUSTES = "ajustes"
    fun resumen(id: String) = "resumen/$id"
}

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        leerEnlace(intent)
        val prefs = Preferencias(this)
        val inicio = when {
            EstadoRecorrido.estado.value.activo || prefs.recorridoActivo != null -> Rutas.ACTIVO
            !prefs.bienvenidaVista -> Rutas.BIENVENIDA
            !prefs.configurado && !prefs.consentimientoVigente -> Rutas.REGISTRO
            !prefs.consentimientoVigente -> Rutas.CONSENTIMIENTO
            !prefs.configurado -> Rutas.REGISTRO
            else -> Rutas.INICIO
        }
        setContent { TemaPuno { App(inicio) } }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        leerEnlace(intent)
    }

    /** Enlace punomov://config enviado por el equipo de investigación. */
    private fun leerEnlace(intent: Intent?) {
        val datos = intent?.dataString ?: return
        val par = Formato.leerEnlace(datos) ?: return
        val error = Formato.validarServidor(par.first, BuildConfig.DEBUG)
        if (error != null) {
            Toast.makeText(this, error, Toast.LENGTH_LONG).show()
            return
        }
        val prefs = Preferencias(this)
        prefs.servidor = par.first
        prefs.claveProyecto = par.second
        prefs.token = null
        Toast.makeText(this, "Servidor configurado: ${par.first}", Toast.LENGTH_LONG).show()
    }
}

private data class Pestana(val ruta: String, val titulo: String, val icono: Int)

private val PESTANAS = listOf(
    Pestana(Rutas.INICIO, "Inicio", R.drawable.ic_inicio),
    Pestana(Rutas.MAPA, "Mapa", R.drawable.ic_mapa),
    Pestana(Rutas.HISTORIAL, "Historial", R.drawable.ic_historial),
    Pestana(Rutas.SYNC, "Envíos", R.drawable.ic_nube),
    Pestana(Rutas.AJUSTES, "Ajustes", R.drawable.ic_ajustes),
)

@Composable
private fun App(inicio: String) {
    val nav = rememberNavController()
    val entrada by nav.currentBackStackEntryAsState()
    val ruta = entrada?.destination?.route
    val estado by EstadoRecorrido.estado.collectAsState()
    val conBarra = PESTANAS.any { it.ruta == ruta }

    Scaffold(
        containerColor = Paleta.Fondo,
        bottomBar = {
            if (conBarra) NavigationBar(containerColor = Paleta.Superficie, tonalElevation = 0.dp) {
                PESTANAS.forEach { p ->
                    NavigationBarItem(
                        selected = ruta == p.ruta,
                        onClick = { irPestana(nav, p.ruta) },
                        icon = { Icono(p.icono, tinte = if (ruta == p.ruta) Paleta.Acento else Paleta.Tenue) },
                        label = { Text(p.titulo, fontSize = 11.sp) },
                        colors = NavigationBarItemDefaults.colors(
                            selectedTextColor = Paleta.Acento, unselectedTextColor = Paleta.Tenue,
                            indicatorColor = Paleta.Acento.copy(alpha = 0.12f)),
                    )
                }
            }
        },
    ) { relleno ->
        Box(Modifier.fillMaxSize().padding(relleno).let { if (conBarra) it else it.safeDrawingPadding() }) {
            NavHost(
                navController = nav, startDestination = inicio,
                enterTransition = { fadeIn() + slideInHorizontally { it / 12 } },
                exitTransition = { fadeOut() },
                popEnterTransition = { fadeIn() },
                popExitTransition = { fadeOut() + slideOutHorizontally { it / 12 } },
            ) {
                composable(Rutas.BIENVENIDA) { PantallaBienvenida { nav.navigate(Rutas.REGISTRO) } }
                composable(Rutas.REGISTRO) {
                    PantallaRegistro(alContinuar = {
                        nav.navigate(Rutas.CONSENTIMIENTO) { popUpTo(Rutas.REGISTRO) { inclusive = false } }
                    }, alVolver = if (nav.previousBackStackEntry != null) ({ nav.popBackStack(); Unit }) else null)
                }
                composable(Rutas.CONSENTIMIENTO) {
                    PantallaConsentimiento(alAceptar = {
                        nav.navigate(Rutas.INICIO) { popUpTo(0) { inclusive = true } }
                    })
                }
                composable(Rutas.INICIO) {
                    PantallaInicio(
                        alIniciar = { nav.navigate(Rutas.PREPARAR) },
                        alVerActivo = { nav.navigate(Rutas.ACTIVO) },
                        alVerRecorrido = { nav.navigate(Rutas.resumen(it)) },
                        alVerSync = { irPestana(nav, Rutas.SYNC) },
                        alConfigurar = { nav.navigate(Rutas.REGISTRO) },
                    )
                }
                composable(Rutas.MAPA) { PantallaMapa() }
                composable(Rutas.PREPARAR) {
                    PantallaPreparar(alVolver = { nav.popBackStack() }, alIniciado = {
                        nav.navigate(Rutas.ACTIVO) { popUpTo(Rutas.INICIO) }
                    })
                }
                composable(Rutas.ACTIVO) {
                    PantallaActivo(alFinalizar = { nav.navigate(Rutas.FINALIZAR) }, alSalir = {
                        nav.navigate(Rutas.INICIO) { popUpTo(0) { inclusive = true } }
                    })
                }
                composable(Rutas.FINALIZAR) {
                    PantallaFinalizar(alContinuar = { nav.popBackStack() }, alFinalizado = { id ->
                        nav.navigate(if (id != null) Rutas.resumen(id) else Rutas.INICIO) { popUpTo(Rutas.INICIO) }
                    })
                }
                composable(Rutas.RESUMEN, arguments = listOf(navArgument("id") { type = NavType.StringType })) { e ->
                    PantallaResumen(e.arguments?.getString("id") ?: "", alVolver = {
                        if (!nav.popBackStack(Rutas.INICIO, inclusive = false)) nav.navigate(Rutas.INICIO)
                    })
                }
                composable(Rutas.HISTORIAL) { PantallaHistorial(alVer = { nav.navigate(Rutas.resumen(it)) }) }
                composable(Rutas.SYNC) { PantallaSincronizacion() }
                composable(Rutas.AJUSTES) {
                    PantallaConfiguracion(alEditarParticipante = { nav.navigate(Rutas.REGISTRO) },
                        alVerConsentimiento = { nav.navigate(Rutas.CONSENTIMIENTO) })
                }
            }
        }
    }
    // Si el recorrido termina desde la notificación, se sale de la pantalla activa.
    if (!estado.activo && ruta == Rutas.ACTIVO && estado.ultimoFinalizado != null) {
        val id = estado.ultimoFinalizado
        LaunchedEffect(id) {
            nav.navigate(if (id != null) Rutas.resumen(id) else Rutas.INICIO) { popUpTo(Rutas.ACTIVO) { inclusive = true } }
        }
    }
}

private fun irPestana(nav: NavHostController, ruta: String) {
    nav.navigate(ruta) {
        popUpTo(Rutas.INICIO) { saveState = true }
        launchSingleTop = true
        restoreState = true
    }
}
