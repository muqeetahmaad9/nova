"""Approval, Settings, Memory and Reminders windows."""
import webbrowser

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPlainTextEdit, QPushButton, QVBoxLayout)

from ..core.providers import PROVIDERS
from .theme import MUTED, ORANGE

TOP = Qt.WindowStaysOnTopHint


class ApprovalDialog(QDialog):
    """Asks the user to allow or deny an action. Denies automatically after a timeout."""
    TIMEOUT = 180

    def __init__(self, title: str, detail: str, reason: str = "", parent=None):
        super().__init__(parent, Qt.Dialog | TOP)
        self.setWindowTitle("Permission needed")
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        head = QLabel(f"🛡  {title}")
        head.setStyleSheet(f"font-size: 13pt; font-weight: 600; color: {ORANGE};")
        lay.addWidget(head)
        if reason:
            r = QLabel(reason)
            r.setWordWrap(True)
            r.setStyleSheet(f"color: {MUTED};")
            lay.addWidget(r)
        box = QPlainTextEdit(detail)
        box.setReadOnly(True)
        lines = detail.count("\n") + 1
        box.setFixedHeight(min(320, 40 + lines * 18))
        lay.addWidget(box)
        self.countdown = QLabel()
        self.countdown.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        lay.addWidget(self.countdown)
        row = QHBoxLayout()
        row.addStretch()
        deny = QPushButton("Deny", objectName="danger")
        allow = QPushButton("Allow", objectName="primary")
        deny.clicked.connect(self.reject)
        allow.clicked.connect(self.accept)
        allow.setAutoDefault(False)
        deny.setDefault(True)          # Enter = Deny (safer)
        row.addWidget(deny)
        row.addWidget(allow)
        lay.addLayout(row)
        self._left = self.TIMEOUT
        self._timer = QTimer(self, interval=1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()

    def _tick(self):
        self.countdown.setText(f"Auto-deny in {self._left}s · Enter = Deny")
        self._left -= 1
        if self._left < 0:
            self.reject()


class SettingsDialog(QDialog):
    LANGS = [("English (US)", "en-US"), ("English (UK)", "en-GB"), ("English (Pakistan/India)", "en-IN"),
             ("Urdu", "ur-PK")]
    NOTES = {
        "claude": "Smartest for laptop tasks. Paid per use (separate from a Claude Pro plan). "
                  "Includes built-in web search.",
        "gemini": "Free tier from Google AI Studio - no card needed, but limited requests per "
                  "minute/day. Google may use free-tier data to improve its products.",
        "grok": "New xAI accounts get free starting credits; after that it's paid per use.",
    }

    def __init__(self, settings, voice_ok: bool, parent=None):
        super().__init__(parent, Qt.Dialog | TOP)
        self.settings = settings
        self.setWindowTitle("Settings")
        self.setMinimumWidth(500)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        # temporary copies so switching brains in the list doesn't lose typed keys
        self.keys = {p: settings.get(f"{p}_api_key") for p in PROVIDERS}
        self.models = {p: settings.get(f"{p}_model") or PROVIDERS[p]["models"][0] for p in PROVIDERS}
        self.current = settings.get("provider")

        self.provider = QComboBox()
        for pid, info in PROVIDERS.items():
            self.provider.addItem(info["label"], pid)
        form.addRow("AI brain", self.provider)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        form.addRow("", self.note)

        self.key = QLineEdit(echoMode=QLineEdit.Password)
        key_row = QHBoxLayout()
        key_row.addWidget(self.key)
        show = QPushButton("Show")
        show.setCheckable(True)
        show.toggled.connect(lambda on: self.key.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        key_row.addWidget(show)
        get_key = QPushButton("Get key")
        get_key.clicked.connect(lambda: webbrowser.open(PROVIDERS[self.current]["key_url"]))
        key_row.addWidget(get_key)
        form.addRow("API key", key_row)

        self.model = QComboBox(editable=True)
        model_row = QHBoxLayout()
        model_row.addWidget(self.model, 1)
        test = QPushButton("Test")
        test.setToolTip("Check the key and load the models your account can use")
        test.clicked.connect(self._test)
        model_row.addWidget(test)
        form.addRow("AI model", model_row)

        self.provider.setCurrentIndex(max(0, self.provider.findData(self.current)))
        self._load_provider(self.current)
        self.provider.currentIndexChanged.connect(self._switch_provider)

        self.name = QLineEdit(settings.get("assistant_name"))
        form.addRow("Assistant name", self.name)

        self.lang = QComboBox()
        for label, code in self.LANGS:
            self.lang.addItem(label, code)
        idx = max(0, self.lang.findData(settings.get("voice_language")))
        self.lang.setCurrentIndex(idx)
        form.addRow("Voice language", self.lang)
        lay.addLayout(form)

        self.wake = QCheckBox("Wake word: say “Hey <name>, …” to call me hands-free")
        self.wake.setChecked(settings.get("wake_word_enabled"))
        self.wake.setEnabled(voice_ok)
        self.speak = QCheckBox("Speak my answers when you talk to me")
        self.speak.setChecked(settings.get("speak_replies"))
        self.always = QCheckBox("Always speak my answers")
        self.always.setChecked(settings.get("always_speak"))
        self.ask_all = QCheckBox("Ask permission for EVERY action (even read-only)")
        self.ask_all.setChecked(settings.get("ask_for_everything"))
        self.web = QCheckBox("Allow web search (Claude: built-in · Gemini/Grok: free DuckDuckGo search)")
        self.web.setChecked(settings.get("web_search"))
        self.startup = QCheckBox("Start with Windows")
        self.startup.setChecked(settings.get("start_with_windows"))
        for cb in (self.wake, self.speak, self.always, self.ask_all, self.web, self.startup):
            lay.addWidget(cb)
        if not voice_ok:
            note = QLabel("🎤 Voice not available: install SpeechRecognition + PyAudio and connect a microphone.")
            note.setWordWrap(True)
            note.setStyleSheet(f"color: {MUTED};")
            lay.addWidget(note)
        privacy = QLabel("Your API keys and settings are saved only on this laptop "
                         "(%APPDATA%\\NovaAgent). Your requests go to the AI brain you picked. "
                         "Voice is converted to text by Google's speech service.")
        privacy.setWordWrap(True)
        privacy.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        lay.addWidget(privacy)

        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton("Cancel")
        save = QPushButton("Save", objectName="primary")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._save)
        row.addWidget(cancel)
        row.addWidget(save)
        lay.addLayout(row)

    # ---------------------------------------------------- brain switching
    def _remember_fields(self):
        self.keys[self.current] = self.key.text().strip()
        self.models[self.current] = self.model.currentText().strip() or PROVIDERS[self.current]["models"][0]

    def _load_provider(self, pid):
        self.current = pid
        self.key.setText(self.keys.get(pid, ""))
        self.key.setPlaceholderText(PROVIDERS[pid]["key_hint"])
        self.model.clear()
        self.model.addItems(PROVIDERS[pid]["models"])
        self.model.setCurrentText(self.models[pid])
        self.note.setText(self.NOTES[pid])

    def _switch_provider(self):
        self._remember_fields()
        self._load_provider(self.provider.currentData())

    def _test(self):
        self._remember_fields()
        from ..core.providers import ClaudeProvider, OpenAICompatibleProvider
        pid, key = self.current, self.keys[self.current]
        if not key:
            QMessageBox.warning(self, "Test", "Paste an API key first.")
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if pid == "claude":
                prov = ClaudeProvider(key, self.models[pid], False)
            else:
                prov = OpenAICompatibleProvider(key, self.models[pid], PROVIDERS[pid]["base_url"])
            models = prov.list_models()
        except Exception as e:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Test failed", f"Couldn't connect:\n{str(e)[:400]}")
            return
        QApplication.restoreOverrideCursor()
        keep = self.model.currentText()
        self.model.clear()
        self.model.addItems(models)
        self.model.setCurrentText(keep if keep in models else (models[0] if models else keep))
        warn = "" if keep in models else f"\n\n'{keep}' isn't in your list, so I picked another one."
        QMessageBox.information(self, "Connected ✓", f"Key works. {len(models)} models available.{warn}")

    def _save(self):
        self._remember_fields()
        name = self.name.text().strip() or "Nova"
        values = {f"{p}_api_key": self.keys[p] for p in PROVIDERS}
        values.update({f"{p}_model": self.models[p] for p in PROVIDERS})
        values["provider"] = self.current
        self.settings.update(values)
        self.settings.update({
            "assistant_name": name.split()[0],
            "voice_language": self.lang.currentData(),
            "wake_word_enabled": self.wake.isChecked(),
            "speak_replies": self.speak.isChecked(),
            "always_speak": self.always.isChecked(),
            "ask_for_everything": self.ask_all.isChecked(),
            "web_search": self.web.isChecked(),
            "start_with_windows": self.startup.isChecked(),
        })
        self.accept()


class _ListDialog(QDialog):
    def __init__(self, title: str, empty_text: str, parent=None):
        super().__init__(parent, Qt.Dialog | TOP)
        self.setWindowTitle(title)
        self.resize(460, 420)
        self.empty_text = empty_text
        self.lay = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.lay.addWidget(self.list, 1)
        self.buttons = QHBoxLayout()
        self.lay.addLayout(self.buttons)

    def fill(self, rows):
        self.list.clear()
        for item_id, text in rows:
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, item_id)
            self.list.addItem(it)
        if not rows:
            it = QListWidgetItem(self.empty_text)
            it.setFlags(Qt.NoItemFlags)
            self.list.addItem(it)

    def selected_id(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it else None


class MemoryDialog(_ListDialog):
    def __init__(self, memory, parent=None):
        super().__init__("Memory - what I remember about you", "Nothing saved yet.", parent)
        self.memory = memory
        self.new = QLineEdit(placeholderText="Add something for me to remember…")
        self.new.returnPressed.connect(self._add)
        self.lay.insertWidget(1, self.new)
        add = QPushButton("Add", objectName="primary")
        add.clicked.connect(self._add)
        delete = QPushButton("Delete selected", objectName="danger")
        delete.clicked.connect(self._delete)
        self.buttons.addWidget(add)
        self.buttons.addStretch()
        self.buttons.addWidget(delete)
        self._refresh()

    def _refresh(self):
        self.fill([(m["id"], f"#{m['id']}  {m['text']}") for m in self.memory.all()])

    def _add(self):
        if self.new.text().strip():
            self.memory.add(self.new.text().strip())
            self.new.clear()
            self._refresh()

    def _delete(self):
        mid = self.selected_id()
        if mid is not None and QMessageBox.question(self, "Delete", "Delete this memory?") == QMessageBox.Yes:
            self.memory.remove(mid)
            self._refresh()


class RemindersDialog(_ListDialog):
    def __init__(self, scheduler, parent=None):
        super().__init__("Reminders & scheduled tasks",
                         "Nothing scheduled. Ask me: “remind me at 5pm to post on Etsy”.", parent)
        self.scheduler = scheduler
        cancel = QPushButton("Cancel selected", objectName="danger")
        cancel.clicked.connect(self._cancel)
        self.buttons.addStretch()
        self.buttons.addWidget(cancel)
        self._refresh()

    def _refresh(self):
        rows = []
        for r in self.scheduler.all():
            kind = "🤖 Task" if r["task_prompt"] else "⏰ Reminder"
            rep = "" if r["repeat"] == "none" else f" · repeats {r['repeat']}"
            extra = f"\n     ↳ {r['task_prompt']}" if r["task_prompt"] else ""
            rows.append((r["id"], f"{kind} #{r['id']}  {r['due'].replace('T', ' ')}{rep}\n     {r['message']}{extra}"))
        self.fill(rows)

    def _cancel(self):
        rid = self.selected_id()
        if rid is not None and QMessageBox.question(self, "Cancel", "Cancel this item?") == QMessageBox.Yes:
            self.scheduler.remove(rid)
            self._refresh()
