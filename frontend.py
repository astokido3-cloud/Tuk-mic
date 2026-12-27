"""Native desktop UI for the lightweight Tuk Mic receiver."""
import secrets
import sys

try:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import (
        QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
        QProgressBar, QPushButton, QVBoxLayout, QWidget,
    )
except ModuleNotFoundError as error:
    if error.name and error.name.startswith("PySide6"):
        raise SystemExit(
            "Tuk Mic needs PySide6. In the project folder run:\n"
            "  python -m venv .venv\n"
            "  .venv/bin/python -m pip install -r requirements.txt\n"
            "  .venv/bin/python frontend.py"
        ) from None
    raise

from backend import DISCOVERY_PORT, PORT, PhoneMicReceiver


STYLE = """
* { font-family: 'Segoe UI', 'Noto Sans', sans-serif; color: #f1f7ff; }
QMainWindow, QWidget#root { background: #0b1420; }
QWidget#sidebar { background: rgba(9,17,27,235); border-right: 1px solid rgba(190,222,255,28); }
QLabel#brand { font-size: 21px; font-weight: 700; color: #8be9e0; }
QLabel#eyebrow { color: #8be9e0; font-size: 10px; font-weight: 700; letter-spacing: 2px; }
QLabel#muted, QLabel#tiny { color: #a2b1c2; }
QLabel#tiny { font-size: 10px; }
QLabel#cardTitle { font-size: 15px; font-weight: 700; }
QFrame#glass { background: rgba(31,48,64,196); border: 1px solid rgba(222,241,255,36); border-top-color: rgba(255,255,255,64); border-radius: 18px; }
QFrame#subglass { background: rgba(255,255,255,10); border: 1px solid rgba(220,239,255,25); border-radius: 12px; }
QLabel#state { color: #8be9e0; font-weight: 700; }
QPushButton#primary { background: #92eadd; color: #092023; border: 1px solid rgba(255,255,255,120); border-radius: 10px; padding: 12px; font-weight: 700; }
QPushButton#primary:hover { background: #b3f6ee; }
QPushButton#secondary { background: rgba(255,255,255,10); border: 1px solid rgba(220,239,255,30); border-radius: 10px; padding: 10px; }
QProgressBar { background: rgba(255,255,255,12); border: 0; border-radius: 5px; text-align: center; height: 10px; }
QProgressBar::chunk { background: #8be9e0; border-radius: 5px; }
"""


class TukMicWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tuk Mic")
        self.resize(1000, 680)
        self.setMinimumSize(800, 560)
        self.token = secrets.token_hex(16)
        self.receiver = None
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self.sidebar())

        main = QWidget()
        layout = QVBoxLayout(main)
        layout.setContentsMargins(36, 25, 36, 28)
        layout.setSpacing(17)
        top = QHBoxLayout()
        top.addWidget(self.muted("Tuk Mic desktop receiver"))
        top.addStretch()
        badge = QLabel("NATIVE · LOW LATENCY")
        badge.setStyleSheet("color:#9cf0e7;background:rgba(139,233,224,18);border:1px solid rgba(139,233,224,45);border-radius:12px;padding:6px 11px;font-size:9px;font-weight:700")
        top.addWidget(badge)
        layout.addLayout(top)
        layout.addWidget(self.eyebrow("ANDROID → PC MICROPHONE"))
        heading = QLabel("Use your phone as the mic.")
        heading.setStyleSheet("font-size:29px;font-weight:700")
        layout.addWidget(heading)
        layout.addWidget(self.muted("Send live audio over your local Wi-Fi and expose it as the PC input device."))
        cards = QHBoxLayout()
        cards.setSpacing(17)
        cards.addWidget(self.pair_card(), 5)
        cards.addWidget(self.mic_card(), 5)
        layout.addLayout(cards, 1)
        layout.addWidget(self.tiny("Both devices need to be on the same Wi-Fi. No browser or cloud connection is used."))
        shell.addWidget(main, 1)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.update_status)
        self.refresh_timer.start(150)

    def sidebar(self):
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(205)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(17, 24, 17, 19)
        brand = QLabel("◉  tuk mic")
        brand.setObjectName("brand")
        layout.addWidget(brand)
        label = self.tiny("PHONE → PC AUDIO")
        label.setStyleSheet("letter-spacing:1px")
        layout.addWidget(label)
        layout.addSpacing(35)
        work = QLabel("WORKSPACE")
        work.setStyleSheet("color:#8092a5;font-size:9px;font-weight:700;letter-spacing:1px")
        layout.addWidget(work)
        item = QLabel("◉   Live microphone")
        item.setStyleSheet("color:#8be9e0;background:rgba(139,233,224,19);border:1px solid rgba(139,233,224,45);border-radius:10px;padding:11px")
        layout.addWidget(item)
        layout.addStretch()
        self.sidebar_state = self.tiny("●  Mic stopped")
        self.sidebar_state.setStyleSheet("border-top:1px solid rgba(190,222,255,28);padding-top:14px")
        layout.addWidget(self.sidebar_state)
        return side

    def pair_card(self):
        card, layout = self.card("Connect with Wi-Fi", "No address or code to type. Tuk Mic announces this PC on your local network.")
        network = QFrame()
        network.setObjectName("subglass")
        network_layout = QVBoxLayout(network)
        network_layout.setContentsMargins(14, 14, 14, 14)
        network_layout.addWidget(self.eyebrow("LOCAL NETWORK DISCOVERY"))
        network_layout.addWidget(QLabel(f"Audio port  {PORT}  ·  discovery port  {DISCOVERY_PORT}"))
        network_layout.addWidget(self.tiny("The Android app finds this PC automatically while the receiver is on."))
        layout.addWidget(network)
        layout.addSpacing(3)
        for number, title, detail in (
            ("1", "Start the PC microphone", "This creates the virtual input and announces Tuk Mic over Wi-Fi."),
            ("2", "Open Tuk Mic Phone", "Tap “Find PC and start mic” on Android."),
            ("3", "Choose Tuk Mic in your game", "Select the Tuk Mic virtual microphone in the game's audio settings."),
        ):
            row = QHBoxLayout()
            marker = QLabel(number)
            marker.setAlignment(Qt.AlignmentFlag.AlignCenter)
            marker.setFixedSize(26, 26)
            marker.setStyleSheet("color:#8be9e0;background:rgba(139,233,224,18);border:1px solid rgba(139,233,224,48);border-radius:13px;font-weight:700")
            row.addWidget(marker, 0, Qt.AlignmentFlag.AlignTop)
            text = QVBoxLayout()
            heading = QLabel(title)
            heading.setStyleSheet("font-size:11px;font-weight:700")
            text.addWidget(heading)
            text.addWidget(self.tiny(detail))
            row.addLayout(text, 1)
            layout.addLayout(row)
        layout.addStretch()
        layout.addWidget(self.tiny("Live audio uses 48 kHz mono PCM in short Wi-Fi packets for low delay."))
        return card

    def mic_card(self):
        card, layout = self.card("PC microphone", "Tuk Mic creates a virtual input and makes it the system default while active.")
        statusbox = QFrame()
        statusbox.setObjectName("subglass")
        row = QHBoxLayout(statusbox)
        row.setContentsMargins(12, 11, 12, 11)
        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color:#edbd75;font-size:18px")
        row.addWidget(self.status_dot)
        copy = QVBoxLayout()
        self.status_title = QLabel("Microphone stopped")
        self.status_title.setObjectName("state")
        self.status_detail = self.tiny("Start the receiver, then connect from Android.")
        copy.addWidget(self.status_title)
        copy.addWidget(self.status_detail)
        row.addLayout(copy, 1)
        layout.addWidget(statusbox)
        level_row = QHBoxLayout()
        level_row.addWidget(self.tiny("LIVE INPUT LEVEL"))
        level_row.addStretch()
        self.level_label = self.tiny("0%")
        level_row.addWidget(self.level_label)
        layout.addLayout(level_row)
        self.level_bar = QProgressBar()
        self.level_bar.setRange(0, 100)
        self.level_bar.setValue(0)
        self.level_bar.setTextVisible(False)
        layout.addWidget(self.level_bar)
        self.start_button = QPushButton("Start microphone")
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(self.toggle_receiver)
        layout.addStretch()
        layout.addWidget(self.start_button)
        note = self.tiny("Linux audio uses PipeWire/PulseAudio. Install pactl and libpulse-simple if they are missing.")
        note.setStyleSheet("color:#a2b1c2;font-size:10px")
        layout.addWidget(note)
        return card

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

    def toggle_receiver(self):
        if self.receiver and self.receiver.running:
            self.receiver.stop()
            self.receiver = None
            self.start_button.setText("Start microphone")
            self.status_title.setText("Microphone stopped")
            self.status_detail.setText("Start the receiver, then connect from Android.")
            self.status_dot.setStyleSheet("color:#edbd75;font-size:18px")
            self.sidebar_state.setText("●  Mic stopped")
            self.level_bar.setValue(0)
            self.level_label.setText("0%")
            return
        receiver = PhoneMicReceiver(self.token)
        try:
            receiver.start()
        except Exception as error:
            receiver.stop()
            QMessageBox.warning(self, "Could not start microphone", str(error))
            return
        self.receiver = receiver
        self.start_button.setText("Stop microphone")
        self.status_title.setText("Waiting for Android")
        self.status_detail.setText("Virtual mic is ready · " + local_ip())
        self.status_dot.setStyleSheet("color:#8be9e0;font-size:18px")
        self.sidebar_state.setText("●  Receiver ready")

    def update_status(self):
        if not self.receiver:
            return
        connected, ip, level, error = self.receiver.status()
        if error:
            self.status_title.setText("Audio output stopped")
            self.status_detail.setText(error)
            self.status_dot.setStyleSheet("color:#edbd75;font-size:18px")
            return
        if connected:
            self.status_title.setText("Phone connected")
            self.status_detail.setText("Streaming from " + ip)
            self.status_dot.setStyleSheet("color:#8be9e0;font-size:18px")
            self.sidebar_state.setText("●  Phone connected")
            self.level_bar.setValue(level)
            self.level_label.setText(f"{level}%")
        else:
            self.status_title.setText("Waiting for Android")
            self.status_detail.setText("Virtual mic is ready · " + local_ip())
            self.sidebar_state.setText("●  Receiver ready")
            self.level_bar.setValue(0)
            self.level_label.setText("0%")

    def closeEvent(self, event):
        if self.receiver:
            self.receiver.stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Tuk Mic")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    window = TukMicWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
