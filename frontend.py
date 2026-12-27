"""Tuk Mic native desktop frontend."""
import sys
try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import (
        QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
        QPushButton, QVBoxLayout, QWidget,
    )
except ModuleNotFoundError as error:
    if error.name and error.name.startswith("PySide6"):
        raise SystemExit(
            "Tuk Mic's native desktop UI needs PySide6. In the project folder run:\n"
            "  /usr/bin/python -m venv .venv\n"
            "  .venv/bin/python -m pip install -r requirements.txt\n"
            "  .venv/bin/python frontend.py"
        ) from None
    raise


STYLE = """
* { font-family: 'Segoe UI', 'Noto Sans', sans-serif; color: #f1f7ff; }
QMainWindow, QWidget#root { background: #0b1420; }
QWidget#sidebar { background: rgba(9, 17, 27, 235); border-right: 1px solid rgba(190,222,255,28); }
QLabel#brand { font-size: 21px; font-weight: 700; }
QLabel#eyebrow { color: #8be9e0; font-size: 10px; font-weight: 700; letter-spacing: 2px; }
QLabel#muted { color: #a2b1c2; }
QLabel#tiny { color: #a2b1c2; font-size: 10px; }
QLabel#navCaption { color: #8092a5; font-size: 9px; font-weight: 700; letter-spacing: 1px; }
QPushButton#nav { color: #b8c5d5; text-align: left; border: 1px solid transparent; border-radius: 10px; padding: 11px 12px; background: transparent; font-size: 12px; }
QPushButton#nav:hover { background: rgba(255,255,255,12); }
QPushButton#nav[active="true"] { color: #8be9e0; border-color: rgba(139,233,224,45); background: rgba(139,233,224,19); }
QFrame#glass { background: rgba(31,48,64,196); border: 1px solid rgba(222,241,255,36); border-top-color: rgba(255,255,255,64); border-radius: 18px; }
QFrame#subglass { background: rgba(255,255,255,10); border: 1px solid rgba(220,239,255,25); border-radius: 12px; }
QLabel#cardTitle { font-size: 15px; font-weight: 700; }
QPushButton#choice { text-align: left; background: rgba(255,255,255,10); border: 1px solid rgba(220,239,255,30); border-radius: 12px; padding: 12px; }
QPushButton#choice:hover { background: rgba(255,255,255,20); }
QPushButton#choice[selected="true"] { background: rgba(98,217,208,35); border: 1px solid #8be9e0; }
QPushButton#primary { background: #92eadd; color: #092023; border: 1px solid rgba(255,255,255,120); border-radius: 10px; padding: 12px; font-weight: 700; }
QPushButton#primary:hover { background: #b3f6ee; }
QLabel#number { color: #8be9e0; background: rgba(139,233,224,18); border: 1px solid rgba(139,233,224,48); border-radius: 12px; padding: 5px; font-size: 10px; font-weight: 700; }
QLabel#warning { color: #f0cb8e; background: rgba(237,189,117,23); border: 1px solid rgba(237,189,117,42); border-radius: 12px; padding: 8px; font-size: 17px; }
"""


class TukMicWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tuk Mic — Phone microphone for PC")
        self.resize(1120, 760)
        self.setMinimumSize(850, 620)
        self.method = "Wi-Fi"
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self.make_sidebar())

        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(38, 22, 38, 28)
        main_layout.setSpacing(18)
        top = QHBoxLayout()
        top.addWidget(self.muted("Tuk Mic desktop"))
        top.addStretch()
        badge = QLabel("DESKTOP APP  ·  v0.2")
        badge.setStyleSheet("color:#f0d49e;background:rgba(237,189,117,22);border:1px solid rgba(237,189,117,38);border-radius:12px;padding:6px 11px;font-size:9px;font-weight:700")
        top.addWidget(badge)
        main_layout.addLayout(top)

        main_layout.addWidget(self.eyebrow("PHONE MICROPHONE"))
        heading = QLabel("Your phone. Your PC. One mic.")
        heading.setStyleSheet("font-size:29px;font-weight:700")
        main_layout.addWidget(heading)
        intro = self.muted("Turn your phone into a wireless microphone for calls, games, and recording.")
        main_layout.addWidget(intro)

        cards = QHBoxLayout()
        cards.setSpacing(18)
        cards.addWidget(self.connection_card(), 6)
        cards.addWidget(self.status_card(), 4)
        main_layout.addLayout(cards, 1)
        main_layout.addWidget(self.tiny("Tip: for best results, keep your phone and PC on the same Wi-Fi network."))
        shell.addWidget(main, 1)

    def make_sidebar(self):
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(210)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(17, 25, 17, 19)
        layout.setSpacing(8)
        brand = QLabel("◉  tuk mic")
        brand.setObjectName("brand")
        brand.setStyleSheet("color:#8be9e0")
        layout.addWidget(brand)
        caption = QLabel("PHONE → PC AUDIO")
        caption.setObjectName("tiny")
        caption.setStyleSheet("letter-spacing:1px")
        layout.addWidget(caption)
        layout.addSpacing(35)
        navcap = QLabel("WORKSPACE")
        navcap.setObjectName("navCaption")
        layout.addWidget(navcap)
        for text in ("◉   Microphone", "▣   Devices", "⚙   Settings"):
            button = QPushButton(text)
            button.setObjectName("nav")
            button.setProperty("active", text.endswith("Microphone"))
            button.style().unpolish(button)
            button.style().polish(button)
            if not text.endswith("Microphone"):
                button.clicked.connect(lambda _checked=False, name=text.split()[-1]: self.notice(
                    name + " settings", "This section is ready for device and app settings."))
            layout.addWidget(button)
        layout.addStretch()
        footer = QLabel("●  Audio service not connected")
        footer.setObjectName("tiny")
        footer.setStyleSheet("border-top:1px solid rgba(190,222,255,28);padding-top:14px")
        layout.addWidget(footer)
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
        return label

    @staticmethod
    def tiny(text):
        label = QLabel(text)
        label.setObjectName("tiny")
        return label

    @staticmethod
    def card(title, subtitle):
        card = QFrame()
        card.setObjectName("glass")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 19, 20, 20)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setObjectName("cardTitle")
        layout.addWidget(heading)
        sub = QLabel(subtitle)
        sub.setObjectName("muted")
        sub.setWordWrap(True)
        layout.addWidget(sub)
        return card, layout

    def connection_card(self):
        card, layout = self.card("Connect your phone", "Choose how your phone will send audio to this PC.")
        options = QHBoxLayout()
        options.setSpacing(9)
        self.choice_buttons = {}
        for method, symbol, detail in (("Wi-Fi", "⌁", "Same network"), ("USB", "↕", "Low latency")):
            button = QPushButton(f"{symbol}\n{method}\n{detail}")
            button.setObjectName("choice")
            button.setProperty("selected", method == self.method)
            button.clicked.connect(lambda _checked=False, m=method: self.select_method(m))
            options.addWidget(button)
            self.choice_buttons[method] = button
        layout.addLayout(options)
        layout.addWidget(self.separator())
        for index, (title, detail) in enumerate((
            ("Open Tuk Mic on your phone", "Install and launch the companion app."),
            ("Connect to this computer", "Pair over Wi-Fi or plug in a USB cable."),
            ("Choose Tuk Mic as your input", "Select it in your PC sound settings."),
        ), 1):
            row = QHBoxLayout()
            number = QLabel(str(index))
            number.setObjectName("number")
            number.setAlignment(Qt.AlignmentFlag.AlignCenter)
            number.setFixedSize(27, 27)
            row.addWidget(number, 0, Qt.AlignmentFlag.AlignTop)
            copy = QVBoxLayout()
            label = QLabel(title)
            label.setStyleSheet("font-size:11px;font-weight:700")
            copy.addWidget(label)
            copy.addWidget(self.tiny(detail))
            row.addLayout(copy, 1)
            layout.addLayout(row)
        connect = QPushButton("Set up connection   →")
        connect.setObjectName("primary")
        connect.clicked.connect(self.connect_phone)
        layout.addStretch(1)
        layout.addWidget(connect)
        return card

    def status_card(self):
        card, layout = self.card("Microphone status", "Live input monitor")
        status = QFrame()
        status.setObjectName("subglass")
        status_row = QHBoxLayout(status)
        icon = QLabel("!")
        icon.setObjectName("warning")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_row.addWidget(icon)
        status_copy = QVBoxLayout()
        title = QLabel("Waiting for audio service")
        title.setStyleSheet("font-size:11px;font-weight:700")
        status_copy.addWidget(title)
        status_copy.addWidget(self.tiny("No phone connected"))
        status_row.addLayout(status_copy, 1)
        layout.addWidget(status)

        meter_heading = QHBoxLayout()
        level = QLabel("INPUT LEVEL")
        level.setObjectName("tiny")
        level.setStyleSheet("font-weight:700;letter-spacing:1px")
        meter_heading.addWidget(level)
        meter_heading.addStretch()
        meter_heading.addWidget(self.tiny("— dB"))
        layout.addLayout(meter_heading)
        track = QFrame()
        track.setFixedHeight(7)
        track.setStyleSheet("background:rgba(255,255,255,16);border:1px solid rgba(255,255,255,18);border-radius:4px")
        layout.addWidget(track)
        layout.addWidget(self.tiny("Waiting for a connection"))
        layout.addWidget(self.separator())
        layout.addWidget(self.eyebrow("CONNECTION"))
        self.transport_value = QLabel("Not selected")
        for name, value in (("Transport", self.transport_value), ("Sample rate", self.tiny("—")), ("Latency", self.tiny("—"))):
            row = QHBoxLayout()
            row.addWidget(self.muted(name))
            row.addStretch()
            value.setStyleSheet("font-size:11px;font-weight:700")
            row.addWidget(value)
            layout.addLayout(row)
        layout.addStretch(1)
        return card

    @staticmethod
    def separator():
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color:rgba(190,222,255,35)")
        return line

    def select_method(self, method):
        self.method = method
        self.transport_value.setText(method)
        for name, button in self.choice_buttons.items():
            button.setProperty("selected", name == method)
            button.style().unpolish(button)
            button.style().polish(button)

    def connect_phone(self):
        QMessageBox.information(
            self, "Connection setup",
            f"{self.method} pairing needs the Tuk Mic phone app and PC audio service.\n\n"
            "The audio services are not included yet, so a microphone connection cannot start from this frontend.",
        )

    def notice(self, title, message):
        QMessageBox.information(self, title, message)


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
