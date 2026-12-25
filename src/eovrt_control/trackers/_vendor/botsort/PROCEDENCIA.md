# Procedencia de este código

> Las menciones a «docs/operacion», «doc N» o a una ADR sin enlace son del cuaderno interno del equipo, que no se publica. No
> hacen falta para entender esta página.

BoT-SORT (Aharon, Orfaig y Bobrovsky, 2022, *BoT-SORT: Robust Associations Multi-Pedestrian Tracking*),
copiado de su repositorio original, `NirAharon/BoT-SORT` (licencia MIT; ver `LICENSE-BoT-SORT`), y
**recortado a lo que la plataforma ejecuta**. Corre **sin re-identificación ni compensación del movimiento
de la cámara**: las dos necesitan imágenes, y el plano de control solo recibe detecciones.

Es el asociador que ganó la comparación del 2026-11-23 entre SORT, ByteTrack, OC-SORT y BoT-SORT, con la
regla fijada antes de medir. Ver `docs/operacion/datos/148-tracker-propio-vs-bytetrack/`.

## Cómo se genera

Lo hace `scripts/l_incorporar_botsort.py` de esa carpeta, a partir del repositorio original. Cuenta cada
reemplazo y cada definición que quita, y falla si el original cambió. El encabezado de cada archivo trae
el sha256 del original, los cambios y el recorte.

## Qué se cambió (lo que no puede viajar a la imagen del servicio)

| Archivo | Cambio |
|---|---|
| `kalman_filter.py`, `basetrack.py` | Ninguno. |
| `bot_sort.py` | Importaciones relativas. Se quitan `cv2` y `matplotlib`, que no se usan en este camino. `np.float` → `np.float64`. |
| `matching.py` | Importaciones relativas. `cython_bbox.bbox_overlaps` → `_bbox.bbox_overlaps`. `np.float` → `np.float64`. |
| `_bbox.py` (nuevo) | La fórmula de `bbox_overlaps` de cython_bbox en numpy: convención de píxeles inclusivos (+1) y las mismas operaciones. `cython_bbox` necesita compilarse y la imagen del servicio no tiene compilador. |

`np.float` era el alias de numpy para el `float` de Python, es decir, float64; numpy lo retiró.

Se conserva `lap.lapjv` para la asignación, como en el original (`lap` se instala con el paquete).

## Qué se quitó (✎ 2026-12-19: lo que con la plataforma no se ejecuta nunca)

Hasta el 2026-12-19 la copia era textual y el código de las capacidades apagadas quedaba sin ejecutarse,
detrás de un `_gmc_none.py` que daba error si se las pedía. Se recortó con tres reglas:

| Regla | Qué se quitó |
|---|---|
| **Capacidades apagadas** | La re-identificación (`fast_reid`, los vectores de apariencia de `STrack`, `embedding_distance` y la compuerta de proximidad, que solo actúa con ella); la compensación del movimiento de la cámara (`GMC`, `multi_gmc`: con el método `none` multiplicaba por la identidad); la variante MOT20 (sin `fuse_score`). El módulo `_gmc_none.py` ya no existe. |
| **Definiciones que ningún camino llama** | La compuerta por incertidumbre del filtro de Kalman (Mahalanobis: `gate_cost_matrix`, `fuse_motion`, `KalmanFilter.gating_distance`, `chi2inv95`), `fuse_iou`, `v_iou_distance`, `merge_matches`, `_indices_to_matches`, `tlbr_expand`, `KalmanFilter.predict` y `STrack.predict` (se usa `multi_predict`), conversiones de caja sin uso, `__repr__`, los métodos abstractos de `BaseTrack`, el estado `LongLost` y los atributos de clase que nadie lee. |
| **Ramas que la plataforma no puede tomar** | La entrada de 6 columnas (el adaptador entrega siempre 5: caja y confianza); la clase de cada detección (nadie la lee); la re-activación con identidad nueva (nadie la pide); la re-activación en la segunda ronda (ahí entran solo tracks activos); en `iou_distance`, la rama de arreglos de cajas (se le pasan siempre tracks). |

**El gating que queda es el tope de costo de cada ronda** de `linear_assignment` (0,8 · 0,5 · 0,7): `lap.lapjv`
no asigna un par que lo supera, y el track queda sin pareja. El criterio es la superposición (IoU) con la
caja que predice el filtro de Kalman, mezclada con la confianza en las rondas 1 y 3. No hay compuerta por
distancia, por tamaño, por incertidumbre ni por apariencia.

## Cómo se comprobó que es el mismo algoritmo

- **Sobre los datos de la evidencia:** el adaptador de la plataforma (`trackers/botsort.py`) da
  identidades idénticas al repositorio original, ejecutado con `cython_bbox` y `lap`, en 149 de 149
  secuencias (67.337 cuadros; paso M). Se volvió a correr después del recorte, con el mismo resultado.
- **Antes y después del recorte (2026-12-19):** identidades idénticas, cuadro por cuadro, sobre todas
  las detecciones que citan las corridas de la evidencia (311 archivos, unos 250.000 cuadros).
- **Con qué código corrió la evidencia.** Con la copia sin recortar: el plano de control en `59e363f`,
  que es el commit que registra PLAT-01 en sus dos corridas (25 y 29 de noviembre), con la imagen
  `eovrt/control-plane@sha256:90c146d87a56…`. Después, hasta el recorte, en los asociadores solo cambiaron
  docstrings (`66dbf4e`). Con el recorte, el código ya no es el de esa imagen, pero da las mismas
  identidades, que es lo que comprueba el punto anterior. Las cifras firmadas no cambian.
- **En la suite:** `tests/test_botsort_tracker.py` corre una secuencia fija y exige las identidades que
  dio el original (`tests/fixtures/botsort_original.json`, generado con el paso N). No necesita el
  original. También comprueba que la copia no trae lo recortado.

## Qué NO es de este código

La adaptación a la plataforma vive en `eovrt_control/trackers/botsort.py`:

- los valores por defecto, que son los de `tools/track.py` del repositorio;
- la memoria expresada en milisegundos;
- el contador de identidades por instancia (el original lo comparte entre instancias y lo reinicia al
  construir cada una);
- el emparejamiento de la salida con las detecciones;
- la identidad provisional de las personas sin track informado.
