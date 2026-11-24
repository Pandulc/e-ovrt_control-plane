"""ByteTrack (Zhang et al., 2022) como asignador de identidad del plano de control.

El algoritmo es el de `_vendor/bytetrack` (supervision 0.29.1, sin cambios); este modulo solo lo
adapta a la interfaz que consume `TrackingSource` (`assign(cajas, confidences=..., frame_index=...,
timestamp_ms=...) -> identidades`), la misma de `SimpleIoUTracker`.

Tres decisiones de integracion, todas fuera del algoritmo:

  - **Parametros por defecto = los del repositorio original** (`tools/demo_track.py` de
    ifzhang/ByteTrack): umbral de confianza alta 0,5 (un track nuevo exige 0,6), emparejamiento
    0,8 y memoria de 30 cuadros a 30 fps. No son los de supervision (0,25): con un detector que
    ya corta en 0,30, ese valor deja sin insumo a la segunda ronda de asociacion, que es lo que
    define a ByteTrack.
  - **La memoria se expresa en milisegundos** (`lost_ms`, 1000 = 30 cuadros a 30 fps) y se
    convierte a cuadros con la cadencia medida del propio flujo. El original la cuenta en
    cuadros y pide un `frame_rate` fijo; aca la cadencia cambia con el paso de muestreo y, en
    vivo, con los descartes. Con cadencia constante da exactamente el valor del original.
  - **Una persona sin track confirmado igual recibe una identidad**, provisional y de un solo
    cuadro (`untracked_<cuadro>_<k>`). ByteTrack no informa un track hasta confirmarlo y no abre
    uno con una deteccion debil; el motor, en cambio, exige `track_id` en todas las personas
    (si falta, degrada el evento a clave de escena). Una identidad de un solo cuadro no puede
    sostener una infraccion, asi que esas personas no se juzgan: no se descartan ni se inventan.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from statistics import median
from typing import Any

import numpy as np

from eovrt_control.trackers import UNTRACKED_PREFIX, is_untracked  # noqa: F401 — se reexporta
from eovrt_control.trackers._vendor.bytetrack import ByteTrack

# Cuadros de referencia del original: su memoria (`track_buffer`) esta definida a 30 fps.
_FPS_REFERENCIA = 30.0
# Cuantos intervalos recientes entran en la cadencia medida (mediana: robusta a un descarte).
_VENTANA_CADENCIA = 61


@dataclass
class ByteTrackTracker:
    track_thresh: float = 0.5
    match_thresh: float = 0.8
    lost_ms: float = 1000.0
    _bt: Any = field(init=False, repr=False)
    _deltas: deque = field(init=False, repr=False)
    _last_ts: float | None = field(default=None, init=False, repr=False)
    _frame_counter: int = field(default=-1, init=False, repr=False)

    def __post_init__(self) -> None:
        self._bt = ByteTrack(
            track_activation_threshold=self.track_thresh,
            minimum_matching_threshold=self.match_thresh,
            lost_track_buffer=self._cuadros_de_memoria(1000.0 / _FPS_REFERENCIA),
            frame_rate=_FPS_REFERENCIA,
            minimum_consecutive_frames=1,
        )
        self._deltas = deque(maxlen=_VENTANA_CADENCIA)

    def _cuadros_de_memoria(self, intervalo_ms: float) -> int:
        return max(1, int(self.lost_ms / intervalo_ms + 0.5))

    def _medir_cadencia(self, timestamp_ms: float | None) -> None:
        """Lleva la memoria de `lost_ms` a cuadros con el intervalo mediano del flujo."""
        if timestamp_ms is None:
            return
        if self._last_ts is not None and timestamp_ms > self._last_ts:
            self._deltas.append(timestamp_ms - self._last_ts)
            self._bt.max_time_lost = self._cuadros_de_memoria(median(self._deltas))
        self._last_ts = timestamp_ms

    @property
    def memory_frames(self) -> int:
        """Memoria vigente, en cuadros procesados (diagnostico y tests)."""
        return int(self._bt.max_time_lost)

    def assign(
        self,
        person_boxes: list[list[float]],
        *,
        confidences: list[float] | None = None,
        appearance_features: list[Any] | None = None,  # noqa: ARG002 — ByteTrack no usa apariencia
        frame_index: int | None = None,
        timestamp_ms: float | None = None,
    ) -> list[str]:
        self._frame_counter = self._frame_counter + 1 if frame_index is None else int(frame_index)
        self._medir_cadencia(timestamp_ms)
        xyxy = np.asarray(person_boxes, dtype=np.float32).reshape(-1, 4)
        if confidences is None:
            conf = np.ones(len(xyxy), dtype=np.float32)
        else:
            conf = np.asarray(confidences, dtype=np.float32)
        ids = self._bt.update(xyxy, conf)
        return [
            f"subject_{int(tid):03d}" if tid >= 0 else f"{UNTRACKED_PREFIX}{self._frame_counter}_{k}"
            for k, tid in enumerate(ids)
        ]
