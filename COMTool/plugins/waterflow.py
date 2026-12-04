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
    import utils
except ImportError:
    from COMTool import utils

try:
    from conn.base import ConnectionStatus
except ImportError:
    from COMTool.conn.base import ConnectionStatus

from PyQt5.QtCore import pyqtSignal, QTimer
from PyQt5.QtWidgets import (QPushButton, QGridLayout, QTextEdit,
                             QLabel, QCheckBox, QLineEdit, QGroupBox,
                             QFileDialog)
from PyQt5.QtGui import QFont, QTextCursor
import threading
import time
import os
from datetime import datetime

METER_TYPE_HEAT = 0x20
READ_DATA = b"\x90\x1F\x00"
FRAME_HEAD = b"\xFE\xFE\xFE\xFE"

# 热量表 90 1F 应答字段，帧内为 BCD（高字节在前，不做反序）
# (显示缩写, 显示名, 从数据区末尾起算的偏移, 字节数, 小数位, 单位)
# 说明：偏移由样例帧推导；不同表计若字段长度/顺序不同，调整此表即可
HEAT_FIELDS = [
    ("HP", _("Heat Power"), -30, 2, 2, "kW"),
    ("FRate", _("Flow Rate"), -26, 2, 2, "m³/h"),
    ("AF", _("Accumulated Flow"), -22, 3, 0, "m³"),
    ("ST", _("Supply Temperature"), -17, 2, 2, "℃"),
    ("RT", _("Return Temperature"), -14, 2, 2, "℃"),
    ("AT", _("Accumulated Working Time"), -12, 3, 0, "h"),
]

# 仿真输出模板：真实热量表 90 1F 应答的数据区（46 字节）
SIM_TEMPLATE_DATA = bytes.fromhex(
    "90 1F 00 00 00 00 79 05 00 00 00 91 05 00 00 00 00 17 00 00 00 00 35 "
    "00 00 37 09 2C 00 19 05 00 45 42 05 58 04 20 26 11 27 09 02 05 00 70")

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


def int_to_bcd(value: int, length: int) -> bytes:
    '''整数转 BCD，如 (3709, 3) -> 00 37 09'''
    text = "{:0{}d}".format(int(value), length * 2)
    if len(text) > length * 2:
        raise ValueError("value too large")
    return bytes(int(text[i:i + 2], 16) for i in range(0, len(text), 2))


