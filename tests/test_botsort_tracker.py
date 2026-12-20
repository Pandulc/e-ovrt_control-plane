"""BoT-SORT como asignador de identidad (`input.tracker.type: botsort`).

Es el asociador que ganó la comparación de cinco trackers del 2026-11-23, con una regla fijada antes de
medir (`docs/operacion/datos/148-tracker-propio-vs-bytetrack/PROTOCOLO-comparacion-trackers.md`).
Se incorpora del repositorio original (NirAharon/BoT-SORT, MIT), sin re-identificación ni compensación
de cámara, recortado a lo que se ejecuta (paso L de `docs/operacion/datos/148-…`).

Invariantes que estos tests fijan:
  - **El algoritmo incorporado ES el original**: sobre una secuencia fija da las mismas identidades que
    el repositorio con `cython_bbox` y `lap` (fixture generado con el original; el test no lo necesita).
  - **`_bbox.bbox_overlaps` es la fórmula de cython_bbox**, con la convención de píxeles inclusivos.
  - **Valores por defecto = los del repositorio**: 0,6 / 0,1 / 0,7 / 0,8 / 30 cuadros a 30 fps.
  - **Cada tracker numera por su cuenta**: el original reinicia un contador de clase compartido al
    construirse; con dos cámaras eso repetiría identidades.
  - **La copia no trae lo que la plataforma no ejecuta**: ni re-identificación, ni compensación de
    cámara, ni la compuerta de Mahalanobis.
  - **El gating es el tope de costo de cada ronda**: una detección que no toca la caja predicha no
    hereda la identidad.
"""
import inspect
import json
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("lap")

from eovrt_control.config import InputSection, TrackerSection  # noqa: E402
from eovrt_control.sources.tracking import maybe_track  # noqa: E402
from eovrt_control.trackers import build_tracker  # noqa: E402
from eovrt_control.trackers._vendor import botsort as botsort_copiado  # noqa: E402
from eovrt_control.trackers._vendor.botsort import BoTSORT  # noqa: E402
from eovrt_control.trackers._vendor.botsort._bbox import bbox_overlaps  # noqa: E402
from eovrt_control.trackers._vendor.botsort.basetrack import BaseTrack  # noqa: E402
from eovrt_control.trackers.botsort import BoTSORTTracker  # noqa: E402
from eovrt_control.trackers.bytetrack import is_untracked  # noqa: E402

GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "botsort_original.json").read_text())

CAJA = [100.0, 100.0, 180.0, 320.0]
OTRA = [900.0, 120.0, 980.0, 340.0]


def _numero(identidad):
    return -1 if is_untracked(identidad) else int(identidad.split("_")[1])


def _seguir(tracker, cuadros, dt=1000.0 / 30):
    return [
        tracker.assign([c for c, _ in personas], confidences=[s for _, s in personas],
                       frame_index=f, timestamp_ms=f * dt)
        for f, personas in enumerate(cuadros)
    ]


# ---------------------------------------------------------------------------
# El algoritmo incorporado es el original
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("config", sorted(GOLDEN["configs"]))
def test_reproduce_las_identidades_del_repositorio_original(config):
    c = GOLDEN["configs"][config]
    tracker = BoTSORTTracker(track_high_thresh=c["track_high_thresh"], track_low_thresh=c["track_low_thresh"],
                             new_track_thresh=c["new_track_thresh"], lost_ms=c["track_buffer"] * 1000.0 / 30)
    for f, (cuadro, esperado) in enumerate(zip(GOLDEN["cuadros"], GOLDEN["esperado"][config], strict=True)):
        ids = tracker.assign(cuadro["cajas"], confidences=cuadro["confianzas"],
                             frame_index=f, timestamp_ms=f * 1000.0 / 30)
        assert [_numero(i) for i in ids] == esperado, f"cuadro {f}"


def test_bbox_overlaps_usa_la_convencion_de_pixeles_inclusivos():
    """La de cython_bbox: [0, 0, 9, 9] mide 10 × 10; la intersección con [5, 5, 14, 14] es 5 × 5."""
    out = bbox_overlaps(np.array([[0, 0, 9, 9]]), np.array([[0, 0, 9, 9], [5, 5, 14, 14], [20, 20, 30, 30]]))
    assert out[0].tolist() == pytest.approx([1.0, 25 / 175, 0.0])


def test_bbox_overlaps_vacio():
    assert bbox_overlaps(np.empty((0, 4)), np.array([[0, 0, 1, 1]])).shape == (0, 1)


# ---------------------------------------------------------------------------
# Valores, memoria e identidades
# ---------------------------------------------------------------------------

def test_los_valores_por_defecto_son_los_del_repositorio_original():
    t = BoTSORTTracker()
    assert (t.track_high_thresh, t.track_low_thresh, t.new_track_thresh, t.match_thresh, t.lost_ms) == (
        0.6, 0.1, 0.7, 0.8, 1000.0)
    assert t.memory_frames == 30
    assert sorted(vars(t._bt.args)) == [
        "match_thresh", "new_track_thresh", "track_buffer", "track_high_thresh", "track_low_thresh"]


