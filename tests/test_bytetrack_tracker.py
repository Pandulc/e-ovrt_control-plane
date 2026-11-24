"""ByteTrack como asignador de identidad elegible (`input.tracker.type: bytetrack`).

Hasta el 2026-11 la lectura por sujeto tenía un solo asociador, `SimpleIoUTracker`: geométrico,
propio y con pesos puestos a mano. Esta opción suma ByteTrack (Zhang et al., 2022), incorporado
de supervision 0.29.1 sin cambios en el algoritmo.

Invariantes que estos tests fijan:
  - **El algoritmo incorporado ES el de la referencia**: sobre una secuencia fija da las mismas
    identidades que `sv.ByteTrack` (fixture generado con supervision; el test no la necesita).
  - **Los valores por defecto son los del repositorio original** (0,5 / 0,8 / 30 cuadros a 30 fps).
  - **La memoria se define en milisegundos** y sigue la cadencia del flujo.
  - **Ninguna persona queda sin `track_id`**: sin track confirmado recibe una identidad
    provisional de un solo cuadro, porque el motor degrada a escena si falta una.
  - **Sin `input.tracker` corre el asociador de la plataforma** (BoT-SORT, ADR-021); el propio de la
    primera versión hay que pedirlo.
"""
import json
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")

from pydantic import ValidationError  # noqa: E402

from eovrt_control.config import InputSection, TrackerSection  # noqa: E402
from eovrt_control.contracts.media import DetectionEvent  # noqa: E402
from eovrt_control.sources.base import MediaEventSource  # noqa: E402
from eovrt_control.sources.tracking import TrackingSource, maybe_track  # noqa: E402
from eovrt_control.tools.track_detections import track_event_stream  # noqa: E402
from eovrt_control.trackers import build_tracker  # noqa: E402
from eovrt_control.trackers._vendor.bytetrack import ByteTrack  # noqa: E402
from eovrt_control.trackers.bytetrack import ByteTrackTracker, is_untracked  # noqa: E402

GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "bytetrack_supervision_0_29_1.json").read_text())

CAJA = [100.0, 100.0, 180.0, 320.0]
OTRA = [900.0, 120.0, 980.0, 340.0]


def _ev(frame, dets, *, source_id="clip.mp4", dt=33.3):
    return DetectionEvent(
        run_id="r", unit_id=f"u{frame}",
        source={"source_id": source_id, "source_type": "video", "width": 1920,
                "height": 1080, "frame_index": frame, "timestamp_ms": frame * dt},
        model={"name": "m"}, prompts={"prompt_set_id": "p"}, detections=dets,
    )


def _det(label, bbox, conf=0.9):
    return {"detection_id": None, "label": label, "prompt_id": label,
            "confidence": conf, "bbox_xyxy": bbox}


class _FakeSource(MediaEventSource):
    kind = "fake"

    def __init__(self, items):
        self._items = items

    def __iter__(self):
        yield from self._items


def _items(*events):
    return [(i, e, None, float(i)) for i, e in enumerate(events, start=1)]


def _seguir(tracker, cuadros, dt=1000.0 / 30):
    """cuadros = [[(caja, confianza), ...], ...] -> identidades por cuadro."""
    return [
        tracker.assign([c for c, _ in personas], confidences=[s for _, s in personas],
                       frame_index=f, timestamp_ms=f * dt)
        for f, personas in enumerate(cuadros)
    ]


# ---------------------------------------------------------------------------
# El algoritmo incorporado es el de la referencia
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("config", sorted(GOLDEN["configs"]))
def test_reproduce_las_identidades_de_supervision(config):
    bt = ByteTrack(frame_rate=GOLDEN["frame_rate"], minimum_matching_threshold=0.8,
                   minimum_consecutive_frames=1, **GOLDEN["configs"][config])
    for cuadro, esperado in zip(GOLDEN["cuadros"], GOLDEN["esperado"][config], strict=True):
        xyxy = np.array(cuadro["cajas"], dtype=np.float32).reshape(-1, 4)
        conf = np.array(cuadro["confianzas"], dtype=np.float32)
        assert [int(t) for t in bt.update(xyxy, conf)] == esperado


def test_el_adaptador_no_altera_las_identidades_de_la_referencia():
    """A 30 fps y con sus valores por defecto, el adaptador ES `repositorio_original`."""
    tracker = ByteTrackTracker()
    for f, (cuadro, esperado) in enumerate(zip(GOLDEN["cuadros"], GOLDEN["esperado"]["repositorio_original"], strict=True)):
        ids = tracker.assign(cuadro["cajas"], confidences=cuadro["confianzas"],
                             frame_index=f, timestamp_ms=f * 1000.0 / 30)
        assert [int(i.split("_")[1]) if not is_untracked(i) else -1 for i in ids] == esperado


# ---------------------------------------------------------------------------
# Valores por defecto y memoria
# ---------------------------------------------------------------------------

def test_los_valores_por_defecto_son_los_del_repositorio_original():
    tracker = ByteTrackTracker()
    assert (tracker.track_thresh, tracker.match_thresh, tracker.lost_ms) == (0.5, 0.8, 1000.0)
    # Un track nuevo exige el umbral + 0,1, como en el original.
    assert tracker._bt.det_thresh == pytest.approx(0.6)
    assert tracker.memory_frames == 30


