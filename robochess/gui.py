"""Postazione desktop italiana. All'avvio vengono creati solo dispositivi simulati."""
from __future__ import annotations

from collections.abc import Callable
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import datetime
import json
from math import ceil, degrees, radians
from pathlib import Path
import random
import shutil
import sys
from threading import Event
from time import monotonic

import chess
from PySide6.QtCore import QEvent, QLibraryInfo, Qt, QTimer, QTranslator, QUrl
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices, QFont, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
    QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton, QScrollArea,
    QSlider, QSpinBox, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem, QTextBrowser,
    QVBoxLayout, QWidget,
)

from .desktop_state import ChessClock, archived_color
from .design import (
    DEFAULT_THEME, EDITION, LOGO, SHORT_EDITION, THEMES, VERSION, Disclosure, Sidebar, icon, make_scrollable, qt_palette, scroll_area, stylesheet,
)
from .analysis_qt import AnalysisController
from .archive_qt import ArchiveController
from .autonomy import AutonomousGame, Phase, RecognitionMode
from .coach_qt import CoachPanel
from .difficulty import EXPERIMENTAL, DifficultyError, EngineCaps, Strength, search_settings
from .engine import (BUNDLED_STOCKFISH, EngineError, SearchCancellation, best_move, engine_capabilities,
                     locate_engine, probe_engine)
from .game_modes import DIGITAL, MODE_STATUS, MODE_TITLES, PHYSICAL, ROBOT, WHITE, GameConfig, human_color
from .new_game_qt import DifficultySelector, NewGameDialog, strength_from
from .fair_play import FAIR_PLAY_MESSAGE, fair_play
from .game import Game, write_json
from .geometry import Point
from .guided_calibration import TITLE as GUIDED_TITLE, GuidedCalibration
from .hardware_panel import HardwarePanel, show_report
from .motion import MotionProfile
from .online_controller import OnlineController
from .online_credentials import system_credentials
from .online_http import OnlineHTTP
from .online_providers import CHESS_COM_ORIGIN, LICHESS_ORIGIN, ChessComAPI, LichessAPI
from .online_qt import OnlinePanel, PlayerClock
from .optics import OpticalReading, OpticalStability, StabilitySettings, guard_neural_changes
from .inventory import InventoryError, PhysicalInventory, PieceState, PromotionUnavailable, alternatives
from .physical_game import PIECE_NAMES, PhysicalGame, PhysicalPhase
from .session import Session, resolve_move
from .robotics.hybrid import CONFIGURATIONS, HYBRID, LATERAL, PRINTED, configuration_id, nominal_profile
from .robotics.hybrid_controls import DEFAULT_DISPLAY, edited_profile
from .robotics.lateral import lateral_profile
from .robotics.overhead import camera_candidates, profile as overhead_profile
from .robotics.web import RobotWebView
from .robot_diagnostics import TITLE as DIAGNOSTICS_TITLE, RobotDiagnostics
from .robot_preview import (
    CLASSIC, EXPANDED, ROBOT, VIEW_HINTS, VIEW_MODES, CompactSplitter, MotionRecorder, ReplayScene,
    RobotPreviewPanel,
)
from .teach import TITLE as TEACH_TITLE, TeachController
from .board_render import VIEW_2D, GraphicsSettings
from .graphics_qt import GraphicsPanel, ViewToggle
from .views import BOARD_THEMES, BoardView
from .viewport import BenchViewport
from .vision import AmbiguousMove, CameraOptions, colors
from .virtual_camera import VirtualCameraSettings
from .vision_panel import CLASSIC_MODEL, DEFAULT_MODEL, Preview, VisionPanel, vision_action_icon
from .voice_qt import VoicePanel


STYLE = stylesheet(DEFAULT_THEME)
# Arrangements of the local game page; sizes are remembered for each one.
EXPANDED_RAIL = "expanded_rail"
PLAY_LAYOUTS = (CLASSIC, ROBOT, EXPANDED, EXPANDED_RAIL)
EXPANDED_BOARD_WIDTH = 260
PROMOTIONS = {"Donna": chess.QUEEN, "Torre": chess.ROOK, "Alfiere": chess.BISHOP, "Cavallo": chess.KNIGHT}


def button(label: str, callback: Callable[[], None], name: str = "") -> QPushButton:
    widget = QPushButton(label)
    widget.setObjectName(name)
    widget.clicked.connect(lambda checked=False: callback())
    return widget


def number(value: float = 0, low: float = -3000, high: float = 3000) -> QDoubleSpinBox:
    field = QDoubleSpinBox()
    field.setRange(low, high)
    field.setDecimals(2)
    field.setValue(value)
    return field


