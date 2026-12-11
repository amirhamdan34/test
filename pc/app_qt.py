"""Modern PySide6 entry point for Pico Camera.

The Qt interface is intentionally independent of the existing Tk interface:
hardware, camera and protocol classes are reused, but widgets are native Qt.
"""

from pathlib import Path
import sys
import uuid
import time

from PySide6.QtCore import QByteArray, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firmware"))

from controller import FIRMWARE, PROTOCOL
from camera_capture import CameraCapture
from link import DemoLink, SerialLink


QSS = """
* {
    font-family: "Segoe UI";
    color: #211B35;
}
QMainWindow, QWidget#central {
    background: #F7F5FC;
}
QFrame#header {
    background: #FFFFFF;
    border: 1px solid #E3DDF0;
    border-radius: 14px;
}
QFrame#cameraCard {
    background: #151426;
    border-radius: 16px;
}
QFrame#controlCard {
    background: #FFFFFF;
    border: 1px solid #E3DDF0;
    border-radius: 14px;
}
QLabel#title {
    font-size: 18px;
    font-weight: 700;
}
QLabel#status {
    color: #716982;
}
QLabel#cameraStatus {
    color: #A78BFA;
    font-size: 11px;
}
QLabel#axisValue {
    color: #5426A8;
    font-size: 20px;
    font-weight: 700;
}
QTabWidget::pane {
    border: 0;
    background: #F7F5FC;
}
QTabBar::tab {
    background: #EDE7FA;
    color: #716982;
    padding: 9px 16px;
    margin-right: 4px;
    border-radius: 8px;
}
QTabBar::tab:selected {
    background: #5426A8;
    color: white;
}
QPushButton {
    background: #FFFFFF;
    border: 1px solid #E3DDF0;
    border-radius: 8px;
    padding: 9px 12px;
}
QPushButton:hover {
    background: #EDE7FA;
    border-color: #A78BFA;
}
QPushButton#primary {
    background: #5426A8;
    border: 0;
    color: white;
    font-weight: 700;
}
QPushButton#primary:hover {
    background: #7848D8;
}
QPushButton#danger {
    background: #C93636;
    border: 0;
    color: white;
    font-weight: 700;
    padding-left: 18px;
    padding-right: 18px;
}
QComboBox, QLineEdit {
    background: #FFFFFF;
    border: 1px solid #E3DDF0;
    border-radius: 8px;
    padding: 7px 9px;
}
QComboBox:focus, QLineEdit:focus {
    border: 2px solid #A78BFA;
}
QScrollArea {
    border: 0;
    background: transparent;
}
"""


