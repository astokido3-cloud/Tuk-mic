"""Native Tuk Mic desktop app connected to the local recording backend."""
import json
import os
import socket
import sys
import threading
from pathlib import Path
from urllib.parse import quote

try:
    from PySide6.QtCore import Qt, QTimer, QUrl, QStandardPaths, QByteArray
    from PySide6.QtGui import QFont
    from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
    from PySide6.QtWidgets import (
        QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QListWidget,
        QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QVBoxLayout,
        QWidget,
    )
except ModuleNotFoundError as error:
    if error.name and error.name.startswith("PySide6"):
        raise SystemExit(
            "Tuk Mic needs its native Qt desktop dependency. In the project folder run:\n"
            "  /usr/bin/python -m venv .venv\n"
            "  .venv/bin/python -m pip install -r requirements.txt\n"
            "  .venv/bin/python frontend.py"
        ) from None
    raise


STYLE = """
* { font-family: 'Segoe UI', 'Noto Sans', sans-serif; color: #f1f7ff; }
QMainWindow, QWidget#root { background: #0b1420; }
QWidget#sidebar { background: rgba(9,17,27,235); border-right: 1px solid rgba(190,222,255,28); }
QLabel#brand { font-size: 21px; font-weight: 700; color: #8be9e0; }
QLabel#eyebrow { color: #8be9e0; font-size: 10px; font-weight: 700; letter-spacing: 2px; }
QLabel#muted, QLabel#tiny { color: #a2b1c2; }
QLabel#tiny { font-size: 10px; }
QLabel#navCaption { color: #8092a5; font-size: 9px; font-weight: 700; letter-spacing: 1px; }
QPushButton#nav { color: #b8c5d5; text-align: left; border: 1px solid transparent; border-radius: 10px; padding: 11px 12px; background: transparent; font-size: 12px; }
QPushButton#nav:hover { background: rgba(255,255,255,12); }
QFrame#glass { background: rgba(31,48,64,196); border: 1px solid rgba(222,241,255,36); border-top-color: rgba(255,255,255,64); border-radius: 18px; }
QFrame#subglass { background: rgba(255,255,255,10); border: 1px solid rgba(220,239,255,25); border-radius: 12px; }
QLabel#cardTitle { font-size: 15px; font-weight: 700; }
QPushButton#primary { background: #92eadd; color: #092023; border: 1px solid rgba(255,255,255,120); border-radius: 10px; padding: 12px; font-weight: 700; }
QPushButton#primary:hover { background: #b3f6ee; }
QPushButton#secondary { background: rgba(255,255,255,10); border: 1px solid rgba(220,239,255,30); border-radius: 10px; padding: 10px; }
QPushButton#secondary:hover { background: rgba(255,255,255,20); }
QLabel#state { color: #8be9e0; font-weight: 700; }
QListWidget { background: rgba(255,255,255,7); border: 1px solid rgba(220,239,255,22); border-radius: 10px; padding: 5px; }
QListWidget::item { padding: 9px; border-radius: 6px; }
QListWidget::item:selected { background: rgba(139,233,224,35); }
"""


