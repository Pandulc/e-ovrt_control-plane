"""Asignadores de identidad temporal para la lectura por sujeto (ver `sources/tracking.py`).

Tres, elegibles por configuracion (`input.tracker.type`):

  - `botsort` (**el de la plataforma**, `DEFAULT_TRACKER`): BoT-SORT (Aharon et al., 2022), incorporado
    de su repositorio original y recortado a lo que se ejecuta, sin re-identificacion ni compensacion de
    camara. El gating es el tope de costo de cada ronda (`trackers/botsort.py`). Se eligio entre los
    asociadores del marco teorico que trabajan sobre detecciones, con una regla fijada antes de medir
    (ADR-021; `docs/operacion/148`). Empareja tracks con detecciones con asignaciones de costo minimo
    por ronda (`lap.lapjv`, Jonker-Volgenant), como el original.
  - `bytetrack`: ByteTrack (Zhang et al., 2022), incorporado de supervision 0.29.1. Segundo en esa
    comparacion; queda como contraste. Asignacion de costo minimo (`scipy.optimize.linear_sum_assignment`).
  - `simple_iou`: el asociador geometrico propio de `eovrt_labs`. Es el de la primera version de la
    lectura por sujeto (hasta el 2026-11-23) y queda SOLO como contraste: hay que pedirlo. Su asignacion
    es greedy: ordena los pares track-deteccion por puntaje y toma el mejor disponible.

Los tres exponen
`assign(cajas, confidences=..., frame_index=..., timestamp_ms=...) -> [identidad]`.
"""

from __future__ import annotations

from typing import Any

TRACKER_TYPES = ("simple_iou", "bytetrack", "botsort")

# El asociador de la plataforma (ADR-021, 2026-11-23). Es el unico lugar donde se decide: la config,
# la fuente, la herramienta offline y el driver de evidencia leen este valor.
DEFAULT_TRACKER = "botsort"

# Identidad provisional, de un solo cuadro, de una persona sin track informado (`bytetrack` y `botsort`).
# Vive aca, sin numpy, porque tambien la leen los analisis que no cargan un tracker.
UNTRACKED_PREFIX = "untracked_"


def is_untracked(track_id: str | None) -> bool:
    """`True` si la identidad es provisional (la persona no tiene track informado en ese cuadro)."""
    return bool(track_id) and str(track_id).startswith(UNTRACKED_PREFIX)

# Parametros que acepta cada uno. Se declaran aca, sin importar numpy, para validar la config.
TRACKER_PARAMS: dict[str, tuple[str, ...]] = {
    "simple_iou": ("iou_threshold", "max_lost_ms", "max_lost_frames", "center_gate_ratio",
                   "area_ratio_min", "min_score"),
    "bytetrack": ("track_thresh", "match_thresh", "lost_ms"),
    "botsort": ("track_high_thresh", "track_low_thresh", "new_track_thresh", "match_thresh", "lost_ms"),
}


def build_tracker(tipo: str = DEFAULT_TRACKER, **params: Any):
    """Un asignador nuevo, sin estado. `TrackingSource` crea uno por `source_id`."""
    if tipo not in TRACKER_PARAMS:
        raise ValueError(f"tracker desconocido: {tipo!r} (validos: {', '.join(TRACKER_TYPES)})")
    desconocidos = sorted(set(params) - set(TRACKER_PARAMS[tipo]))
    if desconocidos:
        raise ValueError(f"{desconocidos} no son parametros de {tipo!r}")
    if tipo == "simple_iou":
        from eovrt_labs.perception.tracking import SimpleIoUTracker

        return SimpleIoUTracker(**params)
    try:
        if tipo == "bytetrack":
            from eovrt_control.trackers.bytetrack import ByteTrackTracker as Clase
        else:
            from eovrt_control.trackers.botsort import BoTSORTTracker as Clase
    except ModuleNotFoundError as exc:  # numpy / scipy / lap: dependencias del paquete
        raise RuntimeError(
            f"input.tracker.type={tipo!r} necesita numpy, scipy y lap, que son dependencias de "
            "eovrt-control-plane: reinstalar el paquete (`pip install -e .`)"
        ) from exc
    return Clase(**params)
