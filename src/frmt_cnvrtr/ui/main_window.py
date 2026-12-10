"""Main application window (milestone a: layout, theme, settings).

Conversion wiring is added in later milestones; for now the window accepts
files, lists them, and remembers the output folder and theme.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from frmt_cnvrtr import APP_NAME, __version__
from frmt_cnvrtr.settings import Settings, save_settings
from frmt_cnvrtr.ui import theme
from frmt_cnvrtr.ui.drop_zone import DropZone
from frmt_cnvrtr.ui.icons import app_icon


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.files: list[Path] = []
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.setMinimumSize(560, 460)
        self.resize(680, 540)

        self._build_menu()
        self._build_body()
        self._restore_geometry()
        self._refresh()

        hints = QGuiApplication.styleHints()
        if hints is not None:
            hints.colorSchemeChanged.connect(self._on_system_theme_changed)

    # ----- construction ---------------------------------------------------
    def _build_menu(self) -> None:
        bar = self.menuBar()

        file_menu = bar.addMenu("&File")
        act_add = QAction("&Add files…", self, shortcut="Ctrl+O")
        act_add.triggered.connect(self.choose_files)
        file_menu.addAction(act_add)
        act_clear = QAction("&Clear list", self)
        act_clear.triggered.connect(self.clear_files)
        file_menu.addAction(act_clear)
        file_menu.addSeparator()
        act_quit = QAction("E&xit", self, shortcut="Alt+F4")
        act_quit.triggered.connect(self.close)
        file_menu.addAction(act_quit)

        view_menu = bar.addMenu("&View")
        theme_menu = view_menu.addMenu("&Theme")
        self.theme_group = QActionGroup(self)
        for key, label in (("system", "Follow &Windows"), ("light", "&Light"), ("dark", "&Dark")):
            act = QAction(label, self, checkable=True)
            act.setData(key)
            act.setChecked(self.settings.theme == key)
            act.triggered.connect(lambda _=False, k=key: self.set_theme(k))
            self.theme_group.addAction(act)
            theme_menu.addAction(act)

        help_menu = bar.addMenu("&Help")
        self.act_updates = QAction("Check for &updates", self)
        self.act_updates.triggered.connect(self.check_for_updates)
        help_menu.addAction(self.act_updates)
        help_menu.addSeparator()
        act_about = QAction(f"&About {APP_NAME}", self)
        act_about.triggered.connect(self.show_about)
        help_menu.addAction(act_about)

    def _build_body(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(14)

        self.drop_zone = DropZone()
        self.drop_zone.files_dropped.connect(self.add_files)
        self.drop_zone.clicked.connect(self.choose_files)
        root.addWidget(self.drop_zone, 1)

        self.file_label = QLabel()
        self.file_label.setObjectName("Muted")
        self.file_label.setWordWrap(True)
        root.addWidget(self.file_label)

        # Convert-to row
        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel("Convert to:"))
        self.format_combo = QComboBox()
        self.format_combo.setMinimumWidth(200)
        self.format_combo.setAccessibleName("Output format")
        fmt_row.addWidget(self.format_combo)
        fmt_row.addStretch(1)
        root.addLayout(fmt_row)

        # Output location
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Save to:"))
        self.rb_beside = QRadioButton("Same folder as original")
        self.rb_folder = QRadioButton("This folder:")
        out_row.addWidget(self.rb_beside)
        out_row.addWidget(self.rb_folder)
        self.folder_btn = QPushButton()
        self.folder_btn.clicked.connect(self.choose_output_folder)
        out_row.addWidget(self.folder_btn, 1)
        root.addLayout(out_row)
        if self.settings.output_mode == "folder" and self.settings.last_output_dir:
            self.rb_folder.setChecked(True)
        else:
            self.rb_beside.setChecked(True)
        # Connect only after the initial state is set, so start-up doesn't trigger it.
        self.rb_beside.toggled.connect(self._on_output_mode_changed)

        # Action row
        action_row = QHBoxLayout()
        action_row.addStretch(1)
        self.convert_btn = QPushButton("Convert")
        self.convert_btn.setObjectName("Primary")
        self.convert_btn.setDefault(True)
        self.convert_btn.clicked.connect(self.convert)
        action_row.addWidget(self.convert_btn)
        root.addLayout(action_row)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready. Files are converted on this PC and never uploaded.")

    # ----- state ----------------------------------------------------------
    def _refresh(self) -> None:
        n = len(self.files)
        if n == 0:
            self.file_label.setText("No files added yet.")
        elif n == 1:
            self.file_label.setText(f"1 file: {self.files[0].name}")
        else:
            self.file_label.setText(f"{n} files added.")
        has_formats = self.format_combo.count() > 0
        self.format_combo.setEnabled(n > 0 and has_formats)
        self.convert_btn.setEnabled(n > 0 and has_formats)
        folder = self.settings.last_output_dir
        self.folder_btn.setText(_elide_path(folder) if folder else "Choose folder…")
        self.folder_btn.setToolTip(folder)
        self.folder_btn.setEnabled(self.rb_folder.isChecked())

    def add_files(self, paths: list[Path]) -> None:
        added = 0
        for p in paths:
            if p.is_file() and p not in self.files:
                self.files.append(p)
                added += 1
        skipped = len(paths) - added
        if skipped:
            self.statusBar().showMessage(
                f"Skipped {skipped} item(s) that are folders, missing, or already added.", 6000
            )
        if self.files:
            self.settings.last_input_dir = str(self.files[-1].parent)
        self._refresh()

    def clear_files(self) -> None:
        self.files.clear()
        self._refresh()

    def choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Choose files to convert", self.settings.last_input_dir or str(Path.home())
        )
        if paths:
            self.add_files([Path(p) for p in paths])

    def choose_output_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Choose where to save converted files",
            self.settings.last_output_dir or str(Path.home()),
        )
        if folder:
            self.settings.last_output_dir = folder
            self.settings.output_mode = "folder"
            self._persist()
        self._refresh()

    def _on_output_mode_changed(self) -> None:
        self.settings.output_mode = "beside_source" if self.rb_beside.isChecked() else "folder"
        if self.settings.output_mode == "folder" and not self.settings.last_output_dir:
            self.choose_output_folder()
            if not self.settings.last_output_dir:
                self.rb_beside.setChecked(True)
                return
        self._persist()
        self._refresh()

    def convert(self) -> None:
        # Implemented in milestone (b).
        self.statusBar().showMessage("Conversion is not available yet in this preview.", 5000)

    # ----- theme ----------------------------------------------------------
    def set_theme(self, mode: str) -> None:
        self.settings.theme = mode
        theme.apply_theme(QApplication.instance(), mode)
        for act in self.theme_group.actions():
            act.setChecked(act.data() == mode)
        self._persist()

    def _on_system_theme_changed(self, *_args) -> None:
        if self.settings.theme == "system":
            theme.apply_theme(QApplication.instance(), "system")

    # ----- help -----------------------------------------------------------
    def check_for_updates(self) -> None:
        # Implemented in milestone (g).
        QMessageBox.information(self, APP_NAME, "Update checking arrives in a later version.")

    def show_about(self) -> None:
        # Full About box with licences arrives in milestone (g).
        QMessageBox.about(
            self, f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> {__version__}<br>Converts files between formats, offline.",
        )

    # ----- persistence ----------------------------------------------------
    def _restore_geometry(self) -> None:
        if self.settings.window_geometry:
            self.restoreGeometry(QByteArray.fromBase64(self.settings.window_geometry.encode()))

    def _persist(self) -> None:
        try:
            save_settings(self.settings)
        except OSError as exc:
            self.statusBar().showMessage(f"Couldn't save settings: {exc}", 6000)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self.settings.window_geometry = bytes(self.saveGeometry().toBase64()).decode()
        self._persist()
        super().closeEvent(event)


def _elide_path(path: str, limit: int = 48) -> str:
    if len(path) <= limit:
        return path
    return path[:16] + "…" + path[-(limit - 17):]