def startup_digital(preferences: Path | None) -> bool:
    """Scena iniziale: una nuova installazione parte senza robot; altrimenti vale l'ultima modalità scelta.
    Senza file di preferenze esplicito (prove, strumenti) resta la scena simulata storica."""
    if preferences is None:
        return False
    try:
        value = json.loads(Path(preferences).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return True
    except (OSError, ValueError):
        return False
    if not isinstance(value, dict):
        return False
    config, _ = GameConfig.from_preferences(value)
    return config.mode != ROBOT


class MainWindow(QMainWindow):
    def __init__(self, session: Session | None = None, preferences: Path | None = None, *,
                 verify_engine: bool = True, online_api=None, chess_com_api=None,
                 startup_from_preferences: bool = False) -> None:
        super().__init__()
        # All'avvio dell'applicazione la scena iniziale segue l'ultima modalità (nuova installazione: senza robot).
        self.session = session or Session(digital=startup_from_preferences and startup_digital(preferences))
        self.robot_diagnostics = RobotDiagnostics(lambda: self.bind_teach().arm_pose)
        self.teach = TeachController((preferences.parent if preferences else Path(".local")) / "teach",
                                     emulated_feedback=lambda: self.robot_diagnostics.read(emulated_only=True))
        self.teach_dialog = None
        self.diagnostics_dialog = None
        self.guided = GuidedCalibration((preferences.parent if preferences else Path(".local")) / "calibration",
                                        self.teach, self.connect_guided_emulator)
        self.guided_dialog = None
        self.robot_profiles = {"DESKTOP": MotionProfile(), LATERAL: lateral_profile(),
                               PRINTED: overhead_profile(), HYBRID: nominal_profile()}
        self.robot_profiles[self.session.profile.configuration] = self.session.profile
        self.hybrid_display = DEFAULT_DISPLAY
        self.robot_web = None
        self.calibrating_robot = False
        self.autonomy: AutonomousGame | None = None
        self.physical: PhysicalGame | None = None
        self.coach_observation: tuple[PhysicalGame, OpticalReading] | None = None
        self.physical_message = ""
        self.visual_batch: Future | None = None
        self.visual_frames = deque()
        self.visual_inventory = None
        self.visual_budget = 0
        self.visual_next = 0.
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="stockfish")
        self.future: Future[chess.Move] | None = None
        self.preflight: tuple | None = None
        self.engine_cancellation: SearchCancellation | None = None
        self.engine_probe: tuple[str,Future,SearchCancellation] | None = None
        self.verify_engine = verify_engine
        self.clock = ChessClock.from_settings(self.session.game.settings)
        self.preferences = preferences
        self.graphics = GraphicsSettings()
        self.events = deque(maxlen=250)
        self.engine_state = "Eseguibile da verificare"
        self.engine_caps = EngineCaps()
        self.engine_name = "Stockfish"
        self.engine_path = locate_engine()
        self.history_key = None
        self.nav_compact = False
        self.focus_mode = False
        # Local game view: the preview reads the shared session and never plans on its own.
        self.play_view = ROBOT
        self.last_robot_view = ROBOT
        self.applied_play_view = None
        self.play_sizes: dict[str, list[int]] = {}
        self.play_side_sizes: dict[str, list[int]] = {}
        self.recorder = MotionRecorder()
        self.replay: ReplayScene | None = None
        self.replay_paused = False
        self.setWindowTitle(f"RoboChess AI {VERSION} · {EDITION}")
        self.setWindowIcon(QIcon(str(LOGO)))
        # Replacing the window style sheet on a theme change drops the font inherited from the window:
        # the widgets fall back to the application font, which therefore has to be the same.
        QApplication.setFont(QFont("Segoe UI", 10))
        self.setFont(QFont("Segoe UI", 10))
        # 440 px: board (208 px) plus the two clocks fit in Partita without overlapping.
        self.setMinimumSize(744, 440)
        self.resize(1240, 760)
        root = QWidget()
        root.setObjectName("workspace")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        topbar = QWidget()
        topbar.setObjectName("topbar")
        top = QHBoxLayout(topbar)
        top.setContentsMargins(12, 7, 12, 7)
        self.menu_button = button("", self.toggle_sidebar)
        top.addWidget(self.menu_button)
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(32, 32))
        top.addWidget(logo)
        brand = QLabel("RoboChess AI")
        brand.setObjectName("brand")
        identity = QVBoxLayout()
        identity.setSpacing(0)
        identity.addWidget(brand)
        subtitle = QLabel(f"{VERSION} · {SHORT_EDITION}")
        subtitle.setToolTip(f"RoboChess AI {VERSION} · {EDITION}")
        subtitle.setObjectName("version")
        identity.addWidget(subtitle)
        top.addLayout(identity)
        top.addStretch()
        self.mode_label = QLabel()
        self.mode_label.setObjectName("mode")
        top.addWidget(self.mode_label)
        self.focus_button = button("", self.toggle_focus_mode)
        self.focus_button.setAccessibleName("Modalità Concentrazione")
        self.focus_button.setToolTip("Modalità Concentrazione (F11)")
        top.addWidget(self.focus_button)
        self.settings_button = button("", lambda: self.tabs.setCurrentWidget(self.controls))
        self.settings_button.setAccessibleName("Impostazioni")
        self.settings_button.setToolTip("Apri impostazioni")
        top.addWidget(self.settings_button)
        stop = button("Arresta robot", self.emergency_stop, "stop")
        stop.setToolTip("Arresto software del robot e della simulazione (Esc)")
        top.addWidget(stop)
        layout.addWidget(topbar)

        workspace = QHBoxLayout()
        workspace.setContentsMargins(0, 0, 0, 0)
        workspace.setSpacing(0)
        layout.addLayout(workspace, 1)
        self.sidebar = Sidebar()
        workspace.addWidget(self.sidebar)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("pages")
        self.tabs.tabBar().hide()
        # The sidebar replaces the hidden tab bar; otherwise Tab stops on the page container.
        self.tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabs.tabBar().setFocusPolicy(Qt.FocusPolicy.NoFocus)
        workspace.addWidget(self.tabs, 1)
        self.dashboard = self.make_dashboard()
        self.tabs.addTab(self.dashboard, "Dashboard")
        play = QWidget()
        self.play_page = play
        layout_play = QVBoxLayout(play)
        play_header = QHBoxLayout()
        local_title = QLabel("Partita locale")
        local_title.setObjectName("heading")
        play_header.addWidget(local_title)
        play_header.addStretch()
        # 2D o 3D: cambia solo la visualizzazione della scacchiera (preferenza comune a tutte le scacchiere).
        self.board_view_toggle = ViewToggle()
        self.board_view_toggle.changed.connect(lambda mode: self.action(lambda: self.set_board_view(mode)))
        play_header.addWidget(self.board_view_toggle)
        self.play_view_selector = QComboBox()
        self.play_view_selector.setAccessibleName("Vista della partita")
        self.play_view_selector.setToolTip("Affianca o nasconde l’anteprima 3D del banco robotico. "
                                           "Il cambio di vista non modifica la partita.")
        for index, (key, label) in enumerate(VIEW_MODES):
            self.play_view_selector.addItem(label, key)
            self.play_view_selector.setItemData(index, VIEW_HINTS[key], Qt.ItemDataRole.ToolTipRole)
        self.play_view_selector.currentIndexChanged.connect(
            lambda index: self.action(lambda: self.set_play_view(self.play_view_selector.itemData(index))))
        play_header.addWidget(self.play_view_selector)
        self.new_game_button = button("Nuova partita", lambda: self.action(self.open_new_game), "primary")
        self.new_game_button.setToolTip("Scegli senza robot o con robot, livello dell’avversario con Elo, colore, "
                                        "tempo e Allenatore, poi inizia la partita.")
        self.new_game_dialog = None
        play_header.addWidget(self.new_game_button)
        play_header.addWidget(button("Apri…", lambda: self.action(self.open_game)))
        play_header.addWidget(button("Salva…", lambda: self.action(self.save_game)))
        play_header.addWidget(button("Ruota", self.rotate_local_board))
        layout_play.addLayout(play_header)
        play_split = QSplitter()
        play_split.setChildrenCollapsible(False)
        self.play_split = play_split
        layout_play.addWidget(play_split)
        self.board = BoardView(self.session)
        self.board.allow_drag = True
        self.board.clicked.connect(lambda square: self.action(lambda: self.select(square)))
        self.board.dragged.connect(self.drag_local)
        self.board.view_fallback.connect(self.board_view_unavailable)
        table = QWidget()
        table_layout = QVBoxLayout(table)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(4)
        self.local_players = (PlayerClock(), PlayerClock())
        table_layout.addWidget(self.local_players[0])
        table_layout.addWidget(self.board, 1)
        table_layout.addWidget(self.local_players[1])
        play_split.addWidget(table)
        # In «Robot 3D esteso» the bench takes its own full-height column between board and rail.
        self.play_stage = QWidget()
        stage_layout = QVBoxLayout(self.play_stage)
        stage_layout.setContentsMargins(0, 0, 0, 0)
        play_split.addWidget(self.play_stage)
        self.play_stage.hide()
        play_controls = QWidget()
        play_rail = scroll_area(play_controls)
        play_rail.setMinimumWidth(284)
        self.play_rail = play_rail
        play_split.addWidget(play_rail)
        play_split.setStretchFactor(0, 4)
        play_split.setStretchFactor(1, 4)
        play_split.setStretchFactor(2, 2)
        play_split.setSizes([720, 0, 340])
        play_split.splitterMoved.connect(lambda *_: self.remember_play_split())
        play_split.installEventFilter(self)
        side = QVBoxLayout()
        play_controls.setLayout(side)
        self.turn = QLabel()
        self.turn.setObjectName("heading")
        self.level_button = button("Livello…", lambda: self.action(self.change_difficulty))
        self.level_button.setToolTip("Il livello si sceglie di norma in «Nuova partita». Cambiarlo durante la "
                                     "partita la registra come «difficoltà variabile».")
        turn_row = QHBoxLayout()
        turn_row.addWidget(self.turn, 1)
        turn_row.addWidget(self.level_button)
        side.addLayout(turn_row)
        self.local_difficulty = QLabel()
        self.local_difficulty.setObjectName("muted")
        self.local_difficulty.setWordWrap(True)
        self.local_difficulty.setAccessibleName("Avversario e modalità della partita")
        self.scene_toggle = QCheckBox("Mostra anteprima del banco")
        self.scene_toggle.toggled.connect(lambda shown: self.action(lambda: self.toggle_play_scene(shown)))
        level_row = QHBoxLayout()
        level_row.addWidget(self.local_difficulty, 1)
        level_row.addWidget(self.scene_toggle)
        side.addLayout(level_row)
        self.prompt = QLabel()
        self.prompt.setWordWrap(True)
        self.prompt.setObjectName("muted")
        side.addWidget(self.prompt)
        self.captured_text = QLabel()
        self.captured_text.setWordWrap(True)
        side.addWidget(self.captured_text)
        self.bench = BenchViewport(self.session)
        self.bench.setMinimumSize(240,160)
        self.bench.setAccessibleName("Anteprima 3D del banco robotico nella partita")
        self.play_scene = QSplitter()
        self.play_scene.setChildrenCollapsible(False)
        self.play_scene.addWidget(self.bench)
        self.play_camera = Preview()
        self.play_camera.setMinimumSize(120,105)
        self.play_camera.hide()
        self.play_scene.addWidget(self.play_camera)
        self.preview_configuration = self.make_robot_configuration_selector()
        self.preview_configuration.setAccessibleName("Configurazione robotica dell’anteprima")
        self.robot_preview = RobotPreviewPanel(
            self.play_scene, self.bench, self.preview_configuration,
            expand=lambda: self.action(self.toggle_preview_expanded),
            open_simulator=lambda: self.tabs.setCurrentWidget(self.robot_page),
            pause=lambda: self.action(self.toggle_preview_pause),
            stop=self.stop_preview, replay=lambda: self.action(self.start_replay),
            recover=lambda: self.action(self.recover))
        self.coords = self.robot_preview.detail
        self.optical_status = QLabel()
        self.optical_status.setWordWrap(True)
        self.optical_status.hide()
        side.addWidget(self.optical_status)
        self.log = QTableWidget(0, 3)
        self.log.setHorizontalHeaderLabels(["Mossa", "Bianco", "Nero"])
        self.log.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.log.verticalHeader().hide()
        self.log.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.log.setShowGrid(False)
        self.log.setMinimumHeight(76)
        self.log.setAccessibleName("Cronologia delle mosse")
        # The rail scrolls only below the minimum of the 3D scene and of the move list.
        self.play_side = CompactSplitter(Qt.Orientation.Vertical)
        self.play_side.setChildrenCollapsible(False)
        self.play_side.addWidget(self.robot_preview)
        self.play_side.addWidget(self.log)
        self.play_side.setStretchFactor(0, 3)
        self.play_side.setStretchFactor(1, 2)
        self.play_side.splitterMoved.connect(lambda *_: self.remember_play_split())
        side.addWidget(self.play_side, 1)
        row = QHBoxLayout()
        self.uci = QLineEdit()
        self.uci.setPlaceholderText("Mossa, es. e2e4")
        self.uci.returnPressed.connect(lambda: self.action(self.submit_text))
        row.addWidget(self.uci)
        row.addWidget(button("Gioca", lambda: self.action(self.submit_text)))
        side.addLayout(row)
        local_actions = QPushButton("Azioni partita")
        local_menu = QMenu(local_actions)
        local_menu.addAction("Esporta PGN…", lambda: self.action(self.export_pgn))
        local_menu.addAction("Reclama patta", lambda: self.action(self.claim))
        self.coach_action = local_menu.addAction("Allenatore", self.open_coach)
        local_actions.setMenu(local_menu)
        self.reply_button = button("Risposta di Stockfish", lambda: self.action(self.request_reply), "primary")
        commands = QHBoxLayout()
        commands.addWidget(local_actions, 1)
        commands.addWidget(self.reply_button, 1)
        side.addLayout(commands)
        self.digital_continue = button("Continua senza robot",lambda:self.action(self.continue_digital))
        self.digital_continue.setToolTip("Prosegue la partita sulla sola scacchiera digitale, con le mosse "
                                         "confermate, la cronologia e i cronometri. Nessuna mossa simulata incompleta "
                                         "viene trasferita.")
        side.addWidget(self.digital_continue)
        self.view_save_timer = QTimer(self)
        self.view_save_timer.setSingleShot(True)
        self.view_save_timer.timeout.connect(lambda: self.action(lambda: self.save_preferences(quiet=True)))
        self.tabs.addTab(play, "Partita")
        self.robot_page = self.make_robot()
        self.tabs.addTab(self.robot_page, "Simulatore 3D")
        self.optics = VisionPanel(self.use_observation, self.notify, self.vision_reference)
        self.physical_board = BoardView(self.session)
        self.physical_board.setAccessibleName("Posizione confermata della partita fisica")
        self.physical_board.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.optics.board_views.insertTab(0, self.physical_board, "Posizione confermata")
        self.optics.board_views.setTabVisible(0, False)
        self.optics.profile_pointer = (preferences.parent if preferences else Path(".local"))/"last-optics.json"
        self.optics.on_physical = self.observe_physical
        self.optics.refine_physical = self.refine_physical_reading
        self.optics.physical_alignment_reference = self.physical_alignment_reference
        self.optics.physical_neural_reference = self.physical_neural_reference
        self.optics.can_follow_start = self.can_follow_start
        self.optics.on_starting_position = self.follow_starting_position
        self.optics.on_assisted_state = self.physical_sync_controls
        self.optics.on_model_changed = self.recheck_optical_model
        self.physical_start = button("Gioca", lambda: self.action(self.configure_physical_game), "visionPlay")
        self.physical_start.setIcon(vision_action_icon(camera=False))
        self.optics.live_controls.addWidget(self.physical_start, 0, 2, 1, 2)
        self.physical_confirm = self.optics.live_action("Conferma mossa",lambda:self.action(self.confirm_physical),1,0)
        self.physical_sync = self.optics.live_action("Risincronizza",lambda:self.action(self.resync_physical),2,1)
        self.physical_pause = self.optics.live_action("Pausa",lambda:self.action(self.pause_physical),1,2)
        self.physical_stop = self.optics.live_action("Arresta partita",lambda:self.action(self.stop_physical),1,3)
        self.physical_digital = self.optics.live_action("Continua in digitale",lambda:self.action(self.continue_digital),2,2)
        virtual = QWidget()
        virtual.setLayout(self.optics.virtual_controls)
        self.robot_controls.insertWidget(self.robot_controls.count() - 1, Disclosure("Ciclo con visione virtuale", virtual))
        self.optical_toggle = button("Avvia ciclo virtuale",lambda:self.action(self.toggle_autonomy),"primary")
        self.optics.virtual_controls.addWidget(self.optical_toggle)
        self.optical_confirm = button("Conferma proposta",lambda:self.action(self.confirm_optical))
        self.optical_inventory = button("Verifica inventario",lambda:self.action(self.verify_optical_inventory))
        self.optics.virtual_controls.addWidget(self.optical_confirm)
        self.optics.virtual_controls.addWidget(self.optical_inventory)
        self.optics.virtual_controls.addWidget(button("Pausa / riprendi",lambda:self.action(self.toggle_pause)))
        self.tabs.addTab(self.optics, "Visione AI")
        self.calibration_page = self.make_calibration()
        self.tabs.addTab(self.calibration_page, "Calibrazione")
        self.hardware = HardwarePanel(self.session.profile,self.apply_profile,self.preview_path,
                                      lambda:self.session.sim.inventory if self.session.robotics_ready else {})
        self.tabs.addTab(self.hardware, "Hardware")
        configuration_row = QHBoxLayout()
        configuration_row.addWidget(QLabel("Configurazione robotica"))
        self.robot_configuration = self.make_robot_configuration_selector()
        configuration_row.addWidget(self.robot_configuration, 1)
        configuration_row.addWidget(button("Vista web locale", lambda: self.action(self.open_robot_web)))
        configuration_row.addWidget(button("Confronto configurazioni robotiche",
                                           lambda: self.action(self.show_robot_comparison)))
        self.hardware.layout().insertLayout(0, configuration_row)
        self.printed_button = button("Overhead — Struttura 100% stampata in 3D",
                                     lambda: self.action(self.show_printed_frame))
        self.hardware.layout().insertWidget(1,self.printed_button)
        self.printed_button.setVisible(self.session.profile.configuration == PRINTED)
        self.hybrid_button = button("Overhead Hybrid — Configurazione e documenti",
                                    lambda: self.action(self.show_hybrid_frame))
        self.hardware.layout().insertWidget(2, self.hybrid_button)
        teach_button = QPushButton(TEACH_TITLE)
        teach_button.clicked.connect(self.open_teach)
        self.hardware.layout().insertWidget(3, teach_button)
        diagnostics_button = QPushButton(DIAGNOSTICS_TITLE)
        diagnostics_button.clicked.connect(self.open_robot_diagnostics)
        self.hardware.layout().insertWidget(4, diagnostics_button)
        guided_button = QPushButton(GUIDED_TITLE)
        guided_button.clicked.connect(self.open_guided_calibration)
        self.hardware.layout().insertWidget(5, guided_button)
        self.hybrid_button.setVisible(self.session.profile.configuration == HYBRID)
        self.hardware.preset.setEnabled(self.session.profile.configuration == "DESKTOP")
        self.inventory_page = self.make_inventory()
        self.tabs.addTab(self.inventory_page,"Inventario")
        self.diagnostics = self.make_diagnostics()
        self.tabs.addTab(self.diagnostics, "Diagnostica")
        self.controls = self.settings()
        self.tabs.addTab(self.controls, "Impostazioni")
        self.coach = CoachPanel(self)
        self.tabs.insertTab(2, self.coach, "Allenatore")
        self.voice_panel = VoicePanel(self)
        self.tabs.insertTab(3, self.voice_panel, "Voce")
        self.coach.result_ready.connect(self.voice_panel.coach_result)
        self.coach.analysis_error.connect(self.voice_panel.coach_error)
        self.coach.context_changed.connect(self.voice_panel.discard_coach_audio)
        lichess = online_api or LichessAPI(OnlineHTTP(LICHESS_ORIGIN, self))
        public = chess_com_api or ChessComAPI(OnlineHTTP(CHESS_COM_ORIGIN, self))
        safety_path = preferences.parent / "online-recovery.json" if preferences else None
        online = OnlineController(lichess, safety_path, system_credentials(), self)
        self.online = OnlinePanel(self, online, public)
        self.tabs.insertTab(self.tabs.indexOf(play) + 1, self.online, "Online")
        # Archivio: le importazioni usano gli stessi client (una richiesta alla volta per host).
        self.archive_apis = (lichess, public)
        self.archive = ArchiveController(self, preferences.parent if preferences else None)
        for page, title in zip(self.archive.pages, ("Le mie partite", "Statistiche", "Profili", "Importa")):
            self.tabs.addTab(page, title)
        self.dashboard_archive.addWidget(self.archive.dashboard_panel)
        self.coach.result_ready.connect(self.archive.coach_result)
        online.game_concluded.connect(self.archive.record_online)
        self.archive_timer = QTimer(self)
        self.archive_timer.setInterval(1000)
        self.archive_timer.timeout.connect(self.archive.flush_local)
        self.archive_timer.start()
        # Analisi completa (0.4.9): pagina propria, un processo Stockfish dedicato, stessi servizi dell'archivio.
        self.analysis = AnalysisController(self, self.archive)
        self.tabs.addTab(self.analysis.page, "Analisi partita")
        self.archive.saved_hooks.append(self.analysis.auto_enqueue)
        analysis_settings = self.controls.findChild(QTabWidget)
        if analysis_settings is not None:
            analysis_settings.addTab(scroll_area(self.analysis.settings_group()), "Analisi partite")
        for technical in (self.hardware, self.calibration_page, self.diagnostics,
                          self.voice_panel, self.coach, self.optics):
            make_scrollable(technical)
        self.setup_navigation()
        self.change_style(self.appearance.currentIndex())
        self.change_board_appearance()
        for board in self.all_boards():
            board.apply_graphics(self.graphics)
        online.safety_changed.connect(self.online_safety)
        online.announcement.connect(self.online.announce_server)
        online.changed.connect(self.update_dashboard_if_visible)
        self.tabs.currentChanged.connect(self.page_changed)
        self.statusBar().setSizeGripEnabled(False)
        self.notify("Simulatore pronto.")
        shortcut = QAction("Arresto software", self)
        shortcut.setShortcut(QKeySequence("Escape"))
        shortcut.triggered.connect(self.emergency_stop)
        self.addAction(shortcut)
        concentration = QAction("Modalità Concentrazione", self)
        concentration.setShortcut(QKeySequence("F11"))
        concentration.triggered.connect(self.toggle_focus_mode)
        self.addAction(concentration)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.on_tick)
        self.timer.start(25)
        # Senza una modalità salvata, la prossima partita propone quella della scena mostrata.
        self.next_mode.setCurrentIndex(self.next_mode.findData(DIGITAL if self.session.digital else ROBOT))
        self.load_preferences()
        self.assign_opponent(self.session.game)
        self.update_play_scene()
        self.focus_button.setVisible(self.tabs.currentWidget() in (self.play_page, self.online))
        self.connect_vision_preferences()
        self.optics.restore_profile()
        self.probe_timer = QTimer(self)
        self.probe_timer.setSingleShot(True)
        self.probe_timer.timeout.connect(self.check_engine)
        self.engine_field.textChanged.connect(lambda _:self.schedule_probe())
        self.schedule_probe()
        self.coach.sync()
        self.refresh()

    def setup_navigation(self):
        groups = (
            ("Home", (("Dashboard", "home", "Avvio rapido e stato della postazione", self.dashboard, None),)),
            ("Gioca", (
                ("Partita locale", "board", "Gioca contro Stockfish o riprendi una partita", self.play_page, None),
                ("Gioca online", "online", "Apri Lichess o lo storico pubblico Chess.com", self.online, None),
            )),
            ("Archivio", (
                ("Le mie partite", "archive", "Elenco, filtri e riproduzione delle partite archiviate",
                 self.archive.games_page, None),
                ("Statistiche", "stats", "Risultati, aperture e andamento del rating", self.archive.stats_page, None),
                ("Profili giocatori", "profile", "Profili locali e nomi utente collegati",
                 self.archive.profiles_page, None),
                ("Importa partite", "import", "PGN, salvataggi, Lichess, Chess.com e backup dell’archivio",
                 self.archive.import_page, None),
            )),
            ("Impara", (
                ("Allenatore AI", "coach", "Apri l’allenatore per le partite locali", self.coach, None),
                ("Analisi partita", "review", "Analisi completa delle partite archiviate con Stockfish",
                 self.analysis.page, None),
            )),
            ("Robotica", (
                ("Simulatore 3D", "robot", "Controlla il banco robotico virtuale", self.robot_page, None),
                ("Visione AI", "camera", "Apri il riconoscimento e la partita assistita", self.optics, None),
                ("Teach & Playback", "teach", "Apri la registrazione delle pose virtuali", None, self.open_teach),
                ("Calibrazione", "calibration", "Configura le coordinate del banco", self.calibration_page, None),
                ("Inventario", "inventory", "Consulta gli originali e i depositi", self.inventory_page, None),
                ("Hardware", "hardware", "Scegli il montaggio e il profilo", self.hardware, None),
                ("Diagnostica", "diagnostics", "Consulta lo stato e gli eventi", self.diagnostics, None),
            )),
            ("Sistema", (
                ("Assistente vocale", "voice", "Imposta gli annunci e i comandi vocali", self.voice_panel, None),
                ("Impostazioni", "settings", "Modifica le preferenze locali", self.controls, None),
                ("Guida e informazioni", "help", "Apri il manuale e le informazioni", None, self.open_help),
            )),
        )
        for title, entries in groups:
            self.sidebar.group(title)
            for label, symbol, hint, page, action in entries:
                self.sidebar.entry(label, symbol, hint,
                                   action or (lambda checked=False, target=page: self.tabs.setCurrentWidget(target)), page)
        self.sidebar.items.addStretch()
        self.sync_sidebar()

    def sync_sidebar(self):
        automatic = self.width() < 1080
        compact = self.nav_compact or self.focus_mode or automatic
        if self.sidebar.width() != (58 if compact else 192):
            self.sidebar.set_compact(compact)
        message = "Espandi navigazione" if self.nav_compact else "Comprimi navigazione"
        if automatic:
            message = "Navigazione compatta alla larghezza attuale"
        self.menu_button.setAccessibleName(message)
        self.menu_button.setToolTip(message)
        self.menu_button.setEnabled(not self.focus_mode and not automatic)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "sidebar"):
            self.sync_sidebar()

    def eventFilter(self, watched, event):
        # Sidebar, Concentrazione and window size all change the room left to the board.
        if watched is getattr(self, "play_split", None) and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            if event.type() == QEvent.Type.Show:
                # Sizes changed while the page was hidden: fit the rail content now, not one frame later.
                self.play_rail.setWidgetResizable(True)
            QTimer.singleShot(0, self, self.fit_play_split)
        return super().eventFilter(watched, event)

    def toggle_sidebar(self):
        self.nav_compact = not self.nav_compact
        self.sync_sidebar()

    def page_changed(self, _index):
        playing = self.tabs.currentWidget() in (self.play_page, self.online)
        if self.focus_mode and not playing:
            self.toggle_focus_mode()
        self.focus_button.setVisible(playing)
        self.statusBar().setVisible(not self.focus_mode and self.tabs.currentWidget() is not self.online)
        self.refresh()
        if hasattr(self, "archive"):
            self.archive.page_shown(self.tabs.currentWidget())

    def toggle_focus_mode(self):
        if not self.focus_mode and self.tabs.currentWidget() not in (self.play_page, self.online):
            return
        self.focus_mode = not self.focus_mode
        state = "Esci da Concentrazione (F11)" if self.focus_mode else "Modalità Concentrazione (F11)"
        self.focus_button.setToolTip(state)
        self.focus_button.setAccessibleName(state)
        self.statusBar().setVisible(not self.focus_mode and self.tabs.currentWidget() is not self.online)
        self.sync_sidebar()
        self.update_play_scene()
        self.online.set_concentration(self.focus_mode)

    def open_review(self):
        """Analisi partita: pagina dell'analisi completa; la revisione dell'Allenatore resta nel suo pannello."""
        if fair_play.active:
            self.open_coach()
            return
        self.tabs.setCurrentWidget(self.analysis.page)

    def rotate_local_board(self):
        self.board.orientation = not self.board.white_at_bottom()
        self.refresh()

    def drag_local(self, origin, target):
        if self.board.selected == origin:
            self.action(lambda: self.select(target))

    def effective_play_view(self) -> str:
        """Le partite digitali e la scacchiera fisica non hanno un banco simulato da mostrare."""
        return CLASSIC if self.session.digital else self.play_view

    def set_play_view(self, mode: str) -> None:
        if mode not in dict(VIEW_MODES):
            raise ValueError("Vista della partita sconosciuta.")
        if mode != CLASSIC and self.session.digital:
            self.update_play_scene()
            raise ValueError("L’anteprima del banco è disponibile nelle partite simulate. "
                             "Avvia una nuova partita «Con robot» da «Nuova partita».")
        if mode == self.play_view:
            self.update_play_scene()
            return
        self.play_view = mode
        if mode != CLASSIC:
            self.last_robot_view = mode
        self.update_play_scene()
        self.schedule_view_save()

    def apply_auto_preview(self) -> None:
        """Nelle partite simulate l'anteprima può aprirsi da sola; nelle digitali resta spenta."""
        if self.auto_preview.isChecked() and not self.session.digital and self.play_view == CLASSIC:
            self.play_view = self.last_robot_view
            self.update_play_scene()

    def view_preferences(self) -> dict:
        return {"mode": self.play_view, "last_robot": self.last_robot_view, "auto": self.auto_preview.isChecked(),
                "sizes": self.play_sizes, "side_sizes": self.play_side_sizes}

    def restore_graphics(self, value) -> None:
        """Preferenze grafiche salvate; valori mancanti o non validi restano ai predefiniti (2D)."""
        self.graphics_panel.restore(GraphicsSettings.from_preferences(value))
        self.graphics = self.graphics_panel.settings()
        self.board_view_toggle.set_mode(self.graphics.view)
        for board in self.all_boards():
            board.apply_graphics(self.graphics)

    def restore_view_preferences(self, value) -> None:
        """Preferenze grafiche: un valore non valido torna al predefinito senza bloccare l'avvio."""
        if not isinstance(value, dict):
            return
        modes = dict(VIEW_MODES)
        if value.get("mode") in modes:
            self.play_view = value["mode"]
        if value.get("last_robot") in (ROBOT, EXPANDED):
            self.last_robot_view = value["last_robot"]
        if type(value.get("auto")) is bool:
            self.auto_preview.setChecked(value["auto"])
        for target, key, length in ((self.play_sizes, "sizes", 3), (self.play_side_sizes, "side_sizes", 2)):
            stored = value.get(key)
            if isinstance(stored, dict):
                target.update({layout: list(sizes) for layout, sizes in stored.items()
                               if layout in PLAY_LAYOUTS and isinstance(sizes, list) and len(sizes) == length
                               and all(type(size) is int and 0 <= size < 20000 for size in sizes)
                               and sum(sizes) > 0})
        self.applied_play_view = None
        self.update_play_scene()

    def toggle_play_scene(self, shown: bool) -> None:
        self.set_play_view(self.last_robot_view if shown else CLASSIC)

    def toggle_preview_expanded(self) -> None:
        self.set_play_view(ROBOT if self.play_view == EXPANDED else EXPANDED)

    def rail_minimum(self, *, with_preview: bool | None = None) -> int:
        """Larghezza sotto la quale la colonna destra taglierebbe i propri controlli."""
        if with_preview is None:
            with_preview = self.robot_preview.parentWidget() is self.play_side and self.robot_preview.isVisible()
        layout = self.play_rail.widget().layout()
        widths = [layout.itemAt(index).minimumSize().width() for index in range(layout.count())
                  if layout.itemAt(index).widget() is not self.play_side]
        widths.append((self.play_side if with_preview else self.log).minimumSizeHint().width())
        margins = layout.contentsMargins()
        content = max(widths) + margins.left() + margins.right()
        return max(284, content + self.play_rail.verticalScrollBar().sizeHint().width() + 2)

    def play_layout(self) -> str:
        """Disposizione effettiva: la vista estesa torna alla sola colonna se la pagina è stretta."""
        mode = self.effective_play_view()
        if mode == EXPANDED:
            handles = 2 * self.play_split.handleWidth()
            needed = (EXPANDED_BOARD_WIDTH + self.robot_preview.minimumSizeHint().width()
                      + self.rail_minimum(with_preview=False) + handles)
            if self.play_split.width() < needed:
                return EXPANDED_RAIL
        return mode

    def arrange_play_view(self) -> None:
        layout = self.play_layout()
        if layout == self.applied_play_view:
            return
        self.applied_play_view = layout
        columns = layout == EXPANDED
        if columns:
            self.play_stage.layout().addWidget(self.robot_preview)
        elif self.robot_preview.parentWidget() is not self.play_side:
            self.play_side.insertWidget(0, self.robot_preview)
        self.play_stage.setVisible(columns)
        self.robot_preview.setVisible(layout != CLASSIC)
        defaults = {CLASSIC: [720, 0, 340], ROBOT: [56, 0, 44], EXPANDED: [30, 44, 26], EXPANDED_RAIL: [36, 0, 64]}
        self.play_split.setSizes(self.play_sizes.get(layout) or defaults[layout])
        if layout in (ROBOT, EXPANDED_RAIL):
            self.play_side.setSizes(self.play_side_sizes.get(layout) or ([62, 38] if layout == ROBOT else [80, 20]))
        QTimer.singleShot(0, self, self.fit_play_split)

    def remember_play_split(self) -> None:
        """Solo il trascinamento dei divisori registra dimensioni scelte dall'utente."""
        layout = self.applied_play_view
        if layout is None or not self.play_split.isVisible():
            return
        self.play_sizes[layout] = self.play_split.sizes()
        if layout in (ROBOT, EXPANDED_RAIL):
            self.play_side_sizes[layout] = self.play_side.sizes()
        self.schedule_view_save()

    def fit_play_split(self) -> None:
        """Senza dimensioni scelte dall'utente, la colonna della scacchiera è larga quanto il suo lato."""
        if not self.play_split.isVisible():
            return
        # The rail never gets narrower than its own controls, whatever the splitter position.
        self.play_rail.setMinimumWidth(self.rail_minimum())
        self.arrange_play_view()
        layout = self.applied_play_view
        sizes = self.play_split.sizes()
        total = sum(sizes)
        if layout in self.play_sizes:
            # Sizes chosen by the user keep their proportions at any window size.
            stored = self.play_sizes[layout]
            target = [round(size * total / sum(stored)) for size in stored]
            target[-1] += total - sum(target)
            if any(abs(size - wanted) > 2 for size, wanted in zip(sizes, target)):
                self.play_split.setSizes(target)
            return
        if layout == CLASSIC:
            return
        rail_minimum = self.play_rail.minimumWidth()
        if layout == EXPANDED:
            rail = max(rail_minimum, round(total * .26))
            preview = self.robot_preview.minimumSizeHint().width()
            table = max(EXPANDED_BOARD_WIDTH, min(round(total * .30), total - rail - preview))
            target = [table, total - table - rail, rail]
        else:
            rail = max(rail_minimum, 340)
            table = self.board.height() + 12 if layout == ROBOT else round(total * .36)
            table = max(min(table, total - rail), min(300, total - rail))
            target = [table, 0, total - table]
        if any(abs(size - wanted) > 2 for size, wanted in zip(sizes, target)):
            self.play_split.setSizes(target)

    def schedule_view_save(self) -> None:
        if self.preferences is not None:
            self.view_save_timer.start(500)

    def update_play_scene(self):
        available = not self.session.digital
        mode = self.effective_play_view()
        shown = mode != CLASSIC
        if self.scene_toggle.isChecked() != shown:
            previous = self.scene_toggle.blockSignals(True)
            self.scene_toggle.setChecked(shown)
            self.scene_toggle.blockSignals(previous)
        self.scene_toggle.setEnabled(available)
        self.scene_toggle.setVisible(not self.focus_mode)
        self.scene_toggle.setToolTip(
            "Mostra o nasconde la simulazione 3D del braccio accanto alla cronologia." if available else
            "Disponibile nelle partite simulate: scegli «Con robot» in «Nuova partita».")
        selector = self.play_view_selector
        previous = selector.blockSignals(True)
        selector.setCurrentIndex(selector.findData(mode))
        for index in range(selector.count()):
            selector.model().item(index).setEnabled(available or selector.itemData(index) == CLASSIC)
        selector.blockSignals(previous)
        self.robot_preview.set_expanded(mode == EXPANDED)
        self.arrange_play_view()
        if not shown and self.replay is not None:
            self.stop_replay("Replay virtuale chiuso con l’anteprima.")

    def toggle_preview_pause(self) -> None:
        if self.replay is not None:
            self.replay_paused = not self.replay_paused
            self.notify("Replay virtuale in pausa." if self.replay_paused else "Replay virtuale ripreso.")
            return
        if not (self.session.active or self.session.paused or self.autonomy):
            raise ValueError("Nessun movimento simulato da mettere in pausa.")
        self.toggle_pause()

    def stop_preview(self) -> None:
        if self.replay is not None:
            self.stop_replay("Replay virtuale arrestato · la partita non è cambiata.")
            self.refresh()
            return
        self.emergency_stop()

    def start_replay(self) -> None:
        recording = self.recorder.last
        if recording is None:
            raise ValueError("Nessun movimento simulato da ripetere in questa partita.")
        if self.session.active or self.preflight is not None or self.session.pending is not None:
            raise ValueError("Attendi la fine del movimento in corso prima del replay.")
        if recording.profile is not self.session.profile:
            raise ValueError("Il movimento registrato appartiene a un’altra configurazione robotica.")
        self.replay = ReplayScene(recording)
        self.replay_paused = False
        self.bench.session = self.replay
        self.bench.set_planned(None)
        self.bench.set_collision()
        self.notify(f"Replay virtuale · {recording.label} · la partita non cambia.")

    def stop_replay(self, message: str = "") -> None:
        if self.replay is None:
            return
        self.replay = None
        self.replay_paused = False
        self.bench.session = self.session
        self.bench.update()
        if message:
            self.notify(message)

    def advance_replay(self) -> None:
        if self.replay is None or self.replay_paused:
            return
        if self.session.active or self.preflight is not None:
            self.stop_replay("Replay interrotto: il simulatore esegue un nuovo movimento.")
        elif not self.replay.advance():
            label = self.replay.recording.label
            self.stop_replay(f"Replay virtuale concluso · {label} · la partita non è cambiata.")
        if self.tabs.currentWidget() is self.play_page and self.robot_preview.isVisible():
            self.refresh_robot_preview()
            self.bench.update()

    def refresh_robot_preview(self) -> None:
        panel = self.robot_preview
        session, sim = self.session, self.session.sim
        busy = session.active or self.preflight is not None or self.future is not None
        if self.replay is not None:
            frame = self.replay.frame
            outcome = "" if self.replay.recording.complete else " · movimento interrotto"
            state = (f"Replay virtuale{' in pausa' if self.replay_paused else ''} · {self.replay.recording.label} · "
                     f"{self.replay.progress}{outcome}\n{frame.phase or 'Posa registrata'} · la partita non cambia")
            level = "warning"
            pose = frame.pose.tcp
            held = frame.held
        else:
            pose, held = sim.position, sim.held
            if session.fault:
                failure = session.robot_path_failure
                state = "Movimento non eseguito · " + session.fault
                if failure:
                    state += "\n" + " · ".join(filter(None, (failure.get("fase"), ", ".join(failure.get("vincoli", ())))))
                state += ("\nPer proseguire: «Continua solo in digitale», «Ripristina» per riprovare "
                          "oppure «Nuova partita».")
                level = "error"
            elif self.preflight is not None:
                state = (f"Verifica della traiettoria · {self.preflight[0].uci()}\n"
                         "Puoi arrestarla o iniziare una «Nuova partita»")
                level = "warning"
            elif self.future is not None:
                state, level = "Stockfish sceglie la mossa · braccio fermo", ""
            elif session.active:
                move = f"{session.pending.uci()} · " if session.pending is not None else ""
                state = ("In pausa · " if session.paused else "In movimento · ") + move + sim.phase
                level = "warning" if session.paused else "active"
            elif session.paused:
                state, level = "Simulazione in pausa · braccio fermo", "warning"
            else:
                state, level = "Braccio fermo · pronto per la prossima mossa", ""
        panel.set_state(state, level)
        margin = session.robot_path_margin if self.replay is None and not session.fault else None
        panel.detail.setText("X %.1f   Y %.1f   Z %.1f mm   ·   %s" % (*pose, "Pinza in presa" if held else "Pinza libera"))
        if margin:
            joint, angle, phase = margin
            panel.detail.setToolTip(f"Margine articolare minimo della traiettoria: {angle:.1f}° · {joint} · {phase}")
        else:
            panel.detail.setToolTip("Posizione dell’utensile e stato della pinza")
        panel.set_paused(self.replay_paused if self.replay is not None else session.paused)
        panel.pause_button.setEnabled(self.replay is not None or session.active or session.paused
                                      or bool(self.autonomy))
        panel.stop_button.setEnabled(self.replay is not None or busy)
        panel.replay_button.setEnabled(self.recorder.last is not None and self.replay is None and not busy
                                       and session.pending is None)
        panel.recover_button.setVisible(bool(session.fault))
        self.preview_configuration.setEnabled(not busy and self.replay is None)

    def make_dashboard(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        content = QWidget()
        outer.addWidget(scroll_area(content))
        layout = QVBoxLayout(content)
        layout.setContentsMargins(14, 8, 14, 10)
        layout.setSpacing(12)
        heading = QLabel("Dashboard")
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)
        quick_start = QWidget()
        quick_start.setObjectName("quickStart")
        actions = QGridLayout(quick_start)
        actions.setContentsMargins(12, 12, 12, 12)
        for i, (title, symbol, page_name) in enumerate((
                ("Gioca contro Stockfish", "board", "play_page"),
                ("Gioca online su Lichess", "online", "online"),
                ("Gioca con la scacchiera fisica", "camera", "optics"),
                ("Allenati con l’assistente", "coach", "coach"),
                ("Analizza una partita", "review", ""),
                ("Apri il simulatore 3D", "robot", "robot_page"),
        )):
            action = self.open_review if not page_name else lambda name=page_name: self.open_dashboard_page(name)
            shortcut = button(title, action, "quickAction")
            shortcut.setProperty("symbol", symbol)
            shortcut.setProperty("featured", i < 2)
            actions.addWidget(shortcut, i // 2, i % 2)
        self.dashboard_actions = [actions.itemAt(i).widget() for i in range(actions.count())]
        layout.addWidget(quick_start)
        self.last_game = QLabel()
        self.last_game.setObjectName("metric")
        self.last_game.setWordWrap(True)
        layout.addWidget(self.last_game)
        self.dashboard_archive = QVBoxLayout()
        self.dashboard_archive.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self.dashboard_archive)
        heading = QLabel("Stato della postazione")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        grid = QGridLayout()
        self.system_metrics = {}
        for i, name in enumerate(("Stockfish", "Visione AI", "Telecamera", "Assistente vocale",
                                  "Lichess", "Chess.com", "Robot reale", "Configurazione robotica")):
            label = QLabel(name)
            label.setWordWrap(True)
            label.setObjectName("metric")
            self.system_metrics[name] = label
            grid.addWidget(label, i // 4, i % 4)
            grid.setColumnStretch(i % 4, 1)
        layout.addLayout(grid)
        events = QPushButton("Mostra ultimi eventi")
        events.setCheckable(True)
        self.dashboard_events = QTextBrowser()
        self.dashboard_events.setMaximumHeight(120)
        self.dashboard_events.hide()
        events.toggled.connect(self.dashboard_events.setVisible)
        events.toggled.connect(lambda shown: events.setText("Nascondi ultimi eventi" if shown else "Mostra ultimi eventi"))
        layout.addWidget(events, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.dashboard_events)
        layout.addStretch()
        return page

    def open_dashboard_page(self, name):
        page = getattr(self, name)
        if page is self.online:
            self.online.provider.setCurrentIndex(0)
        self.tabs.setCurrentWidget(page)

    def open_help(self):
        page = QDialog(self)
        page.setWindowTitle("Guida e informazioni")
        layout = QVBoxLayout(page)
        title = QLabel("Guida e informazioni")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        layout.addWidget(QLabel(f"RoboChess AI {VERSION} · {EDITION}"))
        layout.addWidget(button("Guida all’interfaccia", lambda: show_report(
            self, "docs/ui/INTERFACCIA.md", "Guida all’interfaccia")))
        layout.addWidget(button("Manuale utente", lambda: show_report(self, "docs/guide/USER_GUIDE.md", "Manuale utente")))
        layout.addWidget(button("Guida a Lichess e alla partita fisica",
                                lambda: show_report(self, "docs/common/ONLINE_MULTIPLAYER.md", "Guida al gioco online")))
        layout.addWidget(button("Rapporto delle verifiche", self.show_test_report))
        layout.addWidget(button("Chiudi", page.accept))
        page.exec()
        page.deleteLater()

    def make_robot(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        header = QHBoxLayout()
        title = QLabel("Simulatore 3D")
        title.setObjectName("heading")
        header.addWidget(title)
        header.addStretch()
        self.simulator_configuration = self.make_robot_configuration_selector()
        self.simulator_configuration.setAccessibleName("Configurazione del simulatore 3D")
        header.addWidget(self.simulator_configuration)
        layout.addLayout(header)
        tools = QHBoxLayout()
        for label, view in (("Prospettiva","perspective"),("Dall’alto","top"),
                            ("Laterale","side"),("Centra visuale","reset")):
            tools.addWidget(button(label,lambda mode=view:self.large_bench.set_view(mode)))
        tools.addStretch()
        layout.addLayout(tools)
        options = QWidget()
        toggles = QVBoxLayout(options)
        for label, key, enabled in (("Assi","axes",True),("Spazio di lavoro","envelope",False),
                                     ("Piano","planned",True),("Traccia","trail",True)):
            box = QCheckBox(label)
            box.setChecked(enabled)
            box.toggled.connect(lambda value, option=key:self.large_bench.set_option(option,value))
            toggles.addWidget(box)
        splitter = QSplitter()
        layout.addWidget(splitter,1)
        self.large_bench = BenchViewport(self.session)
        splitter.addWidget(self.large_bench)
        panel = QWidget()
        stack = QVBoxLayout(panel)
        self.robot_telemetry = QLabel()
        self.robot_telemetry.setObjectName("metric")
        self.robot_telemetry.setWordWrap(True)
        stack.addWidget(self.robot_telemetry)
        self.joints = []
        self.joint_sliders = []
        joints = QWidget()
        joint_controls = QVBoxLayout(joints)
        form = QFormLayout()
        limits = self.session.profile.arm.limits
        # In digitale la posa del braccio non si calcola: i comandi partono da valori neutri, poi seguono la scena.
        angles = (self.session.arm_pose.joints if self.session.robotics_ready
                  else tuple(min(max(0., lo), hi) for lo, hi in limits))
        for label, (lo, hi), angle in zip(("Base","Spalla","Gomito","Polso","Rotazione","Pinza"), limits, angles):
            row = QHBoxLayout()
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(round(degrees(lo)*10),round(degrees(hi)*10))
            slider.setAccessibleName(label)
            field = number(degrees(angle),degrees(lo),degrees(hi))
            field.setSuffix("°")
            field.setAccessibleName(label)
            slider.setValue(round(degrees(angle)*10))
            slider.valueChanged.connect(lambda value,target=field:target.setValue(value/10))
            field.valueChanged.connect(lambda value,target=slider:target.setValue(round(value*10)))
            self.joints.append(field)
            self.joint_sliders.append(slider)
            row.addWidget(slider,1)
            row.addWidget(field)
            form.addRow(label,row)
        joint_controls.addLayout(form)
        joint_controls.addWidget(button("Copia gli angoli correnti",self.copy_joints))
        joint_controls.addWidget(button("Esegui movimento articolare",lambda:self.action(self.jog_joints),"primary"))
        stack.addWidget(Disclosure("Controllo articolazioni", joints))
        gripper = QWidget()
        fingers = QHBoxLayout(gripper)
        fingers.addWidget(button("Apri pinza",lambda:self.action(lambda:self.move_gripper(False))))
        fingers.addWidget(button("Chiudi pinza",lambda:self.action(lambda:self.move_gripper(True))))
        stack.addWidget(Disclosure("Pinza", gripper))
        cartesian = QWidget()
        cartesian_layout = QVBoxLayout(cartesian)
        xyz = QHBoxLayout()
        start = self.session.sim.position if self.session.robotics_ready else self.session.profile.home_xyz
        self.xyz = [number(value) for value in start]
        for axis, field in zip("XYZ",self.xyz):
            xyz.addWidget(QLabel(axis))
            field.setFixedWidth(83)
            field.setAccessibleName(f"Utensile {axis} in millimetri")
            xyz.addWidget(field)
        xyz.addStretch()
        cartesian_layout.addLayout(xyz)
        cartesian_layout.addWidget(button("Sposta utensile XYZ",lambda:self.action(self.jog)))
        stack.addWidget(Disclosure("Posizionamento XYZ", cartesian))
        stack.addWidget(Disclosure("Visualizzazione", options))
        self.robot_plan_detail = QLabel()
        self.robot_plan_detail.setWordWrap(True)
        stack.addWidget(self.robot_plan_detail)
        recovery = QWidget()
        recovery_layout = QVBoxLayout(recovery)
        recovery_layout.addWidget(button("Ripristina scena confermata",lambda:self.action(self.recover)))
        recovery_layout.addWidget(button("Riprova la mossa interrotta…", lambda: self.action(self.retry_robot_move)))
        stack.addWidget(Disclosure("Ripristino e traiettorie", recovery))
        self.robot_controls = stack
        stack.addStretch()
        control_scroll = QScrollArea()
        control_scroll.setWidgetResizable(True)
        control_scroll.setWidget(panel)
        control_scroll.setMinimumWidth(337)
        splitter.addWidget(control_scroll)
        splitter.setStretchFactor(0,1)
        splitter.setSizes([850,340])
        playback = QHBoxLayout()
        self.speed = QComboBox()
        self.speed.addItems(["Tempo reale · 1×", "Simulazione · 4×", "Simulazione · 12×"])
        self.speed.setCurrentIndex(2)
        playback.addWidget(QLabel("Velocità"))
        playback.addWidget(self.speed)
        playback.addStretch()
        playback.addWidget(button("Home",lambda:self.action(self.home)))
        self.pause_button = button("Pausa",lambda:self.action(self.toggle_pause))
        playback.addWidget(self.pause_button)
        self.step_button = button("Un passo",lambda:self.action(self.step_motion))
        playback.addWidget(self.step_button)
        playback.addWidget(button("Arresta",self.emergency_stop,"stop"))
        layout.addLayout(playback)
        return page

    def make_calibration(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel("Riferimento della scacchiera")
        heading.setObjectName("heading")
        layout.addWidget(heading)
        info = QLabel("Imposta i centri a1, h1 e a8 nel riferimento XYZ. Il simulatore calcola e verifica la griglia completa.")
        info.setWordWrap(True)
        layout.addWidget(info)
        actions = QHBoxLayout()
        for label, callback in (("Calibra tre centri…", self.calibrate),("Carica profilo…",self.import_profile),
                                ("Esporta profilo…",self.export_profile),
                                ("Apri mappa di raggiungibilità",lambda:self.tabs.setCurrentWidget(self.hardware))):
            actions.addWidget(button(label,lambda fn=callback:self.action(fn)))
        layout.addLayout(actions)
        self.calibration_table = QTableWidget(64,4)
        self.calibration_table.setHorizontalHeaderLabels(["Casella","X (mm)","Y (mm)","Z (mm)"])
        self.calibration_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.calibration_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.calibration_table, 1)
        layout.addWidget(self.optics.calibration_tools)
        self.optics.calibration_tools.show()
        self.calibration_key = None
        return page

    def make_diagnostics(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Diagnostica")
        title.setObjectName("heading")
        layout.addWidget(title)
        self.diagnostics_status = QTextBrowser()
        layout.addWidget(self.diagnostics_status, 1)
        details = QWidget()
        events = QVBoxLayout(details)
        events.setContentsMargins(0, 0, 0, 0)
        self.event_filter = QComboBox()
        self.event_filter.addItems(["Tutti gli eventi","Evento","Avviso","Errore"])
        self.event_filter.currentIndexChanged.connect(lambda _:self.refresh_status())
        events.addWidget(self.event_filter, alignment=Qt.AlignmentFlag.AlignLeft)
        self.diagnostics_view = QTextBrowser()
        events.addWidget(self.diagnostics_view)
        layout.addWidget(Disclosure("Registro degli eventi", details))
        layout.addWidget(Disclosure("Controlli tecnici della visione", self.optics.diagnostic_tools))
        controls = QHBoxLayout()
        controls.addWidget(button("Connessione e diagnostica robot", self.open_robot_diagnostics))
        controls.addWidget(button("Esporta rapporto…",lambda:self.action(self.export_diagnostics)))
        controls.addWidget(button("Rapporto delle prove", lambda: self.action(self.show_test_report)))
        controls.addWidget(button("Benchmark e modelli", lambda: show_report(
            self, "docs/visione/PERFORMANCE_BENCHMARK.md", "Benchmark di Visione AI")))
        controls.addStretch()
        layout.addLayout(controls)
        return page

    def make_inventory(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.inventory_summary = QLabel()
        self.inventory_summary.setWordWrap(True)
        self.inventory_summary.setObjectName("metric")
        layout.addWidget(self.inventory_summary)
        self.inventory_table = QTableWidget(0,8)
        self.inventory_table.setHorizontalHeaderLabels(
            ["ID originale","Colore","Tipo","Posizione","Stato","Altezza (mm)","Diametro (mm)","Presa (mm)"])
        self.inventory_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.inventory_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.inventory_table,1)
        self.inventory_key = None
        return page

    def settings(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Impostazioni")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        categories = QTabWidget()
        categories.setUsesScrollButtons(True)
        layout.addWidget(categories, 1)
        save = button("Salva preferenze", lambda: self.action(self.save_preferences))
        layout.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)

        def category(label, *groups):
            content = QWidget()
            row = QHBoxLayout(content)
            panels = QWidget()
            panels.setMaximumWidth(740)
            column = QVBoxLayout(panels)
            column.setContentsMargins(0, 0, 0, 0)
            for group in groups:
                column.addWidget(group)
            column.addStretch()
            row.addWidget(panels, 1)
            row.addStretch()
            categories.addTab(scroll_area(content), label)

        engine = QGroupBox("Stockfish")
        form = QFormLayout(engine)
        self.engine_field = QLineEdit(self.engine_path)
        form.addRow("Stockfish", self.engine_field)
        form.addRow(button("Seleziona eseguibile…", self.choose_engine))
        self.search_time = number(.25, .01, 30)
        self.search_time.setSuffix(" s")
        form.addRow("Tempo di calcolo per mossa", self.search_time)
        self.automatic = QCheckBox("Risposta automatica di Stockfish")
        self.automatic.setChecked(True)
        form.addRow(self.automatic)
        match = QGroupBox("Prossima partita")
        form = QFormLayout(match)
        self.next_mode = QComboBox()
        self.next_mode.setAccessibleName("Modalità della prossima partita")
        for key in (DIGITAL, PHYSICAL, ROBOT):
            self.next_mode.addItem(MODE_TITLES[key], key)
        form.addRow("Modalità di gioco", self.next_mode)
        # La difficoltà della partita non riguarda Allenatore e analisi completa, che usano la forza piena.
        self.difficulty = DifficultySelector(self.engine_caps)
        form.addRow("Avversario", self.difficulty)
        self.game_mode = QComboBox()
        self.game_mode.addItems(["Giocatore · Bianco", "Giocatore · Nero", "Computer contro computer",
                                 "Giocatore · colore casuale"])
        form.addRow("Colore", self.game_mode)
        self.next_coach = QCheckBox("Attiva l’Allenatore AI all’inizio della partita")
        form.addRow(self.next_coach)
        self.auto_preview = QCheckBox("Mostra l’anteprima 3D a ogni nuova partita simulata")
        self.auto_preview.setChecked(True)
        self.auto_preview.setToolTip("Una nuova partita simulata riapre l’anteprima del banco anche se era nascosta. "
                                     "Nelle partite solo digitali l’anteprima e i calcoli cinematici non si avviano.")
        form.addRow(self.auto_preview)
        self.clock_minutes = QSpinBox()
        self.clock_minutes.setRange(0,180)
        self.clock_minutes.setSpecialValueText("Senza limite")
        self.clock_minutes.setSuffix(" min")
        self.clock_increment = QSpinBox()
        self.clock_increment.setRange(0, 60)
        self.clock_increment.setPrefix("+ ")
        self.clock_increment.setSuffix(" s")
        self.clock_increment.setAccessibleName("Incremento per mossa")
        clock_row = QHBoxLayout()
        clock_row.addWidget(self.clock_minutes)
        clock_row.addWidget(self.clock_increment)
        form.addRow("Tempo di gioco per giocatore", clock_row)
        form.addRow(button("Avvia nuova partita",lambda:self.action(self.new_game)))
        prefs = QGroupBox("Preferenze locali")
        form = QFormLayout(prefs)
        form.addRow("Lingua",QLabel("Italiano"))
        self.launch_page = QComboBox()
        self.launch_page.addItems(["Partita","Dashboard","Simulatore 3D","Visione AI"])
        self.launch_page.setCurrentIndex(1)
        form.addRow("Scheda all'avvio",self.launch_page)
        self.files_folder = QLineEdit("")
        form.addRow("Cartella file",self.files_folder)
        category("Generale", match, prefs)

        appearance = QGroupBox("Tema dell’applicazione")
        form = QFormLayout(appearance)
        self.appearance = QComboBox()
        self.appearance.addItems(THEMES)
        self.appearance.currentIndexChanged.connect(self.change_style)
        form.addRow("Tema", self.appearance)
        category("Aspetto", appearance)

        board = QGroupBox("Aspetto scacchiera")
        form = QFormLayout(board)
        self.board_theme = QComboBox()
        self.board_theme.addItems(BOARD_THEMES)
        self.board_coordinates = QCheckBox("Mostra coordinate")
        self.board_highlight = QCheckBox("Evidenzia l’ultima mossa")
        self.board_scale = QSpinBox()
        self.board_scale.setRange(70, 100)
        self.board_scale.setSuffix(" %")
        self.board_scale.setValue(100)
        self.board_coordinates.setChecked(True)
        self.board_highlight.setChecked(True)
        form.addRow("Palette della scacchiera", self.board_theme)
        form.addRow("Dimensione utile", self.board_scale)
        form.addRow(self.board_coordinates)
        form.addRow(self.board_highlight)
        for signal in (self.board_theme.currentIndexChanged, self.board_scale.valueChanged,
                       self.board_coordinates.toggled, self.board_highlight.toggled):
            signal.connect(self.change_board_appearance)
        category("Scacchiera", board)

        self.graphics_panel = GraphicsPanel()
        self.graphics_panel.changed.connect(lambda: self.action(self.change_graphics))
        category("Grafica e animazioni", self.graphics_panel)

        vision = QGroupBox("Visione e webcam")
        form = QFormLayout(vision)
        form.addRow(self.optics.camera_tools)
        self.optics.camera_tools.show()
        form.addRow("Accelerazione inferenza", QLabel("Automatica · backend compatibile"))
        form.addRow(button("Ripristina impostazioni predefinite", lambda: self.action(self.restore_vision_defaults)))
        category("Webcam e visione", vision)
        category("Motore", engine)

        links = QGroupBox("Altre impostazioni")
        form = QVBoxLayout(links)
        for label, target in (("Audio e voce", "voice_panel"), ("Account online", "online"),
                              ("Configurazione robotica", "hardware"), ("Diagnostica e rapporti", "diagnostics")):
            form.addWidget(button(label, lambda name=target: self.tabs.setCurrentWidget(getattr(self, name))))
        category("Altre sezioni", links)
        return page

    def notify(self, message: str, level: str = "Evento"):
        self.statusBar().showMessage(message)
        self.events.append({"ora":datetime.now().astimezone().isoformat(timespec="seconds"),
                            "livello":level, "descrizione":message})

    def action(self, callback: Callable[[], None]) -> None:
        try:
            callback()
        except (OSError, ValueError, RuntimeError) as exc:
            if isinstance(exc,EngineError):
                self.engine_state = "Errore · " + str(exc)
                self.voice_panel.say("Stockfish non è disponibile. Controlla il motore nelle impostazioni.", "warnings")
            self.notify(str(exc),"Errore")
        self.refresh()

    def unlocked(self):
        if self.future is not None or self.preflight is not None or self.visual_batch is not None or self.visual_frames:
            raise ValueError("Attendi il calcolo in corso o arresta il ciclo.")
        self.session.idle()

    def choose_engine(self):
        path, _ = QFileDialog.getOpenFileName(self, "Seleziona Stockfish")
        if path:
            self.engine_field.setText(path)

    def schedule_probe(self):
        if self.engine_probe is not None:
            self.engine_probe[2].cancel()
            self.engine_probe = None
        if self.verify_engine and not fair_play.active:
            self.engine_state = "Verifica UCI in corso…" if self.engine_field.text().strip() else "Da configurare"
            self.probe_timer.start(150)

    def check_engine(self):
        path = self.engine_field.text().strip()
        if not path or fair_play.active:
            return
        cancellation = SearchCancellation()

        def probe():
            name = probe_engine(path, cancellation)
            try:
                caps = engine_capabilities(path, cancellation)
            except EngineError:
                caps = None
            return name, caps

        self.engine_probe = (path,self.executor.submit(probe),cancellation)

    def poll_engine(self):
        if self.engine_probe is None or not self.engine_probe[1].done():
            return
        (path,job,_), self.engine_probe = self.engine_probe,None
        if path != self.engine_field.text().strip():
            return
        try:
            name, caps = job.result()
            self.engine_name = name or "Stockfish"
            self.engine_state = name+" · UCI verificato"
            if caps is not None:
                self.engine_caps = caps
                self.difficulty.set_caps(caps)
            self.notify(self.engine_state)
        except EngineError as exc:
            self.engine_state = str(exc)
            self.notify(self.engine_state,"Errore")
        self.refresh()

    def select(self, square: int):
        self.unlocked()
        self.update_clock()
        board = self.session.game.board
        if self.session.game.finished or board.turn != self.session.human_color:
            return
        if board.color_at(square) == self.session.human_color:
            self.board.selected = None if self.board.selected == square else square
            return
        if self.board.selected is None:
            return
        moves = [m for m in board.legal_moves if m.from_square == self.board.selected and m.to_square == square]
        if not moves:
            raise ValueError("Scegli una delle destinazioni indicate.")
        if len(moves) > 1:
            piece = self.promotion_choice(moves)
            if piece is None:
                return
            move = next(m for m in moves if m.promotion == piece)
        else:
            move = moves[0]
        self.play_human(move)

    def promotion_choice(self, moves=(), *, digital=False) -> int | None:
        available = set(PROMOTIONS.values())
        if moves and not (self.session.digital or digital):
            available = {m.promotion for m in alternatives(self.session.game.board,moves[0],self.session.sim.stock)}
        labels = {f"{name}{' · assente dal deposito' if piece not in available else ''}":piece
                  for name,piece in PROMOTIONS.items()}
        choice, ok = QInputDialog.getItem(self,"Promozione","Pezzo da collocare",list(labels),0,False)
        return labels[choice] if ok else None

    def vision_reference(self) -> chess.Board | None:
        if self.session.fault or self.session.game.finished:
            raise ValueError(self.session.fault or self.session.game.status)
        if self.autonomy or self.session.digital or self.future or self.preflight or self.session.active or self.session.game.board.turn != self.session.human_color:
            return None
        return self.session.game.board.copy(stack=False)

    def submit_text(self):
        self.unlocked()
        self.update_clock()
        raw = self.uci.text().strip()
        try:
            move = self.session.game.board.parse_san(raw)
        except ValueError:
            raise ValueError("Inserisci una mossa legale, ad esempio e2e4.") from None
        self.play_human(move)
        self.uci.clear()

    def play_human(self, move: chess.Move) -> None:
        if self.physical:
            raise ValueError("Sposta il pezzo sulla scacchiera fisica.")
        if self.autonomy is None:
            self.session.human_move(move)
            self.after_human(move)
            return
        if self.autonomy.phase is not Phase.WAITING:
            raise ValueError("Attendi la verifica iniziale o conferma la proposta ottica.")
        stock = self.autonomy.projected_stock(move)
        self.queue_virtual(stock.occupancy)

    def start_autonomy(self):
        fair_play.require_local()
        self.unlocked()
        if self.autonomy is not None:
            raise ValueError("Il ciclo è già attivo per questa partita.")
        self.optics.stop()
        mode = tuple(RecognitionMode)[self.optics.recognition.currentIndex()]
        if not self.engine_field.text().strip():
            raise EngineError("Seleziona Stockfish prima di avviare il ciclo virtuale.")
        settings = self.optics.virtual_settings
        profile = self.session.profile
        if profile.configuration == PRINTED:
            camera = camera_candidates(profile)[0]
            center = tuple((a+b)/2 for a,b in zip(profile.square_xyz(chess.A1), profile.square_xyz(chess.H8)))
            settings = replace(settings, x_offset=camera[0]-center[0], y_offset=camera[1]-center[1],
                               altitude=camera[2]-center[2])
        self.autonomy = AutonomousGame(self.session,settings,mode=mode,
                                       stability=self.optics.virtual_stability)
        self.scene_toggle.setChecked(True)
        self.play_camera.show()
        self.queue_virtual(self.session.sim.inventory)
        self.notify("Ciclo ottico virtuale avviato.")

    def toggle_autonomy(self):
        if self.autonomy is None:
            self.start_autonomy()
            return
        self.unlocked()
        self.autonomy.close()
        self.autonomy = None
        self.session.paused = False
        self.play_camera.hide()
        self.optics.status.setText("Controllo manuale attivo.")
        self.notify("Ciclo ottico virtuale terminato.")

    def queue_virtual(self, inventory):
        self.visual_inventory = dict(inventory)
        stability = self.autonomy.gate.settings
        self.visual_budget = max(stability.frames,ceil(stability.seconds/self.visual_period())+1)
        self.submit_virtual_sample()

    def submit_virtual_sample(self):
        self.visual_budget -= 1
        self.visual_batch = self.executor.submit(self.autonomy.camera.render,self.visual_inventory)

    def visual_period(self) -> float:
        stability = self.autonomy.gate.settings
        return min(1.25,max(.14,stability.seconds/(stability.frames-1)+.01))

    def poll_virtual(self):
        current = self.autonomy
        if current is None or current.phase is Phase.PAUSED:
            return
        if self.visual_batch is not None and self.visual_batch.done():
            job,self.visual_batch = self.visual_batch,None
            try:
                self.visual_frames.append(job.result())
            except (RuntimeError,ValueError,OSError) as exc:
                message = str(exc)
                current.fail(message)
                self.visual_inventory = None
                self.notify(message,"Errore")
                self.refresh()
                return
        if not self.visual_frames or monotonic() < self.visual_next:
            return
        def advance_image():
            frame = self.visual_frames.popleft()
            self.visual_next = monotonic()+self.visual_period()
            try:
                move = current.feed(frame)
            except (ValueError,RuntimeError,OSError):
                self.visual_frames.clear()
                self.visual_inventory = None
                raise
            self.optics.display(frame,current.latest,streamed=True)
            self.play_camera.show_frame(frame)
            self.optics.status.setText(current.phase.value)
            if current.proposal:
                legal = ", ".join(move.uci() for move in current.proposal.moves)
                self.optics.last_detected.setText(f"Proposta · {legal} · indice {current.proposal.score:.2f}")
            if move is not None:
                self.visual_frames.clear()
                self.visual_inventory = None
                self.show_optical_move(move)
            elif not self.visual_frames:
                if current.phase in (Phase.SETTLING,Phase.MOVEMENT) and self.visual_budget:
                    self.submit_virtual_sample()
                    return
                self.visual_inventory = None
                if current.phase is Phase.ENGINE:
                    self.request_reply()
                elif current.phase in (Phase.SETTLING,Phase.MOVEMENT):
                    message = "La camera virtuale non ha confermato la posizione. Verifica inquadratura e impostazioni."
                    current.fail(message)
                    raise ValueError(message)
        self.action(advance_image)

    def show_optical_move(self, move):
        self.optics.preview.last_move = move
        self.optics.preview.redraw()
        self.optics.last_detected.setText(f"Ultima mossa · {move.uci()} · legale")
        self.after_human(move)

    def confirm_optical(self):
        current = self.autonomy
        if current is None or current.proposal is None:
            raise ValueError("Non c'è una proposta ottica da confermare.")
        moves = current.proposal.moves
        if len(moves) == 1:
            move = moves[0]
        else:
            piece = self.promotion_choice(moves)
            if piece is None:
                return
            move = next(candidate for candidate in moves if candidate.promotion == piece)
        self.show_optical_move(current.confirm(move))

    def verify_optical_inventory(self):
        self.unlocked()
        if self.autonomy is None:
            raise ValueError("Avvia la telecamera virtuale per osservare i vassoi.")
        self.session.verify(self.session.game.board.piece_map())
        self.session.sim.stock.verify(self.session.game.board,self.session.profile)
        self.optics.status.setText("Inventario verificato dalla camera virtuale · 32 originali.")

    def use_observation(self, sample: dict[int, bool]) -> None:
        self.unlocked()
        if self.physical or self.optics.free:
            raise ValueError("La partita resta separata dall’acquisizione di questa posizione.")
        if self.autonomy:
            raise ValueError("Per questa partita usa l’acquisizione del ciclo virtuale.")
        self.update_clock()
        try:
            move = self.session.human_observation(sample)
        except AmbiguousMove as exc:
            piece = self.promotion_choice(exc.candidates)
            if piece is None:
                return
            move = self.session.human_observation(sample, piece)
        self.after_human(move)
        self.refresh()

    def configure_physical_game(self) -> None:
        fair_play.require_local()
        if not self.optics.assisted_camera or self.optics.ready_at is None or self.physical:
            raise ValueError("Attendi che venga verificata la posizione iniziale.")
        if not self.engine_field.text().strip():
            raise EngineError("Seleziona Stockfish nelle impostazioni.")
        if not self.can_replace():
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Partita fisica assistita")
        form = QFormLayout(dialog)
        side = QComboBox()
        side.addItems(("Bianco", "Nero"))
        side.setCurrentIndex(1 if self.game_mode.currentIndex() == 1 else 0)
        difficulty = DifficultySelector(self.engine_caps)
        difficulty.set_choice(self.difficulty.level_key(), self.difficulty.custom_elo(), self.difficulty.legacy_skill)
        clock = QSpinBox()
        clock.setRange(0, 180)
        clock.setSpecialValueText("Senza limite")
        clock.setSuffix(" min")
        clock.setValue(self.clock_minutes.value())
        confirmation = QComboBox()
        confirmation.addItems([mode.value for mode in RecognitionMode])
        confirmation.setCurrentText(self.optics.assisted_confirmation.value)
        for label, field in (("Colore", side), ("Avversario", difficulty),
                             ("Tempo per giocatore", clock), ("Conferma delle mosse", confirmation)):
            form.addRow(label, field)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Gioca")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        accepted = dialog.exec()
        side_index, minutes = side.currentIndex(), clock.value()
        level = (difficulty.level_key(), difficulty.custom_elo(), difficulty.legacy_skill)
        mode, mode_index = confirmation.currentText(), confirmation.currentIndex()
        dialog.deleteLater()
        if not accepted:
            return
        ready = self.optics.ready_at
        if ready is None or monotonic() - ready > 2.:
            raise ValueError("La posizione è cambiata. Attendi che torni pronta e premi Gioca.")
        self.difficulty.set_choice(*level)
        self.clock_minutes.setValue(minutes)
        self.clock_increment.setValue(0)
        self.game_mode.setCurrentIndex(side_index)
        self.optics.assisted_confirmation = RecognitionMode(mode)
        self.optics.live_mode.setCurrentIndex(mode_index)
        if self.preferences is not None:
            self.save_preferences(quiet=True)
        self.begin_physical(chess.WHITE if side_index == 0 else chess.BLACK)

    def can_follow_start(self) -> bool:
        return (self.optics.online_observer is None and not fair_play.active
                and self.physical is None and self.autonomy is None and not self.future and not self.preflight
                and not self.session.fault
                and not self.session.active and not self.session.game.finished
                and not self.session.game.board.move_stack and self.session.game.board.fen() == chess.STARTING_FEN)

    def follow_starting_position(self) -> None:
        self.begin_physical(chess.WHITE, mirror=True)
        self.optics.log_live("Posizione iniziale riconosciuta. Attendi la conferma prima di muovere.")

    def begin_physical(self, human: chess.Color, *, mirror: bool = False):
        if self.optics.online_observer:
            raise ValueError("Arresta la webcam della partita online prima di avviare una sessione fisica locale.")
        if not mirror:
            fair_play.require_local()
        profile = self.session.profile
        settings = {"human":human,"clock":0 if mirror else self.clock_minutes.value()*60}
        if mirror:
            settings["opponent"] = None  # entrambi i colori sulla scacchiera: nessun avversario Stockfish
        else:
            settings.update(self.opponent_settings(), increment=self.clock_increment.value() if settings["clock"] else 0,
                            game_mode=PHYSICAL)
        game = Game(settings=settings)
        physical = PhysicalGame(game,human,profile,mirror=mirror)
        self.replace(Session(game,profile,human,digital=True),keep_source=True)
        self.voice_panel.new_game(deferred=True)
        self.attach_physical(physical)
        self.notify("Partita fisica. Disponi tutti i 32 originali nella posizione iniziale.")

    def attach_physical(self, physical: PhysicalGame):
        self.physical = physical
        self.optics.free = False
        if self.optics.model is not None:
            self.optics.tracking_optics = None
        self.optics.follow_start_requested = False
        self.optics.physical_active = True
        if physical.mirror:
            self.optics.live_mode.setCurrentIndex(tuple(RecognitionMode).index(RecognitionMode.AUTO))
        self.optics.invalidate_live("Mostra la posizione confermata e attendi la verifica di 64 caselle.")
        self.tabs.setCurrentWidget(self.optics)
        self.update_physical_views()
        self.coach.sync()

    def physical_alignment_reference(self):
        return self.physical.confirmed_image if self.physical and self.physical.mirror else None

    def physical_neural_reference(self) -> dict[int, chess.Piece] | None:
        physical = self.physical
        if (physical is not None and physical.mirror and not physical.paused
                and physical.phase is PhysicalPhase.HUMAN and physical.confirmed_image is not None):
            return physical.board.piece_map()
        return None

    def refine_physical_reading(self, reading: OpticalReading) -> OpticalReading:
        physical, model = self.physical, self.optics.model
        if physical is None or reading.pixel_guarded:
            return reading
        if ((self.optics.tracking_reader() is not None or
             self.optics.assisted_camera and reading.model_name) and physical.confirmed_image is not None
                and physical.phase is not PhysicalPhase.SYNC and not physical.paused):
            return guard_neural_changes(reading, physical.confirmed_image, physical.board.piece_map())
        if model is not None and model.foreground:
            return physical.refine_reading(reading, model)
        return reading

    def observe_physical(self, reading: OpticalReading | None, frame: OpticalReading | None, timestamp: float):
        physical = self.physical
        self.coach_observation = (physical, reading) if physical is not None and reading is not None else None
        if physical is None:
            return
        phase = physical.phase
        mode = tuple(RecognitionMode)[self.optics.live_mode.currentIndex()]
        move = None
        if reading is None:
            physical.proposal = None
            physical.sync_conflict = ()
            if self.optics.video is None or not self.optics.orientation_confirmed:
                self.cancel_work()
                physical.invalidate("Verifica sorgente e posizione confermata.",resync=True)
        elif self.optics.orientation_confirmed:
            move = physical.observe(reading,mode)
        if move:
            self.after_physical(move)
            return
        if not self.optics.orientation_confirmed or not self.optics.hybrid_confirmation.isChecked():
            frame = None
        pair = physical.observe_rapid_pair(frame, mode, timestamp, self.optics.physical_stability)
        if pair:
            self.optics.continue_with_neural_tracking()
            self.after_physical(pair[-1], earlier=pair[:-1])
            return
        if phase is PhysicalPhase.SYNC and physical.phase is PhysicalPhase.ENGINE and self.future is None:
            self.action(self.request_reply)
        self.update_physical_views()

    def confirm_physical(self):
        physical = self.physical
        if physical is None or not self.fresh_physical_reading():
            raise ValueError("Attendi una proposta ottica stabile e recente.")
        if physical.sync_conflict:
            squares = physical.sync_conflict
            names = ", ".join(map(chess.square_name,squares))
            ok = QMessageBox.question(self,"Verifica della posizione",
                                      f"Le caselle {names} mostrano tipi diversi dai previsti. "
                                      "Controlla i pezzi sulla tavola e confrontali con la scheda Partita. "
                                      "Confermi che la posizione fisica corrisponde?")
            if ok != QMessageBox.StandardButton.Yes:
                return
            if self.physical is not physical or physical.sync_conflict != squares or not self.fresh_physical_reading():
                raise ValueError("La lettura è cambiata. Attendi una nuova verifica.")
            physical.complete_sync(verified_types=True)
            if physical.phase is PhysicalPhase.ENGINE:
                self.request_reply()
            self.update_physical_views()
            return
        if physical.proposal is None:
            raise ValueError("Attendi una proposta ottica stabile e recente.")
        moves = physical.proposal.moves
        move = moves[0]
        if len(moves) > 1:
            choices = {f"{m.uci()} · {next(name for name,kind in PROMOTIONS.items() if kind == m.promotion)}":m
                       for m in moves}
            choice,ok = QInputDialog.getItem(self,"Mosse compatibili","Quale pezzo è sulla destinazione?",
                                              list(choices),0,False)
            if not ok:
                return
            move = choices[choice]
        conflicts = physical.proposal.conflicts if physical.proposal else ()
        if conflicts:
            expected = physical.board.copy(stack=False)
            expected.push(move)
            details = ", ".join(f"{PIECE_NAMES[expected.piece_type_at(s)-1]} in {chess.square_name(s)}"
                                for s in conflicts)
            if QMessageBox.question(self,"Controllo del tipo",
                                    f"La stima visiva differisce. Verifica tipo e colore sulla tavola. "
                                    f"Confermi {details}?") != QMessageBox.StandardButton.Yes:
                return
        if move.promotion:
            name = next(name for name,kind in PROMOTIONS.items() if kind == move.promotion)
            if QMessageBox.question(self,"Verifica della promozione",
                                    f"Hai ritirato il pedone e collocato {name.lower()} originale del colore previsto "
                                    "sulla destinazione?") != QMessageBox.StandardButton.Yes:
                return
        if (self.physical is not physical or not self.fresh_physical_reading() or physical.proposal is None
                or move not in physical.proposal.moves or physical.proposal.conflicts != conflicts):
            raise ValueError("La lettura è cambiata. Attendi una nuova proposta.")
        try:
            physical.confirm(move,verified_types=bool(conflicts))
        except PromotionUnavailable as exc:
            self.optics.log_live(str(exc))
            self.update_physical_views()
            return
        self.after_physical(move)

    def fresh_physical_reading(self) -> bool:
        return (self.optics.video is not None and self.optics.stable_at is not None
                and monotonic()-self.optics.stable_at <= (1.8 if self.optics.assisted_camera else .45))

    def coach_position_confirmed(self) -> bool:
        physical = self.physical
        if physical is None:
            return True
        observation = self.coach_observation
        if (observation is None or observation[0] is not physical or physical.game is not self.session.game
                or physical.phase is PhysicalPhase.SYNC or physical.confirmed_image is None
                or physical.proposal is not None or physical.sync_conflict or physical.unavailable
                or physical.requested is not None or not self.optics.orientation_confirmed
                or not self.fresh_physical_reading()):
            return False
        reading = observation[1]
        pieces = physical.board.piece_map()
        assessment = reading.assessment
        return (not assessment.uncertain and not assessment.occluded and assessment.pieces == colors(pieces)
                and all(square in pieces and pieces[square].piece_type == kind
                        for square, kind in reading.types.items()))

    def after_physical(self, move: chess.Move, *, earlier: tuple[chess.Move, ...] = ()):
        self.clock.timestamp = None
        self.optics.physical_gate.reset()
        self.optics.assisted_gate.reset()
        self.optics.stable_at = None
        self.optics.last_detected.setText(f"Ultima mossa confermata · {move.uci()}")
        if earlier:
            self.optics.status.setText("Due mosse confermate.")
        for recovered in earlier:
            self.optics.log_live(f"Mossa ottica recuperata · {recovered.uci()}")
        self.optics.log_live(f"Mossa ottica confermata · {move.uci()}")
        self.notify(f"Scacchiera fisica · {move.uci()}")
        if self.physical.phase is PhysicalPhase.ENGINE:
            self.action(self.request_reply)
        self.update_physical_views()
        if self.tabs.currentWidget() is not self.optics:
            self.refresh()

    def update_physical_views(self):
        physical = self.physical
        if physical is None:
            self.physical_sync_controls()
            return
        self.voice_panel.sync_game()
        move = physical.requested
        capture = physical.capture_square(move) if move else None
        marked = move or (physical.proposal.moves[0] if physical.proposal else physical.last)
        self.optics.preview.last_move = self.optics.observed_board.move = marked
        self.optics.preview.capture_square = self.optics.observed_board.capture = capture
        # Una sagoma dedotta usa soltanto la posizione ufficiale o una proposta legale univoca.
        self.optics.observed_board.deduced = physical.board.piece_map()
        if physical.proposal and len(physical.proposal.moves) == 1:
            trial = physical.board.copy(stack=False)
            trial.push(physical.proposal.moves[0])
            self.optics.observed_board.deduced = trial.piece_map()
        message = ("Pausa · Risincronizza alla ripresa." if physical.paused else
                   "Stockfish sta analizzando la posizione." if self.future else physical.status)
        if (physical.mirror and not physical.paused and physical.phase is PhysicalPhase.HUMAN
                and physical.status == PhysicalPhase.HUMAN.value):
            color = "Bianco" if physical.board.turn else "Nero"
            message = f"Segui scacchiera · Muove il {color}. Esegui la mossa sulla tavola."
        instruction = physical.instructions() if move else ""
        if instruction and instruction != message:
            message += "\n" + instruction
        if message != self.physical_message:
            self.physical_message = message
            self.optics.live_sync.setText(message)
            if physical.proposal or physical.sync_conflict or "Replica diversa" in message or "Nessuna mossa legale" in message:
                self.optics.log_live(message.splitlines()[0])
        verify = (physical.sync_conflict or physical.unavailable or physical.proposal and physical.proposal.conflicts
                  or message.startswith(("Replica diversa", "Nessuna mossa legale", "Tipo di pezzo da verificare",
                                         "Ripristina la posizione", "Verifica sorgente")))
        self.voice_panel.physical_warning("Posizione da verificare. Controlla la scacchiera e la vista della webcam."
                                          if verify else "")
        self.optics.observed_board.update()
        self.optics.preview.redraw()
        self.physical_sync_controls()

    def physical_sync_controls(self):
        physical = self.physical
        board_views = self.optics.board_views
        self.physical_board.analysis_board = physical.board if physical else None
        if board_views.isTabVisible(0) != bool(physical):
            board_views.setTabVisible(0, bool(physical))
            board_views.setCurrentIndex(0 if physical else 1)
            self.optics.acquisition_settings.toggle.setChecked(not physical)
        if physical and board_views.currentWidget() is self.physical_board:
            self.physical_board.orientation = physical.human
            self.physical_board.update()
        playing = bool(physical and not physical.game.finished)
        self.optics.physical_move_status.setVisible(physical is not None)
        self.optics.live_sync.setVisible(physical is not None)
        self.optics.last_detected.setVisible(physical is None)
        for control in (self.physical_sync, self.physical_pause,
                        self.physical_stop, self.physical_digital):
            control.setVisible(physical is not None)
        if physical is not None:
            confirmed = physical.last.uci() if physical.last else "—"
            detected = ", ".join(move.uci() for move in physical.proposal.moves) if physical.proposal else confirmed
            self.optics.physical_move_status.setText(f"Ultima rilevata · {detected}    Ultima confermata · {confirmed}")
        self.physical_start.setVisible(physical is None)
        self.physical_start.setEnabled(physical is None and self.optics.ready_at is not None)
        self.physical_start.setToolTip("Configura la partita fisica assistita." if self.physical_start.isEnabled()
                                     else "Attiva la webcam e attendi la verifica dei 32 pezzi iniziali.")
        self.physical_confirm.setVisible(bool(playing and (physical.proposal or physical.sync_conflict)))
        self.physical_confirm.setEnabled(bool(playing and (physical.proposal or physical.sync_conflict)
                                              and not physical.paused))
        self.physical_sync.setEnabled(playing)
        self.physical_pause.setEnabled(playing)
        self.physical_pause.setText("Riprendi" if playing and physical.paused else "Pausa")
        self.physical_stop.setEnabled(physical is not None)
        self.physical_digital.setEnabled(playing)

    def recheck_optical_model(self) -> None:
        if not self.physical or self.physical.game.finished:
            return
        self.cancel_work()
        self.physical.invalidate("Verifica la posizione confermata con il nuovo modello.", resync=True)
        if self.optics.neural_selector.currentText() == CLASSIC_MODEL and self.optics.model is None:
            self.optics.status.setText("Visione classica richiede un profilo ottico. Caricalo in Calibrazione.")
        self.update_physical_views()

    def resync_physical(self):
        if not self.physical or self.physical.game.finished:
            return
        self.optics.invalidate_live("Rimetti i pezzi nella posizione confermata.")
        self.physical.paused = False
        self.physical.invalidate("Verifica della posizione confermata.",resync=True)
        self.update_physical_views()

    def pause_physical(self):
        if not self.physical:
            return
        if self.physical.paused:
            self.resync_physical()
        else:
            self.cancel_work()
            self.physical.paused = True
            self.physical.invalidate("Partita fisica in pausa.",resync=True)
            self.optics.invalidate_live(None)
            self.clock.timestamp = None
            self.update_physical_views()

    def stop_physical(self):
        self.cancel_work()
        self.optics.stop()
        if self.physical:
            self.physical.paused = True
        self.optics.status.setText("Sorgente arrestata. Riattiva la webcam e premi Risincronizza per riprendere.")
        self.optics.log_live("Acquisizione e partita fisica arrestate. Cronologia conservata.")
        self.update_physical_views()

    def after_human(self, move: chess.Move) -> None:
        self.board.selected = None
        self.clock.timestamp = None
        self.notify(f"Mossa riconosciuta · {move.uci()}")
        if not fair_play.active and (self.autonomy or self.automatic.isChecked()) and not self.session.game.finished:
            self.request_reply()

    def request_reply(self):
        fair_play.require_local()
        if self.physical and self.physical.mirror:
            raise ValueError("Muovi entrambi i colori sulla scacchiera fisica.")
        self.unlocked()
        game = self.session.game
        if game.finished or game.board.turn == self.session.human_color:
            raise ValueError("Attendi il turno di Stockfish.")
        if self.physical and (self.physical.paused or self.physical.phase is not PhysicalPhase.ENGINE):
            raise ValueError("Verifica prima la posizione fisica o esegui la risposta già richiesta.")
        if self.autonomy and self.autonomy.phase is not Phase.ENGINE:
            raise ValueError("Il ciclo ottico non ha ancora autorizzato la risposta.")
        path = self.engine_field.text().strip()
        if not path:
            raise EngineError("Seleziona Stockfish nelle impostazioni.")
        self.coach.cancel()
        self.engine_cancellation = SearchCancellation()
        strength = self.game_strength()
        extra = {}
        if isinstance(strength, Strength) and strength.kind == EXPERIMENTAL:
            # Casualità riproducibile: seme della partita e numero della semimossa, registrati nell'archivio.
            seed = game.settings.setdefault("engine_seed", random.SystemRandom().randrange(1 << 31))
            extra["rng"] = random.Random(f"{seed}:{len(game.board.move_stack)}")
        self.future = self.executor.submit(best_move, game.board.copy(), path, self.search_time.value(),
                                           strength,self.engine_cancellation, **extra)
        self.notify("Stockfish sta calcolando la risposta.")

    def on_tick(self):
        if self.teach.robot is not None:
            self.teach.robot.tick(.025)
        if hasattr(self, "archive"):
            self.archive.observe_local()
        self.poll_engine()
        self.poll_virtual()
        self.update_clock()
        def advance():
            if self.future is not None and self.future.done():
                future, self.future = self.future, None
                self.engine_cancellation = None
                try:
                    move = future.result()
                except (ValueError,RuntimeError,OSError) as exc:
                    if self.autonomy:
                        self.autonomy.fail(str(exc))
                    raise
                self.engine_state = "UCI verificato"
                self.clock.timestamp = None
                if self.physical:
                    self.physical.request(move)
                    self.notify(self.physical.instructions())
                    self.optics.log_live(self.physical.instructions())
                    self.update_physical_views()
                    return
                if self.session.digital:
                    self.session.start_robot(move)
                    self.notify(f"Stockfish · {move.uci()}")
                    if (self.session.human_color is None and self.automatic.isChecked()
                            and not self.session.game.finished and not self.session.paused):
                        self.request_reply()
                    return
                try:
                    request = self.autonomy.prepare(move) if self.autonomy else self.session.prepare_robot(move)
                except ValueError as exc:
                    self.session.record_robot_error(exc)
                    self.session.stop(str(exc),robot_move=move)
                    raise
                cancelled = Event()
                job = self.executor.submit(resolve_move,request,self.session.arm_pose,cancelled)
                self.preflight = (move,request,job,cancelled)
                self.notify("Verifica della traiettoria in corso.")
            if self.preflight is not None and self.preflight[2].done():
                (move,request,job,_), self.preflight = self.preflight,None
                try:
                    run = job.result()
                    if self.autonomy:
                        self.autonomy.start(move,request,run)
                    else:
                        self.session.accept_robot(move,request,run)
                except (ValueError,RuntimeError) as exc:
                    self.session.record_robot_error(exc)
                    if self.autonomy:
                        self.autonomy.fail(str(exc),move)
                    else:
                        self.session.stop(str(exc),robot_move=move)
                    raise
                path = " · percorso alternativo verificato" if getattr(run,"used_alternative",False) else ""
                self.notify(f"Esecuzione simulata · {move.uci()}{path}")
            if self.session.active and not self.session.paused:
                tick = self.autonomy.tick if self.autonomy else self.session.tick
                self.recorder.observe(self.session)
                tick(.025 * (1, 4, 12)[self.speed.currentIndex()])
                self.recorder.observe(self.session)
                if not self.session.active:
                    self.notify("Movimento verificato.")
                    self.clock.timestamp = None
                    if self.autonomy:
                        frame = self.autonomy.camera.read()
                        self.optics.display(frame,self.autonomy.optics.read(frame))
                        self.play_camera.show_frame(frame)
                        self.optics.status.setText(self.autonomy.phase.value)
                    if (self.session.human_color is None and self.automatic.isChecked()
                            and not self.session.game.finished):
                        self.request_reply()
        if self.future is not None or self.preflight is not None or self.session.active and not self.session.paused:
            self.action(advance)
        if self.recorder.recording:
            # Also closes a recording interrupted by an exception inside the simulator step.
            self.recorder.observe(self.session)
        self.advance_replay()

    def update_clock(self) -> None:
        game = self.session.game
        running = not (fair_play.active or game.finished or self.session.active or self.preflight or self.session.fault
                       or self.session.paused or self.physical and (
                           self.physical.paused or self.physical.phase not in (PhysicalPhase.HUMAN,PhysicalPhase.ENGINE)
                       )) and (game.board.turn == self.session.human_color or self.future is not None)
        if self.clock.update(game.board.turn,running):
            game.timeout_color = game.board.turn
            self.cancel_work()
            if self.autonomy:
                self.autonomy.finish()
            self.notify(game.status)
            self.refresh()
        if self.tabs.currentWidget() is self.play_page and self.clock.initial:
            self.update_local_players()

    def update_local_players(self):
        game = self.session.game
        bottom = self.board.white_at_bottom()
        for card, color in zip(self.local_players, (not bottom, bottom)):
            name = ("Giocatore" if color == self.session.human_color or self.physical and self.physical.mirror
                    else "Stockfish")
            side = "Bianco" if color else "Nero"
            active = not (fair_play.active or game.finished or self.session.fault) and game.board.turn == color
            display = self.clock.label(color) if self.clock.initial else ""
            card.set_player(side, name, display, active)

    def cancel_work(self) -> None:
        if self.visual_batch is not None:
            self.visual_batch.cancel()
            self.visual_batch = None
        self.visual_frames.clear()
        self.visual_inventory = None
        self.visual_budget = 0
        if self.future is not None:
            if self.engine_cancellation is not None:
                self.engine_cancellation.cancel()
                self.engine_cancellation = None
            self.future.cancel()
            self.future = None
        if self.preflight is not None:
            self.preflight[3].set()
            self.preflight[2].cancel()
            self.preflight = None

    def emergency_stop(self):
        self.stop_replay()
        if self.teach.robot is not None:
            self.teach.robot.stop()
        if self.physical:
            self.stop_physical()
            self.refresh()
            return
        self.optics.stop()
        self.cancel_work()
        self.hardware.cancel.set()
        if self.autonomy:
            self.autonomy.stop()
        else:
            self.session.stop()
        self.board.selected = None
        self.notify("Arresto software. Ripristino disponibile nel Simulatore 3D.","Avviso")
        self.refresh()

    def recover(self):
        if not self.session.fault:
            raise ValueError("Il simulatore è già operativo.")
        if self.autonomy:
            answer = QMessageBox.question(self,"Ripristino","Ripristinare la scena virtuale confermata?")
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.autonomy.recover(confirmed=True)
            self.queue_virtual(self.session.sim.inventory)
        else:
            self.session.recover()
        self.notify("Scena simulata ripristinata dall’ultima mossa confermata.")

    def retry_robot_move(self) -> None:
        move = self.session.failed_robot_move
        if self.autonomy or self.physical or self.session.digital or not self.session.fault or move is None:
            raise ValueError("La ripetizione è disponibile dopo l’arresto di una mossa nel simulatore.")
        if self.future or self.preflight or self.visual_batch:
            raise ValueError("Attendi il termine del calcolo in corso.")
        if QMessageBox.question(self, "Ripeti preflight",
                                f"Ripristinare la scena simulata confermata e riprovare {move.uci()}?") != QMessageBox.StandardButton.Yes:
            return
        self.session.recover()
        request = self.session.prepare_robot(move)
        cancelled = Event()
        job = self.executor.submit(resolve_move, request, self.session.arm_pose, cancelled)
        self.preflight = (move, request, job, cancelled)
        self.notify(f"Nuova verifica della traiettoria · {move.uci()}.")

    def claim(self):
        self.unlocked()
        game = self.session.game
        board = game.board
        intended = None
        if not (board.is_repetition(3) or board.is_fifty_moves()) and board.can_claim_draw():
            raw, ok = QInputDialog.getText(self, "Reclamo di patta", "Mossa che intendi giocare")
            if not ok:
                return
            try:
                intended = board.parse_san(raw.strip())
            except ValueError:
                raise ValueError("Inserisci una mossa legale per reclamare la patta.") from None
        game.claim_draw(intended)
        if self.autonomy:
            self.autonomy.finish()
        self.notify(self.session.game.status)

    def manual_unlock(self):
        self.unlocked()
        if self.autonomy:
            raise ValueError("Il controllo manuale è sospeso durante il ciclo ottico.")

    def jog(self):
        self.manual_unlock()
        self.session.manual(*(field.value() for field in self.xyz))
        self.notify("Posizionamento manuale in corso.")

    def copy_joints(self):
        if not self.session.robotics_ready:
            return
        for field, slider, value, (lo,hi) in zip(self.joints,self.joint_sliders,self.session.arm_pose.joints,
                                                self.session.profile.arm.limits):
            field.blockSignals(True)
            slider.blockSignals(True)
            field.setRange(degrees(lo),degrees(hi))
            field.setValue(degrees(value))
            slider.setRange(round(degrees(lo)*10),round(degrees(hi)*10))
            slider.setValue(round(degrees(value)*10))
            field.blockSignals(False)
            slider.blockSignals(False)

    def jog_joints(self):
        self.manual_unlock()
        target = tuple(min(hi,max(lo,radians(field.value()))) for field,(lo,hi) in
                       zip(self.joints,self.session.profile.arm.limits))
        self.session.manual_joints(target)
        self.notify("Movimento articolare verificato.")

    def move_gripper(self, closing: bool):
        self.manual_unlock()
        angle = self.session.profile.arm.limits[5][int(closing)]
        self.session.manual_joints((*self.session.arm_pose.joints[:5],angle))

    def home(self):
        self.manual_unlock()
        self.session.home()
        self.notify("Ritorno alla posa Home virtuale.")

    def toggle_pause(self):
        if self.autonomy:
            self.autonomy.pause()
            if self.autonomy.phase is Phase.PAUSED and self.visual_inventory is not None:
                if self.visual_batch is not None:
                    self.visual_batch.cancel()
                    self.visual_batch = None
                self.visual_frames.clear()
            elif self.visual_inventory is not None:
                self.queue_virtual(self.visual_inventory)
            self.clock.timestamp = None
            self.optics.status.setText(self.autonomy.phase.value)
            return
        if self.session.fault:
            raise ValueError("Ripristina la scena prima di riprendere.")
        self.session.paused = not self.session.paused
        self.clock.timestamp = None
        self.notify("Simulazione in pausa." if self.session.paused else "Simulazione ripresa.")
        if (not self.session.paused and not self.session.active and self.session.human_color is None
                and self.automatic.isChecked() and not self.session.game.finished and not self.future and not self.preflight):
            self.request_reply()

    def step_motion(self):
        (self.autonomy or self.session).step()
        self.notify("Fase simulata completata.")

    def make_robot_configuration_selector(self) -> QComboBox:
        selector = QComboBox()
        selector.setAccessibleName("Configurazione robotica")
        for key, label in CONFIGURATIONS:
            selector.addItem(label, key)
        selector.setCurrentIndex(selector.findData(self.session.profile.configuration))
        selector.currentIndexChanged.connect(lambda index: self.choose_robot_configuration(selector.itemData(index)))
        return selector

    def choose_robot_configuration(self, configuration: str) -> None:
        self.action(lambda: self.switch_robot_configuration(configuration))
        self.sync_robot_selector()

    def sync_robot_selector(self) -> None:
        profile = self.session.profile
        for selector in (self.robot_configuration, self.simulator_configuration, self.preview_configuration):
            previous = selector.blockSignals(True)
            selector.setCurrentIndex(selector.findData(profile.configuration))
            selector.blockSignals(previous)
        self.hardware.preset.setEnabled(profile.configuration == "DESKTOP")
        self.printed_button.setVisible(profile.configuration == PRINTED)
        self.hybrid_button.setVisible(profile.configuration == HYBRID)

    def require_idle_robot_configuration(self) -> None:
        if self.teach.robot is not None and self.teach.robot.busy:
            raise ValueError("Arresta Teach & Playback prima di cambiare configurazione.")
        if (self.future or self.preflight or self.visual_batch or self.visual_frames
                or self.session.active or self.session.pending is not None):
            raise ValueError("Attendi il calcolo o il movimento prima di cambiare configurazione.")
        if (self.calibrating_robot or self.hardware.future is not None or self.autonomy or self.physical
                or self.session.sim.held is not None
                or (self.session.game.board.move_stack and not self.session.digital
                    and not self.session.game.finished and not self.session.fault)):
            raise ValueError("Arresta la sessione robotica e termina la calibrazione prima del cambio.")

    def switch_robot_configuration(self, configuration: str, *, persist: bool = True) -> None:
        active = self.session.profile
        configuration = configuration_id(configuration)
        if configuration not in self.robot_profiles:
            raise ValueError("Configurazione robotica sconosciuta o mancante.")
        if active.configuration == configuration:
            return
        self.require_idle_robot_configuration()
        if self.session.game.board.move_stack:
            if QMessageBox.question(self, "Cambia configurazione", "Aprire una nuova scena robotica? "
                                    "Salva prima la partita confermata se vuoi riaprirla.") != QMessageBox.StandardButton.Yes:
                raise ValueError("Cambio di configurazione annullato.")
        profile = self.robot_profiles[configuration]
        session = Session(profile=profile, human_color=self.session.human_color, digital=self.session.digital)
        self.robot_profiles[active.configuration] = active
        self.replace(session, keep_source=True)
        if persist:
            self.save_preferences(quiet=True)
        self.notify(f"Configurazione attiva · {configuration}.")
        self.refresh()

    def bind_teach(self):
        return self.teach.bind(self.session.profile)

    def open_teach(self):
        from .teach_qt import TeachDialog

        if self.teach_dialog is None:
            try:
                self.teach_dialog = TeachDialog(self)
            except ValueError as error:
                self.notify(str(error), "Errore")
                return
        self.teach_dialog.show()
        self.teach_dialog.raise_()
        self.teach_dialog.activateWindow()

    def open_robot_web(self) -> None:
        if self.robot_web is None:
            self.robot_web = RobotWebView(self, self.switch_robot_configuration)
        QDesktopServices.openUrl(QUrl(self.robot_web.url))

    def open_coach(self):
        self.tabs.setCurrentWidget(self.coach)

    def coach_web_snapshot(self) -> dict[str, str]:
        return self.coach.web_snapshot()

    def online_safety(self, locked):
        if locked:
            self.board.selected = None
            self.probe_timer.stop()
            if self.engine_probe:
                self.engine_probe[2].cancel()
                self.engine_probe[1].cancel()
                self.engine_probe = None
            if self.future:
                if self.engine_cancellation:
                    self.engine_cancellation.cancel()
                self.future.cancel()
                self.future = self.engine_cancellation = None
            if self.preflight:
                self.preflight[3].set()
                self.preflight[2].cancel()
                self.preflight = None
            self.voice_panel.discard_coach_audio()
        else:
            self.schedule_probe()
        self.archive.set_locked(locked)
        self.analysis.set_locked(locked)
        self.clock.timestamp = None
        self.coach.sync()
        self.refresh()

    def open_robot_diagnostics(self):
        from .robot_diagnostics_views import DiagnosticsDialog

        if self.diagnostics_dialog is None:
            self.diagnostics_dialog = DiagnosticsDialog(self)
        self.diagnostics_dialog.show()
        self.diagnostics_dialog.raise_()
        self.diagnostics_dialog.activateWindow()

    def connect_guided_emulator(self):
        diagnostics = self.robot_diagnostics
        diagnostics.configure("emulator", diagnostics.port, "normal")
        diagnostics.connect()

    def guided_state(self):
        self.bind_teach()
        return self.guided.snapshot()

    def check_guided_signature(self, signature):
        self.bind_teach()
        if signature != self.teach.signature:
            raise ValueError("Configurazione o geometria cambiata. Aggiorna il pannello di calibrazione.")

    def guided_export(self, signature):
        self.check_guided_signature(signature)
        if self.guided.draft.step is None:
            raise ValueError("Inizia o riprendi la calibrazione.")
        return self.guided.mapping(calibrated=self.guided.draft.saved)

    def run_guided(self, action, fields, *, web=False):
        self.check_guided_signature(fields.get("signature"))
        if action == "configuration":
            if web and self.session.game.board.move_stack:
                raise ValueError("Termina la partita nel desktop prima del cambio di configurazione.")
            self.switch_robot_configuration(fields.get("configuration", ""))
            self.bind_teach()
            return f"Configurazione attiva · {self.session.profile.configuration}."
        return self.guided.dispatch(action, fields)

    def open_guided_calibration(self):
        from .guided_calibration_views import GuidedCalibrationDialog

        if self.guided_dialog is None:
            try:
                self.bind_teach()
                self.guided_dialog = GuidedCalibrationDialog(self)
            except ValueError as error:
                self.notify(str(error), "Errore")
                return
        self.guided_dialog.show()
        self.guided_dialog.raise_()
        self.guided_dialog.activateWindow()

    def show_printed_frame(self) -> None:
        from .robotics.printed_controls import show_panel

        show_panel(self)

    def show_hybrid_frame(self) -> None:
        from .robotics.hybrid_controls import show_panel

        show_panel(self)

    def sync_hybrid_display(self):
        for view in (self.bench, self.large_bench):
            view.hybrid_display = self.hybrid_display
            view.update()

    def apply_hybrid_controls(self, submitted, *, reset=False):
        self.require_idle_robot_configuration()
        active = self.session.profile
        profile, display = edited_profile(active, self.hybrid_display, submitted, reset=reset)
        if profile != active:
            self.apply_profile(profile)
        self.hybrid_display = display
        self.sync_hybrid_display()
        if self.preferences is not None:
            self.save_preferences(quiet=True)
        return "Profilo nominale Hybrid ripristinato." if reset else "Profilo Hybrid applicato."

    def show_robot_comparison(self) -> None:
        report = ("hardware/desktop/lateral_500/FATTIBILITA.md"
                  if self.session.profile.configuration == LATERAL
                  else "docs/common/ROBOT_CONFIGURATION_COMPARISON.md")
        show_report(self, report, "Confronto configurazioni robotiche")

    def apply_profile(self, profile: MotionProfile):
        self.unlocked()
        if profile.configuration != self.session.profile.configuration:
            raise ValueError("Usa il selettore prima di applicare un profilo di un’altra configurazione.")
        if profile.hybrid_frame is not None or profile.configuration == LATERAL:
            self.require_idle_robot_configuration()
        self.replace(Session(self.session.game,profile,self.session.human_color,digital=self.session.digital,
                             stock=None if self.session.digital else self.session.confirmed),keep_clock=True)
        if self.preferences is not None:
            self.save_preferences(quiet=True)
        self.notify("Profilo virtuale applicato.")
        self.refresh()

    def preview_path(self, path: tuple[Point,...], profile: MotionProfile):
        dialog = QDialog(self)
        dialog.setWindowTitle("Traiettoria calcolata · profilo analizzato")
        dialog.resize(900,620)
        layout = QVBoxLayout(dialog)
        preview = BenchViewport(Session(profile=profile))
        preview.set_planned(path)
        layout.addWidget(preview,1)
        layout.addWidget(button("Chiudi",dialog.accept))
        dialog.exec()
        dialog.deleteLater()

    def replace(self, new_session: Session, *, keep_clock: bool = False, keep_source: bool = False) -> None:
        if hasattr(self, "archive") and new_session.game is not self.session.game:
            # La partita sostituita resta nell'archivio: conclusa oppure «interrotta» e recuperabile.
            self.archive.close_local()
        if new_session.profile != self.session.profile:
            if self.teach.robot is not None:
                self.teach.robot.stop()
            self.robot_diagnostics.invalidate_virtual_sample()
        clock = self.clock if keep_clock else ChessClock.from_settings(new_session.game.settings)
        if self.autonomy:
            self.cancel_work()
            self.autonomy.close()
            self.autonomy = None
            self.play_camera.hide()
        self.physical = None
        self.coach_observation = None
        self.optics.physical_active = False
        self.optics.observed_board.deduced = {}
        self.optics.observed_board.move = self.optics.preview.last_move = None
        self.optics.observed_board.capture = self.optics.preview.capture_square = None
        self.physical_message = ""
        if not keep_source:
            self.optics.stop()
        self.optics.observed = None
        if self.session.human_color != new_session.human_color:
            self.board.orientation = None
        self.stop_replay()
        self.recorder.reset()
        self.session = new_session
        self.assign_opponent(new_session.game)
        self.voice_panel.reset_game(new_session.game)
        self.clock = clock
        self.clock.timestamp = None
        self.board.selected = None
        for widget in (self.board, self.bench, self.large_bench):
            widget.session = new_session
        self.bench.set_planned(None)
        self.bench.set_collision()
        # In digitale i comandi del braccio non mostrano una scena: posizione e giunti restano quelli precedenti.
        if new_session.robotics_ready:
            for field, value in zip(self.xyz, new_session.sim.position):
                field.setValue(value)
        for slider,field,(lo,hi) in zip(self.joint_sliders,self.joints,new_session.profile.arm.limits):
            slider.setRange(round(degrees(lo)*10),round(degrees(hi)*10))
            field.setRange(degrees(lo),degrees(hi))
        self.large_bench.set_planned(None)
        self.large_bench.set_collision()
        self.copy_joints()
        self.hardware.active = new_session.profile
        self.robot_profiles[new_session.profile.configuration] = new_session.profile
        self.sync_robot_selector()
        if new_session.profile.configuration != "DESKTOP":
            self.hardware.preset.setCurrentIndex(0)
        if self.hardware.preset.currentIndex() == 0:
            self.hardware.set_profile(new_session.profile)
        self.history_key = None
        self.coach.sync()
        self.update_play_scene()

    def interrupted_by_replacement(self) -> list[str]:
        """Lavori del banco virtuale che una nuova partita interrompe."""
        work = []
        if self.preflight is not None:
            work.append(f"la verifica della traiettoria di {self.preflight[0].uci()}")
        if self.future is not None:
            work.append("il calcolo di Stockfish")
        if self.visual_batch is not None or self.visual_frames:
            work.append("la lettura ottica virtuale")
        if self.session.active or self.session.pending is not None:
            work.append("il movimento simulato del braccio")
        if self.session.fault:
            work.append("l’arresto del banco simulato")
        return work

    def can_replace(self) -> bool:
        """Conferma la sostituzione della partita. Con il solo banco virtuale, interrompe anche i calcoli e gli arresti."""
        if self.physical is not None or self.autonomy is not None:
            # Physical play keeps the strict rule: the real board must be settled first.
            self.unlocked()
            work = []
        else:
            work = self.interrupted_by_replacement()
        if not work and not self.session.game.board.move_stack:
            return True
        text = "Sostituire la partita aperta? Le mosse non salvate andranno perse."
        if work:
            text = (f"Sostituire la partita aperta? Verrà interrotto {', '.join(work)}. "
                    "Il banco simulato ripartirà dalla posizione iniziale e le mosse non salvate andranno perse.")
        if QMessageBox.question(self, "Sostituire la partita?", text) != QMessageBox.StandardButton.Yes:
            return False
        if work:
            # Only virtual work: cancelled searches end on their own and their results are discarded.
            self.stop_replay()
            self.cancel_work()
            if self.session.active:
                self.session.stop("Partita sostituita.")
        return True

    def open_new_game(self):
        """Finestra «Nuova partita»: modalità, avversario con Elo, colore, tempo e Allenatore."""
        fair_play.require_local()
        dialog = NewGameDialog(self.next_config(), self.engine_caps, self, engine_name=self.engine_name)
        self.new_game_dialog = dialog
        try:
            if not dialog.exec():
                return
            config = dialog.config()
        finally:
            self.new_game_dialog = None
            dialog.deleteLater()
        self.apply_next_config(config)
        if self.preferences is not None:
            self.save_preferences(quiet=True)
        self.new_game(config)

    def next_config(self) -> GameConfig:
        """Configurazione della prossima partita secondo le Impostazioni (ultima scelta memorizzata)."""
        color = {0: "white", 1: "black", 3: "random"}.get(self.game_mode.currentIndex(), WHITE)
        return GameConfig(mode=self.next_mode.currentData(), configuration=self.session.profile.configuration,
                          level=self.difficulty.level_key() or "intermediate", custom_elo=self.difficulty.custom_elo(),
                          legacy_skill=self.difficulty.legacy_skill, color=color,
                          minutes=self.clock_minutes.value(),
                          increment=self.clock_increment.value() if self.clock_minutes.value() else 0,
                          coach=self.next_coach.isChecked())

    def apply_next_config(self, config: GameConfig) -> None:
        self.next_mode.setCurrentIndex(max(0, self.next_mode.findData(config.mode)))
        self.difficulty.set_choice(config.level, config.custom_elo, config.legacy_skill)
        self.game_mode.setCurrentIndex({"white": 0, "black": 1, "random": 3}[config.color])
        self.clock_minutes.setValue(config.minutes)
        self.clock_increment.setValue(config.increment)
        self.next_coach.setChecked(config.coach)

    def opponent_settings(self, strength: Strength | None = None) -> dict:
        """Avversario fissato all'inizio della partita: forza, parametri di ricerca e versione del motore."""
        strength = strength or self.difficulty.strength()
        return {"opponent": strength.to_settings(), "engine_search": search_settings(strength),
                "engine_name": self.engine_name, "difficulty_changes": []}

    def assign_opponent(self, game: Game) -> None:
        """Una partita nuova senza avversario fissato riceve il livello scelto, prima della prima mossa."""
        if "opponent" in game.settings or game.board.move_stack:
            return
        try:
            game.settings.update(self.opponent_settings())
        except DifficultyError:
            pass

    def game_strength(self) -> Strength:
        """Forza della partita in corso. Le partite precedenti alla 0.4.9 ricevono il livello scelto ora."""
        settings = self.session.game.settings
        try:
            strength = Strength.from_settings(settings.get("opponent"))
        except DifficultyError:
            strength = None
        if strength is None:
            strength = self.difficulty.strength()
            settings.update(self.opponent_settings(strength))
        return strength

    def opponent_text(self) -> str:
        """Avversario, livello con Elo, modalità e colore della partita in corso."""
        settings = self.session.game.settings
        try:
            strength = Strength.from_settings(settings.get("opponent"))
        except DifficultyError:
            strength = None
        name = settings.get("engine_name") or self.engine_name
        if strength is None:
            try:
                level = f"{self.difficulty.strength().label} · dalla prossima risposta"
            except DifficultyError as exc:
                level = str(exc)
        else:
            level = strength.label
        if settings.get("difficulty_changes"):
            level += " · difficoltà variabile"
        if self.physical:
            mode = MODE_STATUS[PHYSICAL]
        elif self.session.digital:
            mode = MODE_STATUS[DIGITAL]
        else:
            mode = f"{MODE_STATUS[ROBOT]} · {dict(CONFIGURATIONS)[self.session.profile.configuration]}"
        human = self.session.human_color
        side = "Computer contro computer" if human is None else f"Giochi con il {'Bianco' if human else 'Nero'}"
        # Testo breve nella colonna (la modalità è anche nella barra superiore); dettagli nel suggerimento.
        self.local_difficulty.setToolTip(f"{name}\n{level}\n{mode}\n{side}")
        return f"{name} · {level}"

    def change_difficulty(self):
        """Cambia il livello durante la partita, con conferma; la partita risulta a difficoltà variabile."""
        fair_play.require_local()
        game = self.session.game
        dialog = QDialog(self)
        dialog.setWindowTitle("Livello dell'avversario")
        layout = QVBoxLayout(dialog)
        selector = DifficultySelector(self.engine_caps)
        current = self.game_strength()
        if current.kind == "skill":
            selector.set_choice("legacy", self.difficulty.custom_elo(), current.skill)
        else:
            selector.set_choice(current.level, current.elo or self.difficulty.custom_elo())
        layout.addWidget(selector)
        note = QLabel("Il nuovo livello vale dalla prossima risposta di Stockfish; una ricerca già avviata non "
                      "cambia. Una partita con più livelli è registrata come «difficoltà variabile», senza un "
                      "unico Elo." if game.board.move_stack and not game.finished else
                      "Il livello vale per questa partita e per le successive.")
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Applica")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        accepted = dialog.exec()
        choice = (selector.level_key(), selector.custom_elo(), selector.legacy_skill)
        try:
            strength = selector.strength() if accepted else None
        finally:
            dialog.deleteLater()
        if strength is None or strength == current:
            return
        self.apply_difficulty_change(strength, choice)

    def apply_difficulty_change(self, strength: Strength, choice: tuple, *, confirm: bool = True) -> None:
        game = self.session.game
        settings = game.settings
        current = self.game_strength()
        playing = bool(game.board.move_stack) and not game.finished
        if playing and confirm and QMessageBox.question(
                self, "Cambiare livello?", f"Passare da «{current.short}» a «{strength.short}» durante la partita? "
                "La partita sarà registrata con difficoltà variabile.") != QMessageBox.StandardButton.Yes:
            return
        if playing:
            settings.setdefault("difficulty_changes", []).append(
                {"ply": len(game.board.move_stack), "from": current.to_settings(), "to": strength.to_settings()})
        settings["opponent"] = strength.to_settings()
        settings["engine_search"] = search_settings(strength)
        self.difficulty.set_choice(*choice)
        if self.preferences is not None:
            self.save_preferences(quiet=True)
        self.notify(f"Avversario · {strength.short}" + (" · dalla prossima risposta" if playing else ""))
        self.refresh()

    def new_game(self, config: GameConfig | None = None):
        observe = config is None and self.game_mode.currentIndex() == 2
        config = config or self.next_config()
        strength = strength_from(config, self.engine_caps)
        if config.mode == PHYSICAL:
            self.start_physical_mode(config)
            return
        profile = self.session.profile
        if config.mode == ROBOT and config.configuration != profile.configuration:
            if config.configuration not in self.robot_profiles:
                raise ValueError("Configurazione robotica sconosciuta o mancante.")
            self.require_robot_tools_idle()
            profile = self.robot_profiles[config.configuration]
        if not self.can_replace():
            return
        human = None if observe else human_color(config.color)
        settings = {"human": human, "clock": config.minutes * 60,
                    "increment": config.increment if config.minutes else 0, "game_mode": config.mode,
                    **self.opponent_settings(strength)}
        self.replace(Session(Game(settings=settings), profile, human, digital=config.mode == DIGITAL))
        self.coach.active.setChecked(config.coach)
        self.apply_auto_preview()
        self.voice_panel.new_game()
        self.tabs.setCurrentWidget(self.play_page)
        side = "" if human is None else f" · giochi con il {'Bianco' if human else 'Nero'}"
        self.notify(f"Nuova partita · {MODE_STATUS[config.mode]} · {self.engine_name} {strength.short}{side}.")
        if human != chess.WHITE and self.automatic.isChecked():
            self.request_reply()

    def start_physical_mode(self, config: GameConfig) -> None:
        """Scacchiera fisica assistita: parte subito se la webcam ha già confermato la posizione iniziale,
        altrimenti porta in Visione AI. La webcam non viene mai accesa automaticamente."""
        if self.optics.assisted_camera and self.optics.ready_at is not None and not self.physical:
            if not self.can_replace():
                return
            self.begin_physical(human_color(config.color))
            self.coach.active.setChecked(config.coach)
            return
        self.tabs.setCurrentWidget(self.optics)
        self.notify("Scacchiera fisica: avvia la webcam in Visione AI e disponi i 32 pezzi nella posizione "
                    "iniziale. Le scelte di avversario, colore e tempo sono memorizzate.")

    def require_robot_tools_idle(self) -> None:
        if self.teach.robot is not None and self.teach.robot.busy:
            raise ValueError("Arresta Teach & Playback prima di cambiare configurazione.")
        if self.calibrating_robot or self.hardware.future is not None:
            raise ValueError("Termina la calibrazione o l’analisi hardware prima di cambiare configurazione.")

    def open_game(self):
        if self.physical is not None or self.autonomy is not None:
            self.unlocked()
        path, _ = QFileDialog.getOpenFileName(self, "Apri partita", self.files_folder.text(), "Partita (*.json)")
        if path:
            game = Game.load(Path(path))
            archived_configuration = configuration_id((game.physical_profile or {}).get("configuration", "DESKTOP"))
            if archived_configuration != self.session.profile.configuration and (game.physical_profile is not None or not game.settings.get("digital")):
                raise ValueError(f"L’archivio appartiene a {archived_configuration}. Seleziona tale configurazione prima di aprirlo.")
            if game.settings.get("physical_assisted") is True:
                human = archived_color(game.settings)
                if human is None:
                    raise ValueError("La partita fisica richiede il colore del giocatore.")
                if not isinstance(game.physical_profile, dict):
                    raise ValueError("La partita fisica non contiene il profilo robotico.")
                try:
                    profile = MotionProfile.from_mapping(game.physical_profile)
                except TypeError as exc:
                    raise ValueError("Il profilo robotico della partita fisica non è valido.") from exc
                stock = PhysicalInventory.load(game.physical,game.board,profile)
                physical = PhysicalGame(game,human,profile,stock,mirror=game.settings.get("physical_mirror") is True)
                if (pending := game.settings.get("physical_reply")) and not game.finished:
                    physical.request(game.board.parse_uci(pending))
                if self.can_replace():
                    self.replace(Session(game,profile,human,digital=True),keep_source=True)
                    self.attach_physical(physical)
                    self.notify("Partita fisica ripristinata. Mostra la posizione confermata alla webcam.")
                return
            try:
                profile = None if game.physical_profile is not None else self.session.profile
                loaded = Session(game,profile,archived_color(game.settings))
            except InventoryError as exc:
                if QMessageBox.question(self,"Apri in digitale?",str(exc)) != QMessageBox.StandardButton.Yes:
                    return
                loaded = Session(game,self.session.profile,archived_color(game.settings),digital=True)
            if self.can_replace():
                self.replace(loaded)
                self.notify("Partita ripristinata.")

    def resume_archived_game(self, archived: dict) -> None:
        """Riprende nella Partita locale una partita RoboChess interrotta, conservandone l'identificativo."""
        if archived["platform"] != "local" or archived["completion"] not in ("interrupted", "in_progress"):
            raise ValueError("Si possono riprendere solo le partite locali interrotte.")
        if archived["user_color"] is None:
            human = None
        else:
            human = chess.WHITE if archived["user_color"] == "white" else chess.BLACK
        board = chess.Board(archived["initial_fen"] or chess.STARTING_FEN)
        for uci in archived["moves"]:
            board.push(chess.Move.from_uci(uci))
        settings = {"human": human, "archive_id": archived["uid"]}
        if archived["time_initial_s"]:
            settings["clock"] = archived["time_initial_s"]
        digital = archived["mode"] != "simulation"
        settings["digital"] = digital
        game = Game(board=board, settings=settings)
        if not self.can_replace():
            return
        try:
            loaded = Session(game, self.session.profile, human, digital=digital)
        except InventoryError:
            loaded = Session(game, self.session.profile, human, digital=True)
            digital = True
        self.replace(loaded)
        self.tabs.setCurrentWidget(self.play_page)
        note = " in modalità digitale" if digital and archived["mode"] != "digital" else ""
        self.notify(f"Partita archiviata ripresa{note} · {len(archived['moves'])} semimosse.")

    def continue_digital(self):
        if self.physical:
            physical = self.physical
            question = ("Passare al gioco digitale conservando le mosse confermate?" +
                        (f" Verrà giocata la risposta Stockfish {physical.requested.uci()}."
                         if physical.requested else ""))
            if QMessageBox.question(self,"Continua in digitale?",question) != QMessageBox.StandardButton.Yes:
                return
            self.cancel_work()
            for key in ("physical_assisted","physical_reply","physical_mirror"):
                physical.game.settings.pop(key,None)
            if physical.requested and not physical.game.finished:
                physical.game.commit(physical.requested)
            self.replace(self.session,keep_clock=True)
            self.tabs.setCurrentWidget(self.play_page)
            self.notify("Partita digitale · cronologia conservata.")
            return
        if self.session.digital:
            raise ValueError("La partita è già senza robot.")
        if self.autonomy:
            raise ValueError("Arresta il ciclo ottico virtuale prima di passare alla partita senza robot.")
        game = self.session.game
        busy = (self.session.active or self.session.pending is not None or self.preflight is not None
                or self.future is not None)
        # Solo dopo un arresto la mossa già calcolata e mostrata può essere giocata, su conferma esplicita.
        move = self.session.failed_robot_move if self.session.fault else None
        message = "Passare alla partita senza robot conservando le mosse confermate, la cronologia e i cronometri?"
        if move is not None and move in game.board.legal_moves and not game.finished and not busy:
            message += f" Verrà giocata la mossa Stockfish {move.uci()} già calcolata."
        else:
            move = None
        if busy:
            message += (" Il calcolo o il movimento simulato in corso viene arrestato e non sarà registrato: "
                        "Stockfish ricalcolerà la risposta dalla posizione confermata.")
        if QMessageBox.question(self,"Passare alla partita senza robot?",
                                message) != QMessageBox.StandardButton.Yes:
            return
        self.cancel_work()
        if self.session.active or self.session.pending is not None:
            self.session.stop("Passaggio alla partita senza robot.")
        game.settings["game_mode"] = DIGITAL
        game.settings.setdefault("mode_changes", []).append(
            {"ply": len(game.board.move_stack), "from": ROBOT, "to": DIGITAL})
        digital = Session(game,self.session.profile,self.session.human_color,digital=True)
        if move is not None:
            digital.start_robot(move)
        self.replace(digital,keep_clock=True)
        self.notify(f"Partita senza robot · Stockfish ha giocato {move.uci()}." if move else
                    "Partita senza robot · cronologia conservata.")
        if (move is None and not game.finished and game.board.turn != self.session.human_color
                and self.automatic.isChecked()):
            self.request_reply()

    def save_game(self):
        interrupted = self.session.robot_interruption() is not None
        if not interrupted or self.future or self.preflight or self.visual_batch or self.visual_frames:
            self.unlocked()
        path, _ = QFileDialog.getSaveFileName(self, "Salva partita", self.output_path("partita.json"), "Partita (*.json)")
        if path:
            self.session.game.settings.update(human=self.session.human_color, clock=self.clock.initial,
                                              remaining=self.clock.remaining.copy())
            if self.physical:
                game = self.session.game
                pending = self.physical.requested
                game.settings.update(digital=True,physical_assisted=True,physical_mirror=self.physical.mirror,
                                     physical_reply=pending.uci() if pending else None)
                game.physical = self.physical.stock.dump()
                game.physical_profile = asdict(self.physical.profile)
                game.save(Path(path))
            elif interrupted:
                self.session.save_interrupted(Path(path))
            else:
                self.session.save(Path(path))
            self.notify("Posizione confermata e stato dell’interruzione salvati." if interrupted
                        else "Partita salvata.")

    def export_profile(self):
        path, _ = QFileDialog.getSaveFileName(self, "Esporta profilo", "banco.json", "Profilo (*.json)")
        if path:
            self.session.profile.save(Path(path))

    def import_profile(self):
        self.unlocked()
        path, _ = QFileDialog.getOpenFileName(self, "Carica profilo", "", "Profilo (*.json)")
        if path:
            self.apply_profile(MotionProfile.load(Path(path)))
            self.notify("Profilo verificato e applicato alla scena.")

    def calibrate(self):
        self.unlocked()
        profile = self.session.profile
        dialog = QDialog(self)
        dialog.setWindowTitle("Calibrazione virtuale · centri in mm")
        grid = QGridLayout(dialog)
        fields = []
        for idx, axis in enumerate("XYZ", 1):
            grid.addWidget(QLabel(axis), 0, idx)
        for row, square in enumerate((chess.A1, chess.H1, chess.A8), 1):
            grid.addWidget(QLabel(chess.square_name(square)), row, 0)
            triple = []
            for col, value in enumerate(profile.square_xyz(square), 1):
                field = number(value)
                grid.addWidget(field, row, col)
                triple.append(field)
            fields.append(triple)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Apply).setText("Applica")
        buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(dialog.accept)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Annulla")
        buttons.rejected.connect(dialog.reject)
        grid.addWidget(buttons, 4, 0, 1, 4)
        self.calibrating_robot = True
        try:
            accepted = dialog.exec()
        finally:
            self.calibrating_robot = False
        points = [tuple(field.value() for field in row) for row in fields]
        dialog.deleteLater()
        if accepted:
            calibrated = profile.calibrated(*points)
            self.apply_profile(calibrated)
            self.notify("Calibrazione virtuale applicata. Esporta il profilo per conservarla.")

    def refresh(self):
        # In digitale il simulatore non esiste: nessun accesso che lo crei.
        sim = self.session.sim if self.session.robotics_ready else None
        game = self.session.game
        self.voice_panel.sync_game()
        if fair_play.active:
            mode = FAIR_PLAY_MESSAGE
        elif self.tabs.currentWidget() is self.online:
            mode = "Online"
        elif self.physical:
            mode = "Scacchiera fisica · webcam"
        else:
            mode = ("Senza robot · Digitale" if self.session.digital else
                    "Con robot · Simulazione · 32 pezzi")
        self.mode_label.setText(mode)
        if self.bench.isHidden() != self.session.digital:
            self.bench.setVisible(not self.session.digital)
            # The splitter around the scene sized itself while empty: recompute it before the next frame.
            self.play_scene.refresh()
        self.board.setEnabled(not fair_play.active)
        self.update_play_scene()
        self.tabs.setTabEnabled(self.tabs.indexOf(self.robot_page),not self.session.digital)
        self.sidebar.sync(self.tabs)
        self.dashboard_actions[-1].setEnabled(not self.session.digital)
        self.dashboard_actions[3].setEnabled(not fair_play.active)
        self.dashboard_actions[4].setEnabled(not fair_play.active)
        self.coach_action.setEnabled(not fair_play.active)
        self.digital_continue.setVisible(not self.session.digital and not self.autonomy and (
            bool(self.session.fault) or bool(game.board.move_stack) and not game.finished))
        self.turn.setText("Arresto attivo" if self.session.fault else game.status)
        self.local_difficulty.setText(self.opponent_text())
        shown = not fair_play.active and not (self.physical and self.physical.mirror)
        self.local_difficulty.setVisible(shown)
        self.level_button.setVisible(shown)
        self.level_button.setEnabled(not game.finished)
        if self.physical:
            message = self.physical_message or self.physical.phase.value
        elif self.session.fault:
            message = self.session.fault
        elif self.future:
            message = "Stockfish sta analizzando la posizione."
        elif self.preflight:
            message = "Verifica della traiettoria."
        elif self.session.active:
            message = "In pausa" if self.session.paused else sim.phase if sim.active else "Movimento articolare"
        elif game.finished:
            message = "Partita conclusa."
        elif fair_play.active:
            message = FAIR_PLAY_MESSAGE
        elif game.board.turn == self.session.human_color:
            message = "Seleziona un pezzo e la sua destinazione."
        else:
            message = "Stockfish è pronto per l’analisi."
        self.prompt.setText(message)
        failure = self.session.robot_path_failure
        margin = self.session.robot_path_margin
        if failure and self.session.fault:
            constraints = ", ".join(failure["vincoli"])
            detail = " · ".join(filter(None, (failure["fase"], constraints)))
        elif margin:
            joint, angle, phase = margin
            detail = f"Margine minimo {angle:.1f}° · {joint} · {phase}"
        else:
            detail = ""
        self.robot_plan_detail.setText(detail)
        self.robot_plan_detail.setVisible(bool(detail))
        self.reply_button.setEnabled(not (fair_play.active or self.session.fault or self.session.active or self.future or
                                         self.preflight or game.finished or game.board.turn == self.session.human_color
                                         or self.physical and (self.physical.paused or
                                                               self.physical.phase is not PhysicalPhase.ENGINE)))
        history_key = (id(game), len(game.board.move_stack))
        if history_key != self.history_key:
            self.history_key = history_key
            self.log.setRowCount(0)
            board = game.board.root()
            digital_captures = []
            for move in game.board.move_stack:
                if board.turn or not self.log.rowCount():
                    row = self.log.rowCount()
                    self.log.insertRow(row)
                    self.log.setItem(row, 0, QTableWidgetItem(str(board.fullmove_number)))
                item = QTableWidgetItem(board.san(move))
                self.log.setItem(self.log.rowCount()-1, 1 if board.turn else 2, item)
                if self.session.digital:
                    square = move.to_square
                    if board.is_en_passant(move):
                        square += -8 if board.turn else 8
                    if captured := board.piece_at(square):
                        digital_captures.append(captured.unicode_symbol())
                board.push(move)
            if game.board.move_stack:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                item.setToolTip("Ultima mossa confermata")
            self.log.scrollToBottom()
            if self.physical:
                captured = [r.piece.unicode_symbol() for r in self.physical.stock.records if r.state is PieceState.STORED]
                self.captured_text.setText("Scacchiera fisica · 32 originali\nCatturati  " + (" ".join(captured) or "—"))
            elif self.session.digital:
                self.captured_text.setText("Catturati  " + (" ".join(digital_captures) or "—"))
            else:
                captured = [r.piece.unicode_symbol() for r in sim.stock.records if r.state is PieceState.STORED]
                available = [r.piece.unicode_symbol() for r in sim.stock.records if r.promotable]
                self.captured_text.setText("Catturati  " + (" ".join(captured) or "—") +
                                           "\nRecuperabili per promozione  " + (" ".join(available) or "—"))
        self.pause_button.setText("Riprendi" if self.session.paused else "Pausa")
        self.step_button.setEnabled(self.session.active and not self.session.fault)
        self.refresh_optical_status()
        self.physical_sync_controls()
        if self.tabs.currentWidget() is self.robot_page and sim is not None:
            pose = self.session.arm_pose
            angles = "  ·  ".join(f"{degrees(value):.1f}°" for value in pose.joints[:5])
            self.robot_telemetry.setText(
                "X %.1f   Y %.1f   Z %.1f mm\n" % pose.tcp
                + f"Inclinazione {degrees(pose.tilt):.1f}°\n{angles}\n"
                + ("Pezzo in presa" if sim.held else f"Pinza {degrees(pose.joints[-1]):.1f}°"))
            self.large_bench.update()
        if self.tabs.currentWidget() is self.play_page:
            self.update_local_players()
            self.board.update()
            if self.robot_preview.isVisible():
                # Hidden previews are not painted: the simulation keeps running without them.
                self.refresh_robot_preview()
                self.bench.update()
        profile = self.session.profile
        if self.tabs.currentWidget() is self.calibration_page and self.calibration_key != profile:
            self.calibration_key = profile
            for row, square in enumerate(chess.SQUARES):
                for col,value in enumerate((chess.square_name(square), *(f"{v:.2f}" for v in profile.square_xyz(square)))):
                    self.calibration_table.setItem(row,col,QTableWidgetItem(value))
        if self.tabs.currentWidget() in (self.dashboard,self.diagnostics):
            self.refresh_status()
        if self.tabs.currentWidget() is self.inventory_page:
            self.refresh_inventory()
        if self.tabs.currentWidget() is self.hardware:
            self.hardware.refresh_deposits()
        if self.tabs.currentWidget() is self.online:
            self.online.sync_bench()

    def refresh_inventory(self):
        profile = self.session.profile
        if self.session.digital and self.physical is None:
            key = (None, profile, True, self.session.fault, False)
            if key != self.inventory_key:
                self.inventory_key = key
                self.inventory_table.setRowCount(0)
                self.inventory_summary.setText("Inventario fisico separato dalla partita digitale.")
            return
        sim = self.session.sim
        stock = self.physical.stock if self.physical else sim.stock
        key = (stock,sim.profile,self.session.digital,self.session.fault,self.physical is not None)
        if key == self.inventory_key:
            return
        self.inventory_key = key
        self.inventory_table.setRowCount(0)
        counts = {state:sum(r.state is state for r in stock.records) for state in PieceState}
        available = sum(r.promotable for r in stock.records)
        self.inventory_summary.setText(
            ("Inventario logico della scacchiera fisica · catturati da conservare a lato\n" if self.physical else "")
            +
            f"Originali {len(stock.records)}/32 · Scacchiera {counts[PieceState.BOARD]} · "
            f"Catturati {counts[PieceState.STORED]} · Pedoni ritirati {counts[PieceState.RETIRED]} · "
            f"Recuperabili {available} · Posti liberi {len(sim.profile.deposit_sites)-counts[PieceState.STORED]-counts[PieceState.RETIRED]}"
            + (f"\nVerifica richiesta · {self.session.fault}" if self.session.fault else ""))
        descriptions = ("Pedone","Cavallo","Alfiere","Torre","Donna","Re")
        self.inventory_table.setRowCount(32)
        for row,record in enumerate(stock.records):
            values = (record.identity,"Bianco" if record.piece.color else "Nero",
                      descriptions[record.piece.piece_type-1],record.site,
                      "Catturato · promozione" if record.promotable else record.state.value,
                      *(f"{v:.1f}" for v in record.dimensions(sim.profile)))
            for column,value in enumerate(values):
                self.inventory_table.setItem(row,column,QTableWidgetItem(value))

    def component_states(self) -> dict[str,str]:
        sim = self.session.sim if self.session.robotics_ready else None
        profile = self.session.profile
        survey = self.hardware.result
        stock = sim.stock.records if sim is not None else ()
        in_tray = sum(r.site in profile.deposit_sites for r in stock)
        reachable = (f"{sum(c.static==6 for c in survey.cells)}/64 statiche · "
                     f"{sum(c.transfer for c in survey.cells)}/64 complete"
                     if survey and survey.profile == profile else "Analisi del profilo attivo da eseguire")
        return {"Sistema":self.session.fault or "Pronto", "Stockfish":self.engine_state if self.engine_field.text().strip() else "Da configurare",
                "Simulatore":self.prompt.text(), "Telecamera":"Webcam attiva" if self.optics.live else
                "Sorgente locale" if self.optics.video is not None else
                "Virtuale 3D" if self.autonomy else "Webcam spenta",
                "Visione AI":self.optics.neural_selector.currentText() + " · " + self.optics.analysis_selector.currentText(),
                "Assistente vocale":self.voice_panel.speech_status.text(),
                "Lichess":self.online.controller.connection,
                "Chess.com":"Profili e storico pubblici",
                "Configurazione robotica":dict(CONFIGURATIONS)[profile.configuration],
                "Robot reale":"Disabilitato · collaudo fisico richiesto","Versione":VERSION,
                "Profilo":f"{profile.arm.name} · caselle {profile.square_mm:g} mm",
                "Raggiungibilità":reachable,
                "Inventario":f"32 originali · {len(self.physical.stock.board_view)} sulla scacchiera" if self.physical else
                "Partita senza robot" if self.session.digital or sim is None else
                f"{len(stock)}/32 originali · {len(sim.scene)} sulla scacchiera · "
                f"{sum(r.state is PieceState.STORED for r in stock)} catturati",
                "Depositi":f"{len(profile.deposit_sites)-in_tray} liberi / {len(profile.deposit_sites)}",
                "Ultima collisione":self.collision_summary(),
                "Prove e limiti":"Rapporto delle prove in Diagnostica · verifica fisica pendente",
                "Ciclo ottico":self.autonomy.phase.value if self.autonomy else "Da avviare in Visione AI"}

    def collision_summary(self) -> str:
        hits = [event for event in self.events if event["livello"] == "Errore"
                and "collision" in event["descrizione"].casefold()]
        if not hits:
            return "Nessun evento di collisione"
        return f"{len(hits)} nel registro · {hits[-1]['descrizione']}"

    def refresh_optical_status(self):
        cycle = self.autonomy
        self.optical_toggle.setText("Termina ciclo virtuale" if cycle else "Avvia ciclo virtuale")
        self.optical_toggle.setEnabled(not self.session.digital)
        self.optical_confirm.setEnabled(bool(cycle and cycle.proposal))
        self.optical_inventory.setEnabled(bool(cycle and cycle.initial_verified and
                                               cycle.phase is Phase.WAITING and not self.session.active))
        self.optics.events.setVisible(bool(cycle))
        self.optical_status.setVisible(bool(cycle))
        if cycle:
            self.optics.events.setText("\n".join(f"{e.phase.value} · {e.detail}" if e.detail else e.phase.value
                                                for e in cycle.events[-2:]))
            human = cycle.last_human.uci() if cycle.last_human else "—"
            robot = cycle.last_robot.uci() if cycle.last_robot else "—"
            self.optical_status.setText(f"{cycle.phase.value} · Visione {human} · Stockfish {robot}")

    def refresh_status(self):
        states = self.component_states()
        lines = [f"{event['ora'][11:19]}  {event['livello']}  {event['descrizione']}" for event in reversed(self.events)]
        if self.tabs.currentWidget() is self.dashboard:
            for name, label in self.system_metrics.items():
                status = f"{name}\n{states[name]}"
                if label.text() != status:
                    label.setText(status)
            local = self.session.game
            online = self.online.controller.game
            summary = []
            if local.board.move_stack or local.finished:
                summary.append(f"Locale · {local.status} · {len(local.board.move_stack)} semimosse")
            if online and online.finished:
                summary.append(f"Lichess · {online.result}")
            details = "Partite recenti in questa sessione\n" + "\n".join(summary) if summary else ""
            if details != self.last_game.text():
                self.last_game.setText(details)
            self.last_game.setVisible(bool(details))
            log = "\n".join(lines[:12])
            if log != self.dashboard_events.toPlainText():
                self.dashboard_events.setPlainText(log)
            return
        summary = "\n".join(f"{name} · {state}" for name, state in states.items())
        if summary != self.diagnostics_status.toPlainText():
            self.diagnostics_status.setPlainText(summary)
        choice = self.event_filter.currentText()
        filtered = [line for event,line in zip(reversed(self.events),lines)
                    if self.event_filter.currentIndex()==0 or event["livello"]==choice]
        log = "\n".join(filtered)
        if self.autonomy:
            log += "\n\n" + "\n".join(f"{e.number} · {e.phase.value} · {e.detail}" for e in self.autonomy.events)
        if log != self.diagnostics_view.toPlainText():
            self.diagnostics_view.setPlainText(log)

    def update_dashboard_if_visible(self):
        if self.tabs.currentWidget() is self.dashboard:
            self.refresh_status()

    def export_diagnostics(self):
        path,_ = QFileDialog.getSaveFileName(self,"Esporta diagnostica",self.output_path("diagnostica.json"),"JSON (*.json)")
        if path:
            write_json(Path(path),{"componenti":self.component_states(),"eventi":list(self.events),
                                   "collisione":self.session.collision_point,
                                   "margine_articolare":self.session.robot_path_margin,
                                   "interruzione_robotica":self.session.robot_interruption(),
                                   "ciclo_ottico":[{"ordine":e.number,"fase":e.phase.value,"dettaglio":e.detail}
                                                   for e in self.autonomy.events] if self.autonomy else [],
                                   "inventario":None if self.session.digital else self.session.sim.stock.dump()})
            self.notify("Rapporto diagnostico esportato.")

    def show_test_report(self):
        show_report(self,"docs/prove/TEST_REPORT.md","Rapporto delle prove")

    def export_pgn(self):
        self.unlocked()
        path,_ = QFileDialog.getSaveFileName(self,"Esporta PGN",self.output_path("partita.pgn"),"PGN (*.pgn)")
        if path:
            human = self.session.human_color
            self.session.game.export_pgn(Path(path),"Giocatore" if human is chess.WHITE else "Stockfish",
                                         "Giocatore" if human is chess.BLACK else "Stockfish")
            self.notify("Partita esportata in PGN.")

    def output_path(self,name: str) -> str:
        folder = self.files_folder.text().strip()
        return str(Path(folder)/name) if folder else name

    def change_style(self, _index: int):
        theme = THEMES.get(self.appearance.currentText(), DEFAULT_THEME)
        self.setPalette(qt_palette(theme))
        self.setStyleSheet(stylesheet(theme))
        self.sidebar.update_icons(theme.text)
        self.robot_preview.update_icons(theme.text)
        for control, symbol in ((self.menu_button, "menu"), (self.focus_button, "focus"),
                                (self.settings_button, "settings")):
            control.setIcon(icon(symbol, theme.text))
        for shortcut in self.dashboard_actions:
            shortcut.setIcon(icon(shortcut.property("symbol"), theme.accent))
        for board in (self.board, self.online.board, self.coach.preview, self.physical_board):
            board.coordinate_color = theme.text
            board.update()
        self.archive.apply_theme(theme)
        self.analysis.apply_theme(theme)

    def all_boards(self) -> tuple[BoardView, ...]:
        """Tutte le scacchiere: gioco, online, Allenatore, banco fisico, archivio e analisi."""
        boards = (self.board, self.online.board, self.coach.preview, self.physical_board, *self.archive.boards)
        return tuple(dict.fromkeys(boards))

    def change_graphics(self) -> None:
        """Applica grafica e animazioni a tutte le scacchiere; la partita non cambia."""
        self.graphics = self.graphics_panel.settings()
        self.board_view_toggle.set_mode(self.graphics.view)
        for board in self.all_boards():
            board.apply_graphics(self.graphics)
        if self.preferences is not None:
            self.save_preferences(quiet=True)

    def set_board_view(self, mode: str) -> None:
        """Selettore 2D/3D: nessun effetto su posizione, cronologia, turno, orologi, motore o partita online."""
        if mode == self.graphics.view:
            return
        self.graphics_panel.set_view(mode)   # emette changed → change_graphics

    def board_view_unavailable(self, reason: str) -> None:
        self.notify(reason, "Avviso")
        self.graphics.view = VIEW_2D
        self.graphics_panel.set_view(VIEW_2D)
        self.board_view_toggle.set_mode(VIEW_2D)

    def change_board_appearance(self, *_):
        for board in (self.board, self.online.board, self.coach.preview, self.physical_board):
            board.board_theme = BOARD_THEMES[self.board_theme.currentText()]
            board.coordinates = self.board_coordinates.isChecked()
            board.highlight_last = self.board_highlight.isChecked()
            board.board_scale = self.board_scale.value()
            board.update()
        self.archive.apply_board_appearance(BOARD_THEMES[self.board_theme.currentText()],
                                            self.board_coordinates.isChecked(), self.board_highlight.isChecked(),
                                            self.board_scale.value())

    def save_preferences(self, *, quiet: bool = False):
        if self.preferences is None:
            self.preferences = Path(".local/settings.json")
        self.preferences.parent.mkdir(parents=True,exist_ok=True)
        engine = self.engine_field.text()
        if engine and Path(engine).absolute() == BUNDLED_STOCKFISH.absolute():
            engine = BUNDLED_STOCKFISH.as_posix()
        try:
            next_game = self.next_config().validate().to_preferences()
        except ValueError:
            next_game = None
        try:
            # Le chiavi sconosciute (versioni successive o strumenti) non vanno perse.
            previous = json.loads(self.preferences.read_text(encoding="utf-8-sig"))
            previous = previous if isinstance(previous, dict) else {}
        except (OSError, ValueError):
            previous = {}
        legacy_skill = self.difficulty.legacy_skill if self.difficulty.level_key() == "legacy" else 20
        write_json(self.preferences,{**previous,"robot_configuration":self.session.profile.configuration,
                   "robot_profiles":{key:asdict(profile) for key,profile in self.robot_profiles.items()},
                   "hybrid_display":self.hybrid_display,
                   "voice":self.voice_panel.preferences(),
                   "engine":engine,"seconds":self.search_time.value(),
                   "skill":legacy_skill,"new_game":next_game,"automatic":self.automatic.isChecked(),
                   "speed":self.speed.currentIndex(),"mode":self.game_mode.currentIndex(),
                   "minutes":self.clock_minutes.value(),"theme":self.appearance.currentIndex(),
                   "board_appearance":{"theme": self.board_theme.currentText(),
                                       "coordinates": self.board_coordinates.isChecked(),
                                       "highlight_last": self.board_highlight.isChecked(),
                                       "scale": self.board_scale.value()},
                   "digital":self.next_mode.currentData() != ROBOT,
                   "play_view":self.view_preferences(),
                   "graphics":self.graphics.to_preferences(),
                   "launch":self.launch_page.currentIndex(),"files":self.files_folder.text(),
                   "camera_options":asdict(self.optics.options),"camera_index":self.optics.camera_index.value(),
                   "virtual_camera":asdict(self.optics.virtual_settings),
                   "free_vision_model":self.optics.neural_selector.currentText(),
                   "analysis_profile":self.optics.analysis_selector.currentText(),"inference_acceleration":"automatic",
                   "move_confirmation":self.optics.assisted_confirmation.value,
                   "neural_boxes":self.optics.neural_boxes.isChecked(),
                   "hybrid_confirmation":self.optics.hybrid_confirmation.isChecked(),
                   "vision_settle_seconds":self.optics.MOVE_SETTLE_SECONDS,
                   "physical_stability":asdict(self.optics.physical_stability),
                   "virtual_stability":asdict(self.optics.virtual_stability)})
        if not quiet:
            self.notify("Preferenze salvate.")

    def load_preferences(self):
        if self.preferences is None or not self.preferences.is_file():
            return
        try:
            value = json.loads(self.preferences.read_text(encoding="utf-8-sig"))
            if not isinstance(value, dict):
                raise ValueError("il file non contiene un oggetto JSON.")
            self.voice_panel.restore_preferences(value.get("voice", {}))
            engine = value["engine"]
            if Path(engine) == BUNDLED_STOCKFISH:
                engine = str(BUNDLED_STOCKFISH.resolve())
            self.engine_field.setText(engine)
            self.search_time.setValue(value["seconds"])
            self.automatic.setChecked(value["automatic"])
            self.speed.setCurrentIndex(value["speed"])
            if value.get("mode") in (0, 1, 2, 3):
                self.game_mode.setCurrentIndex(value["mode"])
            config, notes = GameConfig.from_preferences(value)
            if value.get("mode") == 2:
                config = replace(config, color=WHITE)
            self.apply_next_config(config)
            if "new_game" not in value and "digital" not in value:
                self.next_mode.setCurrentIndex(self.next_mode.findData(DIGITAL if self.session.digital else ROBOT))
            if value.get("mode") == 2:
                self.game_mode.setCurrentIndex(2)
            for note in notes:
                self.notify(f"Preferenze della nuova partita · {note}", "Avviso")
            theme_index = value.get("theme", 0)
            if type(theme_index) is int and 0 <= theme_index < self.appearance.count():
                self.appearance.setCurrentIndex(theme_index)
            board_appearance = value.get("board_appearance")
            if isinstance(board_appearance, dict):
                index = self.board_theme.findText(str(board_appearance.get("theme", "")))
                if index >= 0:
                    self.board_theme.setCurrentIndex(index)
                for checkbox, key in ((self.board_coordinates, "coordinates"), (self.board_highlight, "highlight_last")):
                    if type(board_appearance.get(key)) is bool:
                        checkbox.setChecked(board_appearance[key])
                if type(board_appearance.get("scale")) is int:
                    self.board_scale.setValue(board_appearance["scale"])
            self.restore_view_preferences(value.get("play_view"))
            self.restore_graphics(value.get("graphics"))
            self.launch_page.setCurrentIndex(value["launch"])
            self.files_folder.setText(value["files"])
            self.optics.options = CameraOptions(**value.get("camera_options",{}))
            self.optics.camera_index.setValue(int(value.get("camera_index",self.optics.camera_index.value())))
            index = self.optics.neural_selector.findText(value.get("free_vision_model",DEFAULT_MODEL))
            self.optics.neural_selector.setCurrentIndex(max(0, index))
            profile = self.optics.analysis_selector.findText(str(value.get("analysis_profile", "Default")))
            self.optics.analysis_selector.setCurrentIndex(max(0, profile))
            confirmation = value.get("move_confirmation")
            if confirmation in tuple(RecognitionMode):
                self.optics.assisted_confirmation = RecognitionMode(confirmation)
            self.optics.neural_boxes.setChecked(bool(value.get("neural_boxes", True)))
            self.optics.hybrid_confirmation.setChecked(bool(value.get("hybrid_confirmation", False)))
            self.optics.virtual_settings = VirtualCameraSettings(**value.get("virtual_camera",{}))
            self.optics.virtual_stability = StabilitySettings(**value.get("virtual_stability",{}))
            settle = float(value.get("vision_settle_seconds",self.optics.MOVE_SETTLE_SECONDS))
            if 0 <= settle <= 10:
                self.optics.MOVE_SETTLE_SECONDS = settle
            self.optics.physical_stability = StabilitySettings(**value.get("physical_stability",{"seconds":settle}))
            self.optics.physical_gate = OpticalStability(self.optics.physical_stability)
            self.tabs.setCurrentWidget((self.play_page,self.dashboard,self.robot_page,self.optics)[value["launch"]])
            profiles = value.get("robot_profiles", {})
            if not isinstance(profiles, dict) or any(configuration_id(key) not in self.robot_profiles for key in profiles):
                raise ValueError("Profili robotici non validi.")
            loaded = {configuration_id(key):MotionProfile.from_mapping(data) for key,data in profiles.items()}
            if len(loaded) != len(profiles) or any(profile.configuration != key for key,profile in loaded.items()):
                raise ValueError("Identificatore del profilo robotico incoerente.")
            display = value.get("hybrid_display", DEFAULT_DISPLAY)
            if not isinstance(display, (list, tuple)) or len(display) != 2 or not all(type(flag) is bool for flag in display):
                raise ValueError("Preferenze della vista Hybrid non valide.")
            self.hybrid_display = tuple(display)
            self.sync_hybrid_display()
            self.robot_profiles.update(loaded)
            selected = configuration_id(value.get("robot_configuration", self.session.profile.configuration))
            if selected not in self.robot_profiles or "robot_configuration" in value and selected not in loaded:
                raise ValueError("Profilo robotico selezionato mancante.")
            startup = self.session.profile.configuration
            if selected != startup:
                self.switch_robot_configuration(selected,persist=False)
                # The initial scene is a default. Keep the saved copy of that inactive profile.
                if startup in loaded:
                    self.robot_profiles[startup] = loaded[startup]
            elif selected in loaded and loaded[selected] != self.session.profile:
                self.apply_profile(loaded[selected])
        except (TypeError,ValueError,KeyError,IndexError,OSError) as exc:
            self.notify(f"Preferenze locali illeggibili · {exc}{self.keep_unreadable_preferences()}","Errore")

    def keep_unreadable_preferences(self) -> str:
        """Copy the file before the next save replaces robot profiles and calibrations with defaults."""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        name = lambda attempt: f"{self.preferences.stem}.illeggibile-{stamp}{f'-{attempt}' if attempt else ''}.json"
        copy = next(self.preferences.with_name(name(attempt)) for attempt in range(1000)
                    if not self.preferences.with_name(name(attempt)).exists())
        try:
            shutil.copy2(self.preferences, copy)
        except OSError as exc:
            return f" · copia non riuscita: {exc}"
        return f" · copia conservata in {copy.name}"

    def connect_vision_preferences(self) -> None:
        if self.preferences is None:
            return
        for signal in (self.optics.neural_selector.currentIndexChanged, self.optics.analysis_selector.currentIndexChanged,
                       self.optics.camera_index.valueChanged,
                       self.optics.neural_boxes.toggled,
                       self.optics.hybrid_confirmation.toggled, self.difficulty.changed, self.clock_minutes.valueChanged,
                       self.clock_increment.valueChanged, self.next_mode.currentIndexChanged, self.next_coach.toggled,
                       self.game_mode.currentIndexChanged, self.appearance.currentIndexChanged,
                       self.board_theme.currentIndexChanged, self.board_scale.valueChanged,
                       self.board_coordinates.toggled, self.board_highlight.toggled, self.auto_preview.toggled,
                       self.launch_page.currentIndexChanged, self.optics.preferences_changed):
            signal.connect(lambda *_: self.action(lambda: self.save_preferences(quiet=True)))

    def restore_vision_defaults(self) -> None:
        self.optics.neural_selector.setCurrentText(DEFAULT_MODEL)
        self.optics.analysis_selector.setCurrentText("Default")
        self.optics.assisted_confirmation = RecognitionMode.AUTO
        if self.preferences is not None:
            self.save_preferences(quiet=True)
        self.notify("Visione ripristinata · ChessQ Lite V6 · Default · Accelerazione automatica.")

    def closeEvent(self, event: QCloseEvent) -> None:
        self.timer.stop()
        self.view_save_timer.stop()
        self.stop_replay()
        self.archive_timer.stop()
        self.analysis.shutdown()
        self.archive.shutdown()
        if self.online.timer.isActive():
            self.online.controller.safety_changed.disconnect(self.online_safety)
            self.online.shutdown()
        self.voice_panel.shutdown()
        self.coach.timer.stop()
        self.coach.cancel()
        if self.guided_dialog is not None:
            self.guided_dialog.close()
        if self.diagnostics_dialog is not None:
            self.diagnostics_dialog.close()
        try:
            self.robot_diagnostics.disconnect()
        except OSError as error:
            self.notify(f"Errore alla chiusura del collegamento diagnostico · {error}", "Errore")
        if self.teach_dialog is not None:
            self.teach_dialog.close()
        if self.teach.robot is not None:
            self.teach.robot.stop()
        self.probe_timer.stop()
        if self.engine_probe is not None:
            self.engine_probe[2].cancel()
        self.cancel_work()
        self.optics.shutdown()
        if self.autonomy:
            self.autonomy.close()
        if self.robot_web is not None:
            self.robot_web.close()
        self.hardware.shutdown()
        self.session.stop()
        self.executor.shutdown(wait=False, cancel_futures=True)
        if self.preferences is not None:
            try:
                self.save_preferences(quiet=True)
            except OSError as exc:
                self.notify(f"Preferenze locali non salvate · {exc}", "Errore")
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("RoboChess AI")
    app.setApplicationVersion(VERSION)
    app.setWindowIcon(QIcon(str(LOGO)))
    translator = QTranslator(app)
    if translator.load("qtbase_it", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
    app.setStyle("Fusion")
    preferences = Path(".local/settings.json")
    window = MainWindow(preferences=preferences, startup_from_preferences=True)
    window.show()
    return app.exec()
