package com.proyectopuno.recolector

import com.proyectopuno.recolector.nucleo.Checksum
import com.proyectopuno.recolector.nucleo.EstadoSync
import com.proyectopuno.recolector.nucleo.Formato
import com.proyectopuno.recolector.nucleo.PuntoCanonico
import com.proyectopuno.recolector.nucleo.Retencion
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NucleoTest {

    private val dia = Retencion.DIA_MS
    private val ahora = 1_800_000_000_000L

    @Test
    fun checksumCoincideConElServidor() {
        // Valor calculado con puno.db.checksum_puntos (Python) para los mismos puntos.
        val pts = listOf(
            PuntoCanonico(1797062400000, -15.8402, -70.0219),
            PuntoCanonico(1797062402000, -15.84031234567, -70.02200000049),
        )
        assertEquals(CHECKSUM_SERVIDOR, Checksum.de(pts))
    }

    @Test
    fun confirmadosSeEliminanSoloTrasTresDias() {
        assertFalse(Retencion.debeEliminar(EstadoSync.CONFIRMADO, ahora - 2 * dia, ahora, 3))
        assertTrue(Retencion.debeEliminar(EstadoSync.CONFIRMADO, ahora - 3 * dia, ahora, 3))
        assertTrue(Retencion.debeEliminar(EstadoSync.CONFIRMADO, ahora - 10 * dia, ahora, 3))
    }

    @Test
    fun pendientesYErroresNuncaSeEliminan() {
        for (e in listOf(EstadoSync.PENDIENTE, EstadoSync.SIN_CONFIRMAR, EstadoSync.ERROR, EstadoSync.ENVIANDO, EstadoSync.GRABANDO)) {
            assertFalse(e.name, Retencion.debeEliminar(e, ahora - 100 * dia, ahora, 3))
        }
        assertFalse(Retencion.debeEliminar(EstadoSync.CONFIRMADO, null, ahora, 3))
    }

    @Test
    fun envioSemanal() {
        assertTrue(Retencion.tocaEnvio(0, ahora, 7))
        assertFalse(Retencion.tocaEnvio(ahora - 6 * dia, ahora, 7))
        assertTrue(Retencion.tocaEnvio(ahora - 7 * dia, ahora, 7))
    }

    @Test
    fun enlaceDeConfiguracion() {
        val r = Formato.leerEnlace("Únete: punomov://config?servidor=https%3A%2F%2Fpuno.ejemplo.org&clave=pm-abc_123")
        assertEquals("https://puno.ejemplo.org" to "pm-abc_123", r)
        assertNull(Formato.leerEnlace("https://otra.cosa"))
        assertNull(Formato.validarServidor("https://puno.ejemplo.org", false))
        assertTrue(Formato.validarServidor("http://127.0.0.1:8001", false) != null)
        assertNull(Formato.validarServidor("http://10.0.2.2:8001", true))
        assertTrue(Formato.validarServidor("http://puno.org", false) != null)
    }

    companion object {
        const val CHECKSUM_SERVIDOR = "bb7637c0860e304fc8ae0d05842c14152ceb701934627cbcdd6f3d903691699a"
    }
}