class Card(QFrame):
    def __init__(self, title):
        super().__init__()
        self.setObjectName("controlCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        title_label = QLabel(title)
        title_label.setObjectName("title")
        layout.addWidget(title_label)
        self.body = layout


class PicoCameraQt(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pico Camera Auto 3.1")
        self.resize(1180, 760)
        self.setMinimumSize(1020, 680)

        self.link = None
        self.capture = None
        self.session = ""
        self.ident = 0
        self.ready = False
        self.state = None

        root = QWidget()
        root.setObjectName("central")
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(14, 14, 14, 14)
        main.setSpacing(10)

        header = QFrame()
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 10, 14, 10)

        title = QLabel("Pico Camera")
        title.setObjectName("title")
        header_layout.addWidget(title)

        header_layout.addStretch()
        header_layout.addWidget(QLabel("Seri port"))
        self.port = QComboBox()
        self.port.setMinimumWidth(180)
        self.refresh_ports()
        header_layout.addWidget(self.port)

        self.connect_button = QPushButton("Bağlan")
        self.connect_button.setObjectName("primary")
        self.connect_button.clicked.connect(self.connect)
        header_layout.addWidget(self.connect_button)

        disconnect_button = QPushButton("Kes")
        disconnect_button.clicked.connect(self.disconnect)
        header_layout.addWidget(disconnect_button)

        stop_button = QPushButton("ACİL STOP")
        stop_button.setObjectName("danger")
        stop_button.clicked.connect(self.stop)
        header_layout.addWidget(stop_button)
        main.addWidget(header)

        self.tabs = QTabWidget()
        main.addWidget(self.tabs, 1)

        camera_tab = QWidget()
        camera_layout = QHBoxLayout(camera_tab)
        camera_layout.setContentsMargins(0, 8, 0, 0)
        camera_layout.setSpacing(10)

        camera_card = QFrame()
        camera_card.setObjectName("cameraCard")
        camera_layout_inner = QVBoxLayout(camera_card)
        camera_layout_inner.setContentsMargins(10, 10, 10, 10)

        camera_toolbar = QHBoxLayout()
        self.camera_source = QComboBox()
        self.camera_source.addItems(["DSHOW", "MSMF", "HIKROBOT"])
        self.camera_index = QLineEdit("0")
        self.camera_index.setMaximumWidth(70)
        camera_toolbar.addWidget(QLabel("Kaynak"))
        camera_toolbar.addWidget(self.camera_source)
        camera_toolbar.addWidget(QLabel("No"))
        camera_toolbar.addWidget(self.camera_index)
        open_camera = QPushButton("Kamerayı aç")
        open_camera.setObjectName("primary")
        open_camera.clicked.connect(self.open_camera)
        camera_toolbar.addWidget(open_camera)
        camera_toolbar.addStretch()
        camera_layout_inner.addLayout(camera_toolbar)

        self.camera_view = QLabel("Kamera görüntüsü bekleniyor")
        self.camera_view.setAlignment(Qt.AlignCenter)
        self.camera_view.setMinimumSize(560, 420)
        self.camera_view.setStyleSheet("color: #A78BFA; background: #151426; border-radius: 10px;")
        camera_layout_inner.addWidget(self.camera_view, 1)
        self.camera_status = QLabel("Açılmamış")
        self.camera_status.setObjectName("cameraStatus")
        camera_layout_inner.addWidget(self.camera_status)
        camera_layout.addWidget(camera_card, 3)

        side = QScrollArea()
        side.setWidgetResizable(True)
        side_widget = QWidget()
        side_layout = QVBoxLayout(side_widget)
        side_layout.setContentsMargins(0, 0, 4, 0)
        side_layout.setSpacing(8)
        self.axis_cards = {}
        for axis in "XYZ":
            card = Card(f"{axis} ekseni")
            value = QLabel("Konum bilinmiyor")
            value.setObjectName("axisValue")
            card.body.addWidget(value)
            speed = QLineEdit("10")
            jog = QLineEdit("1")
            target = QLineEdit("0")
            card.body.addWidget(QLabel("Hız (mm/s)"))
            card.body.addWidget(speed)
            card.body.addWidget(QLabel("Jog mesafesi (mm)"))
            card.body.addWidget(jog)
            card.body.addWidget(QLabel("ABS hedef (mm)"))
            card.body.addWidget(target)
            actions = QHBoxLayout()
            left = QPushButton("−")
            right = QPushButton("+")
            zero = QPushButton("Sıfırla")
            abs_button = QPushButton("ABS")
            left.clicked.connect(lambda _, a=axis: self.jog(a, -1))
            right.clicked.connect(lambda _, a=axis: self.jog(a, 1))
            zero.clicked.connect(lambda _, a=axis: self.send("zero", axis=a))
            abs_button.clicked.connect(lambda _, a=axis: self.absolute(a))
            actions.addWidget(left)
            actions.addWidget(right)
            actions.addWidget(zero)
            actions.addWidget(abs_button)
            card.body.addLayout(actions)
            side_layout.addWidget(card)
            self.axis_cards[axis] = {
                "value": value,
                "speed": speed,
                "jog": jog,
                "target": target,
            }

        arm_card = Card("Bağlantı")
        arm = QPushButton("Hareket izni aç")
        arm.setObjectName("primary")
        arm.clicked.connect(lambda: self.send("arm"))
        arm_card.body.addWidget(arm)
        soft = QPushButton("Yumuşak duruş")
        soft.clicked.connect(lambda: self.send("soft_stop"))
        arm_card.body.addWidget(soft)
        side_layout.addWidget(arm_card)
        side_layout.addStretch()
        side.setWidget(side_widget)
        camera_layout.addWidget(side, 1)
        self.tabs.addTab(camera_tab, "Kamera")

        placeholder = QLabel("Çizim ve otomatik akış Tk arayüzünde kullanılmaya devam ediyor.")
        placeholder.setAlignment(Qt.AlignCenter)
        placeholder.setObjectName("status")
        self.tabs.addTab(placeholder, "Çizim / Otomatik")

        self.feedback = QLabel("Hazır. Ödeme gerekmez.")
        self.feedback.setObjectName("status")
        main.addWidget(self.feedback)

        self.serial_timer = QTimer(self)
        self.serial_timer.timeout.connect(self.pump)
        self.serial_timer.start(30)

        self.camera_timer = QTimer(self)
        self.camera_timer.timeout.connect(self.poll_camera)
        self.camera_timer.start(33)

    def refresh_ports(self):
        ports = ["SIMÜLATÖR"]
        try:
            from serial.tools import list_ports
            ports += [p.device for p in list_ports.comports()]
        except ImportError:
            pass
        self.port.clear()
        self.port.addItems(ports)

    def connect(self):
        self.disconnect()
        try:
            selected = self.port.currentText()
            self.link = DemoLink() if selected == "SIMÜLATÖR" else SerialLink(selected)
            self.session = uuid.uuid4().hex
            self.ident = 0
            self.send("hello", protocol=PROTOCOL)
            self.feedback.setText("Bağlantı doğrulanıyor…")
        except Exception as exc:
            self.feedback.setText(str(exc))

    def disconnect(self):
        if self.link:
            try:
                self.link.send({"cmd": "stop"})
            except Exception:
                pass
            self.link.close()
        self.link = None
        self.ready = False
        self.state = None

    def send(self, cmd, **kwargs):
        if not self.link:
            self.feedback.setText("Önce cihaza bağlanın.")
            return None
        self.ident += 1
        msg = {"cmd": cmd, "id": self.ident, "session": self.session, **kwargs}
        try:
            self.link.send(msg)
            return self.ident
        except Exception as exc:
            self.feedback.setText(f"Bağlantı hatası: {exc}")
            return None

    def pump(self):
        if not self.link:
            return
        for msg in self.link.poll():
            if "link_error" in msg:
                self.feedback.setText("Bağlantı kesildi: " + msg["link_error"])
                self.disconnect()
                return
            state = msg.get("state")
            if not isinstance(state, dict):
                continue
            if state.get("protocol") != PROTOCOL or state.get("firmware") != FIRMWARE:
                self.feedback.setText("Pico Camera 2.3 firmware gerekli.")
                self.disconnect()
                return
            if state.get("session") != self.session:
                continue
            self.state = state
            if msg.get("id") is not None and not msg.get("ok", True):
                self.feedback.setText(msg.get("error", "Komut reddedildi"))
                continue
            if state.get("armed"):
                self.feedback.setText("Hareket izni açık")
            for axis in "XYZ":
                item = state["axes"][axis]
                self.axis_cards[axis]["value"].setText(f"{item['mm']:g} mm")
            if msg.get("event") == "done":
                self.feedback.setText("Hareket tamamlandı")

    def jog(self, axis, sign):
        try:
            card = self.axis_cards[axis]
            distance = float(card["speed"].text().replace(",", "."))
            jog_distance = float(card["jog"].text().replace(",", "."))
            if distance <= 0 or jog_distance <= 0:
                raise ValueError
            self.send("jog", axis=axis, distance=sign * jog_distance,
                      speed=distance, ramp_up_ms=150, ramp_down_ms=150)
        except ValueError:
            self.feedback.setText("Hız 0’dan büyük sayı olmalı.")

    def absolute(self, axis):
        try:
            card = self.axis_cards[axis]
            position = float(card["target"].text().replace(",", "."))
            speed = float(card["speed"].text().replace(",", "."))
            self.send("abs", axis=axis, position=position, speed=speed,
                      ramp_up_ms=150, ramp_down_ms=150)
        except ValueError:
            self.feedback.setText("ABS hedefi ve hız geçerli sayı olmalı.")

    def stop(self):
        self.send("stop")

    def open_camera(self):
        try:
            index = int(self.camera_index.text())
            previous = self.capture
            if previous:
                previous.close()
            self.capture = CameraCapture(
                index,
                self.camera_source.currentText(),
                previous=previous,
            )
            self.camera_status.setText("Kamera açılıyor…")
        except ValueError:
            self.camera_status.setText("Kamera numarası 0–20 olmalı.")

    def poll_camera(self):
        if not self.capture:
            return
        if self.capture.error:
            self.camera_status.setText(self.capture.error)
            return
        frame, stamp = self.capture.latest()
        if frame is None:
            return
        image = frame.convert("RGBA")
        rgba = bytes(image.tobytes("raw", "RGBA"))
        qimage = QImage(rgba, image.width, image.height, QImage.Format.Format_RGBA8888)
        pixmap = QPixmap.fromImage(qimage)
        size = self.camera_view.size()
        self.camera_view.setPixmap(pixmap.scaled(
            size.width() - 20,
            size.height() - 20,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        ))
        self.camera_status.setText("Canlı görüntü")

    def closeEvent(self, event):
        if self.capture:
            self.capture.close()
        self.disconnect()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    window = PicoCameraQt()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
