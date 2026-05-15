import sys
import os
import librosa

from PyQt6.QtWidgets import (
    QApplication, QComboBox, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QFileDialog, QTableWidget, QHeaderView, 
    QDoubleSpinBox, QSizePolicy, QFrame
)
from PyQt6.QtGui import QPixmap, QColor, QPalette, QFont, QPainter, QFontDatabase
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

# def resource_path(relative: str = "") -> str:
#     base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
#     return os.path.join(base, relative) if relative else base

def resource_path(relative: str = "") -> str:
    if getattr(sys, 'frozen', False):
        # Running as PyInstaller .exe
        base = sys._MEIPASS
    else:
        # Running as plain .py — always relative to this file
        base = os.path.dirname(os.path.realpath(__file__))
    return os.path.join(base, relative) if relative else base

GAMEMODES = ["cube", "ship", "ball", "ufo", "wave", "robot", "spider", "swing"]
SPEEDS = ["0.5x", "1x", "2x", "3x", "4x"]

class GenWorker(QThread):
    finished = pyqtSignal(str)
    error    = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, music_path, ng_id, gamemode_changes, speed_changes, song_offset=0.0, duration=None):
        super().__init__()
        self.music_path       = music_path
        self.ng_id            = ng_id
        self.gamemode_changes = gamemode_changes
        self.speed_changes    = speed_changes
        self.song_offset      = song_offset
        self.duration         = duration
            
    def run(self):
        try:
            import os
            os.chdir(resource_path())
            import generate

            gd_path = os.path.expandvars(r"%LOCALAPPDATA%\GeometryDash\CCLocalLevels.dat")

            env = generate.generate_level(
                filepath=self.music_path,
                song_id=self.ng_id,
                gamemode_changes=self.gamemode_changes,
                speed_changes=self.speed_changes,
                song_offset=self.song_offset,
                duration=self.duration,
                callback=self.progress.emit,
            )

            self.progress.emit("Injecting level...")
            generate.inject_env(env, gd_path)
            self.finished.emit("Done!")

        except Exception as e:
            self.error.emit(str(e))

class Banner(QWidget):
    BASE_HEIGHT = 100

    def __init__(self, logo_path: str, logo_font: str = "Arial", scale: float = 1.0):
        super().__init__()
        self.setFixedHeight(int(self.BASE_HEIGHT * scale))
        self.bg = QPixmap(resource_path("assets/bg.png"))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)

        logo_label = QLabel()
        if os.path.exists(logo_path):
            pix = QPixmap(logo_path)
            pix = pix.scaledToHeight(
                int((self.BASE_HEIGHT - 16) * scale),
                Qt.TransformationMode.SmoothTransformation
            )
            logo_label.setPixmap(pix)
            logo_label.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        else:
            logo_label.setText("GD GARNET")
            logo_label.setStyleSheet(
                f"color: white; background: transparent; font-family: '{logo_font}';"
            )

        layout.addWidget(logo_label)
        layout.addStretch()

        # Decorative image on the right
        deco_path = resource_path("assets/garnet.png")
        if os.path.exists(deco_path):
            deco_label = QLabel()
            deco_pix = QPixmap(deco_path)
            deco_pix = deco_pix.scaledToHeight(
                int((self.BASE_HEIGHT - 8) * scale),
                Qt.TransformationMode.SmoothTransformation
            )
            deco_label.setPixmap(deco_pix)
            deco_label.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            layout.addWidget(deco_label)

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.bg.isNull():
            return
        x = 0
        while x < self.width():
            painter.drawPixmap(x, 0, self.bg)
            x += self.bg.width()


class Divider(QFrame):
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.Shape.HLine)
        self.setFrameShadow(QFrame.Shadow.Sunken)
        self.setStyleSheet("color: #e5e7eb;")


def section_label(text: str, scale: float = 1.0) -> QLabel:
    lbl = QLabel(text.upper())
    lbl.setStyleSheet(f"font-size: {int(30 * scale)}px; color: #9ca3af; letter-spacing: .5px;")
    return lbl


