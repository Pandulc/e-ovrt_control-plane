# Procedencia de este código

BoT-SORT (Aharon, Orfaig y Bobrovsky, 2022, *BoT-SORT: Robust Associations Multi-Pedestrian Tracking*),
copiado de su repositorio original, `NirAharon/BoT-SORT` (licencia MIT; ver `LICENSE-BoT-SORT`). Corre
**sin re-identificación ni compensación del movimiento de la cámara**: las dos necesitan imágenes, y el
plano de control solo recibe detecciones.

Es el asociador que ganó la comparación del 2026-11-23 entre SORT, ByteTrack, OC-SORT y BoT-SORT, con la
regla fijada antes de medir. Ver `docs/operacion/datos/148-tracker-propio-vs-bytetrack/`.

## Qué se cambió

Lo hace `scripts/l_incorporar_botsort.py`, que cuenta cada reemplazo y falla si el original cambió.

| Archivo | Cambio |
|---|---|
| `kalman_filter.py`, `basetrack.py` | Ninguno. |
| `bot_sort.py` | Importaciones relativas. Se quitan `cv2` y `matplotlib`, que no se usan en este camino. `GMC` y `FastReIDInterface` vienen de `_gmc_none.py`. `np.float` → `np.float64`. |
| `matching.py` | Importaciones relativas. `cython_bbox.bbox_overlaps` → `_bbox.bbox_overlaps`. `np.float` → `np.float64`. |
| `_bbox.py` (nuevo) | La fórmula de `bbox_overlaps` de cython_bbox en numpy: convención de píxeles inclusivos (+1) y las mismas operaciones. `cython_bbox` necesita compilarse y la imagen del servicio no tiene compilador. |
| `_gmc_none.py` (nuevo) | `GMC` con el único método que no mira la imagen, `none`: devuelve la identidad, como el original. Pedir otro método, o la re-identificación, es un error. |

`np.float` era el alias de numpy para el `float` de Python, es decir, float64; numpy lo retiró.

Se conserva `lap.lapjv` para la asignación, como en el original (extra `tracking`).

## Cómo se comprobó que es el mismo algoritmo

- **Sobre los datos de la evidencia:** el adaptador de la plataforma (`trackers/botsort.py`) da
  identidades idénticas al repositorio original, ejecutado con `cython_bbox` y `lap`, en 149 de 149
  secuencias (67.337 cuadros; paso M).
- **En la suite:** `tests/test_botsort_tracker.py` corre una secuencia fija y exige las identidades que
  dio el original (`tests/fixtures/botsort_original.json`, generado con el paso N). No necesita el original.

## Qué NO es de este código

La adaptación a la plataforma vive en `eovrt_control/trackers/botsort.py`:

- los valores por defecto, que son los de `tools/track.py` del repositorio;
- la memoria expresada en milisegundos;
- el contador de identidades por instancia (el original lo comparte entre instancias y lo reinicia al
  construir cada una);
- el emparejamiento de la salida con las detecciones;
- la identidad provisional de las personas sin track informado.