def build_sim_frame(address, tick=0) -> bytes:
    '''生成一帧仿真应答，字段在样例基础上缓慢变化，结构与真实表计一致'''
    data = bytearray(SIM_TEMPLATE_DATA)
    values = [
        17 + (tick // 5) % 3,     # HP   0.17 ~ 0.19 kW
        0,                        # FRate 0.00 m³/h
        3709 + tick // 10,        # AF   累计流量
        1905,                     # ST   19.05 ℃
        4542 + (tick // 7) % 3,   # RT   45.42 ~ 45.44 ℃
        55804 + tick // 1800,     # AT   累计工作时间
    ]
    for (abbr, name, offset, length, decimals, unit), value in zip(HEAT_FIELDS, values):
        start = len(data) + offset
        data[start:start + length] = int_to_bcd(value, length)
    now = datetime.now()
    data[-9:-2] = bytes([0x20] + [int_to_bcd(v, 1)[0] for v in
                                  (now.year % 100, now.month, now.day,
                                   now.hour, now.minute, now.second)])
    data[-2:] = b"\x00\x70"

    addr = normalize_address(address)
    if addr is None:
        addr = bytes.fromhex("61159002000000")
    body = bytes([0x68, METER_TYPE_HEAT]) + addr[::-1] + bytes([0x81, len(data)]) + bytes(data)
    body += bytes([sum(body) & 0xFF, 0x16])
    return b"\xFE\xFE" + body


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
    for abbr, name, offset, length, decimals, unit in HEAT_FIELDS:
        start = len(data) + offset
        raw = data[start:start + length]
        try:
            value = bcd_to_int(raw)
            text = "{:.{}f}".format(value / (10 ** decimals), decimals)
        except ValueError:
            text = None
        fields.append((abbr, text, raw, unit))
    return {
        "fields": fields,
        "time": decode_datetime(data[-9:-2]),
        "status": data[-2:],
    }


def format_parse_result(info) -> str:
    '''把解析结果格式化为单行文本，如：
       [2026-11-26 15:09:42.245] HP: 0.17 kW, FRate: 0.00 m³/h, AF: 3709 m³, ST: 19.09 ℃, RT: 46.72 ℃, AT: 55803 h, RT 2026-11-27 08:52:05, St: 00 70
    '''
    stamp = utils.datetime_format_ms(datetime.now())
    data = info["data"]
    if info["ctrl"] == 0x81 and data[:2] == READ_DATA[:2]:
        parsed = parse_heat_data(data)
        if parsed is None:
            return "[{}] data length {} not as expected 46\n".format(stamp, len(data))
        parts = []
        for abbr, text, raw, unit in parsed["fields"]:
            if text is None:
                parts.append("{}: {} ({})".format(abbr, _("BCD error"), hex_str(raw)))
            else:
                parts.append("{}: {} {}".format(abbr, text, unit))
        parts.append("RT {}".format(parsed["time"] or _("Invalid")))
        parts.append("St: {}".format(hex_str(parsed["status"])))
        return "[{}] {}\n".format(stamp, ", ".join(parts))
    if info["ctrl"] == 0x81:
        return "[{}] DI {} ({})\n".format(stamp, hex_str(data[:2]), _("Unknown"))
    return "[{}] {}: 0x{:02X}\n".format(stamp, _("Control Code"), info["ctrl"])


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
            "saveParse": False,
            "saveParsePath": "",
            "simulate": False,
            "simulateInterval": 2000,
        }
        for k in default:
            if k not in self.config:
                self.config[k] = default[k]
        self.rxParseBuf = b""
        self.lastParseTime = 0
        self.lockParse = threading.Lock()
        self.readTimer = None
        self.simTimer = None
        self.simTick = 0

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
        self.simulateCheckBox = QCheckBox(_("Simulate Output"))
        self.simulateCheckBox.setToolTip(_("Output simulated meter data periodically, no hardware needed"))
        self.simulateInterval = QLineEdit("2000")
        self.simulateInterval.setProperty("class", "smallInput")
        self.simulateInterval.setMaximumWidth(75)
        self.simulateInterval.setToolTip(_("Simulation interval, unit: ms"))
        grid.addWidget(self.addressLabel, 0, 0, 1, 1)
        grid.addWidget(self.addressInput, 0, 1, 1, 3)
        grid.addWidget(QLabel(_("Read Command")), 1, 0, 1, 1)
        grid.addWidget(self.framePreview, 1, 1, 1, 3)
        grid.addWidget(self.readButton, 2, 0, 1, 2)
        grid.addWidget(self.autoReadCheckBox, 2, 2, 1, 1)
        grid.addWidget(self.autoReadInterval, 2, 3, 1, 1)
        grid.addWidget(self.simulateCheckBox, 3, 0, 1, 2)
        grid.addWidget(self.simulateInterval, 3, 2, 1, 2)
        self.meterGroupBox.setLayout(grid)
        layout.addWidget(self.meterGroupBox)

        self.saveParseGroupBox = QGroupBox(_("Save Parsed Data"))
        saveGrid = QGridLayout()
        saveGrid.setContentsMargins(4, 4, 4, 4)
        saveGrid.setVerticalSpacing(3)
        saveGrid.setHorizontalSpacing(4)
        self.saveParseCheckBox = QCheckBox(_("Save parsed data to file"))
        self.saveParsePathEdit = QLineEdit()
        self.saveParsePathEdit.setReadOnly(True)
        self.saveParsePathEdit.setPlaceholderText(_("Select a file to save parsed data"))
        self.saveParseBrowseBtn = QPushButton(_("Browse..."))
        saveGrid.addWidget(self.saveParseCheckBox, 0, 0, 1, 4)
        saveGrid.addWidget(QLabel(_("File")), 1, 0, 1, 1)
        saveGrid.addWidget(self.saveParsePathEdit, 1, 1, 1, 2)
        saveGrid.addWidget(self.saveParseBrowseBtn, 1, 3, 1, 1)
        self.saveParseGroupBox.setLayout(saveGrid)
        layout.addWidget(self.saveParseGroupBox)
        return widget

    def onUiInitDone(self):
        super().onUiInitDone()
        self.addressInput.setText(self.config["address"])
        self.autoReadInterval.setText(str(self.config["autoReadInterval"]))
        self.autoReadCheckBox.setChecked(self.config["autoRead"])
        self.simulateCheckBox.setChecked(self.config["simulate"])
        self.simulateInterval.setText(str(self.config["simulateInterval"]))
        self.saveParseCheckBox.setChecked(self.config["saveParse"])
        self.saveParsePathEdit.setText(self.config["saveParsePath"])
        self.saveParsePathEdit.setToolTip(self.config["saveParsePath"])
        self.updateFramePreview()
        self.addressInput.textChanged.connect(self.onAddressChanged)
        self.readButton.clicked.connect(self.onReadOnce)
        self.autoReadCheckBox.clicked.connect(self.onAutoReadChanged)
        self.autoReadInterval.textChanged.connect(self.onAutoReadIntervalChanged)
        self.simulateCheckBox.clicked.connect(self.onSimulateChanged)
        self.simulateInterval.textChanged.connect(self.onSimulateIntervalChanged)
        self.saveParseCheckBox.clicked.connect(lambda: self.bindVar(self.saveParseCheckBox, self.config, "saveParse"))
        self.saveParseBrowseBtn.clicked.connect(self.selectParseFile)
        self.readTimer = QTimer()
        self.readTimer.timeout.connect(self.onAutoReadTimeout)
        self.simTimer = QTimer()
        self.simTimer.timeout.connect(self.onSimulateTimeout)
        if self.config["autoRead"]:
            self.startAutoRead()
        if self.config["simulate"]:
            self.startSimulate()

    def onDel(self):
        self.stopAutoRead()
        self.stopSimulate()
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

    def selectParseFile(self):
        oldPath = self.config.get("saveParsePath", "")
        if oldPath and os.path.isdir(oldPath):
            start = os.path.join(oldPath, "waterflow_parse.log")
        elif oldPath:
            start = oldPath
        else:
            start = os.path.join(os.getcwd(), "waterflow_parse.log")
        fileName_choose, filetype = QFileDialog.getSaveFileName(
            self.mainWidget,
            _("Select file"),
            start,
            _("Log file (*.log);;txt file (*.txt);;All Files (*)"))
        if not fileName_choose:
            return
        self.saveParsePathEdit.setText(fileName_choose)
        self.saveParsePathEdit.setToolTip(fileName_choose)
        self.config["saveParsePath"] = fileName_choose

    def saveParseText(self, text):
        '''把一行解析结果追加写入用户指定文件（config 为唯一事实来源）'''
        if not self.config.get("saveParse") or not self.config.get("saveParsePath"):
            return
        path = self.config["saveParsePath"]
        try:
            folder = os.path.dirname(path)
            if folder and not os.path.exists(folder):
                os.makedirs(folder, exist_ok=True)
            with open(path, "a", encoding="utf-8", newline="\n") as f:
                f.write(text)
        except Exception as e:
            self.hintSignal.emit("error", _("Error"),
                                 _("Save parsed data failed:") + " " + str(e))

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

    def onSimulateChanged(self):
        self.config["simulate"] = self.simulateCheckBox.isChecked()
        if self.config["simulate"]:
            self.startSimulate()
        else:
            self.stopSimulate()

    def onSimulateIntervalChanged(self):
        self.bindVar(self.simulateInterval, self.config, "simulateInterval", vtype=int,
                     vErrorMsg=_("Simulation interval error, must be integer"), emptyDefault="2000")
        if self.config["simulate"]:
            self.startSimulate()

    def startSimulate(self):
        if self.simTimer is None:
            return
        try:
            interval = max(200, int(self.config["simulateInterval"]))
        except Exception:
            interval = 2000
        self.simTimer.start(interval)

    def stopSimulate(self):
        if self.simTimer is not None:
            self.simTimer.stop()

    def onSimulateTimeout(self):
        '''仿真输出：与真实表计走同一条解析 / 显示 / 保存链路'''
        self.simTick += 1
        self.consumeBytes(build_sim_frame(self.config["address"], self.simTick))

    def onReceived(self, data: bytes):
        super().onReceived(data)
        self.consumeBytes(data)

    def consumeBytes(self, data: bytes):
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
                    text = format_parse_result(info)
                    self.parseSignal.emit(text)
                    self.saveParseText(text)
            self.rxParseBuf = buf
