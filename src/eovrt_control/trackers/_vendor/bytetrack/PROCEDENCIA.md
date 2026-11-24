# Procedencia de este código

ByteTrack (Zhang et al., 2022, *ByteTrack: Multi-Object Tracking by Associating Every Detection
Box*, ECCV 2022) en la implementación de **supervision 0.29.1** (Roboflow, licencia MIT; ver
`LICENSE-supervision.md`), que a su vez porta el repositorio original `ifzhang/ByteTrack` (MIT).

Es la misma implementación que el plano de medios usa para pre-anotar la referencia de video
(`eovrt_media.tools.preannotate_video`, `sv.ByteTrack`).

## Por qué se copia en vez de depender del paquete

- `sv.ByteTrack` está deprecado desde supervision 0.28 y se retira en la 0.30.
- Su reemplazo, el paquete `trackers`, exige supervision ≥ 0.31 y opencv; el plano de control no
  tiene ninguna dependencia de visión y así sigue.
- Copiado, el algoritmo queda fijo: necesita solo numpy y scipy (extra `tracking`).

## Qué se cambió

| Archivo | Cambio |
|---|---|
| `kalman_filter.py`, `utils.py` | Ninguno. |
| `matching.py`, `single_object_track.py` | Solo las importaciones (absolutas de supervision → relativas). |
| `_iou.py` | El cuerpo de `box_iou_batch` de `supervision/detection/utils/iou_and_nms.py`, sin la métrica IOS. Las operaciones numéricas son las mismas. |
| `core.py` | `__init__`, `reset`, `update_with_tensors`, `joint_tracks`, `sub_tracks` y `remove_duplicate_tracks` son textuales. Se quita `update_with_detections`, que depende de `sv.Detections`, y se agrega `update`, que hace el mismo emparejamiento entre detecciones y tracks con arreglos de numpy. |

El encabezado de cada archivo trae el sha256 del original.

## Cómo se comprobó que es el mismo algoritmo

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
provisional de las personas sin track confirmado. El algoritmo no se toca.
