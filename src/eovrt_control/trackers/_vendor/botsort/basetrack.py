# Copia de NirAharon/BoT-SORT (MIT): tracker/basetrack.py
# sha256 del original: a0f717a5059ebfa626a63cea5b040a649acd7720072f503cabfa24d749f082f6
# Cambios: ninguno.
# Recorte: 4 bloques; `BaseTrack.activate`, `BaseTrack.predict`, `BaseTrack.update`, `BaseTrack.mark_long_lost`.
# Ver PROCEDENCIA.md.
class TrackState(object):
    New = 0
    Tracked = 1
    Lost = 2
    Removed = 4


class BaseTrack(object):
    _count = 0

    track_id = 0
    is_activated = False
    state = TrackState.New

    score = 0
    start_frame = 0
    frame_id = 0

    @property
    def end_frame(self):
        return self.frame_id

    @staticmethod
    def next_id():
        BaseTrack._count += 1
        return BaseTrack._count

    def mark_lost(self):
        self.state = TrackState.Lost

    def mark_removed(self):
        self.state = TrackState.Removed

    @staticmethod
    def clear_count():
        BaseTrack._count = 0