class MainWindow(QMainWindow):
    def __init__(self, text_font: str = "Arial", logo_font: str = "Arial", scale: float = 1.0):
        super().__init__()
        self.scale = scale
        self.text_font = text_font
        self.logo_font = logo_font
        self._worker = None

        self.setWindowTitle("GD Garnet")
        self.setMinimumSize(int(800 * scale), int(800 * scale))
        #self.setMaximumSize(int(1500 * scale), int(1500 * scale))  # ← max size

        logo_path = resource_path("assets/logo.png")

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(Banner(logo_path, logo_font=self.logo_font, scale=self.scale))

        body = QWidget()

        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(20, 18, 20, 20)
        body_layout.setSpacing(12)

        body_layout.addWidget(section_label("Song", self.scale))
        body_layout.addLayout(self._build_song_row())
        body_layout.addWidget(self._build_timestamp_row())
        body_layout.addWidget(Divider())

        body_layout.addWidget(section_label("Gamemode & Speed Changes", self.scale))
        body_layout.addWidget(self._build_table())      # ← table expands to fill space
        body_layout.addWidget(self._build_add_row_btn())
        body_layout.addWidget(self._build_status_bar())
        body_layout.addWidget(self._build_run_btn())    # ← no addStretch() before this
        

        root_layout.addWidget(body)
        self.setCentralWidget(root)

    def _build_song_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)

        music_col = QVBoxLayout()
        music_col.setSpacing(4)
        music_col.addWidget(QLabel("Music"))

        file_row = QHBoxLayout()
        file_row.setSpacing(0)

        self.file_label = QLineEdit()
        self.file_label.setPlaceholderText("No file selected...")
        self.file_label.setStyleSheet(f"""
            font-size: {int(18 * self.scale)}px;  
            padding: {int(4 * self.scale)}px;                         
        """)
        self.file_label.setReadOnly(True)
        self.file_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        browse_btn = QPushButton("Browse")
        browse_btn.setStyleSheet(f"""
            QPushButton {{
                border: 1px dashed #8b5cf6;
                border-radius: 6px;
                color: #8b5cf6;
                background: transparent;
                padding: {int(6 * self.scale)}px;
                font-size: {int(13 * self.scale)}px;
            }}""")

        browse_btn.setFixedSize(int(100 * self.scale), int(32 * self.scale))
        browse_btn.clicked.connect(self._pick_file)

        file_row.addWidget(self.file_label)
        file_row.addWidget(browse_btn)
        music_col.addLayout(file_row)

        ng_col = QVBoxLayout()
        ng_col.setSpacing(4)
        ng_col.addWidget(QLabel("Newgrounds ID"))
        self.ng_id_input = QLineEdit()
        self.ng_id_input.setStyleSheet(f"""
            font-size: {int(18 * self.scale)}px;     
            padding: {int(6 * self.scale)}px;                      
        """)
        self.ng_id_input.setPlaceholderText("123456")
        self.ng_id_input.setFixedWidth(int(140 * self.scale))
        ng_col.addWidget(self.ng_id_input)

        row.addLayout(music_col, stretch=3)
        row.addLayout(ng_col, stretch=1)
        return row

    def _pick_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Audio File", "",
            "Audio Files (*.mp3 *.ogg *.wav *.flac *.aac *.m4a);;All Files (*)"
        )
        if path:
            self.file_label.setText(path)
            self.song_duration = get_audio_duration(path)
            print(f"song_duration: {self.song_duration}")

            self.slice_start.blockSignals(True)
            self.slice_end.blockSignals(True)

            self.slice_start.setRange(0.0, self.song_duration)
            locked_time = self.table.cellWidget(0, 2)

            if locked_time:
                locked_time.setRange(0.0, 0.0)
                locked_time.setValue(0.0)

            self.slice_end.setRange(0.0, self.song_duration)
            self.slice_end.setValue(self.song_duration)

            self.slice_start.blockSignals(False)
            self.slice_end.blockSignals(False)

            self._update_time_limits()

    def _update_time_limits(self):
        duration = getattr(self, "song_duration", 0.0)
        start    = getattr(self, "slice_start", None)
        end      = getattr(self, "slice_end",   None)

        low  = start.value() if start else 0.0
        high = end.value()   if end   else duration

        for r in range(self.table.rowCount()):
            if r == 0:
                continue  # ← skip the locked row
            time_widget = self.table.cellWidget(r, 2)
            if time_widget:
                time_widget.setRange(low, high)

    def _build_timestamp_row(self) -> QWidget:
        wrapper = QWidget()
        layout = QHBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(int(8 * self.scale))

        duration = getattr(self, "song_duration", 0.0)
        spinbox_style = f"font-size: {int(18 * self.scale)}px; padding: {int(4 * self.scale)}px;"

        # Start
        start_widget = QWidget()
        start_col = QVBoxLayout(start_widget)
        start_col.setContentsMargins(0, 0, int(8 * self.scale), 0)
        start_col.setSpacing(4)
        start_col.addWidget(QLabel("Start (s)"))
        self.slice_start = QDoubleSpinBox()
        self.slice_start.setDecimals(2)
        self.slice_start.setRange(0.0, duration)
        self.slice_start.setSingleStep(1.0)
        self.slice_start.setStyleSheet(spinbox_style)
        self.slice_start.valueChanged.connect(self._on_slice_changed)
        start_col.addWidget(self.slice_start)

        # End
        end_widget = QWidget()
        end_col = QVBoxLayout(end_widget)
        end_col.setContentsMargins(0, 0, 0, 0)
        end_col.setSpacing(4)
        end_col.addWidget(QLabel("End (s)"))
        self.slice_end = QDoubleSpinBox()
        self.slice_end.setDecimals(2)
        self.slice_end.setRange(0.0, duration)
        self.slice_end.setSingleStep(1.0)
        self.slice_end.setStyleSheet(spinbox_style)
        self.slice_end.valueChanged.connect(self._on_slice_changed)
        end_col.addWidget(self.slice_end)

        layout.addWidget(start_widget)
        layout.addWidget(end_widget)
        layout.addStretch()
        return wrapper

    def _on_slice_changed(self):
        if self.slice_start.value() > self.slice_end.value():
            self.slice_start.blockSignals(True)
            self.slice_start.setValue(self.slice_end.value())
            self.slice_start.blockSignals(False)
        
        # Keep locked row in sync with slice_start
        locked_time = self.table.cellWidget(0, 2)
        if locked_time:
            locked_time.setRange(self.slice_start.value(), self.slice_start.value())
            locked_time.setValue(self.slice_start.value())

        self._update_time_limits()

    def _build_table(self) -> QTableWidget:
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Gamemode", "Speed", "Time", ""])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, int(36 * self.scale))
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setStyleSheet(f"""
            QTableWidget {{ border: 1px solid #e5e7eb; border-radius: 6px; }}
            QHeaderView::section {{
                background: transparent;
                font-size: {int(11 * self.scale)}px;
                color: #9ca3af;
                border: none;
                padding: {int(4 * self.scale)}px {int(8 * self.scale)}px;
            }}
        """)
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._add_row(locked=True)
        return self.table

    def _add_row(self, locked: bool = False):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setRowHeight(row, int(36 * self.scale))

        gm_input = QComboBox()
        gm_input.addItems(GAMEMODES)
        gm_input.setStyleSheet(f"padding: {int(6 * self.scale)}px; font-size: {int(20 * self.scale)}px;")
        self.table.setCellWidget(row, 0, gm_input)

        speed_input = QComboBox()
        speed_input.addItems(SPEEDS)
        speed_input.setStyleSheet(f"padding: {int(6 * self.scale)}px; font-size: {int(20 * self.scale)}px;")
        self.table.setCellWidget(row, 1, speed_input)

        time_input = QDoubleSpinBox()
        time_input.setDecimals(3)
        time_input.setSingleStep(0.1)
        time_input.setFrame(False)

        if locked:
            time_input.setRange(0.0, 0.0)  # fixed at 0
            time_input.setValue(0.0)
            time_input.setReadOnly(True)
            time_input.setStyleSheet("color: #9ca3af;")
        else:
            low  = self.slice_start.value() if hasattr(self, "slice_start") else 0.0
            high = self.slice_end.value()   if hasattr(self, "slice_end")   else 0.0
            time_input.setRange(low, high)

        self.table.setCellWidget(row, 2, time_input)

        if locked:
            self.table.setCellWidget(row, 3, QWidget())  # ← empty placeholder
        else:
            del_btn = QPushButton("✕")
            del_btn.setFixedSize(int(28 * self.scale), int(28 * self.scale))
            del_btn.setStyleSheet(f"color: #ff0000; border: none; background: transparent; font-size: {int(13 * self.scale)}px;")
            del_btn.clicked.connect(lambda checked, b=del_btn: self._remove_row(b))
            self.table.setCellWidget(row, 3, del_btn)

    def _remove_row(self, btn: QPushButton):
        for r in range(1, self.table.rowCount()):  # ← start from 1
            if self.table.cellWidget(r, 3) is btn:
                self.table.removeRow(r)
                break

    def _build_add_row_btn(self) -> QPushButton:
        btn = QPushButton("+ Add row")
        btn.setStyleSheet(f"""
            QPushButton {{
                border: 1px dashed #8b5cf6;
                border-radius: 6px;
                color: #8b5cf6;
                background: transparent;
                padding: {int(6 * self.scale)}px;
                font-size: {int(13 * self.scale)}px;
            }}
            QPushButton:hover {{ background: rgba(139,92,246,0.06); }}
        """)
        btn.clicked.connect(self._add_row)
        return btn

    def _build_run_btn(self) -> QWidget:
        bar = QWidget()
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)

        # Credits on the left
        credits = QLabel("made by 4nub & ohiyant. 2026-v1.0")
        credits.setStyleSheet(f"color: #9ca3af; font-size: {int(25 * self.scale)}px;")
        layout.addWidget(credits)

        layout.addStretch()

        # Toggle to skip the warning
        self.skip_warning = QPushButton("⚠ Warn me")
        self.skip_warning.setCheckable(True)
        self.skip_warning.setChecked(True)
        self.skip_warning.setFixedHeight(int(38 * self.scale))
        self.skip_warning.setStyleSheet(f"""
            QPushButton {{
                border: 1px solid #f59e0b;
                border-radius: 6px;
                color: #f59e0b;
                background: transparent;
                font-size: {int(13 * self.scale)}px;
                padding: 0 {int(10 * self.scale)}px;
            }}
            QPushButton:checked {{
                background: #f59e0b;
                color: white;
            }}
            QPushButton:hover {{ background: rgba(245,158,11,0.1); }}
        """)
        layout.addSpacing(int(8 * self.scale))
        layout.addWidget(self.skip_warning)
        layout.addSpacing(int(8 * self.scale))

        # Clickable image on the right
        self.run_btn = QLabel()
        pix = QPixmap(resource_path("assets/run_button.png"))
        pix = pix.scaledToHeight(int(50 * self.scale), Qt.TransformationMode.SmoothTransformation)
        self.run_btn.setPixmap(pix)
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_btn.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.run_btn.mousePressEvent = lambda e: self._run_gen()
        layout.addWidget(self.run_btn)

        return bar

    def _build_status_bar(self) -> QWidget:
        self.status_label = QLabel("Ready.")
        self.status_label.setStyleSheet(f"""
            QLabel {{
                background: #f3f4f6;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
                padding: {int(6 * self.scale)}px {int(10 * self.scale)}px;
                font-size: {int(12 * self.scale)}px;
                color: #6b7280;
            }}
        """)
        self.status_label.setFixedHeight(int(36 * self.scale))
        return self.status_label

    def _set_status(self, msg: str, color: str = "#6b7280"):
        self.status_label.setText(msg)
        self.status_label.setStyleSheet(f"""
            QLabel {{
                background: #f3f4f6;
                border: 1px solid #e5e7eb;
                border-radius: 6px;
                padding: {int(6 * self.scale)}px {int(10 * self.scale)}px;
                font-size: {int(12 * self.scale)}px;
                color: {color};
            }}
        """)

    def _run_gen(self):
        song_offset = self.slice_start.value()
        end_time    = self.slice_end.value()
        duration    = end_time - song_offset

        if duration <= 0:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Invalid Range", "End time must be greater than start time.")
            return

        music_path = self.file_label.text().strip()
        try:
            ng_id = int(self.ng_id_input.text().strip())
        except ValueError:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Invalid ID", "Newgrounds ID must be a number.")
            return

        gamemode_changes = []
        speed_changes = []
        for r in range(self.table.rowCount()):
            gm_widget    = self.table.cellWidget(r, 0)
            speed_widget = self.table.cellWidget(r, 1)
            time_widget  = self.table.cellWidget(r, 2)
            if gm_widget and speed_widget and time_widget:
                time = time_widget.value()
                gamemode_changes.append((time, gm_widget.currentText()))
                speed_changes.append((time, speed_widget.currentText()))

        if self.skip_warning.isChecked():
            from PyQt6.QtWidgets import QMessageBox
            reply = QMessageBox.warning(
                self,
                "Close Geometry Dash",
                "Please make sure Geometry Dash is closed before continuing.\n\nProceed?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self.run_btn.setCursor(Qt.CursorShape.ForbiddenCursor)
        self.run_btn.mousePressEvent = lambda e: None

        self._worker = GenWorker(music_path, ng_id, gamemode_changes, speed_changes,
                                song_offset=song_offset, duration=duration)
        self._worker.progress.connect(lambda msg: self._set_status(msg, "#7c3aed"))
        self._worker.finished.connect(self._on_done)
        self._worker.error.connect(self._on_error)
        self._worker.start()
        self._set_status("Starting...", "#7c3aed")

    def _on_done(self, msg: str):
        self._set_status("Done!", "#16a34a")
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_btn.mousePressEvent = lambda e: self._run_gen()
        QTimer.singleShot(3000, lambda: self._set_status("Ready."))  # ← 3 seconds

    def _on_error(self, msg: str):
        self._set_status(f"Error: {msg}", "#dc2626")
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)  # ← already here, good
        self.run_btn.mousePressEvent = lambda e: self._run_gen()   # ← already here, good
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.critical(self, "Error", msg)

def get_audio_duration(path: str) -> float:
    try:
        return librosa.get_duration(path=path)
    except Exception:
        pass
    return 0.0

if __name__ == "__main__":
    print("Base path:", resource_path())
    print("Assets exist:", os.path.exists(resource_path("assets")))

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet("QLabel { padding-top: 4px; }")

    screen = app.primaryScreen()
    SCALE = screen.logicalDotsPerInch() / 96.0
    base_size = int(24 * SCALE)

    assets_dir = resource_path("assets")

    def load_font(filename: str) -> str:
        path = os.path.join(assets_dir, filename)
        fid = QFontDatabase.addApplicationFont(path)
        if fid == -1:
            print(f"Warning: failed to load font '{filename}'")
            return "Arial"
        return QFontDatabase.applicationFontFamilies(fid)[0]

    text_gd = load_font("Pusab.otf")
    logo_gd = load_font("Oxygene1.ttf")

    app.setFont(QFont(text_gd, base_size))  # ← only once, using scaled base_size

    window = MainWindow(text_font=text_gd, logo_font=logo_gd, scale=SCALE)
    window.show()
    sys.exit(app.exec())