"""`bbox_overlaps` de cython_bbox (Fast R-CNN, MIT), la misma fórmula en numpy.

Convención de píxeles inclusivos: ancho = x2 − x1 + 1. La intersección cuenta solo si su ancho y su alto
son positivos, como en el original (`if iw > 0: ... if ih > 0:`). Las operaciones son las mismas y en el
mismo orden, en float64.
"""

import numpy as np


def bbox_overlaps(boxes, query_boxes):
    boxes = np.asarray(boxes, dtype=np.float64)
    query_boxes = np.asarray(query_boxes, dtype=np.float64)
    overlaps = np.zeros((boxes.shape[0], query_boxes.shape[0]), dtype=np.float64)
    if overlaps.size == 0:
        return overlaps
    box_area = (query_boxes[:, 2] - query_boxes[:, 0] + 1) * (query_boxes[:, 3] - query_boxes[:, 1] + 1)
    areas = (boxes[:, 2] - boxes[:, 0] + 1) * (boxes[:, 3] - boxes[:, 1] + 1)
    iw = np.minimum(boxes[:, None, 2], query_boxes[None, :, 2]) - np.maximum(boxes[:, None, 0], query_boxes[None, :, 0]) + 1
    ih = np.minimum(boxes[:, None, 3], query_boxes[None, :, 3]) - np.maximum(boxes[:, None, 1], query_boxes[None, :, 1]) + 1
    valido = (iw > 0) & (ih > 0)
    ua = areas[:, None] + box_area[None, :] - iw * ih
    np.divide(iw * ih, ua, out=overlaps, where=valido)
    return overlaps