@pytest.mark.parametrize(("dt_ms", "cuadros"), [(1000.0 / 30, 30), (7000.0 / 30, 4), (500.0, 2), (26000.0 / 30, 1)])
def test_la_memoria_en_ms_sigue_la_cadencia(dt_ms, cuadros):
    t = BoTSORTTracker()
    _seguir(t, [[(CAJA, 0.9)]] * 5, dt=dt_ms)
    assert t.memory_frames == cuadros


def test_un_track_nuevo_exige_0_7_y_recibe_identidad_desde_el_primer_cuadro():
    debil = [fila[0] for fila in _seguir(BoTSORTTracker(), [[(CAJA, 0.65)]] * 5)]
    assert all(is_untracked(i) for i in debil), "0,65 no alcanza para nacer"
    fuerte = [fila[0] for fila in _seguir(BoTSORTTracker(), [[(CAJA, 0.75)]] * 5)]
    assert set(fuerte) == {"subject_001"}, "BoT-SORT informa también los tracks sin confirmar"


def test_una_deteccion_debil_sostiene_un_track_existente():
    ids = [fila[0] for fila in _seguir(BoTSORTTracker(), [[(CAJA, 0.9)]] * 4 + [[(CAJA, 0.3)]] * 4)]
    assert set(ids) == {"subject_001"}


def test_los_cuadros_vacios_envejecen_los_tracks():
    t = BoTSORTTracker(lost_ms=100.0)  # 3 cuadros a 30 fps
    ids = _seguir(t, [[(CAJA, 0.9)]] * 3 + [[]] * 6 + [[(CAJA, 0.9)]] * 2)
    assert ids[2] == ["subject_001"] and ids[5] == []
    assert ids[-1] == ["subject_002"], "pasada la memoria, es una identidad nueva"


def test_cada_tracker_numera_por_su_cuenta():
    """Dos cámaras: crear el segundo tracker no reinicia la numeración del primero."""
    a = BoTSORTTracker()
    ids_a = _seguir(a, [[(CAJA, 0.9)]] * 3)
    b = BoTSORTTracker()
    ids_b = _seguir(b, [[(OTRA, 0.9)]] * 3)
    mas_a = a.assign([CAJA, OTRA], confidences=[0.9, 0.9], frame_index=3, timestamp_ms=100.0)
    assert ids_a[-1] == ["subject_001"] and ids_b[-1] == ["subject_001"]
    assert mas_a == ["subject_001", "subject_002"], "sin el contador propio, la segunda sería otra vez la 001"


def test_no_altera_el_contador_de_clase_de_otros_usuarios():
    BaseTrack._count = 77
    t = BoTSORTTracker()
    _seguir(t, [[(CAJA, 0.9)]] * 3)
    assert BaseTrack._count == 77


def test_la_copia_no_trae_lo_que_la_plataforma_no_ejecuta():
    """Sin re-identificación, compensación de cámara, MOT20 ni compuerta de Mahalanobis (el encabezado de
    cada archivo las nombra como recortadas; el código no las tiene)."""
    codigo = "\n".join(
        linea
        for archivo in sorted(Path(botsort_copiado.__file__).parent.glob("*.py"))
        for linea in archivo.read_text().splitlines()
        if not linea.startswith("#")
    )
    for ausente in ("reid", "ReID", "gmc", "GMC", "appearance", "proximity", "embedding", "gating",
                    "chi2inv95", "mot20"):
        assert ausente not in codigo, ausente
    assert list(inspect.signature(BoTSORT.update).parameters) == ["self", "output_results"], "sin imagen"


def test_el_gating_es_el_tope_de_costo_de_cada_ronda():
    """Una detección que no toca la caja predicha (IoU 0) cuesta 1 y no pasa ningún tope: el track queda
    sin pareja y la detección abre otra identidad, en vez de heredar la de una persona que estaba lejos."""
    ids = _seguir(BoTSORTTracker(), [[(CAJA, 0.9)]] * 3 + [[(OTRA, 0.9)]] + [[(CAJA, 0.9)]])
    assert ids[2] == ["subject_001"] and ids[3] == ["subject_002"]
    assert ids[4] == ["subject_001"], "dentro de la memoria, la de antes se recupera en su lugar"


# ---------------------------------------------------------------------------
# Como capacidad de la plataforma
# ---------------------------------------------------------------------------

def test_la_config_elige_botsort():
    seccion = InputSection(path="x.jsonl", track_persons=True, tracker={"type": "botsort"}).tracker
    tracker = maybe_track(object.__new__(type("F", (), {})), True, tracker=seccion)._tracker_for("cam")
    assert isinstance(tracker, BoTSORTTracker)


def test_la_config_valida_los_parametros_de_botsort():
    TrackerSection(type="botsort", params={"new_track_thresh": 0.6, "lost_ms": 1500})
    with pytest.raises(ValueError, match="no son parametros de 'botsort'"):
        TrackerSection(type="botsort", params={"track_thresh": 0.5})
    assert isinstance(build_tracker("botsort", new_track_thresh=0.6), BoTSORTTracker)