class TukMicWindow(QMainWindow):
    def __init__(self, backend_url):
        super().__init__()
        self.backend_url = backend_url.rstrip("/")
        self.network = QNetworkAccessManager(self)
        self.setWindowTitle("Tuk Mic")
        self.resize(1050, 700)
        self.setMinimumSize(820, 580)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self.make_sidebar())

        main = QWidget()
        layout = QVBoxLayout(main)
        layout.setContentsMargins(36, 24, 36, 26)
        layout.setSpacing(16)
        top = QHBoxLayout()
        top.addWidget(self.muted("Tuk Mic desktop"))
        top.addStretch()
        badge = QLabel("NATIVE DESKTOP APP")
        badge.setStyleSheet("color:#9cf0e7;background:rgba(139,233,224,18);border:1px solid rgba(139,233,224,45);border-radius:12px;padding:6px 11px;font-size:9px;font-weight:700")
        top.addWidget(badge)
        layout.addLayout(top)
        layout.addWidget(self.eyebrow("PHONE AUDIO RECORDINGS"))
        title = QLabel("Your phone. Your PC. One mic.")
        title.setStyleSheet("font-size:29px;font-weight:700")
        layout.addWidget(title)
        intro = self.muted("Manage audio recordings with the Tuk Mic backend running on this PC.")
        layout.addWidget(intro)

        cards = QHBoxLayout()
        cards.setSpacing(16)
        cards.addWidget(self.backend_card(), 5)
        cards.addWidget(self.recordings_card(), 5)
        layout.addLayout(cards, 1)
        layout.addWidget(self.tiny("Backend API: " + self.backend_url + "   ·   Saved audio stays on this computer."))
        shell.addWidget(main, 1)

        QTimer.singleShot(350, self.check_backend)

    def make_sidebar(self):
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(205)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(17, 24, 17, 19)
        layout.setSpacing(8)
        brand = QLabel("◉  tuk mic")
        brand.setObjectName("brand")
        layout.addWidget(brand)
        tagline = QLabel("PHONE → PC AUDIO")
        tagline.setObjectName("tiny")
        tagline.setStyleSheet("letter-spacing:1px")
        layout.addWidget(tagline)
        layout.addSpacing(35)
        caption = QLabel("WORKSPACE")
        caption.setObjectName("navCaption")
        layout.addWidget(caption)
        button = QPushButton("◉   Recordings")
        button.setObjectName("nav")
        layout.addWidget(button)
        layout.addStretch()
        self.sidebar_status = QLabel("●  Starting backend…")
        self.sidebar_status.setObjectName("tiny")
        self.sidebar_status.setStyleSheet("border-top:1px solid rgba(190,222,255,28);padding-top:14px")
        layout.addWidget(self.sidebar_status)
        return side

    @staticmethod
    def eyebrow(text):
        label = QLabel(text)
        label.setObjectName("eyebrow")
        return label

    @staticmethod
    def muted(text):
        label = QLabel(text)
        label.setObjectName("muted")
        label.setWordWrap(True)
        return label

    @staticmethod
    def tiny(text):
        label = QLabel(text)
        label.setObjectName("tiny")
        label.setWordWrap(True)
        return label

    @staticmethod
    def card(title, subtitle):
        card = QFrame()
        card.setObjectName("glass")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(19, 18, 19, 18)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        layout.addWidget(heading)
        description = QLabel(subtitle)
        description.setObjectName("muted")
        description.setWordWrap(True)
        layout.addWidget(description)
        return card, layout

    def backend_card(self):
        card, layout = self.card("Backend connection", "The desktop app starts the local recording API automatically.")
        statebox = QFrame()
        statebox.setObjectName("subglass")
        row = QHBoxLayout(statebox)
        row.setContentsMargins(12, 11, 12, 11)
        mark = QLabel("●")
        mark.setStyleSheet("color:#edbd75;font-size:18px")
        row.addWidget(mark)
        textcol = QVBoxLayout()
        self.backend_state = QLabel("Starting local service…")
        self.backend_state.setObjectName("state")
        self.backend_detail = self.tiny("Checking /health")
        textcol.addWidget(self.backend_state)
        textcol.addWidget(self.backend_detail)
        row.addLayout(textcol, 1)
        layout.addWidget(statebox)

        layout.addWidget(self.tiny("Backend address"))
        address = QLabel(self.backend_url)
        address.setStyleSheet("font-family:monospace;font-size:11px;color:#d8e6f2")
        layout.addWidget(address)
        layout.addStretch(1)
        self.upload_button = QPushButton("Upload audio file  →")
        self.upload_button.setObjectName("primary")
        self.upload_button.clicked.connect(self.upload_recording)
        layout.addWidget(self.upload_button)
        refresh = QPushButton("Check backend")
        refresh.setObjectName("secondary")
        refresh.clicked.connect(self.check_backend)
        layout.addWidget(refresh)
        note = self.tiny("The uploaded backend stores recordings. It does not provide live phone microphone streaming yet.")
        note.setStyleSheet("color:#d6b878;font-size:10px")
        layout.addWidget(note)
        return card

    def recordings_card(self):
        card, layout = self.card("Saved recordings", "Audio files stored by the backend on this PC.")
        self.recordings_list = QListWidget()
        self.recordings_list.itemDoubleClicked.connect(self.download_recording)
        layout.addWidget(self.recordings_list, 1)
        self.recordings_count = self.tiny("Waiting for backend")
        layout.addWidget(self.recordings_count)
        buttons = QHBoxLayout()
        refresh = QPushButton("Refresh list")
        refresh.setObjectName("secondary")
        refresh.clicked.connect(self.load_recordings)
        buttons.addWidget(refresh)
        self.download_button = QPushButton("Save selected")
        self.download_button.setObjectName("secondary")
        self.download_button.clicked.connect(self.download_selected)
        buttons.addWidget(self.download_button)
        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("secondary")
        self.delete_button.clicked.connect(self.delete_selected)
        buttons.addWidget(self.delete_button)
        layout.addLayout(buttons)
        return card

    def check_backend(self):
        self.backend_state.setText("Checking backend…")
        self.backend_detail.setText(self.backend_url)
        request = QNetworkRequest(QUrl(self.backend_url + "/health"))
        reply = self.network.get(request)
        reply.finished.connect(lambda r=reply: self._health_finished(r))

    def _health_finished(self, reply):
        try:
            if reply.error():
                raise RuntimeError(reply.errorString())
            payload = json.loads(bytes(reply.readAll()).decode("utf-8"))
            if payload.get("status") != "ok":
                raise RuntimeError(reply.errorString() or "Unexpected health response")
            self.backend_state.setText("Backend online")
            self.backend_detail.setText("Recording API ready")
            self.sidebar_status.setText("●  Backend online")
            self.load_recordings()
        except Exception as error:
            self.backend_state.setText("Backend unavailable")
            self.backend_detail.setText(str(error))
            self.sidebar_status.setText("●  Backend offline")
            self.recordings_count.setText("Could not reach backend")
        finally:
            reply.deleteLater()

    def load_recordings(self):
        reply = self.network.get(QNetworkRequest(QUrl(self.backend_url + "/recordings")))
        reply.finished.connect(lambda r=reply: self._recordings_finished(r))

    def _recordings_finished(self, reply):
        try:
            if reply.error():
                raise RuntimeError(reply.errorString())
            payload = json.loads(bytes(reply.readAll()).decode("utf-8"))
            if not isinstance(payload, list):
                raise RuntimeError(reply.errorString() or "Invalid recordings response")
            self.recordings_list.clear()
            for recording in payload:
                item = QListWidgetItem(recording.get("filename", "Audio recording"))
                item.setData(Qt.ItemDataRole.UserRole, recording)
                self.recordings_list.addItem(item)
            count = len(payload)
            self.recordings_count.setText(f"{count} recording" + ("s" if count != 1 else ""))
        except Exception as error:
            self.recordings_count.setText("Could not load recordings: " + str(error))
        finally:
            reply.deleteLater()

    def upload_recording(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose audio recording", "",
            "Audio files (*.aac *.flac *.m4a *.mp3 *.ogg *.wav *.webm)",
        )
        if not path:
            return
        file_path = Path(path)
        try:
            data = file_path.read_bytes()
        except OSError as error:
            QMessageBox.warning(self, "Could not read file", str(error))
            return
        self.upload_button.setEnabled(False)
        self.upload_button.setText("Uploading…")
        request = QNetworkRequest(QUrl(self.backend_url + "/recordings?filename=" + quote(file_path.name, safe="")))
        request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/octet-stream")
        reply = self.network.post(request, QByteArray(data))
        reply.finished.connect(lambda r=reply, name=file_path.name: self._upload_finished(r, name))

    def _upload_finished(self, reply, filename):
        try:
            response = bytes(reply.readAll())
            try:
                payload = json.loads(response.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = {}
            if reply.error():
                detail = payload.get("detail", reply.errorString()) if isinstance(payload, dict) else reply.errorString()
                raise RuntimeError(str(detail))
            self.backend_detail.setText("Uploaded " + filename)
            self.load_recordings()
        except Exception as error:
            QMessageBox.warning(self, "Upload failed", str(error))
        finally:
            self.upload_button.setEnabled(True)
            self.upload_button.setText("Upload audio file  →")
            reply.deleteLater()

    def selected_recording(self):
        item = self.recordings_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def download_selected(self):
        recording = self.selected_recording()
        if not recording:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save audio recording", recording.get("filename", "recording.webm"))
        if not path:
            return
        reply = self.network.get(QNetworkRequest(QUrl(self.backend_url + "/recordings/" + recording["id"])))
        reply.finished.connect(lambda r=reply, destination=path: self._download_finished(r, destination))

    def download_recording(self, _item):
        self.download_selected()

    def _download_finished(self, reply, destination):
        try:
            data = bytes(reply.readAll())
            if reply.error():
                raise RuntimeError(reply.errorString())
            Path(destination).write_bytes(data)
            self.backend_detail.setText("Saved recording")
        except OSError as error:
            QMessageBox.warning(self, "Save failed", str(error))
        except RuntimeError as error:
            QMessageBox.warning(self, "Download failed", str(error))
        finally:
            reply.deleteLater()

    def delete_selected(self):
        recording = self.selected_recording()
        if not recording:
            return
        answer = QMessageBox.question(self, "Delete recording", f"Delete {recording.get('filename', 'this recording')}?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        request = QNetworkRequest(QUrl(self.backend_url + "/recordings/" + recording["id"]))
        reply = self.network.sendCustomRequest(request, QByteArray(b"DELETE"))
        reply.finished.connect(lambda r=reply: self._delete_finished(r))

    def _delete_finished(self, reply):
        try:
            if reply.error():
                raise RuntimeError(reply.errorString())
            self.load_recordings()
        except RuntimeError as error:
            QMessageBox.warning(self, "Delete failed", str(error))
        finally:
            reply.deleteLater()


def start_backend():
    app_data = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    recordings = Path(app_data or (Path.home() / ".tuk-mic")) / "recordings"
    recordings.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MIC_RECORDINGS_DIR", str(recordings))
    configured_port = os.environ.get("MIC_BACKEND_PORT")
    if configured_port:
        port = int(configured_port)
    else:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
    import uvicorn
    from backend import app as backend_app
    config = uvicorn.Config(backend_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    threading.Thread(target=server.run, daemon=True, name="tuk-mic-backend").start()
    return f"http://127.0.0.1:{port}"


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Tuk Mic")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    backend_url = start_backend()
    window = TukMicWindow(backend_url)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