@pytest.mark.parametrize(("dt_ms", "lost_ms", "cuadros"), [
    (1000.0 / 30, 1000.0, 30),   # los 30 cuadros a 30 fps del original
    (1000.0 / 30, 1500.0, 45),
    (7000.0 / 30, 1000.0, 4),    # 1 de cada 7 cuadros (4,29 fps)
    (500.0, 1000.0, 2),          # 2,00 fps
    (26000.0 / 30, 1000.0, 1),   # 1,15 fps: nunca menos de un cuadro
])
def test_la_memoria_en_ms_sigue_la_cadencia_del_flujo(dt_ms, lost_ms, cuadros):
    tracker = ByteTrackTracker(lost_ms=lost_ms)
    _seguir(tracker, [[(CAJA, 0.9)]] * 5, dt=dt_ms)
    assert tracker.memory_frames == cuadros


def test_un_descarte_aislado_no_cambia_la_memoria():
    """La cadencia es la mediana de los intervalos: un cuadro perdido no la mueve."""
    tracker = ByteTrackTracker()
    for f in [0, 1, 2, 3, 5, 6, 7, 8]:  # falta el 4
        tracker.assign([CAJA], confidences=[0.9], frame_index=f, timestamp_ms=f * 1000.0 / 30)
    assert tracker.memory_frames == 30


# ---------------------------------------------------------------------------
# Identidades
# ---------------------------------------------------------------------------

def test_la_misma_persona_conserva_su_identidad():
    ids = _seguir(ByteTrackTracker(), [[(CAJA, 0.9)]] * 6)
    assert {i[0] for i in ids} == {"subject_001"}


def test_dos_personas_separadas_reciben_identidades_distintas():
    ids = _seguir(ByteTrackTracker(), [[(CAJA, 0.9), (OTRA, 0.9)]] * 4)
    assert all(a != b for a, b in ids)
    assert {x for fila in ids for x in fila} == {"subject_001", "subject_002"}


def test_una_deteccion_debil_no_funda_un_track():
    """Por debajo de 0,6 no nace un track: la persona queda con identidades de un solo cuadro."""
    ids = [fila[0] for fila in _seguir(ByteTrackTracker(), [[(CAJA, 0.45)]] * 6)]
    assert all(is_untracked(i) for i in ids)
    assert len(set(ids)) == len(ids), "cada identidad provisional vale para un solo cuadro"


def test_una_deteccion_debil_si_sostiene_un_track_existente():
    """Lo que define a ByteTrack: las cajas de confianza baja se asocian en una segunda ronda."""
    cuadros = [[(CAJA, 0.9)]] * 4 + [[(CAJA, 0.35)]] * 4
    ids = [fila[0] for fila in _seguir(ByteTrackTracker(), cuadros)]
    assert set(ids) == {"subject_001"}


def test_un_track_que_nace_despues_del_primer_cuadro_se_confirma_al_siguiente():
    cuadros = [[(CAJA, 0.9)]] * 3 + [[(CAJA, 0.9), (OTRA, 0.9)]] * 3
    ids = _seguir(ByteTrackTracker(), cuadros)
    assert is_untracked(ids[3][1]), "el cuadro en que nace todavía no tiene track confirmado"
    assert ids[4][1] == ids[5][1] == "subject_002"


def test_un_cuadro_sin_personas_no_rompe_y_envejece_los_tracks():
    tracker = ByteTrackTracker(lost_ms=100.0)  # 3 cuadros a 30 fps
    cuadros = [[(CAJA, 0.9)]] * 3 + [[]] * 6 + [[(CAJA, 0.9)]] * 3
    ids = _seguir(tracker, cuadros)
    assert ids[2] == ["subject_001"]
    assert ids[5] == []
    assert ids[-1] == ["subject_002"], "pasada la memoria, la misma caja es una identidad nueva"


def test_sin_confianzas_todas_valen_uno():
    assert ByteTrackTracker().assign([CAJA], frame_index=0, timestamp_ms=0.0) == ["subject_001"]


# ---------------------------------------------------------------------------
# Como capacidad de la plataforma
# ---------------------------------------------------------------------------

def test_sin_seccion_tracker_corre_el_asociador_de_la_plataforma():
    """ADR-021: el asociador de la plataforma es BoT-SORT; el propio hay que pedirlo."""
    from eovrt_control.trackers import DEFAULT_TRACKER

    assert DEFAULT_TRACKER == "botsort"
    assert InputSection(path="x.jsonl").tracker is None
    assert TrackerSection().type == "botsort"
    src = maybe_track(_FakeSource([]), True)
    assert isinstance(src, TrackingSource)
    assert src._tracker_type == "botsort"
    assert type(build_tracker()).__name__ == "BoTSORTTracker"


def test_el_asociador_de_la_primera_version_hay_que_pedirlo():
    src = maybe_track(_FakeSource([]), True, tracker=TrackerSection(type="simple_iou"))
    assert src._tracker_type == "simple_iou"
    assert type(src._tracker_for("cam")).__name__ == "SimpleIoUTracker"
    assert type(build_tracker("simple_iou")).__name__ == "SimpleIoUTracker"


