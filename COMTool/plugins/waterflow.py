'''
    水流量表（热量表）只读插件

    帧格式（CJ/T 188 风格）：
        [FE...] 68 T A0..A6 C L DATA(L) CS 16
        - T=0x20 热量表（0x10 冷水表 / 0x11 热水表 / 0x30 燃气表 / 0x40 电表）
        - 地址 7 字节 BCD，低字节在前；界面按显示顺序填写，如 61159002000000
        - CS = sum(68 ... 最后一个数据字节) & 0xFF
    读指令固定：C=01 L=03 DATA=90 1F 00
        样例：FE FE FE FE 68 20 00 00 00 02 90 15 61 01 03 90 1F 00 43 16
    应答：C=81，数据区以 90 1F 开头，随后各字段为 BCD，字节顺序与帧内一致（高字节在前，不做反序）
'''
try:
    from i18n import _
except ImportError:
    from COMTool.i18n import _

try:
    from .dbg import Plugin as DbgPlugin
except ImportError:
    from dbg import Plugin as DbgPlugin

try:
    from conn.base import ConnectionStatus
except ImportError:
    from COMTool.conn.base import ConnectionStatus

from PyQt5.QtCore import pyqtSignal, QTimer
from PyQt5.QtWidgets import (QPushButton, QGridLayout, QTextEdit,
                             QLabel, QCheckBox, QLineEdit, QGroupBox)
from PyQt5.QtGui import QFont, QTextCursor
import threading
import time
from datetime import datetime

METER_TYPE_HEAT = 0x20
READ_DATA = b"\x90\x1F\x00"
FRAME_HEAD = b"\xFE\xFE\xFE\xFE"

# 热量表 90 1F 应答字段，帧内为 BCD（高字节在前，不做反序）
# (显示名, 从数据区末尾起算的偏移, 字节数, 小数位, 单位)
# 说明：偏移由样例帧推导；不同表计若字段长度/顺序不同，调整此表即可
HEAT_FIELDS = [
    (_("Heat Power"), -30, 2, 2, "kW"),
    (_("Flow Rate"), -26, 2, 2, "m³/h"),
    (_("Accumulated Flow"), -22, 3, 0, "m³"),
    (_("Supply Temperature"), -17, 2, 2, "℃"),
    (_("Return Temperature"), -14, 2, 2, "℃"),
    (_("Accumulated Working Time"), -12, 3, 0, "h"),
]

METER_TYPE_NAMES = {
    0x10: _("Cold Water Meter"),
    0x11: _("Hot Water Meter"),
    0x20: _("Heat Meter"),
    0x30: _("Gas Meter"),
    0x40: _("Electricity Meter"),
}


def hex_str(data: bytes) -> str:
    return " ".join("{:02X}".format(b) for b in data)


def bcd_byte(b: int) -> int:
    hi, lo = b >> 4, b & 0x0F
    if hi > 9 or lo > 9:
        raise ValueError("not bcd")
    return hi * 10 + lo


def bcd_to_int(raw: bytes) -> int:
    '''按帧内字节顺序转整数（高字节在前），如 01 79 -> 179'''
    value = 0
    for b in raw:
        value = value * 100 + bcd_byte(b)
    return value


def normalize_address(text) -> bytes:
    '''把界面填写的地址转为 7 字节（显示顺序），不合法返回 None'''
    s = "".join(str(text).split())
    if len(s) != 14:
        return None
    try:
        return bytes.fromhex(s)
    except ValueError:
        return None


def build_read_frame(address) -> bytes:
    '''组装读表指令，地址不合法返回 b""'''
    addr = normalize_address(address)
    if addr is None:
        return b""
    body = bytes([0x68, METER_TYPE_HEAT]) + addr[::-1] + bytes([0x01, len(READ_DATA)]) + READ_DATA
    body += bytes([sum(body) & 0xFF, 0x16])
    return FRAME_HEAD + body


def parse_frame(frame: bytes):
    '''解析一帧完整数据（以 0x68 开头，含 CS 与 16 结束符）'''
    if len(frame) < 13 or frame[0] != 0x68:
        return None
    length = frame[10]
    if len(frame) < 13 + length:
        return None
    data = frame[11:11 + length]
    return {
        "type": frame[1],
        "address": frame[2:9][::-1].hex().upper(),
        "ctrl": frame[9],
        "di": data[:2],
        "data": data,
        "frame": frame[:13 + length],
    }


def decode_datetime(raw: bytes):
    '''实时时间：7 字节，yy(2) MM dd hh mm ss，高字节在前，如 20 26 11 27 03 32 05 -> 2026-11-27 03:32:05'''
    if len(raw) != 7:
        return None
    try:
        yy = bcd_byte(raw[0]) * 100 + bcd_byte(raw[1])
        mm = bcd_byte(raw[2])
        dd = bcd_byte(raw[3])
        hh = bcd_byte(raw[4])
        mi = bcd_byte(raw[5])
        ss = bcd_byte(raw[6])
    except ValueError:
        return None
    return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(yy, mm, dd, hh, mi, ss)


