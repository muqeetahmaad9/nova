"""Wires everything together: orb, chat panel, tray, brain, voice, reminders."""
import sys
import threading

from PySide6.QtCore import QLockFile, QObject, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .core.brain import Brain, Callbacks
from .core.config import Settings, app_dir, set_start_with_windows
from .core.memory import Memory
from .core.providers import PROVIDERS
from .core.scheduler import Scheduler
from .core.voice import Voice
from .ui.dialogs import ApprovalDialog, MemoryDialog, RemindersDialog, SettingsDialog
from .ui.orb import Orb
from .ui.panel import ChatPanel
from .ui.theme import STYLE, orb_icon


class ApprovalRequest:
    def __init__(self, title, detail, reason):
        self.title, self.detail, self.reason = title, detail, reason
        self.approved = False
        self.done = threading.Event()


class NovaApp(QObject):
    # signals carry work from background threads to the interface thread
    sig_status = Signal(str)
    sig_text = Signal(str)
    sig_event = Signal(str)
    sig_reply = Signal(str, str)
    sig_error = Signal(str)
    sig_approval = Signal(object)
    sig_wake = Signal(str)
    sig_heard = Signal(str)

    def __init__(self, qt_app: QApplication):
        super().__init__()
        self.qt = qt_app
        self.settings = Settings()
        self.memory = Memory()
        self.scheduler = Scheduler()
        self.voice = Voice(self.settings.get("voice_language"))
        self.voice_ok = self.voice.can_listen
        self.listening = False
        self.unread = False

        name = self.settings.get("assistant_name")
        self.orb = Orb()
        self.panel = ChatPanel(name)
        self.tray = QSystemTrayIcon(orb_icon(), self.qt)
        self.tray.setToolTip(f"{name} assistant")

        self.brain = Brain(self.settings, self.memory, self.scheduler, Callbacks(
            on_status=self.sig_status.emit, on_text=self.sig_text.emit,
            on_event=self.sig_event.emit, on_reply=self.sig_reply.emit,
            on_error=self.sig_error.emit, ask=self._ask_from_thread))

        self._connect()
        self._build_menu()
        self.orb.place(self.settings.get("orb_x"), self.settings.get("orb_y"))
        self.orb.show()
        self.tray.show()

        self.timer = QTimer(self, interval=15000)
        self.timer.timeout.connect(self._check_reminders)
        self.timer.start()
        QTimer.singleShot(1500, self._check_reminders)

        self._welcome()
        self._apply_wake_word()

    # ---------------------------------------------------------------- wiring
    def _connect(self):
        self.sig_status.connect(self._on_status)
        self.sig_text.connect(lambda t: self.panel.add_message("assistant", t))
        self.sig_event.connect(self.panel.add_event)
        self.sig_reply.connect(self._on_reply)
        self.sig_error.connect(self._on_error)
        self.sig_approval.connect(self._on_approval)
        self.sig_wake.connect(self._on_wake)
        self.sig_heard.connect(self._on_heard)

        self.orb.clicked.connect(self.toggle_panel)
        self.orb.moved.connect(lambda x, y: self.settings.update({"orb_x": x, "orb_y": y}))
        self.orb.menu_requested.connect(lambda pos: self.menu.exec(pos))
        self.panel.send_text.connect(lambda t: self.ask_agent(t, "typed"))
        self.panel.mic_clicked.connect(self.start_listening)
        self.panel.stop_clicked.connect(self._stop)
        self.panel.open_settings.connect(self.open_settings)
        self.panel.open_memory.connect(lambda: MemoryDialog(self.memory).exec())
        self.panel.open_reminders.connect(lambda: RemindersDialog(self.scheduler).exec())
        self.panel.new_chat.connect(self.new_chat)
        self.tray.activated.connect(
            lambda reason: self.toggle_panel() if reason == QSystemTrayIcon.Trigger else None)

    def _build_menu(self):
        self.menu = QMenu()
        self.menu.addAction("💬  Open chat", self.show_panel)
        self.menu.addAction("🎤  Listen now", self.start_listening)
        self.wake_action = QAction("👂  Wake word", self.menu, checkable=True)
        self.wake_action.setChecked(self.settings.get("wake_word_enabled"))
        self.wake_action.setEnabled(self.voice_ok)
        self.wake_action.toggled.connect(self._toggle_wake)
        self.menu.addAction(self.wake_action)
        brain_menu = self.menu.addMenu("🤖  AI brain")
        self.brain_group = QActionGroup(self.menu, exclusive=True)
        self.brain_actions = {}
        for pid, info in PROVIDERS.items():
            act = QAction(info["label"], brain_menu, checkable=True)
            act.setChecked(pid == self.settings.get("provider"))
            act.triggered.connect(lambda _=False, p=pid: self.switch_brain(p))
            self.brain_group.addAction(act)
            brain_menu.addAction(act)
            self.brain_actions[pid] = act
        self.menu.addSeparator()
        self.menu.addAction("🧠  Memory", lambda: MemoryDialog(self.memory).exec())
        self.menu.addAction("⏰  Reminders", lambda: RemindersDialog(self.scheduler).exec())
        self.menu.addAction("⚙  Settings", self.open_settings)
        self.menu.addAction("＋  New conversation", self.new_chat)
        self.menu.addSeparator()
        self.menu.addAction("⏻  Quit", self.quit)
        self.tray.setContextMenu(self.menu)

    def _welcome(self):
        name = self.settings.get("assistant_name")
        self.panel.add_message("assistant",
            f"Hi! I'm **{name}**, your laptop assistant. Try:\n\n"
            "- *find photos bigger than 5 MB in Downloads*\n"
            "- *open Chrome and search canvas painting ideas*\n"
            "- *remind me at 5pm to post on Etsy*\n"
            "- *set volume to 30*\n\n"
            "I'll always ask before I create, change or delete anything.")
        if not self.settings.api_key:
            self.panel.add_message("notice",
                "First, open Settings (⚙), pick an AI brain and paste its API key.\n"
                "Free option: Gemini - get a key at aistudio.google.com/apikey")
            QTimer.singleShot(600, self.show_panel)

    # ----------------------------------------------------------- panel/orb
    def show_panel(self):
        self.panel.show_near(self.orb.frameGeometry())
        if self.unread:
            self.unread = False
            if not self.brain.busy:
                self.orb.set_state("idle")

    def toggle_panel(self):
        if self.panel.isVisible():
            self.panel.hide()
        else:
            self.show_panel()

    def new_chat(self):
        self.brain.reset()
        self.panel.clear()
        self.panel.add_message("assistant", "New conversation started. What can I do for you?")

    # --------------------------------------------------------------- agent
    def ask_agent(self, text: str, source: str):
        if source != "schedule":
            self.panel.add_message("user", ("🎤 " if source == "voice" else "") + text)
        if self.brain.busy:
            self.panel.add_event("⏳ queued - I'll do this after the current task")
        self.brain.submit(text, source)

    def _stop(self):
        self.brain.stop()
        self.panel.add_event("■ stopping…")

    def _on_status(self, status: str):
        busy = status == "thinking"
        self.panel.set_busy(busy)
        if not self.listening:
            self.orb.set_state("thinking" if busy else ("alert" if self.unread else "idle"))

    def _on_reply(self, text: str, source: str):
        if text:
            self.panel.add_message("assistant", text)
        speak = self.settings.get("always_speak") or (
            source == "voice" and self.settings.get("speak_replies"))
        if speak:
            self.voice.say(text)
        if not self.panel.isVisible():
            self.unread = True
            self.orb.set_state("alert")
            self.tray.showMessage(self.settings.get("assistant_name"), text[:200],
                                  QSystemTrayIcon.Information, 6000)

    def _on_error(self, text: str):
        self.panel.add_message("error", text)
        if not self.panel.isVisible():
            self.show_panel()

    # ------------------------------------------------------------ approvals
    def _ask_from_thread(self, title: str, detail: str, reason: str = "") -> bool:
        """Called by the brain thread; waits for the user's click."""
        req = ApprovalRequest(title, detail, reason)
        self.sig_approval.emit(req)
        req.done.wait(ApprovalDialog.TIMEOUT + 10)
        return req.approved

    def _on_approval(self, req: ApprovalRequest):
        self.show_panel()
        QApplication.beep()
        dlg = ApprovalDialog(req.title, req.detail, req.reason)
        dlg.raise_()
        dlg.activateWindow()
        req.approved = dlg.exec() == ApprovalDialog.Accepted
        self.panel.add_event(("✅ allowed: " if req.approved else "⛔ denied: ") + req.title)
        req.done.set()

    # ---------------------------------------------------------------- voice
    def start_listening(self):
        if not self.voice_ok:
            self.show_panel()
            self.panel.add_message("notice", "Voice isn't set up. Install SpeechRecognition and "
                                             "PyAudio and connect a microphone (see README).")
            return
        if self.listening:
            return
        self.listening = True
        self.orb.set_state("listening")
        self.panel.set_status("Listening… speak now")
        threading.Thread(target=lambda: self.sig_heard.emit(self.voice.listen_once()),
                         daemon=True).start()

    def _on_heard(self, text: str):
        self.listening = False
        self.orb.set_state("thinking" if self.brain.busy else "idle")
        self.panel.set_status("Working…" if self.brain.busy else "Ready")
        if text:
            self.show_panel()
            self.ask_agent(text, "voice")
        else:
            self.panel.set_status("Didn't catch that - try again")

    def _on_wake(self, rest: str):
        self.show_panel()
        QApplication.beep()
        if rest:
            self.ask_agent(rest, "voice")
        else:
            self.start_listening()

    def _apply_wake_word(self):
        self.voice.language = self.settings.get("voice_language")
        self.voice.stop_wake_word()
        if self.voice_ok and self.settings.get("wake_word_enabled"):
            QTimer.singleShot(800, lambda: self.voice.start_wake_word(
                self.settings.get("assistant_name"), self.sig_wake.emit))

    def _toggle_wake(self, on: bool):
        self.settings.set("wake_word_enabled", on)
        self._apply_wake_word()
        name = self.settings.get("assistant_name")
        self.tray.showMessage(name, f"Wake word {'ON - say “Hey ' + name + '”' if on else 'OFF'}",
                              QSystemTrayIcon.Information, 3000)

    # ------------------------------------------------------------ reminders
    def _check_reminders(self):
        for r in self.scheduler.pop_due():
            if r["task_prompt"]:
                self.panel.add_message("notice", f"⏰ Scheduled task: {r['message']}")
                self.ask_agent(r["task_prompt"], "schedule")
            else:
                self.show_panel()
                self.panel.add_message("notice", f"⏰ Reminder: {r['message']}")
                self.tray.showMessage("Reminder", r["message"], QSystemTrayIcon.Information, 10000)
                self.voice.say(f"Reminder: {r['message']}")
                QApplication.beep()

    # ---------------------------------------------------------------- brain
    def switch_brain(self, pid: str):
        self.settings.set("provider", pid)
        label = PROVIDERS[pid]["label"]
        if not self.settings.api_key:
            self.show_panel()
            self.panel.add_message("notice", f"No API key for {label} yet - add it in Settings (⚙).")
        else:
            self.panel.add_event(f"🤖 brain switched to {label} (new conversation)")

    def _sync_brain_menu(self):
        act = self.brain_actions.get(self.settings.get("provider"))
        if act:
            act.setChecked(True)

    # ------------------------------------------------------------- settings
    def open_settings(self):
        old_startup = self.settings.get("start_with_windows")
        dlg = SettingsDialog(self.settings, self.voice_ok)
        if dlg.exec() != SettingsDialog.Accepted:
            return
        name = self.settings.get("assistant_name")
        self.panel.set_name(name)
        self.tray.setToolTip(f"{name} assistant")
        self.wake_action.blockSignals(True)
        self.wake_action.setChecked(self.settings.get("wake_word_enabled"))
        self.wake_action.blockSignals(False)
        self._apply_wake_word()
        if self.settings.get("start_with_windows") != old_startup:
            self.panel.add_event(set_start_with_windows(self.settings.get("start_with_windows")))
        self._sync_brain_menu()
        self.panel.add_event(f"⚙ settings saved · brain: {PROVIDERS[self.settings.get('provider')]['label']}")

    def quit(self):
        self.voice.stop_wake_word()
        self.tray.hide()
        self.qt.quit()


def run():
    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)
    qt_app.setApplicationName("NovaAgent")
    qt_app.setStyleSheet(STYLE)
    qt_app.setWindowIcon(orb_icon())

    lock = QLockFile(str(app_dir() / "running.lock"))
    if not lock.tryLock(100):
        print("Nova is already running (look for the orb on your screen).")
        return 0

    nova = NovaApp(qt_app)  # noqa: F841 - keep a reference
    return qt_app.exec()
