# Procedencia de este código

> Las menciones a «docs/operacion», «doc N» o a una ADR sin enlace son del cuaderno interno del equipo, que no se publica. No
> hacen falta para entender esta página.

ByteTrack (Zhang et al., 2022, *ByteTrack: Multi-Object Tracking by Associating Every Detection
Box*, ECCV 2022) en la implementación de **supervision 0.29.1** (Roboflow, licencia MIT; ver
`LICENSE-supervision.md`), que a su vez porta el repositorio original `ifzhang/ByteTrack` (MIT).

Es la misma implementación que el plano de medios usa para pre-anotar la referencia de video
(`eovrt_media.tools.preannotate_video`, `sv.ByteTrack`).

## Por qué se copia en vez de depender del paquete

- `sv.ByteTrack` está deprecado desde supervision 0.28 y se retira en la 0.30.
- Su reemplazo, el paquete `trackers`, exige supervision ≥ 0.31 y opencv; el plano de control no
  tiene ninguna dependencia de visión y así sigue.
- Copiado, el algoritmo queda fijo: necesita solo numpy y scipy, que se instalan con el paquete.

## Qué se cambió

| Archivo | Cambio |
|---|---|
| `utils.py` | Ninguno. |
| `kalman_filter.py`, `matching.py`, `single_object_track.py` | Las importaciones (absolutas de supervision → relativas), y el recorte de abajo. |
| `_iou.py` | El cuerpo de `box_iou_batch` de `supervision/detection/utils/iou_and_nms.py`, sin la métrica IOS. Las operaciones numéricas son las mismas. |
| `core.py` | `__init__`, `update_with_tensors`, `joint_tracks`, `sub_tracks` y `remove_duplicate_tracks` son textuales, salvo el recorte de abajo. Se quita `update_with_detections`, que depende de `sv.Detections`, y se agrega `update`, que hace el mismo emparejamiento entre detecciones y tracks con arreglos de numpy. |

El encabezado de cada archivo trae el sha256 del original. La copia se hizo a mano (no hay script de
incorporación, a diferencia de BoT-SORT).

## Qué se quitó (✎ 2026-12-19: lo que con la plataforma no se ejecuta nunca)

Con las mismas reglas que el recorte de BoT-SORT, a mano y declarado en el encabezado de cada archivo:

- **Definiciones que ningún camino llama:** `ByteTrack.reset`, `KalmanFilter.predict` y `STrack.predict`
  (se usa `multi_predict`), `STrack.to_xyah`, `STrack.tlwh_to_tlbr` y `STrack.__repr__`.
- **Ramas que no se pueden tomar:** la re-activación en la segunda ronda (ahí entran solo tracks
  activos) y, en `iou_distance`, la rama de arreglos de cajas (se le pasan siempre tracks).

## Cómo se comprobó que es el mismo algoritmo

- **Antes y después del recorte (2026-12-19):** identidades idénticas, cuadro por cuadro, sobre todas
  las detecciones que citan las corridas de la evidencia (311 archivos, unos 250.000 cuadros).
- **Con qué código corrió la evidencia.** Con la copia sin recortar: el plano de control en `59e363f`,
  que es el commit que registra PLAT-01 en sus dos corridas (25 y 29 de noviembre), con la imagen
  `eovrt/control-plane@sha256:90c146d87a56…`. Después, hasta el recorte, en los asociadores solo cambiaron
  docstrings (`66dbf4e`). Con el recorte, el código ya no es el de esa imagen, pero da las mismas
  identidades, que es lo que comprueba el punto anterior. Las cifras firmadas no cambian.

- **Contra supervision, sobre los datos de la evidencia:** identidades idénticas, cuadro por
  cuadro, en 447 de 447 secuencias (47 clips a 30 fps y 34 clips a 4,29, 2,00 y 1,15 fps, en tres
  configuraciones; 202.011 cuadros). Script: `docs/operacion/datos/148-tracker-propio-vs-bytetrack/scripts/g_equivalencia.py`.
- **En la suite:** `tests/test_bytetrack_tracker.py` corre una secuencia fija y exige las
  identidades que dio `sv.ByteTrack` (`tests/fixtures/bytetrack_supervision_0_29_1.json`,
  generado con `h_fixture_referencia.py` de la misma carpeta). No necesita supervision.

## Frente al repositorio original (`ifzhang/ByteTrack`)

supervision calcula el IoU sin la convención de píxeles inclusivos del original, que usa `cython_bbox`
con +1 en el ancho y el alto. Sobre las 149 secuencias de la comparación del 2026-11-23, las identidades
son iguales en 139. Las alertas son las mismas salvo una falsa alarma en obra real (176 contra 177).
Ver el paso K de `docs/operacion/datos/148-tracker-propio-vs-bytetrack/`.

## Qué NO es de este código

La adaptación a la plataforma vive en `eovrt_control/trackers/bytetrack.py`: los valores por
defecto (los del repositorio original), la memoria expresada en milisegundos y la identidad
provisional de las personas sin track confirmado. El algoritmo no se toca: el recorte quita solo lo que
no se ejecuta.