def parse_heat_data(data: bytes):
    '''解析 90 1F 应答数据区（含 DI），长度不符返回 None'''
    if len(data) < 46:
        return None
    fields = []
    for name, offset, length, decimals, unit in HEAT_FIELDS:
        start = len(data) + offset
        raw = data[start:start + length]
        try:
            value = bcd_to_int(raw)
            text = "{:.{}f}".format(value / (10 ** decimals), decimals)
        except ValueError:
            text = None
        fields.append((name, text, raw, unit))
    return {
        "fields": fields,
        "time": decode_datetime(data[-9:-2]),
        "status": data[-2:],
    }


def format_parse_result(info) -> str:
    '''把解析结果格式化为多行文本'''
    stamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    type_name = METER_TYPE_NAMES.get(info["type"], "Type 0x{:02X}".format(info["type"]))
    lines = ["[{}] <= {} {}".format(stamp, info["address"], type_name)]
    data = info["data"]
    if info["ctrl"] == 0x81 and data[:2] == READ_DATA[:2]:
        parsed = parse_heat_data(data)
        if parsed is None:
            lines.append("  " + _("Data length {} not as expected 46, show raw only").format(len(data)))
        else:
            for name, text, raw, unit in parsed["fields"]:
                if text is None:
                    lines.append("  {}: {} ({})".format(name, _("BCD error"), hex_str(raw)))
                else:
                    lines.append("  {}: {} {}".format(name, text, unit))
            lines.append("  {}: {}".format(_("Real Time"), parsed["time"] or _("Invalid")))
            lines.append("  {}: {}".format(_("Status"), hex_str(parsed["status"])))
    else:
        if info["ctrl"] == 0x81:
            lines.append("  DI {} ({})".format(hex_str(data[:2]), _("Unknown")))
            lines.append("  {}: {}".format(_("Data"), hex_str(data)))
        else:
            lines.append("  {}: 0x{:02X}".format(_("Control Code"), info["ctrl"]))
            lines.append("  {}: {}".format(_("Data"), hex_str(data)))
    lines.append("  {}: {}".format(_("Raw frame"), hex_str(info["frame"])))
    return "\n".join(lines) + "\n"


