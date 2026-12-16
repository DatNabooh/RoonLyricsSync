from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtGui import QColor

from core.i18n import tr
from core.models import ResultStatus, TrackInfo, TrackOutcome
from core.processor import describe_state
from ui.theme import STATUS_COLORS

COLUMNS = ["Fichier", "Artiste", "Titre", "Format", "État actuel", "Résultat trouvé", "Action effectuée"]
COL_FILE, COL_ARTIST, COL_TITLE, COL_FORMAT, COL_STATE, COL_FOUND, COL_ACTION = range(len(COLUMNS))

_STATUS_QCOLORS = {status: QColor(color) for status, color in STATUS_COLORS.items()}


@dataclass
class TrackRow:
    track: TrackInfo
    state: str
    found: str = "—"
    action: str = ""
    status: ResultStatus = ResultStatus.PENDING
    outcome: TrackOutcome | None = None


class TrackTableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[TrackRow] = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return tr(COLUMNS[section])
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        column = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            track = row.track
            if column == COL_FILE:
                return track.filename
            if column == COL_ARTIST:
                return track.search_artist
            if column == COL_TITLE:
                return track.title
            if column == COL_FORMAT:
                return track.format
            if column == COL_STATE:
                return row.state
            if column == COL_FOUND:
                return row.found
            if column == COL_ACTION:
                return row.action
        elif role == Qt.ItemDataRole.ToolTipRole:
            if column == COL_FILE:
                return row.track.path
            if column == COL_ACTION:
                return row.action
            if column == COL_STATE:
                return row.state
            if column == COL_FOUND and row.outcome and row.outcome.provider:
                return tr("Source : {provider}", provider=row.outcome.provider)
        elif role == Qt.ItemDataRole.ForegroundRole:
            if column in (COL_FOUND, COL_ACTION):
                return _STATUS_QCOLORS[row.status]
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            if column == COL_FORMAT:
                return int(Qt.AlignmentFlag.AlignCenter)
        return None

    def clear(self) -> None:
        self.beginResetModel()
        self._rows = []
        self.endResetModel()

    def add_tracks(self, tracks: list[TrackInfo]) -> None:
        if not tracks:
            return
        start = len(self._rows)
        self.beginInsertRows(QModelIndex(), start, start + len(tracks) - 1)
        pending = tr("En attente")
        self._rows.extend(TrackRow(track=track, state=describe_state(track), action=pending) for track in tracks)
        self.endInsertRows()

    def tracks(self) -> list[TrackInfo]:
        return [row.track for row in self._rows]

    def row(self, index: int) -> TrackRow:
        return self._rows[index]

    def _emit_row_changed(self, index: int) -> None:
        self.dataChanged.emit(self.index(index, 0), self.index(index, len(COLUMNS) - 1))

    def set_running(self, index: int) -> None:
        row = self._rows[index]
        row.status = ResultStatus.RUNNING
        row.action = tr("Recherche…")
        self._emit_row_changed(index)

    def set_outcome(self, index: int, outcome: TrackOutcome) -> None:
        row = self._rows[index]
        row.outcome = outcome
        row.status = outcome.status
        row.found = outcome.found
        row.action = outcome.action
        self._emit_row_changed(index)

    def mark_all_analysed(self) -> None:
        if not self._rows:
            return
        for row in self._rows:
            if row.track.error:
                row.status = ResultStatus.ERROR
                row.found = tr("Erreur")
                row.action = row.track.error
                row.outcome = TrackOutcome(ResultStatus.ERROR, row.found, row.track.error, reason=row.track.error)
            else:
                row.action = tr("Analysé")
        self.dataChanged.emit(self.index(0, 0), self.index(len(self._rows) - 1, len(COLUMNS) - 1))

    def rows_with_status(self, statuses: set[ResultStatus]) -> list[TrackRow]:
        return [row for row in self._rows if row.status in statuses]


class TrackFilterProxy(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._statuses: set[ResultStatus] | None = None

    def set_statuses(self, statuses: set[ResultStatus] | None) -> None:
        self._statuses = statuses
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent):
        if self._statuses is None:
            return True
        return self.sourceModel().row(source_row).status in self._statuses
