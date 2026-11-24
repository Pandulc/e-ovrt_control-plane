"""Lo único que el plano de control usa de `gmc.py` y de `fast_reid`.

- `GMC` con el método `none`: el original devuelve la matriz identidad (`np.eye(2, 3)`) y no mira la
  imagen. Los demás métodos necesitan imágenes, que el plano de control no recibe.
- `FastReIDInterface`: la re-identificación necesita imágenes y un vector de apariencia por persona;
  el diseño la excluye.
"""

import numpy as np


class GMC:
    def __init__(self, method="none", downscale=2, verbose=None):
        if method not in ("none", "None"):
            raise ValueError(f"compensación de cámara {method!r}: el plano de control solo admite 'none'")
        self.method = "none"

    def apply(self, raw_frame, detections=None):
        return np.eye(2, 3)


class FastReIDInterface:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("BoT-SORT con re-identificación no está disponible en el plano de control")