class Plugin(DbgPlugin):
    id = "waterflow"
    name = _("Water Flow Meter")

    parseSignal = pyqtSignal(str)

    def onInit(self, config):
        super().onInit(config)
        default = {
            "address": "61159002000000",
            "autoRead": False,
            "autoReadInterval": 1000,
        }
        for k in default:
            if k not in self.config:
                self.config[k] = default[k]
        self.rxParseBuf = b""
        self.lastParseTime = 0
        self.lockParse = threading.Lock()
        self.readTimer = None

    def onWidgetMain(self, parent):
        mainWidget = super().onWidgetMain(parent)
        self.parseArea = QTextEdit()
        self.parseArea.setReadOnly(True)
        self.parseArea.setLineWrapMode(QTextEdit.NoWrap)
        # 限制解析区最大行数，避免长时间自动读取导致内存增长
        self.parseArea.document().setMaximumBlockCount(5000)
        self.parseArea.setFont(QFont('Menlo,Consolas,Bitstream Vera Sans Mono,Courier New,monospace, Microsoft YaHei', 10))
        self.parseArea.setPlaceholderText(_("Meter data will be parsed and shown here"))
        # 接收区 / 解析结果 / 发送区 / 发送历史
        mainWidget.insertWidget(1, self.parseArea)
        mainWidget.setStretchFactor(0, 7)
        mainWidget.setStretchFactor(1, 4)
        mainWidget.setStretchFactor(2, 2)
        mainWidget.setStretchFactor(3, 1)
        self.parseSignal.connect(self.onParseText)
        return mainWidget

    def onWidgetSettings(self, parent):
        widget = super().onWidgetSettings(parent)
        layout = widget.layout()
        self.meterGroupBox = QGroupBox(_("Meter Command"))
        grid = QGridLayout()
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setVerticalSpacing(3)
        grid.setHorizontalSpacing(4)
        self.addressLabel = QLabel(_("Meter Address"))
        self.addressInput = QLineEdit()
        self.addressInput.setPlaceholderText("61159002000000")
        self.addressInput.setToolTip(_("14 hex digits, e.g. 61159002000000"))
        self.framePreview = QLineEdit()
        self.framePreview.setReadOnly(True)
        self.framePreview.setToolTip(_("Read command assembled from address"))
        self.readButton = QPushButton(_("Read Once"))
        self.autoReadCheckBox = QCheckBox(_("Auto Read"))
        self.autoReadInterval = QLineEdit("1000")
        self.autoReadInterval.setProperty("class", "smallInput")
        self.autoReadInterval.setMaximumWidth(75)
        self.autoReadInterval.setToolTip(_("Auto read interval, unit: ms"))
        grid.addWidget(self.addressLabel, 0, 0, 1, 1)
        grid.addWidget(self.addressInput, 0, 1, 1, 3)
        grid.addWidget(QLabel(_("Read Command")), 1, 0, 1, 1)
        grid.addWidget(self.framePreview, 1, 1, 1, 3)
        grid.addWidget(self.readButton, 2, 0, 1, 2)
        grid.addWidget(self.autoReadCheckBox, 2, 2, 1, 1)
        grid.addWidget(self.autoReadInterval, 2, 3, 1, 1)
        self.meterGroupBox.setLayout(grid)
        layout.addWidget(self.meterGroupBox)
        return widget

    def onUiInitDone(self):
        super().onUiInitDone()
        self.addressInput.setText(self.config["address"])
        self.autoReadInterval.setText(str(self.config["autoReadInterval"]))
        self.autoReadCheckBox.setChecked(self.config["autoRead"])
        self.updateFramePreview()
        self.addressInput.textChanged.connect(self.onAddressChanged)
        self.readButton.clicked.connect(self.onReadOnce)
        self.autoReadCheckBox.clicked.connect(self.onAutoReadChanged)
        self.autoReadInterval.textChanged.connect(self.onAutoReadIntervalChanged)
        self.readTimer = QTimer()
        self.readTimer.timeout.connect(self.onAutoReadTimeout)
        if self.config["autoRead"]:
            self.startAutoRead()

    def onDel(self):
        self.stopAutoRead()
        super().onDel()

    def onConnChanged(self, status, msg):
        super().onConnChanged(status, msg)
        if status == ConnectionStatus.CONNECTED and self.config["autoRead"]:
            self.startAutoRead()

    def changeFontSize(self, size):
        super().changeFontSize(size)
        if getattr(self, "parseArea", None) is not None:
            font = self.parseArea.font()
            font.setPointSize(size)
            self.parseArea.setFont(font)

    def clearReceiveBuffer(self):
        super().clearReceiveBuffer()
        if getattr(self, "parseArea", None) is not None:
            self.parseArea.clear()

    def onParseText(self, text):
        self.parseArea.moveCursor(QTextCursor.End)
        self.parseArea.insertPlainText(text)
        self.parseArea.moveCursor(QTextCursor.End)

    def updateFramePreview(self):
        frame = build_read_frame(self.config["address"])
        if frame:
            self.framePreview.setText(hex_str(frame))
        else:
            self.framePreview.setText(_("Address error, should be 14 hex digits like 61159002000000"))

    def onAddressChanged(self, text):
        self.config["address"] = text
        self.updateFramePreview()

    def onReadOnce(self):
        if not self.isConnected():
            self.hintSignal.emit("warning", _("Warning"), _("Connect first please"))
            return
        self.sendReadFrame()

    def sendReadFrame(self):
        frame = build_read_frame(self.config["address"])
        if not frame:
            self.hintSignal.emit("error", _("Error"), _("Address error, should be 14 hex digits like 61159002000000"))
            return
        self.send(data_bytes=frame, callback=self.onSent)

    def onAutoReadChanged(self):
        self.config["autoRead"] = self.autoReadCheckBox.isChecked()
        if self.config["autoRead"]:
            self.startAutoRead()
        else:
            self.stopAutoRead()

    def onAutoReadIntervalChanged(self):
        self.bindVar(self.autoReadInterval, self.config, "autoReadInterval", vtype=int,
                     vErrorMsg=_("Auto read interval error, must be integer"), emptyDefault="1000")
        if self.config["autoRead"]:
            self.startAutoRead()

    def startAutoRead(self):
        if self.readTimer is None:
            return
        try:
            interval = max(100, int(self.config["autoReadInterval"]))
        except Exception:
            interval = 1000
        self.readTimer.start(interval)

    def stopAutoRead(self):
        if self.readTimer is not None:
            self.readTimer.stop()

    def onAutoReadTimeout(self):
        if not self.isConnected():
            return
        frame = build_read_frame(self.config["address"])
        if frame:
            self.send(data_bytes=frame, callback=self.onSent)

    def onReceived(self, data: bytes):
        super().onReceived(data)
        with self.lockParse:
            now = time.time()
            # 超过 2s 未收到新数据，丢弃残留半帧
            if now - self.lastParseTime > 2.0:
                self.rxParseBuf = b""
            self.lastParseTime = now
            buf = self.rxParseBuf + data
            if len(buf) > 4096:
                buf = buf[-2048:]
            while True:
                idx = buf.find(b"\x68")
                if idx < 0:
                    buf = b""
                    break
                if idx > 0:
                    buf = buf[idx:]
                if len(buf) < 13:
                    break
                length = buf[10]
                if length > 200:
                    buf = buf[1:]
                    continue
                total = 13 + length
                if len(buf) < total:
                    break
                frame = buf[:total]
                if (sum(frame[:11 + length]) & 0xFF) != frame[11 + length] or frame[12 + length] != 0x16:
                    buf = buf[1:]
                    continue
                buf = buf[total:]
                info = parse_frame(frame)
                if info:
                    self.parseSignal.emit(format_parse_result(info))
            self.rxParseBuf = buf
