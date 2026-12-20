"""BoT-SORT (Aharon et al., 2022) como asignador de identidad, sin re-identificación ni compensación de cámara.

El algoritmo es el de `_vendor/botsort` (NirAharon/BoT-SORT, recortado a lo que se ejecuta; ver su
`PROCEDENCIA.md`); este módulo solo lo adapta a la interfaz de `TrackingSource`, la misma de
`SimpleIoUTracker` y de `ByteTrackTracker`. Es el asociador que ganó la comparación del 2026-11-23
(`docs/operacion/datos/148-tracker-propio-vs-bytetrack/`).

**Cómo empareja (es la lógica del original; la copia recortada da las mismas identidades).** Cada
cuadro, después de predecir los tracks con el filtro de Kalman, resuelve hasta tres asignaciones de
**costo mínimo** con `lap.lapjv` (Jonker-Volgenant, un resolvedor exacto del problema de asignación;
`_vendor/botsort/matching.py`):

  1. detecciones de confianza > 0,6 contra los tracks activos y perdidos; costo `1 − IoU·confianza`,
     se aceptan los pares con costo ≤ 0,8 (`match_thresh`);
  2. detecciones de confianza entre 0,1 y 0,6 contra los tracks activos que quedaron libres; costo
     `1 − IoU`, pares con costo ≤ 0,5;
  3. tracks nacidos en el cuadro anterior contra las detecciones de confianza alta que quedaron
     libres; costo `1 − IoU·confianza`, pares con costo ≤ 0,7.

Las detecciones de confianza alta que siguen libres abren un track solo si llegan a 0,7. Cada asignación es
óptima dentro de su ronda; la cascada entre rondas es la prioridad de diseño de ByteTrack. **No es una
asignación greedy:** greedy era el asociador de la primera versión (`SimpleIoUTracker`), que queda como
contraste.

**El gating es el tope de costo de cada ronda** (0,8 · 0,5 · 0,7). `lap.lapjv` lo aplica dentro del
resolvedor (`cost_limit`): un par que lo supera no se asigna, y el track queda sin pareja en vez de
aceptar una detección incompatible. El único criterio es la **superposición** con la caja que predice
el filtro de Kalman, mezclada con la confianza en las rondas 1 y 3: una caja que no toca la predicción
(IoU 0) cuesta 1 y no pasa ningún tope. En la práctica, según la confianza, la ronda 1 pide un IoU de al
menos 0,20 a 0,33, la 2 de al menos 0,5 y la 3 de al menos 0,30 a 0,50. No hay compuerta por distancia, por
tamaño ni por incertidumbre (Mahalanobis), ni la de apariencia de BoT-SORT, que solo actúa con
re-identificación. Ese código no está en la copia.

Decisiones de integración, todas fuera del algoritmo:

  - **Valores por defecto = los del repositorio original** (`tools/track.py`): confianza alta 0,6, baja
    0,1, un track nuevo exige 0,7, emparejamiento 0,8 y memoria de 30 cuadros a 30 fps.
  - **Sin re-identificación ni compensación de cámara:** las dos necesitan imágenes, y el plano de
    control solo recibe detecciones. La re-identificación, además, es un vector de apariencia por
    persona: el diseño dice identidad temporal y nada más. Su código se quitó de la copia, junto con
    todo lo que la plataforma no ejecuta (paso L de `docs/operacion/datos/148-…`).
  - **La memoria se expresa en milisegundos** (`lost_ms`) y se lleva a cuadros con la cadencia medida
    del flujo, igual que en `ByteTrackTracker`. Con cadencia constante da el valor del original.
  - **Contador de identidades por instancia.** El original numera con un contador de clase compartido
    (`BaseTrack._count`) y lo reinicia al construir cada tracker: con dos cámaras, la segunda reiniciaría
    la numeración de la primera y repetiría identidades. Acá cada tracker guarda y restaura el suyo.
  - **Salida → detección:** el original informa la caja del track; se la empareja con la detección por
    IoU con una asignación de costo mínimo (`scipy.optimize.linear_sum_assignment`, costo ≤ 0,5), como
    hace supervision con ByteTrack.
  - **Persona sin track informado:** identidad provisional de un solo cuadro (`untracked_<cuadro>_<k>`),
    como en `ByteTrackTracker`.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from statistics import median
from types import SimpleNamespace
from typing import Any

import numpy as np
from scipy.optimize import linear_sum_assignment

from eovrt_control.trackers._vendor.botsort import BoTSORT
from eovrt_control.trackers._vendor.botsort.basetrack import BaseTrack
from eovrt_control.trackers import UNTRACKED_PREFIX

_FPS_REFERENCIA = 30.0
_VENTANA_CADENCIA = 61


def _iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    den = area_a[:, None] + area_b[None, :] - inter
    return np.where(den > 0, inter / np.where(den > 0, den, 1), 0.0)


def emparejar_salida(cajas: np.ndarray, tracks: list) -> dict[int, int]:
    """{índice de la detección: identidad del track}, asignación de costo mínimo con costo 1 − IoU ≤ 0,5."""
    if not len(cajas) or not tracks:
        return {}
    costo = 1 - _iou(cajas, np.array([t.tlbr for t in tracks], dtype=float))
    costo[costo > 0.5] = 0.5 + 1e-4
    filas, cols = linear_sum_assignment(costo)
    return {int(i): int(tracks[j].track_id) for i, j in zip(filas, cols) if costo[i, j] <= 0.5}


@dataclass
class BoTSORTTracker:
    track_high_thresh: float = 0.6
    track_low_thresh: float = 0.1
    new_track_thresh: float = 0.7
    match_thresh: float = 0.8
    lost_ms: float = 1000.0
    _bt: Any = field(init=False, repr=False)
    _count: int = field(default=0, init=False, repr=False)
    _deltas: deque = field(init=False, repr=False)
    _last_ts: float | None = field(default=None, init=False, repr=False)
    _frame_counter: int = field(default=-1, init=False, repr=False)

    def __post_init__(self) -> None:
        args = SimpleNamespace(
            track_high_thresh=self.track_high_thresh, track_low_thresh=self.track_low_thresh,
            new_track_thresh=self.new_track_thresh, match_thresh=self.match_thresh,
            track_buffer=self._cuadros_de_memoria(1000.0 / _FPS_REFERENCIA),
        )
        guardado = BaseTrack._count
        self._bt = BoTSORT(args, frame_rate=_FPS_REFERENCIA)  # reinicia el contador de clase...
        BaseTrack._count = guardado                          # ...y se lo devolvemos a los demás
        self._deltas = deque(maxlen=_VENTANA_CADENCIA)

    def _cuadros_de_memoria(self, intervalo_ms: float) -> int:
        return max(1, int(self.lost_ms / intervalo_ms + 0.5))

    def _medir_cadencia(self, timestamp_ms: float | None) -> None:
        if timestamp_ms is None:
            return
        if self._last_ts is not None and timestamp_ms > self._last_ts:
            self._deltas.append(timestamp_ms - self._last_ts)
            self._bt.max_time_lost = self._cuadros_de_memoria(median(self._deltas))
        self._last_ts = timestamp_ms

    @property
    def memory_frames(self) -> int:
        return int(self._bt.max_time_lost)

    def assign(
        self,
        person_boxes: list[list[float]],
        *,
        confidences: list[float] | None = None,
        frame_index: int | None = None,
        timestamp_ms: float | None = None,
    ) -> list[str]:
        self._frame_counter = self._frame_counter + 1 if frame_index is None else int(frame_index)
        self._medir_cadencia(timestamp_ms)
        cajas = np.asarray(person_boxes, dtype=float).reshape(-1, 4)
        conf = np.ones(len(cajas)) if confidences is None else np.asarray(confidences, dtype=float)
        dets = np.hstack([cajas, conf[:, None]]) if len(cajas) else np.empty((0, 5))
        ajeno = BaseTrack._count
        BaseTrack._count = self._count
        try:
            tracks = self._bt.update(dets.copy())
        finally:
            self._count = BaseTrack._count
            BaseTrack._count = ajeno
        pares = emparejar_salida(cajas, tracks)
        return [
            f"subject_{pares[k]:03d}" if k in pares else f"{UNTRACKED_PREFIX}{self._frame_counter}_{k}"
            for k in range(len(cajas))
        ]
