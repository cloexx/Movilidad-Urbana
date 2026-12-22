# Artículo y sustento académico

## Artículo de investigación: Puno en movimiento

Explica el problema, la arquitectura, los métodos de procesamiento, el uso de grafos, la evaluación simulada y las limitaciones de las capturas reales.

- [Versión PDF para lectura](1_Articulo_Puno_en_movimiento.pdf)
- [Versión Word editable](1_Articulo_Puno_en_movimiento.docx)
- [Fuente LaTeX](2_Articulo_LaTeX/Articulo_Puno_en_movimiento.tex)
- [Figuras de LaTeX](2_Articulo_LaTeX/figuras/)

Se conserva la estructura relativa de LaTeX: las imágenes de `figuras/` deben permanecer junto al archivo `.tex` dentro de `2_Articulo_LaTeX/`. Para compilar se necesita una distribución LaTeX compatible con los paquetes declarados en la fuente. No se recompiló ni se corrigieron los originales al organizar esta carpeta.

## Estado del arte: ¿Cómo se mide el tránsito de una ciudad?

Revisión bibliográfica del equipo sobre redes viales, Dijkstra, crowdsensing, precisión GPS, map-matching, agrupación temporal y experiencias nacionales e internacionales.

- [Versión PDF](3_Estado_del_arte_Puno_en_movimiento.pdf)
- [Versión Word editable](3_Estado_del_arte_Puno_en_movimiento.docx)

## Relación con la implementación

| Tema del estado del arte | Aplicación en el repositorio |
|---|---|
| Grafo de la ciudad y OpenStreetMap | `servidor/puno/grafo.py` |
| Captura voluntaria de ubicación | `app-android/` |
| Limpieza y asociación espacial | `servidor/puno/procesar.py` |
| Perfiles y anomalías | `servidor/puno/perfiles.py`, `anomalias.py` |
| Arquitectura cliente-servidor | `servidor/puno/api.py`, `visualizador/` |
| Rutas y estructuras de datos | `cpp/grafo_aristas.cpp` |

Las referencias bibliográficas se conservan dentro de los documentos originales. Antes de hacer público el repositorio, confirmar con todos los coautores la autorización para divulgar el artículo, el estado del arte, las figuras y los escudos institucionales. No incorporar copias completas de publicaciones de terceros sin permiso de redistribución.