def test_la_herramienta_offline_usa_el_mismo_asociador_que_una_corrida(tmp_path):
    """Sin `tracker`, `track_event_stream` corre el de la plataforma: una persona de confianza 0,65
    no llega a fundar un track en BoT-SORT (exige 0,7) y sí en el asociador propio."""
    entrada = tmp_path / "det.jsonl"
    with entrada.open("w") as fh:
        for f in range(5):
            fh.write(json.dumps({"source": {"source_id": "c", "frame_index": f, "timestamp_ms": f * 33.3},
                                 "detections": [_det("person", CAJA, 0.65)]}) + "\n")
    track_event_stream(entrada, tmp_path / "plataforma.jsonl")
    track_event_stream(entrada, tmp_path / "propio.jsonl", tracker="simple_iou")
    ids = lambda ruta: [json.loads(linea)["detections"][0]["track_id"] for linea in ruta.open()]  # noqa: E731
    assert all(is_untracked(i) for i in ids(tmp_path / "plataforma.jsonl"))
    assert set(ids(tmp_path / "propio.jsonl")) == {"subject_001"}


def test_la_config_elige_bytetrack_y_sus_parametros():
    seccion = InputSection(path="x.jsonl", track_persons=True,
                           tracker={"type": "bytetrack", "params": {"lost_ms": 1500}}).tracker
    assert seccion.params == {"lost_ms": 1500.0}
    src = maybe_track(_FakeSource([]), True, tracker=seccion)
    assert src._tracker_type == "bytetrack"
    tracker = src._tracker_for("clip.mp4")
    assert isinstance(tracker, ByteTrackTracker)
    assert tracker.lost_ms == 1500.0


def test_sin_params_corre_con_los_valores_del_repositorio():
    tracker = maybe_track(_FakeSource([]), True, tracker=TrackerSection(type="bytetrack"))._tracker_for("c")
    assert (tracker.track_thresh, tracker.match_thresh, tracker.lost_ms) == (0.5, 0.8, 1000.0)


def test_un_parametro_que_el_tracker_no_tiene_se_rechaza():
    with pytest.raises(ValidationError, match="no son parametros de 'simple_iou'"):
        TrackerSection(type="simple_iou", params={"track_thresh": 0.7})
    with pytest.raises(ValueError, match="no son parametros"):
        build_tracker("bytetrack", new_track_thresh=0.7)


def test_un_tipo_desconocido_se_rechaza():
    with pytest.raises(ValidationError):
        TrackerSection(type="sort")
    with pytest.raises(ValueError, match="tracker desconocido"):
        build_tracker("sort")


def test_track_persons_apagado_ignora_la_seccion_tracker():
    src = _FakeSource([])
    assert maybe_track(src, False, tracker=TrackerSection(type="bytetrack")) is src


def test_tracking_source_con_bytetrack_asigna_a_las_personas_y_solo_a_ellas():
    eventos = [_ev(f, [_det("person", CAJA), _det("helmet", [120.0, 100.0, 160.0, 140.0])]) for f in range(4)]
    salida = [e for _, e, _, _ in TrackingSource(_FakeSource(_items(*eventos)), tracker="bytetrack")]
    for e in salida:
        persona, casco = e.detections
        assert persona.track_id == "subject_001"
        assert casco.track_id is None


def test_tracking_source_con_bytetrack_tiene_un_tracker_por_fuente():
    eventos = []
    for f in range(3):
        eventos.append(_ev(f, [_det("person", CAJA)], source_id="cam_a"))
        eventos.append(_ev(f, [_det("person", CAJA)], source_id="cam_b"))
    src = TrackingSource(_FakeSource(_items(*eventos)), tracker="bytetrack")
    ids = {(e.source.source_id, e.detections[0].track_id) for _, e, _, _ in src}
    # Cada cámara arranca su propia numeración: la misma caja NO es la misma identidad.
    assert ids == {("cam_a", "subject_001"), ("cam_b", "subject_001")}
    assert len(src._trackers) == 2


def test_la_herramienta_offline_con_bytetrack_no_deja_personas_sin_track_id(tmp_path):
    entrada, salida = tmp_path / "det.jsonl", tmp_path / "out.jsonl"
    with entrada.open("w") as fh:
        for f in range(6):
            dets = [_det("person", CAJA, 0.9), _det("person", OTRA, 0.4), _det("vest", [110.0, 180.0, 170.0, 260.0])]
            fh.write(json.dumps({"source": {"source_id": "c", "frame_index": f, "timestamp_ms": f * 33.3},
                                 "detections": dets}) + "\n")
    stats = track_event_stream(entrada, salida, tracker="bytetrack")
    assert stats["frames"] == 6
    filas = [json.loads(linea) for linea in salida.open()]
    for fila in filas:
        fuerte, debil, chaleco = fila["detections"]
        assert fuerte["track_id"] == "subject_001"
        assert is_untracked(debil["track_id"])
        assert "track_id" not in chaleco
