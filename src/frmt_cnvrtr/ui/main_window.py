"""Main application window."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, QUrl
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from frmt_cnvrtr import APP_NAME, __version__
from frmt_cnvrtr.core import registry
from frmt_cnvrtr.core.formats import FORMATS, all_extensions, detect
from frmt_cnvrtr.core.registry import Option
from frmt_cnvrtr.settings import Settings, save_settings
from frmt_cnvrtr.ui import theme
from frmt_cnvrtr.ui.about_dialog import AboutDialog
from frmt_cnvrtr.ui.drop_zone import DropZone
from frmt_cnvrtr.ui.icons import app_icon
from frmt_cnvrtr.ui.options_panel import OptionsPanel
from frmt_cnvrtr.ui.queue_view import FileQueue
from frmt_cnvrtr.ui.update_ui import UpdateBanner, UpdateChecker, open_release_page
from frmt_cnvrtr.ui.worker import ConvertWorker, Job, start_worker

QUALITY_LABEL = {"high": "best quality", "good": "good quality", "medium": "approximate layout",
                 "basic": "basic – content only"}
SUMMARY_MAX_FILES = 8


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.files: list[Path] = []
        self.worker: ConvertWorker | None = None
        self.thread = None
        self.results: list = []
        self._fractions: list[float] = []
        self._pending: list[Path] = []  # files sent while a conversion was running
        self.interactive = True  # tests switch this off to skip pop-up dialogs
        self.last_summary = ""
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.setMinimumSize(600, 520)
        self.resize(720, 620)

        self.update_checker = UpdateChecker(self)
        self.update_checker.finished.connect(self._on_update_result)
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
        self.act_updates = QAction("Check for &updates now", self)
        self.act_updates.triggered.connect(self.check_for_updates)
        help_menu.addAction(self.act_updates)
        self.act_auto_updates = QAction("Check for updates &automatically", self, checkable=True)
        self.act_auto_updates.setChecked(self.settings.check_updates)
        self.act_auto_updates.setToolTip("When on, the app asks GitHub for the newest version number "
                                         "at start-up. Nothing else is sent.")
        self.act_auto_updates.toggled.connect(self._set_auto_updates)
        help_menu.addAction(self.act_auto_updates)
        help_menu.addSeparator()
        act_about = QAction(f"&About {APP_NAME}", self)
        act_about.triggered.connect(self.show_about)
        help_menu.addAction(act_about)

    def _build_body(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 16, 20, 12)
        root.setSpacing(10)

        self.update_banner = UpdateBanner()
        self.update_banner.skip_requested.connect(self._skip_version)
        root.addWidget(self.update_banner)

        self.drop_zone = DropZone()
        self.drop_zone.files_dropped.connect(self.add_files)
        self.drop_zone.clicked.connect(self.choose_files)
        root.addWidget(self.drop_zone, 1)

        # "3 files added   [Add files…] [Clear list]"
        files_row = QHBoxLayout()
        self.file_label = QLabel()
        self.file_label.setObjectName("Muted")
        files_row.addWidget(self.file_label, 1)
        self.clear_btn = QPushButton("Clear list")
        self.clear_btn.clicked.connect(self.clear_files)
        files_row.addWidget(self.clear_btn)
        root.addLayout(files_row)

        # The batch list (shown when there is more than one file)
        self.queue = FileQueue()
        self.queue.remove_requested.connect(self.remove_rows)
        self.queue.hide()
        root.addWidget(self.queue, 3)

        # Convert-to row
        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel("Convert to:"))
        self.format_combo = QComboBox()
        self.format_combo.setMinimumWidth(200)
        self.format_combo.setAccessibleName("Output format")
        self.format_combo.setMinimumContentsLength(28)
        self.format_combo.currentIndexChanged.connect(self._on_target_changed)
        fmt_row.addWidget(self.format_combo)
        fmt_row.addStretch(1)
        root.addLayout(fmt_row)

        self.target_note = QLabel()
        self.target_note.setObjectName("Muted")
        self.target_note.setWordWrap(True)
        root.addWidget(self.target_note)

        # Quality / size options for the chosen conversion
        self.options_panel = OptionsPanel()
        self.options_panel.set_expanded(bool(self.settings.extra.get("options_expanded", False)))
        self.options_panel.toggled.connect(self._on_options_toggled)
        self.options_panel.hide()
        root.addWidget(self.options_panel)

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

        # Action row: overall progress, Cancel, Convert / Convert All
        action_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.hide()
        action_row.addWidget(self.progress, 1)
        self.progress_label = QLabel()
        self.progress_label.setObjectName("Muted")
        self.progress_label.hide()
        action_row.addWidget(self.progress_label)
        action_row.addStretch(0)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.cancel)
        self.cancel_btn.hide()
        action_row.addWidget(self.cancel_btn)
        self.convert_btn = QPushButton("Convert")
        self.convert_btn.setObjectName("Primary")
        self.convert_btn.setDefault(True)
        self.convert_btn.clicked.connect(lambda: self.convert())
        action_row.addWidget(self.convert_btn)
        root.addLayout(action_row)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready. Files are converted on this PC and never uploaded.")

    # ----- state ----------------------------------------------------------
    def _refresh(self) -> None:
        n = len(self.files)
        busy = self.worker is not None
        if n == 0:
            self.file_label.setText("No files added yet.")
        elif n == 1:
            status = self.queue.state_text(0) if self.results else ""
            self.file_label.setText(f"1 file: {self.files[0].name}" + (f"   {status}" if status else ""))
        else:
            self.file_label.setText(f"{n} files added.")
        self.queue.setVisible(n > 1)
        self.queue.locked = busy
        self.drop_zone.set_compact(n > 1)
        self.clear_btn.setVisible(n > 0)
        self.clear_btn.setEnabled(not busy)
        has_formats = self.format_combo.count() > 0
        self.format_combo.setEnabled(n > 0 and has_formats and not busy)
        self.options_panel.setEnabled(not busy)
        self.convert_btn.setText("Convert All" if n > 1 else "Convert")
        self.convert_btn.setEnabled(n > 0 and has_formats and not busy)
        self.drop_zone.setEnabled(not busy)
        self.rb_beside.setEnabled(not busy)
        self.rb_folder.setEnabled(not busy)
        folder = self.settings.last_output_dir
        self.folder_btn.setText(_elide_path(folder) if folder else "Choose folder…")
        self.folder_btn.setToolTip(folder)
        self.folder_btn.setEnabled(self.rb_folder.isChecked() and not busy)

    def _files_changed(self) -> None:
        self.results = []
        self.queue.set_files(self.files)
        self._update_targets()
        self._refresh()

    def add_files(self, paths: list[Path]) -> None:
        if self.worker is not None:
            return
        paths = list(paths)  # may grow when a folder is dropped
        unsupported: list[str] = []
        skipped = 0
        for p in paths:
            if p.is_dir():
                # A dropped folder: add the supported files directly inside it.
                inner = sorted(c for c in p.iterdir() if c.is_file() and detect(c))
                if inner:
                    paths.extend(inner)
                else:
                    skipped += 1
            elif not p.is_file() or p in self.files:
                skipped += 1
            elif detect(p) is None:
                unsupported.append(p.name)
            else:
                self.files.append(p)
        if unsupported:
            names = ", ".join(unsupported[:3]) + ("…" if len(unsupported) > 3 else "")
            self._info(
                f"These files are not a type {APP_NAME} can convert yet:\n{names}\n\n"
                "Supported: " + ", ".join(e.lstrip(".").upper() for e in all_extensions())
            )
        if skipped:
            self.statusBar().showMessage(
                f"Skipped {skipped} item(s) that are missing, empty folders, or already added.", 6000
            )
        if self.files:
            self.settings.last_input_dir = str(self.files[-1].parent)
        self._files_changed()

    def receive_files(self, paths: list[str]) -> None:
        """Files handed over by another copy of the app (e.g. Explorer right-click)."""
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        if not paths:
            return
        if self.worker is not None:
            self._pending.extend(Path(p) for p in paths)
            self.statusBar().showMessage(
                f"{len(self._pending)} file(s) will be added when the current conversion finishes.", 8000
            )
            return
        self.add_files([Path(p) for p in paths])

    def remove_rows(self, rows: list[int]) -> None:
        if self.worker is not None:
            return
        for r in sorted(rows, reverse=True):
            if 0 <= r < len(self.files):
                del self.files[r]
        self._files_changed()

    def clear_files(self) -> None:
        if self.worker is not None:
            return
        self.files.clear()
        self._files_changed()

    def _update_targets(self) -> None:
        """Fill 'Convert to' with targets valid for every added file."""
        previous = self.format_combo.currentData()
        sources = [detect(p) for p in self.files]
        targets = registry.common_targets([s for s in sources if s])
        self.format_combo.blockSignals(True)
        self.format_combo.clear()
        for t in targets:
            label = f"{FORMATS[t.format].label}  ({QUALITY_LABEL.get(t.quality, t.quality)})"
            self.format_combo.addItem(label, t.format)
            self.format_combo.setItemData(self.format_combo.count() - 1, t.note, 3)  # tooltip
        idx = self.format_combo.findData(previous) if previous else -1
        self.format_combo.setCurrentIndex(idx if idx >= 0 else (0 if targets else -1))
        self.format_combo.blockSignals(False)
        if self.files and not targets:
            self.target_note.setText(
                "These files are of different kinds and have no output format in common. "
                "Convert them in separate groups."
            )
            self.options_panel.set_options([])
        else:
            self._on_target_changed()

    def _current_options(self) -> list[Option]:
        """Options for the chosen target, merged across the kinds of files added."""
        fmt = self.format_combo.currentData()
        merged: dict[str, Option] = {}
        for src in sorted({detect(p) for p in self.files} - {None}):
            conv = registry.find(src, fmt) if fmt else None
            for opt in conv.options(src, fmt) if conv else []:
                merged.setdefault(opt.key, opt)
        return list(merged.values())

    def _on_target_changed(self, *_args) -> None:
        fmt = self.format_combo.currentData()
        if not fmt or not self.files:
            self.target_note.setText("")
            self.options_panel.set_options([])
            return
        notes = []
        for src in sorted({detect(p) for p in self.files}):
            conv = registry.find(src, fmt)
            if conv:
                q = conv.quality(src, fmt)
                note = conv.note(src, fmt)
                if q in ("medium", "basic") or note:
                    notes.append(f"{FORMATS[src].label} → {FORMATS[fmt].label}: "
                                 f"{QUALITY_LABEL.get(q, q)}{'; ' + note if note else ''}.")
        self.target_note.setText("  ".join(notes))
        saved = self.settings.extra.get("options", {}).get(fmt, {})
        self.options_panel.set_options(self._current_options(), saved if isinstance(saved, dict) else {})

    def _on_options_toggled(self, on: bool) -> None:
        self.settings.extra["options_expanded"] = on
        self._persist()

    def choose_files(self) -> None:
        exts = " ".join(f"*{e}" for e in all_extensions())
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Choose files to convert", self.settings.last_input_dir or str(Path.home()),
            f"Supported files ({exts});;All files (*)",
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

    # ----- converting ----------------------------------------------------
    def _dest_for(self, source: Path) -> Path:
        if self.settings.output_mode == "folder" and self.settings.last_output_dir:
            return Path(self.settings.last_output_dir)
        return source.parent

    def convert(self, inline: bool = False) -> None:
        target = self.format_combo.currentData()
        if not self.files or not target or self.worker is not None:
            return
        options = self.options_panel.values()
        self.settings.extra.setdefault("options", {})[target] = options
        self._persist()
        jobs = [Job(p, target, self._dest_for(p), options) for p in self.files]
        self.results = [None] * len(jobs)
        self._fractions = [0.0] * len(jobs)
        self.queue.set_files(self.files)
        self.worker = ConvertWorker(jobs, inline=inline)
        self.worker.job_started.connect(self._on_job_started)
        self.worker.progress.connect(self._on_progress)
        self.worker.job_finished.connect(self._on_job_finished)
        self.worker.all_finished.connect(self._on_all_finished)
        self.progress.setValue(0)
        self.progress.show()
        self.progress_label.setText("Starting…")
        self.progress_label.show()
        self.cancel_btn.show()
        self.cancel_btn.setEnabled(True)
        self.convert_btn.hide()
        self._refresh()
        self.thread = start_worker(self.worker)

    def cancel(self) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.cancel_btn.setEnabled(False)
            self.progress_label.setText("Cancelling…")

    def _update_overall(self) -> None:
        n = len(self._fractions) or 1
        self.progress.setValue(int(1000 * sum(self._fractions) / n))
        done = sum(1 for r in self.results if r is not None)
        if self.worker is not None and not self.worker.cancelled:
            self.progress_label.setText(f"{done} of {n} done" if n > 1 else "Converting…")

    def _on_job_started(self, index: int) -> None:
        self.queue.set_state(index, "running")
        self.queue.set_progress(index, 0.0)

    def _on_progress(self, index: int, fraction: float, message: str) -> None:
        if index < len(self._fractions) and self.results[index] is None:
            self._fractions[index] = fraction
            self.queue.set_progress(index, fraction)
            if len(self.files) == 1:
                self.progress_label.setText(message or "Converting…")
                self.progress.setValue(int(1000 * fraction))
                return
            self._update_overall()

    def _on_job_finished(self, index: int, result) -> None:
        self.results[index] = result
        self._fractions[index] = 1.0
        if result.status == "ok":
            state = "warning" if result.warnings else "ok"
            tip = "\n".join(f"• {w}" for w in result.warnings)
        elif result.status == "failed":
            state, tip = "failed", result.error
        else:
            state, tip = "cancelled", "Stopped before it finished; nothing was saved."
        self.queue.set_state(index, state, tip, result.outputs)
        self._update_overall()

    def _on_all_finished(self, cancelled: bool) -> None:
        if self.thread is not None:
            self.thread.quit()
            self.thread.wait(5000)
        self.worker = None
        self.thread = None
        self.progress.hide()
        self.progress_label.hide()
        self.cancel_btn.hide()
        self.convert_btn.show()
        self._refresh()
        self._show_summary(cancelled)
        if self._pending:
            pending, self._pending = self._pending, []
            self.add_files(pending)

    def _show_summary(self, cancelled: bool) -> None:
        results = [r for r in self.results if r is not None]
        ok = [r for r in results if r.status == "ok"]
        failed = [(self.files[i], r) for i, r in enumerate(self.results) if r and r.status == "failed"]
        warned = [(self.files[i], r) for i, r in enumerate(self.results)
                  if r and r.status == "ok" and r.warnings]
        outputs = [p for r in ok for p in r.outputs]
        self.statusBar().showMessage(
            f"Converted {len(ok)} of {len(self.results)} file(s)." + (" Cancelled." if cancelled else ""),
            10000,
        )
        if not failed and not warned and not cancelled and outputs:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Information)
            box.setWindowTitle(APP_NAME)
            box.setText("Done! " + (f"Saved as “{outputs[0].name}”." if len(outputs) == 1
                                     else f"{len(outputs)} files were created."))
            self._add_open_folder_button(box, outputs[0].parent)
            self._exec(box)
            return
        lines = []
        if cancelled:
            lines.append("<p>Conversion was cancelled. Files that weren't finished were not saved.</p>")
        if ok:
            lines.append(f"<p>{len(ok)} of {len(self.results)} file(s) converted.</p>")
        shown = 0
        for src, r in failed:
            if shown < SUMMARY_MAX_FILES:
                lines.append(f"<p><b>✗ {_html(src.name)}</b><br>{_html(r.error)}</p>")
            shown += 1
        for src, r in warned:
            if shown < SUMMARY_MAX_FILES:
                items = "".join(f"<li>{_html(w)}</li>" for w in r.warnings)
                lines.append(f"<p><b>⚠ {_html(src.name)}</b> converted, but please check:</p>"
                             f"<ul>{items}</ul>")
            shown += 1
        if shown > SUMMARY_MAX_FILES:
            lines.append(f"<p>…and {shown - SUMMARY_MAX_FILES} more. Point at a file in the list to see "
                         "its details.</p>")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning if failed or warned else QMessageBox.Icon.Information)
        box.setWindowTitle(APP_NAME)
        box.setText("".join(lines))
        details = "\n\n".join(f"{s.name}:\n{r.details}" for s, r in failed if r.details)
        if details:
            box.setDetailedText(details)
        if outputs:
            self._add_open_folder_button(box, outputs[0].parent)
        self._exec(box)

    def _exec(self, box: QMessageBox) -> None:
        self.last_summary = box.text()
        if self.interactive:
            box.exec()

    def _info(self, text: str) -> None:
        self.last_summary = text
        if self.interactive:
            QMessageBox.information(self, APP_NAME, text)

    def _add_open_folder_button(self, box: QMessageBox, folder: Path) -> None:
        btn = box.addButton("Open folder", QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Ok)
        btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))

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
        """Help → Check for updates now."""
        self.statusBar().showMessage("Checking for a new version…")
        self.update_checker.start(manual=True)

    def check_for_updates_automatically(self) -> None:
        """Called shortly after start-up; does nothing if switched off."""
        if self.settings.check_updates:
            self.update_checker.start(manual=False)

    def _set_auto_updates(self, on: bool) -> None:
        self.settings.check_updates = on
        self._persist()

    def _skip_version(self, version: str) -> None:
        self.settings.extra["skipped_version"] = version
        self._persist()

    def _on_update_result(self, result, manual: bool) -> None:
        self.last_update_result = result
        if manual:
            self.statusBar().clearMessage()
        if result.status == "newer":
            if manual or result.latest != self.settings.extra.get("skipped_version"):
                self.update_banner.show_update(result)
            if manual:
                box = QMessageBox(self)
                box.setIcon(QMessageBox.Icon.Information)
                box.setWindowTitle(APP_NAME)
                box.setText(f"Version {result.latest} is available (you have {__version__}).\n\n"
                            "Open the release page to download the new installer?")
                open_btn = box.addButton("Open release page", QMessageBox.ButtonRole.AcceptRole)
                box.addButton("Not now", QMessageBox.ButtonRole.RejectRole)
                open_btn.clicked.connect(lambda: open_release_page(result.url))
                self._exec(box)
            return
        if not manual:
            return  # automatic checks stay silent unless there is news
        if result.status == "current":
            self._info(f"You have the latest version ({__version__}).")
        elif result.status == "no_releases":
            self._info("No versions have been published on GitHub yet.")
        else:
            self._info(f"Couldn't check for updates. {result.error}")

    def show_about(self) -> None:
        dialog = AboutDialog(self)
        self.last_about = dialog
        if self.interactive:
            dialog.exec()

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
        if self.worker is not None:
            answer = QMessageBox.question(
                self, APP_NAME, "A conversion is still running. Stop it and quit?"
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.worker.cancel()
            if self.thread is not None:
                self.thread.quit()
                self.thread.wait(10000)
        self.settings.window_geometry = bytes(self.saveGeometry().toBase64()).decode()
        self._persist()
        super().closeEvent(event)


def _html(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _elide_path(path: str, limit: int = 48) -> str:
    if len(path) <= limit:
        return path
    return path[:16] + "…" + path[-(limit - 17):]

