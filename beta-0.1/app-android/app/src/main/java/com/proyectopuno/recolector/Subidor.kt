package com.proyectopuno.recolector

import android.content.Context
import android.os.Build

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

import org.json.JSONObject

import java.net.HttpURLConnection
import java.net.URL


object Subidor {

    private val mutex = Mutex()

    // Resultado del envio
    data class Resultado(
        val subidos: Int,
        val fallidos: Int,
        val error: String?
    )


    // ======================================================
    // ENVIAR RECORRIDOS PENDIENTES
    // ======================================================

    suspend fun subirPendientes(
        context: Context
    ): Resultado = withContext(Dispatchers.IO) {

        mutex.withLock {

            val almacen = AlmacenRecorridos(context)

            val estado = EstadoRecorrido.estado.value

            if (estado.activo) {
                return@withLock Resultado(
                    0,
                    0,
                    "Finaliza el recorrido antes de enviar"
                )
            }

            almacen.cerrarInconclusos(estado.idRecorrido)

            var ok = 0
            var mal = 0
            var error: String? = null


            // Recorrer los archivos pendientes
            for (id in almacen.pendientes()) {

                var conexion: HttpURLConnection? = null

                try {

                    // Preparar los datos del recorrido
                    val cuerpo = almacen.armarJson(
                        id,
                        Build.MODEL
                    )

                    if (cuerpo == null) {
                        mal++
                        error = "Recorrido sin datos disponibles"
                        continue
                    }


                    // Direccion de nuestro servidor FastAPI
                    val url = URL(
                        "${Config.SERVIDOR}/api/recorridos"
                    )


                    // Abrir conexion HTTP
                    val con = url.openConnection()
                            as HttpURLConnection

                    conexion = con

                    con.requestMethod = "POST"

                    con.connectTimeout = 10_000

                    con.readTimeout = 30_000

                    con.doOutput = true

                    con.instanceFollowRedirects = false


                    // Encabezados de la peticion
                    con.setRequestProperty(
                        "Content-Type",
                        "application/json; charset=utf-8"
                    )

                    con.setRequestProperty(
                        "X-API-Key",
                        Config.API_KEY
                    )


                    // Enviar los datos JSON
                    con.outputStream.use {

                        it.write(
                            cuerpo.toString()
                                .toByteArray(Charsets.UTF_8)
                        )
                    }


                    // Obtener respuesta del servidor
                    val codigo = con.responseCode


                    if (codigo == HttpURLConnection.HTTP_OK) {

                        val respuesta = con.inputStream
                            .bufferedReader()
                            .use { it.readText() }

                        val resultado = JSONObject(respuesta)

                        if (
                            resultado.optBoolean("ok", false) &&
                            resultado.optString("id") == id
                        ) {

                            // Archivar recorrido confirmado
                            almacen.archivar(id)

                            ok++

                        } else {

                            mal++

                            error = "Respuesta del servidor no valida"
                        }

                    } else {

                        mal++

                        error = when (codigo) {

                            401 -> "Clave API incorrecta"

                            403 -> "Acceso denegado"

                            422 -> "Datos del recorrido no validos"

                            500 -> "Error interno del servidor"

                            else -> "Error HTTP $codigo"
                        }
                    }

                } catch (e: CancellationException) {

                    throw e

                } catch (e: Exception) {

                    mal++

                    error = e.message
                        ?: e.javaClass.simpleName

                } finally {

                    conexion?.disconnect()
                }
            }


            // Devolver resumen del proceso
            Resultado(
                subidos = ok,
                fallidos = mal,
                error = error
            )
        }
    }
}