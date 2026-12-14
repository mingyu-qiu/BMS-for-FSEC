from __future__ import annotations

import csv
import json
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Deque, Dict, List, Optional, Tuple

from PyQt5.QtCore import QRectF, QTimer, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .can_io import CanFrame, CanWorker, ZLG_DEVICE_TYPES, make_frame
from .dbc import Database, Message


APP_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_ROOT.parents[1]
DEFAULT_DBC = (
    REPO_ROOT / "01_Reference" / "CommunicationProtocols" / "FSEC_BMS_CAN_ANSI.dbc"
)

CELL_VOLT_FIRST_ID = 0x180050F3
CELL_TEMP_FIRST_ID = 0x185050F3
CAN_FRAME_STEP = 0x00010000
CELL_VOLT_FRAME_COUNT = 30
CELL_TEMP_FRAME_COUNT = 5

COLORS = {
    "bg": "#EEF2F6",
    "panel": "#FFFFFF",
    "panel2": "#F6F8FA",
    "border": "#D5DEE7",
    "text": "#1E2933",
    "muted": "#6C7D8D",
    "green": "#1EA76F",
    "blue": "#2C7FB8",
    "orange": "#D9891C",
    "red": "#D94848",
    "cyan": "#2CA7B8",
}

BMS_STATE_TEXT = {
    1: "休眠",
    2: "自检",
    3: "待机",
    4: "预充",
    5: "运行",
    6: "关机",
    7: "故障",
}

REQUEST_TEXT = {
    0: "HV_Off",
    1: "HV_On",
    2: "EnCharge",
}

FAULTS = [
    ("ALM_CELL_OV", "过压"),
    ("ALM_CELL_UV", "欠压"),
    ("ALM_CELL_OT", "过温"),
    ("ALM_CELL_UT", "低温"),
    ("ALM_CHRG_OCS", "充电过流"),
    ("ALM_DSCH_OCS", "放电过流"),
    ("ALM_PRECHRG_FAIL", "预充失败"),
    ("ALM_VCU_OFFLINE", "VCU 超时"),
]

PREFERRED_VALUES = {
    "CellVolt": 3700.0,
    "CellTemp": 25.0,
    "BatVoltage": 220.0,
    "BatCurrent": 0.0,
    "BatSoc": 80.0,
    "BatSoh": 100.0,
    "BatState": 5.0,
    "BatAlmLv": 0.0,
    "BatLife": 1.0,
    "NegRlyStr": 1.0,
    "PosRlyStr": 1.0,
    "PreRlyStr": 0.0,
    "CoolingCtl": 0.0,
    "MainRlyCmd": 1.0,
    "ShutDownCmd": 0.0,
    "Vset": 220.0,
    "Iset": 10.0,
    "ChargeControl": 0.0,
    "Vout": 220.0,
    "Iout": 0.0,
}


def _signal_default(name: str, minimum: float, maximum: float) -> float:
    value = next(
        (value for prefix, value in PREFERRED_VALUES.items() if prefix in name),
        0.0,
    )
    if minimum != 0 or maximum != 0:
        value = min(max(value, minimum), maximum)
    return value


def _signal_ordinal(name: str) -> int:
    try:
        return int(name.rsplit("_", 1)[1])
    except (IndexError, ValueError):
        return 0


class ArcGauge(QWidget):
    def __init__(
        self,
        title: str,
        unit: str,
        minimum: float,
        maximum: float,
        color: str,
    ):
        super().__init__()
        self.title = title
        self.unit = unit
        self.minimum = minimum
        self.maximum = maximum
        self.color = color
        self.value = None
        self.setMinimumSize(160, 190)

    def set_value(self, value: Optional[float]) -> None:
        self.value = value
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(20, 35, -20, -34)
        side = min(rect.width(), rect.height())
        arc_rect = QRectF(
            rect.center().x() - side / 2,
            rect.center().y() - side / 2,
            side,
            side,
        )

        painter.setPen(QPen(QColor("#DCE4EC"), 13, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(arc_rect, 225 * 16, -270 * 16)

        fraction = 0.0
        if self.value is not None and self.maximum != self.minimum:
            fraction = (self.value - self.minimum) / (self.maximum - self.minimum)
            fraction = max(0.0, min(1.0, fraction))
        painter.setPen(QPen(QColor(self.color), 13, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(arc_rect, 225 * 16, int(-270 * 16 * fraction))

        painter.setPen(QColor(COLORS["muted"]))
        title_font = QFont("Microsoft YaHei UI", 9)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.drawText(
            QRectF(0, 4, self.width(), 26),
            Qt.AlignHCenter | Qt.AlignVCenter,
            self.title,
        )

        value_font = QFont("DIN Alternate", 22)
        value_font.setBold(True)
        painter.setFont(value_font)
        painter.setPen(QColor("#213547"))
        display = "--" if self.value is None else f"{self.value:.1f}"
        painter.drawText(
            QRectF(0, arc_rect.center().y() - 18, self.width(), 42),
            Qt.AlignHCenter | Qt.AlignVCenter,
            display,
        )
        painter.setFont(QFont("Microsoft YaHei UI", 9))
        painter.setPen(QColor(COLORS["muted"]))
        painter.drawText(
            QRectF(0, arc_rect.center().y() + 23, self.width(), 22),
            Qt.AlignHCenter | Qt.AlignVCenter,
            self.unit,
        )
        painter.drawText(
            int(arc_rect.left() - 2),
            int(arc_rect.bottom() + 15),
            f"{self.minimum:g}",
        )
        painter.drawText(
            int(arc_rect.right() - 22),
            int(arc_rect.bottom() + 15),
            f"{self.maximum:g}",
        )


class ConnectionDialog(QDialog):
    def __init__(self, parent, current: Dict[str, object]):
        super().__init__(parent)
        self.setWindowTitle("CAN 设备连接")
        self.setObjectName("ConnectionDialog")
        self.setModal(True)
        self.setFixedWidth(430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        title = QLabel("连接 BMS CAN 设备")
        title.setObjectName("DialogTitle")
        subtitle = QLabel("选择接口、设备、通道和波特率后连接。无硬件时可使用模拟模式。")
        subtitle.setWordWrap(True)
        subtitle.setObjectName("PageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        form = QFrame()
        form.setObjectName("DialogCard")
        form_layout = QGridLayout(form)
        form_layout.setContentsMargins(14, 14, 14, 14)
        form_layout.setHorizontalSpacing(12)
        form_layout.setVerticalSpacing(12)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("ZLG USBCAN", "zlg")
        self.mode_combo.addItem("模拟数据", "sim")
        current_mode = str(current.get("mode", "zlg"))
        self.mode_combo.setCurrentIndex(max(self.mode_combo.findData(current_mode), 0))
        self.mode_combo.currentIndexChanged.connect(self._mode_changed)
        self.model_combo = QComboBox()
        for model in ZLG_DEVICE_TYPES:
            self.model_combo.addItem(model)
        current_model = str(current.get("model", "USBCAN-E-U"))
        if self.model_combo.findText(current_model) >= 0:
            self.model_combo.setCurrentText(current_model)
        self.channel_combo = QComboBox()
        self.channel_combo.addItems(["CAN0", "CAN1"])
        self.channel_combo.setCurrentIndex(int(current.get("channel", 0)))
        self.bitrate_combo = QComboBox()
        for bitrate in (1_000_000, 500_000, 250_000, 125_000, 100_000, 50_000):
            self.bitrate_combo.addItem(f"{bitrate // 1000} kbps", bitrate)
        current_bitrate = int(current.get("bitrate", 500_000))
        self.bitrate_combo.setCurrentIndex(
            max(self.bitrate_combo.findData(current_bitrate), 0)
        )

        fields = (
            ("模式", self.mode_combo),
            ("设备", self.model_combo),
            ("通道", self.channel_combo),
            ("波特率", self.bitrate_combo),
        )
        for row, (label_text, widget) in enumerate(fields):
            label = QLabel(label_text)
            label.setObjectName("FormLabel")
            form_layout.addWidget(label, row, 0)
            form_layout.addWidget(widget, row, 1)
        form_layout.setColumnStretch(1, 1)
        layout.addWidget(form)

        button_row = QHBoxLayout()
        button_row.addStretch()
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        connect = QPushButton("连接 CAN")
        connect.setObjectName("PrimaryButton")
        connect.clicked.connect(self.accept)
        button_row.addWidget(cancel)
        button_row.addWidget(connect)
        layout.addLayout(button_row)
        self._mode_changed()

    def _mode_changed(self) -> None:
        simulation = self.mode_combo.currentData() == "sim"
        for widget in (self.model_combo, self.channel_combo, self.bitrate_combo):
            widget.setEnabled(not simulation)

    def config(self) -> Dict[str, object]:
        return {
            "mode": self.mode_combo.currentData(),
            "model": self.model_combo.currentText(),
            "channel": self.channel_combo.currentIndex(),
            "bitrate": self.bitrate_combo.currentData(),
        }


class ValueCell(QFrame):
    def __init__(self, channel: str, kind: str):
        super().__init__()
        self.kind = kind
        self.setObjectName("ValueCell")
        self.setMinimumSize(68, 46)
        self.setToolTip(f"通道 {channel}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(0)
        self.index_label = QLabel(channel)
        self.index_label.setObjectName("CellIndex")
        self.index_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.value_label = QLabel("--")
        self.value_label.setObjectName("CellValue")
        self.value_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.index_label)
        layout.addWidget(self.value_label, 1)
        self._set_style(
            "#F7F9FB", "#D9E1E8", COLORS["muted"], COLORS["text"]
        )

    def _set_style(
        self, background: str, border: str, index_color: str, value_color: str
    ) -> None:
        self.setStyleSheet(
            f"QFrame#ValueCell {{ background: {background};"
            f"border: 1px solid {border}; border-radius: 8px; }}"
            "QLabel { background: transparent; border: none; }"
        )
        self.index_label.setStyleSheet(
            f"color: {index_color}; font-size: 8px; font-weight: 600;"
        )
        self.value_label.setStyleSheet(
            f"color: {value_color}; font-size: 12px; font-weight: 700;"
        )

    def set_measurement(self, value: Optional[float]) -> None:
        if value is None:
            self.value_label.setText("--")
            self._set_style(
                "#F7F9FB", "#D9E1E8", COLORS["muted"], COLORS["muted"]
            )
            return
        if self.kind == "voltage":
            background, border, foreground = self._voltage_color(value)
            self.value_label.setText(f"{value / 1000:.3f} V")
        else:
            background, border, foreground = self._temperature_color(value)
            self.value_label.setText(f"{value:.1f} ℃")
        self._set_style(background, border, foreground, foreground)

    @staticmethod
    def _voltage_color(value: float) -> Tuple[str, str, str]:
        if value < 3200 or value > 4000:
            return "#FFF0F1", "#E7A0A5", "#C83B44"
        if value < 3450 or value > 3850:
            return "#FFF8E8", "#E7C57C", "#B66A08"
        return "#F3FBF7", "#BFE3D2", "#197552"

    @staticmethod
    def _temperature_color(value: float) -> Tuple[str, str, str]:
        if value < 0:
            return "#EDF7FF", "#A9D3F0", "#1C6EA4"
        if value < 15:
            return "#EDF9FA", "#AADDE3", "#187E89"
        if value <= 40:
            return "#F3FBF7", "#BFE3D2", "#197552"
        if value <= 55:
            return "#FFF8E8", "#E7C57C", "#B66A08"
        return "#FFF0F1", "#E7A0A5", "#C83B44"


class StatusLamp(QFrame):
    def __init__(self, name: str, on_text: str = "闭合", off_text: str = "断开"):
        super().__init__()
        self.on_text = on_text
        self.off_text = off_text
        self.setObjectName("LampCard")
        self.setMinimumHeight(48)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 6, 11, 6)
        layout.setSpacing(9)
        self.light = QFrame()
        self.light.setFixedSize(16, 16)
        layout.addWidget(self.light)
        text_layout = QVBoxLayout()
        text_layout.setSpacing(1)
        self.name_label = QLabel(name)
        self.name_label.setObjectName("LampName")
        self.state_label = QLabel("--")
        self.state_label.setObjectName("LampState")
        text_layout.addWidget(self.name_label)
        text_layout.addWidget(self.state_label)
        layout.addLayout(text_layout, 1)
        self.set_closed(None)

    def set_closed(self, value: Optional[float]) -> None:
        self.closed = None if value is None else value >= 0.5
        if value is None:
            color = "#CBD3DB"
            border = "#9AA8B5"
            self.state_label.setText("等待数据")
        elif value >= 0.5:
            color = "#20A66F"
            border = "#8DD9B8"
            self.state_label.setText(self.on_text)
        else:
            color = "#CBD3DB"
            border = "#9AA8B5"
            self.state_label.setText(self.off_text)
        self.light.setStyleSheet(
            f"background: {color}; border: 2px solid {border}; border-radius: 8px;"
        )


class BmsCanWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.worker: Optional[CanWorker] = None
        self.connected = False
        self.connection_config: Dict[str, object] = {
            "mode": "zlg",
            "model": "USBCAN-E-U",
            "channel": 0,
            "bitrate": 500_000,
        }
        self.last_signal: Dict[str, float] = {}
        self.cell_values: List[Optional[float]] = [None] * 120
        self.temperature_values: List[Optional[float]] = [None] * 40
        self.rx_count = 0
        self.tx_count = 0
        self.last_rx_time: Optional[float] = None
        self.pending_trace: Deque[Tuple[CanFrame, Optional[Message], Dict[str, float]]] = deque()
        self.log_file = None
        self.log_writer = None
        self.periodic_timer = QTimer(self)
        self.periodic_timer.timeout.connect(self.send_selected_message)

        self.setWindowTitle("FSEC BMS 调试软件")
        self.resize(1480, 900)
        self.setMinimumSize(1180, 740)
        self._build_ui()
        self._apply_style()
        self._populate_send_messages()

        self.ui_timer = QTimer(self)
        self.ui_timer.timeout.connect(self.refresh_ui)
        self.ui_timer.start(100)

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 6)
        root.setSpacing(8)

        header = QFrame()
        header.setObjectName("TopHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 9, 14, 9)
        header_layout.setSpacing(10)
        brand = QLabel("B")
        brand.setObjectName("BrandMark")
        brand.setAlignment(Qt.AlignCenter)
        brand.setFixedSize(42, 42)
        header_layout.addWidget(brand)
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("FSEC BMS 调试软件")
        title.setObjectName("AppTitle")
        subtitle = QLabel(
            f"Battery Management System  ·  {self.db.path.name}  ·  {len(self.db.messages)} 条报文"
        )
        subtitle.setObjectName("Subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)
        header_layout.addStretch()
        self.connection_status_chip = QLabel("● 未连接")
        self.connection_status_chip.setObjectName("ConnectionChip")
        header_layout.addWidget(self.connection_status_chip)
        self.connect_button = QPushButton("连接设备")
        self.connect_button.setObjectName("PrimaryButton")
        self.connect_button.clicked.connect(self.toggle_connection)
        self.connect_button.setFixedWidth(96)
        header_layout.addWidget(self.connect_button)
        root.addWidget(header)

        body = QHBoxLayout()
        body.setSpacing(8)

        left_panel = QFrame()
        left_panel.setObjectName("LeftPanel")
        left_panel.setFixedWidth(218)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(10, 12, 10, 10)
        left_layout.setSpacing(8)
        tree_title = QLabel("BMS")
        tree_title.setObjectName("SideSectionTitle")
        left_layout.addWidget(tree_title)
        self.navigation = QTreeWidget()
        self.navigation.setObjectName("DeviceTree")
        self.navigation.setHeaderHidden(True)
        self.navigation.setIndentation(18)
        self.navigation.setAnimated(True)
        self.navigation.itemClicked.connect(self.on_navigation_clicked)
        left_layout.addWidget(self.navigation, 1)
        device_info = QLabel(
            "主控  STM32F407\n"
            f"DBC  {len(self.db.messages)} 条报文\n"
            "CAN  经典帧"
        )
        device_info.setObjectName("DeviceInfo")
        left_layout.addWidget(device_info)
        body.addWidget(left_panel)

        workspace = QFrame()
        workspace.setObjectName("Workspace")
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(10, 8, 10, 8)
        workspace_layout.setSpacing(8)
        workspace_header = QHBoxLayout()
        workspace_header.setContentsMargins(4, 2, 4, 2)
        self.breadcrumb_label = QLabel("BMS 主控  /  综合信息")
        self.breadcrumb_label.setObjectName("Breadcrumb")
        workspace_header.addWidget(self.breadcrumb_label)
        workspace_header.addStretch()
        self.page_chip = QLabel("等待通信")
        self.page_chip.setObjectName("PageChip")
        workspace_header.addWidget(self.page_chip)
        workspace_layout.addLayout(workspace_header)
        self.stack = QStackedWidget()
        self.stack.setObjectName("WorkspaceStack")
        workspace_layout.addWidget(self.stack, 1)
        body.addWidget(workspace, 1)

        self.right_sidebar = self._build_status_sidebar()
        body.addWidget(self.right_sidebar)
        root.addLayout(body, 1)

        page_specs = [
            ("overview", "综合信息", self._build_monitor_tab),
            ("voltage", "单体电压", self._build_voltage_tab),
            ("temperature", "温度采集", self._build_temperature_tab),
            ("trace", "实时报文", self._build_trace_tab),
            ("send", "信号发送", self._build_send_tab),
        ]
        root_item = QTreeWidgetItem(["全部设备"])
        root_item.setExpanded(True)
        self.navigation.addTopLevelItem(root_item)
        bms_item = QTreeWidgetItem(["BMS 主控"])
        bms_item.setExpanded(True)
        root_item.addChild(bms_item)
        self.page_items: Dict[str, QTreeWidgetItem] = {}
        for key, label, builder in page_specs:
            page = builder()
            page_index = self.stack.addWidget(page)
            item = QTreeWidgetItem([label])
            item.setData(0, Qt.UserRole, page_index)
            bms_item.addChild(item)
            self.page_items[key] = item
        self.navigation.setCurrentItem(self.page_items["overview"])
        self.page_items["overview"].setSelected(True)

        self.status_can = QLabel("CAN: OFF")
        self.status_rx = QLabel("RxNum: 0")
        self.status_tx = QLabel("TxNum: 0")
        self.status_time = QLabel("最后接收: --")
        for widget in (
            self.status_can,
            self.status_rx,
            self.status_tx,
            self.status_time,
        ):
            self.statusBar().addPermanentWidget(widget)

        self.setCentralWidget(central)
        self.statusBar().showMessage("GPRS: OFF     O: 0    B: 0")

    def _build_status_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("RightSidebar")
        sidebar.setFixedWidth(300)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 12, 14, 10)
        layout.setSpacing(8)
        title = QLabel("电池状态")
        title.setObjectName("SideSectionTitle")
        layout.addWidget(title)

        def add_row(label_text: str) -> QLabel:
            row = QFrame()
            row.setObjectName("StatusRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(8, 4, 8, 4)
            row_layout.setSpacing(8)
            label = QLabel(label_text)
            label.setObjectName("SideLabel")
            label.setFixedWidth(76)
            value = QLabel("--")
            value.setObjectName("SideValue")
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row_layout.addWidget(label)
            row_layout.addWidget(value, 1)
            layout.addWidget(row)
            return value

        self.side_state_value = add_row("BMS状态")
        self.side_current_value = add_row("电池电流")
        self.side_voltage_value = add_row("电池总压")
        self.side_outer_value = add_row("外侧电压")
        self.soc_value = add_row("SOC")
        self.soc_progress = QProgressBar()
        self.soc_progress.setObjectName("SocProgress")
        self.soc_progress.setRange(0, 100)
        self.soc_progress.setTextVisible(False)
        self.soc_progress.setFixedHeight(11)
        layout.addWidget(self.soc_progress)

        divider = QFrame()
        divider.setObjectName("SideDivider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)
        self.side_cell_max_value = add_row("最高单体")
        self.side_cell_min_value = add_row("最低单体")
        self.side_temp_max_value = add_row("最高温度")
        self.side_temp_min_value = add_row("最低温度")

        contactor_title = QLabel("控制输出")
        contactor_title.setObjectName("SideSubTitle")
        layout.addWidget(contactor_title)
        self.negative_lamp = StatusLamp("负极接触器")
        self.positive_lamp = StatusLamp("主正接触器")
        self.precharge_lamp = StatusLamp("预充接触器")
        self.fan_lamp = StatusLamp("冷却风扇", "开启", "关闭")
        for lamp in (
            self.negative_lamp,
            self.positive_lamp,
            self.precharge_lamp,
            self.fan_lamp,
        ):
            layout.addWidget(lamp)

        self.fault_summary = QLabel("等待 BMS 状态报文")
        self.fault_summary.setObjectName("FaultSummary")
        self.fault_summary.setWordWrap(True)
        layout.addWidget(self.fault_summary)
        layout.addStretch()
        self.side_last_time_value = add_row("BMS时间")
        return sidebar

    def on_navigation_clicked(self, item: QTreeWidgetItem, column: int) -> None:
        page_index = item.data(0, Qt.UserRole)
        if page_index is None:
            return
        self.navigation.setCurrentItem(item)
        item.setSelected(True)
        self.stack.setCurrentIndex(int(page_index))
        self.breadcrumb_label.setText(f"BMS 主控  /  {item.text(0)}")

    def _build_monitor_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(10)

        page_header = QHBoxLayout()
        heading_box = QVBoxLayout()
        heading_box.setSpacing(1)
        heading = QLabel("综合信息")
        heading.setObjectName("PageTitle")
        subheading = QLabel("电池包运行参数与控制状态总览")
        subheading.setObjectName("PageSubtitle")
        heading_box.addWidget(heading)
        heading_box.addWidget(subheading)
        page_header.addLayout(heading_box)
        page_header.addStretch()
        self.data_rate_chip = QLabel("刷新周期 100 ms")
        self.data_rate_chip.setObjectName("PageChip")
        page_header.addWidget(self.data_rate_chip)
        layout.addLayout(page_header)

        gauge_panel = QFrame()
        gauge_panel.setObjectName("PanelCard")
        gauge_layout = QHBoxLayout(gauge_panel)
        gauge_layout.setContentsMargins(10, 10, 10, 8)
        gauge_layout.setSpacing(4)
        self.voltage_gauge = ArcGauge("电池总压", "V", 0, 300, COLORS["blue"])
        self.current_gauge = ArcGauge("电池电流", "A", -300, 300, COLORS["orange"])
        self.soc_gauge = ArcGauge("SOC", "%", 0, 100, COLORS["green"])
        self.temperature_gauge = ArcGauge("最高温度", "℃", -20, 80, COLORS["red"])
        for gauge in (
            self.voltage_gauge,
            self.current_gauge,
            self.soc_gauge,
            self.temperature_gauge,
        ):
            gauge_layout.addWidget(gauge, 1)
        layout.addWidget(gauge_panel, 2)

        lower = QHBoxLayout()
        lower.setSpacing(10)
        info_panel = QFrame()
        info_panel.setObjectName("PanelCard")
        info_layout = QVBoxLayout(info_panel)
        info_layout.setContentsMargins(14, 12, 14, 12)
        info_layout.setSpacing(8)
        info_title = QLabel("电池数据概况")
        info_title.setObjectName("CardTitle")
        info_layout.addWidget(info_title)
        summary_grid = QGridLayout()
        summary_grid.setHorizontalSpacing(12)
        summary_grid.setVerticalSpacing(8)
        self.voltage_summary = self._add_info_block(
            summary_grid, 0, 0, "单体电压", COLORS["blue"]
        )
        self.temperature_summary = self._add_info_block(
            summary_grid, 0, 1, "温度", COLORS["cyan"]
        )
        self.pack_summary = self._add_info_block(
            summary_grid, 1, 0, "电池组", COLORS["green"]
        )
        self.connection_summary = self._add_info_block(
            summary_grid, 1, 1, "通信", COLORS["orange"]
        )
        info_layout.addLayout(summary_grid)
        lower.addWidget(info_panel, 3)

        fault_panel = QFrame()
        fault_panel.setObjectName("PanelCard")
        fault_layout = QVBoxLayout(fault_panel)
        fault_layout.setContentsMargins(14, 12, 14, 12)
        fault_layout.setSpacing(8)
        fault_title = QLabel("故障状态")
        fault_title.setObjectName("CardTitle")
        fault_layout.addWidget(fault_title)
        fault_grid = QGridLayout()
        fault_grid.setSpacing(6)
        self.fault_chips: Dict[str, QLabel] = {}
        for index, (name, label) in enumerate(FAULTS):
            chip = QLabel(f"●  {label}")
            chip.setAlignment(Qt.AlignCenter)
            chip.setObjectName("FaultChip")
            chip.setProperty("active", False)
            self.fault_chips[name] = chip
            fault_grid.addWidget(chip, index // 2, index % 2)
        fault_layout.addLayout(fault_grid)
        lower.addWidget(fault_panel, 2)
        layout.addLayout(lower, 1)
        return page

    def _add_info_block(
        self, layout: QGridLayout, row: int, column: int, title: str, color: str
    ) -> QLabel:
        block = QFrame()
        block.setObjectName("InfoBlock")
        block_layout = QVBoxLayout(block)
        block_layout.setContentsMargins(10, 8, 10, 8)
        block_layout.setSpacing(3)
        title_label = QLabel(title)
        title_label.setStyleSheet(f"color: {color}; font-weight: 700;")
        value = QLabel("--")
        value.setObjectName("InfoValue")
        value.setWordWrap(True)
        block_layout.addWidget(title_label)
        block_layout.addWidget(value, 1)
        layout.addWidget(block, row, column)
        return value

    def _build_voltage_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("单体电压")
        title.setObjectName("PageTitle")
        subtitle = QLabel("120 个采集通道，按 5 个电池组排列")
        subtitle.setObjectName("PageSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        count = QLabel("120 CHANNELS")
        count.setObjectName("StatusPill")
        header.addWidget(count)
        layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        groups = QVBoxLayout(content)
        groups.setContentsMargins(0, 0, 0, 0)
        groups.setSpacing(10)
        self.voltage_cells: List[ValueCell] = []
        self._add_voltage_groups(groups)
        groups.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        return page

    def _build_temperature_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("温度数据")
        title.setObjectName("PageTitle")
        subtitle = QLabel("40 个温度通道，按 5 个电池组排列")
        subtitle.setObjectName("PageSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        count = QLabel("40 CHANNELS")
        count.setObjectName("StatusPill")
        header.addWidget(count)
        layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        groups = QVBoxLayout(content)
        groups.setContentsMargins(0, 0, 0, 0)
        groups.setSpacing(10)
        self.temperature_cells: List[ValueCell] = []
        self._add_temperature_groups(groups)
        groups.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        return page

    def _add_voltage_groups(self, layout: QVBoxLayout) -> None:
        for pack in range(5):
            group = QFrame()
            group.setObjectName("CellGroup")
            group_layout = QVBoxLayout(group)
            group_layout.setContentsMargins(12, 10, 12, 12)
            group_layout.setSpacing(6)
            group_title = QLabel(f"PACK {pack + 1:02d}    24 串单体电压")
            group_title.setObjectName("GroupTitle")
            group_layout.addWidget(group_title)
            grid = QGridLayout()
            grid.setSpacing(4)
            for local_index in range(24):
                cell = ValueCell(f"{pack + 1}-{local_index + 1:02d}", "voltage")
                self.voltage_cells.append(cell)
                grid.addWidget(cell, local_index // 12, local_index % 12)
            group_layout.addLayout(grid)
            layout.addWidget(group)

    def _add_temperature_groups(self, layout: QVBoxLayout) -> None:
        for pack in range(5):
            group = QFrame()
            group.setObjectName("CellGroup")
            group_layout = QVBoxLayout(group)
            group_layout.setContentsMargins(12, 10, 12, 12)
            group_layout.setSpacing(6)
            group_title = QLabel(f"PACK {pack + 1:02d}     温度")
            group_title.setObjectName("GroupTitle")
            group_layout.addWidget(group_title)
            grid = QGridLayout()
            grid.setSpacing(4)
            for local_index in range(8):
                cell = ValueCell(f"{pack + 1}-{local_index + 1:02d}", "temperature")
                self.temperature_cells.append(cell)
                grid.addWidget(cell, 0, local_index)
            group_layout.addLayout(grid)
            layout.addWidget(group)

    def _build_trace_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 14, 12, 12)
        toolbar = QHBoxLayout()
        self.trace_count_label = QLabel("尚未收到报文")
        self.trace_count_label.setObjectName("Subtitle")
        toolbar.addWidget(self.trace_count_label)
        toolbar.addStretch()
        self.log_button = QPushButton("开始记录 CSV")
        self.log_button.clicked.connect(self.toggle_logging)
        toolbar.addWidget(self.log_button)
        clear_button = QPushButton("清空")
        clear_button.clicked.connect(self.clear_trace)
        toolbar.addWidget(clear_button)
        layout.addLayout(toolbar)

        self.trace_table = QTableWidget(0, 7)
        self.trace_table.setHorizontalHeaderLabels(
            ["时间", "方向", "CAN ID", "报文", "DLC", "数据", "解码值"]
        )
        self.trace_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.trace_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.trace_table.setAlternatingRowColors(True)
        self.trace_table.verticalHeader().setVisible(False)
        header = self.trace_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.Stretch)
        layout.addWidget(self.trace_table, 1)
        return page

    def _build_send_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        message_row = QHBoxLayout()
        message_row.addWidget(QLabel("DBC 报文"))
        self.send_message_combo = QComboBox()
        self.send_message_combo.setMinimumWidth(360)
        self.send_message_combo.currentIndexChanged.connect(self.load_send_message)
        message_row.addWidget(self.send_message_combo, 1)
        self.send_id_label = QLabel("--")
        self.send_id_label.setObjectName("CodeText")
        message_row.addWidget(self.send_id_label)
        layout.addLayout(message_row)

        self.send_table = QTableWidget(0, 4)
        self.send_table.setHorizontalHeaderLabels(["信号", "发送值", "单位", "DBC 范围"])
        self.send_table.verticalHeader().setVisible(False)
        self.send_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.send_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.send_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.send_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        layout.addWidget(self.send_table, 1)

        controls = QHBoxLayout()
        self.periodic_interval = QSpinBox()
        self.periodic_interval.setRange(50, 60_000)
        self.periodic_interval.setValue(100)
        self.periodic_interval.setSuffix(" ms")
        controls.addWidget(QLabel("周期"))
        controls.addWidget(self.periodic_interval)
        self.periodic_button = QPushButton("周期发送")
        self.periodic_button.clicked.connect(self.toggle_periodic_send)
        controls.addWidget(self.periodic_button)
        send_once = QPushButton("发送一次")
        send_once.setObjectName("PrimaryButton")
        send_once.clicked.connect(self.send_selected_message)
        controls.addWidget(send_once)
        controls.addStretch()
        layout.addLayout(controls)

        raw_group = QFrame()
        raw_group.setObjectName("Panel")
        raw_layout = QGridLayout(raw_group)
        raw_layout.setContentsMargins(14, 12, 14, 12)
        raw_title = QLabel("原始帧发送")
        raw_title.setObjectName("PanelTitle")
        raw_layout.addWidget(raw_title, 0, 0, 1, 5)
        raw_layout.addWidget(QLabel("CAN ID"), 1, 0)
        self.raw_id_edit = QLineEdit("36")
        self.raw_id_edit.setPlaceholderText("十六进制，例如 100 或 18FF50E5")
        raw_layout.addWidget(self.raw_id_edit, 1, 1)
        raw_layout.addWidget(QLabel("数据"), 1, 2)
        self.raw_data_edit = QLineEdit("00 00 00 00 00 00 00 00")
        self.raw_data_edit.setPlaceholderText("00 FF 12 ...")
        raw_layout.addWidget(self.raw_data_edit, 1, 3)
        raw_send = QPushButton("发送原始帧")
        raw_send.clicked.connect(self.send_raw_frame)
        raw_layout.addWidget(raw_send, 1, 4)
        layout.addWidget(raw_group)
        return page

    def _apply_style(self) -> None:
        self.setStyleSheet(
            f"""
            QWidget {{
                background: {COLORS['bg']};
                color: {COLORS['text']};
                font-family: "Microsoft YaHei UI", "Microsoft YaHei";
                font-size: 10pt;
            }}
            QLabel {{
                background: transparent;
            }}
            QFrame#HeaderPanel {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #16222C, stop: 0.62 #121B24, stop: 1 #101820
                );
                border: 1px solid #263A4B;
                border-radius: 14px;
            }}
            QFrame#ConnectionBar {{
                background: #0E171F;
                border: 1px solid #263A4B;
                border-radius: 11px;
            }}
            QFrame#HeaderDivider {{
                background: #243746;
                border: none;
            }}
            QLabel#BrandBadge {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 #55B8FF, stop: 1 #35D6B2
                );
                color: #07131B;
                border-radius: 12px;
                font-family: Consolas;
                font-size: 13px;
                font-weight: 900;
                letter-spacing: 1px;
            }}
            QLabel#AppTitle {{
                font-size: 21px;
                font-weight: 900;
                letter-spacing: 1.5px;
                color: {COLORS['text']};
            }}
            QLabel#Subtitle, QLabel#MetricDetail {{
                color: {COLORS['muted']};
                font-size: 8.5pt;
            }}
            QLabel#ControlLabel {{
                color: #6F8799;
                font-size: 8pt;
                font-weight: 600;
                padding-left: 2px;
            }}
            QLabel#HeaderPill {{
                background: #14222B;
                color: #81B7D8;
                border: 1px solid #294354;
                border-radius: 9px;
                padding: 5px 10px;
                font-family: Consolas;
                font-size: 8pt;
                font-weight: 600;
            }}
            QLabel#SectionCaption {{
                color: #71899B;
                font-family: Consolas;
                font-size: 8pt;
                font-weight: 700;
                letter-spacing: 1px;
                padding-left: 3px;
            }}
            QLabel#ProtocolHint {{
                color: #5F7687;
                font-family: Consolas;
                font-size: 8pt;
                letter-spacing: 0.5px;
                padding-right: 3px;
            }}
            QLabel#PageTitle {{
                color: #F3F8FC;
                font-size: 16px;
                font-weight: 800;
            }}
            QLabel#PageSubtitle {{
                color: {COLORS['muted']};
                font-size: 9pt;
            }}
            QLabel#StatusPill {{
                background: #132820;
                color: #83E3B1;
                border: 1px solid #285441;
                border-radius: 11px;
                padding: 5px 12px;
                font-family: Consolas, "Microsoft YaHei UI";
                font-size: 8.5pt;
                font-weight: 700;
            }}
            QFrame#MetricCard {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 #192630, stop: 1 #111A22
                );
                border: 1px solid #27394A;
                border-radius: 11px;
            }}
            QLabel#MetricTitle {{
                color: {COLORS['muted']};
                font-size: 8.5pt;
                font-weight: 600;
            }}
            QLabel#MetricValue {{
                font-size: 23px;
                font-weight: 800;
            }}
            QProgressBar#SocProgress {{
                background: #0B151C;
                border: 1px solid #2A4050;
                border-radius: 5px;
            }}
            QProgressBar#SocProgress::chunk {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #42D392, stop: 1 #4EC8D7
                );
                border-radius: 4px;
            }}
            QFrame#SummaryStrip {{
                background: transparent;
                border: none;
            }}
            QFrame#SummaryCard {{
                background: #141F28;
                border: 1px solid #263848;
                border-radius: 9px;
            }}
            QLabel#SummaryCardTitle {{
                font-size: 8.5pt;
                font-weight: 700;
            }}
            QLabel#SummaryValue {{
                color: #DDEAF4;
                font-size: 9.5pt;
                font-weight: 600;
            }}
            QFrame#ContactorPanel {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 #14212A, stop: 1 #0F171E
                );
                border: 1px solid #263948;
                border-radius: 12px;
            }}
            QFrame#LampCard {{
                background: #111B23;
                border: 1px solid #243744;
                border-radius: 10px;
            }}
            QFrame#LampCard:hover {{
                border-color: #355469;
                background: #14222C;
            }}
            QLabel#LampName {{
                color: #DCE8F1;
                font-size: 10pt;
                font-weight: 700;
            }}
            QLabel#LampState {{
                color: #7890A2;
                font-size: 8.5pt;
            }}
            QLabel#LampLegend {{
                color: #7890A2;
                font-size: 8.5pt;
            }}
            QFrame#Panel {{
                background: #131D26;
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
            }}
            QFrame#CellGroup {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 1,
                    stop: 0 #15212A, stop: 1 #111920
                );
                border: 1px solid #263946;
                border-radius: 11px;
            }}
            QLabel#GroupTitle {{
                color: #C9D9E5;
                font-family: Consolas, "Microsoft YaHei UI";
                font-size: 10pt;
                font-weight: 700;
                letter-spacing: 0.5px;
                padding: 1px 2px 3px 2px;
            }}
            QLabel#CodeText {{
                color: #75BFFF;
                font-family: Consolas;
                font-size: 10pt;
                font-weight: 700;
            }}
            QPushButton {{
                background: #1A2833;
                color: #E7F1F8;
                border: 1px solid #2B4051;
                border-radius: 8px;
                padding: 7px 14px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                border-color: #4C9BDD;
                background: #213442;
            }}
            QPushButton:disabled {{
                color: #5F7180;
                background: #111920;
                border-color: #202E39;
            }}
            QPushButton#PrimaryButton {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #419FF0, stop: 1 #4EC8D7
                );
                color: #06131D;
                border: none;
                font-weight: 800;
            }}
            QPushButton#PrimaryButton:hover {{
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 1, y2: 0,
                    stop: 0 #65B5FA, stop: 1 #69D9E4
                );
            }}
            QComboBox, QSpinBox, QLineEdit {{
                background: #18252F;
                color: #E7F1F8;
                border: 1px solid #2A4050;
                border-radius: 7px;
                padding: 6px 8px;
                selection-background-color: #2F77B5;
            }}
            QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{
                border-color: #4589C4;
            }}
            QComboBox:disabled, QSpinBox:disabled, QLineEdit:disabled {{
                color: #617382;
                background: #111920;
                border-color: #1F2D38;
            }}
            QComboBox QAbstractItemView {{
                background: #17242E;
                selection-background-color: #285C84;
                border: 1px solid {COLORS['border']};
                outline: none;
            }}
            QTabWidget::pane {{
                border: 1px solid #223442;
                border-radius: 12px;
                background: #0C131A;
                top: -1px;
            }}
            QTabBar::tab {{
                background: transparent;
                color: {COLORS['muted']};
                padding: 10px 26px;
                margin-right: 3px;
                border-radius: 7px;
                border-bottom: 2px solid transparent;
                font-weight: 600;
            }}
            QTabBar::tab:hover {{
                color: #DCE8F1;
                background: #121E27;
            }}
            QTabBar::tab:selected {{
                color: #F0F7FC;
                background: #172630;
                border-bottom-color: #50A8FF;
                font-weight: 800;
            }}
            QTableWidget {{
                background: #121B23;
                alternate-background-color: #0F171E;
                border: 1px solid #223442;
                border-radius: 10px;
                gridline-color: #20313D;
                selection-background-color: #254A66;
                selection-color: #FFFFFF;
            }}
            QHeaderView::section {{
                background: #182630;
                color: #8FA7B9;
                border: none;
                border-bottom: 1px solid #2A3D4B;
                padding: 8px;
                font-weight: 700;
            }}
            QTableCornerButton::section {{
                background: #182630;
                border: none;
            }}
            QStatusBar {{
                color: #8FA5B6;
                background: #0B1117;
                border-top: 1px solid #182530;
            }}
            QScrollArea {{
                border: none;
                background: transparent;
            }}
            QScrollBar:vertical {{
                background: #0D151C;
                width: 10px;
                margin: 2px;
                border: none;
                border-radius: 5px;
            }}
            QScrollBar::handle:vertical {{
                background: #2B4556;
                min-height: 32px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: #3A6177;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            QScrollBar:horizontal {{
                background: #0D151C;
                height: 10px;
                margin: 2px;
                border: none;
                border-radius: 5px;
            }}
            QScrollBar::handle:horizontal {{
                background: #2B4556;
                min-width: 32px;
                border-radius: 4px;
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0;
            }}

            /* Keli-inspired light industrial theme */
            QMainWindow, QWidget {{
                background: {COLORS['bg']};
                color: {COLORS['text']};
            }}
            QFrame#TopHeader {{
                background: #FFFFFF;
                border: 1px solid {COLORS['border']};
                border-radius: 8px;
            }}
            QLabel#BrandMark {{
                background: #1779B8;
                color: #FFFFFF;
                border-radius: 20px;
                font-family: Consolas;
                font-size: 20px;
                font-weight: 900;
            }}
            QLabel#AppTitle {{
                color: #172A3A;
                font-size: 18px;
                font-weight: 800;
                letter-spacing: 0;
            }}
            QLabel#Subtitle, QLabel#PageSubtitle {{
                color: #6C7D8D;
                font-size: 9pt;
            }}
            QLabel#ConnectionChip {{
                background: #FFF4F3;
                color: #C43E3E;
                border: 1px solid #F0C4C1;
                border-radius: 12px;
                padding: 5px 12px;
                font-size: 9pt;
                font-weight: 700;
            }}
            QLabel#PageChip, QLabel#StatusPill {{
                background: #EDF6FC;
                color: #27688F;
                border: 1px solid #C8DFF0;
                border-radius: 11px;
                padding: 4px 10px;
                font-size: 8.5pt;
                font-weight: 600;
            }}
            QLabel#Breadcrumb {{
                color: #263847;
                font-size: 11pt;
                font-weight: 700;
            }}
            QFrame#LeftPanel {{
                background: #F8FAFC;
                border: 1px solid {COLORS['border']};
                border-radius: 7px;
            }}
            QLabel#SideSectionTitle {{
                color: #1F3444;
                font-size: 11pt;
                font-weight: 800;
                padding: 2px 2px 5px 2px;
            }}
            QTreeWidget#DeviceTree {{
                background: #FFFFFF;
                border: 1px solid #E0E6EC;
                outline: none;
                padding: 4px;
            }}
            QTreeWidget#DeviceTree::item {{
                height: 28px;
                padding-left: 4px;
                color: #34495A;
            }}
            QTreeWidget#DeviceTree::item:selected {{
                background: #E4F0FB;
                color: #175C8A;
                border-radius: 4px;
            }}
            QTreeWidget#DeviceTree::item:hover {{
                background: #F0F6FB;
            }}
            QLabel#DeviceInfo {{
                background: #FFFFFF;
                color: #6E8090;
                border: 1px solid #E0E6EC;
                border-radius: 5px;
                padding: 8px;
                font-family: Consolas, "Microsoft YaHei UI";
                font-size: 8.5pt;
                line-height: 1.4;
            }}
            QFrame#Workspace {{
                background: #F8FAFC;
                border: 1px solid {COLORS['border']};
                border-radius: 7px;
            }}
            QStackedWidget#WorkspaceStack {{
                border: none;
                background: transparent;
            }}
            QFrame#RightSidebar {{
                background: #F8FAFC;
                border: 1px solid {COLORS['border']};
                border-radius: 7px;
            }}
            QLabel#SideSubTitle {{
                color: #43596B;
                font-size: 9pt;
                font-weight: 700;
                padding-top: 4px;
            }}
            QFrame#SideDivider {{
                background: #DCE4EB;
                border: none;
            }}
            QFrame#StatusRow {{
                background: #F2F5F8;
                border: 1px solid #E0E6EC;
                border-radius: 3px;
            }}
            QLabel#SideLabel {{
                color: #43596B;
                font-size: 9pt;
            }}
            QLabel#SideValue {{
                color: #1E2933;
                font-family: Consolas, "Microsoft YaHei UI";
                font-size: 9.5pt;
                font-weight: 600;
            }}
            QFrame#LampCard {{
                background: #F2F5F8;
                border: 1px solid #DEE5EB;
                border-radius: 4px;
            }}
            QLabel#LampName {{
                color: #2D4252;
                font-size: 9pt;
                font-weight: 700;
            }}
            QLabel#LampState {{
                color: #71818E;
                font-size: 8pt;
            }}
            QLabel#FaultSummary {{
                background: #ECF8F2;
                color: #177A52;
                border: 1px solid #BEE3D1;
                border-radius: 5px;
                padding: 8px;
                font-size: 9pt;
                font-weight: 600;
            }}
            QLabel#PageTitle {{
                color: #182C3D;
                font-size: 15px;
                font-weight: 800;
            }}
            QFrame#PanelCard {{
                background: #FFFFFF;
                border: 1px solid {COLORS['border']};
                border-radius: 6px;
            }}
            QLabel#CardTitle {{
                color: #243A4B;
                font-size: 10.5pt;
                font-weight: 800;
            }}
            QFrame#InfoBlock {{
                background: #F7F9FB;
                border: 1px solid #E0E6EC;
                border-radius: 5px;
            }}
            QLabel#InfoValue {{
                color: #213547;
                font-size: 9.5pt;
                font-weight: 600;
            }}
            QLabel#FaultChip {{
                background: #EFF8F4;
                color: #247856;
                border: 1px solid #CFE7DC;
                border-radius: 4px;
                padding: 7px 8px;
                font-size: 8.5pt;
                font-weight: 600;
            }}
            QLabel#FaultChip[active="true"] {{
                background: #FFF0F0;
                color: #C43E3E;
                border-color: #E8B2B2;
            }}
            QFrame#CellGroup {{
                background: #FFFFFF;
                border: 1px solid {COLORS['border']};
                border-radius: 6px;
            }}
            QLabel#GroupTitle {{
                color: #31475A;
                font-size: 10pt;
                font-weight: 800;
                padding: 1px 2px 3px 2px;
            }}
            QLabel#CodeText {{
                color: #246F9F;
                font-family: Consolas;
                font-size: 9.5pt;
                font-weight: 700;
            }}
            QPushButton {{
                background: #FFFFFF;
                color: #263848;
                border: 1px solid #C7D2DC;
                border-radius: 4px;
                padding: 6px 12px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                border-color: #4A94C5;
                background: #F5FAFE;
            }}
            QPushButton:disabled {{
                color: #9AA7B2;
                background: #F0F2F4;
                border-color: #E0E4E7;
            }}
            QPushButton#PrimaryButton {{
                background: #2B8BC4;
                color: #FFFFFF;
                border: 1px solid #2079AE;
                font-weight: 700;
            }}
            QPushButton#PrimaryButton:hover {{
                background: #2480B9;
            }}
            QComboBox, QSpinBox, QLineEdit {{
                background: #FFFFFF;
                color: #263848;
                border: 1px solid #C7D2DC;
                border-radius: 3px;
                padding: 5px 8px;
                selection-background-color: #CBE5F5;
            }}
            QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{
                border-color: #5A9BC8;
            }}
            QComboBox QAbstractItemView {{
                background: #FFFFFF;
                selection-background-color: #DCEEF9;
                border: 1px solid #C7D2DC;
                outline: none;
            }}
            QDialog#ConnectionDialog {{
                background: #F4F7FA;
            }}
            QFrame#DialogCard {{
                background: #FFFFFF;
                border: 1px solid #D6DFE7;
                border-radius: 6px;
            }}
            QLabel#DialogTitle {{
                color: #1C3447;
                font-size: 14pt;
                font-weight: 800;
            }}
            QLabel#FormLabel {{
                color: #475D6E;
                font-weight: 600;
            }}
            QProgressBar#SocProgress {{
                background: #E7EDF2;
                border: 1px solid #D2DCE4;
                border-radius: 4px;
            }}
            QProgressBar#SocProgress::chunk {{
                background: #28B77A;
                border-radius: 3px;
            }}
            QTableWidget {{
                background: #FFFFFF;
                alternate-background-color: #F7F9FB;
                border: 1px solid #D5DEE7;
                border-radius: 5px;
                gridline-color: #E1E7ED;
                selection-background-color: #DCEEF9;
                selection-color: #1D3446;
            }}
            QHeaderView::section {{
                background: #EFF3F7;
                color: #4F6475;
                border: none;
                border-bottom: 1px solid #D5DEE7;
                padding: 7px;
                font-weight: 700;
            }}
            QTableCornerButton::section {{
                background: #EFF3F7;
                border: none;
            }}
            QStatusBar {{
                color: #536A7A;
                background: #F8FAFC;
                border-top: 1px solid #D5DEE7;
            }}
            QScrollBar:vertical {{
                background: #F3F6F8;
                width: 10px;
                margin: 1px;
                border-radius: 5px;
            }}
            QScrollBar::handle:vertical {{
                background: #B6C4D0;
                min-height: 28px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: #8FA6B8;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            """
        )

    def toggle_connection(self) -> None:
        if self.worker is not None:
            self.disconnect_can()
            return
        dialog = ConnectionDialog(self, self.connection_config)
        if dialog.exec_() != QDialog.Accepted:
            return
        self.connection_config = dialog.config()
        simulation = self.connection_config["mode"] == "sim"
        worker = CanWorker(
            db=self.db,
            simulation=simulation,
            model=str(self.connection_config["model"]),
            channel=int(self.connection_config["channel"]),
            bitrate=int(self.connection_config["bitrate"]),
        )
        worker.frame_received.connect(self.on_frame)
        worker.connection_changed.connect(self.on_connection_changed)
        worker.error_occurred.connect(self.on_worker_error)
        worker.finished.connect(self.on_worker_finished)
        self.worker = worker
        self.connect_button.setText("停止")
        self.connect_button.setEnabled(False)
        self.statusBar().showMessage("正在连接…")
        worker.start()

    def disconnect_can(self) -> None:
        if self.worker is None:
            return
        self.connect_button.setEnabled(False)
        self.connect_button.setText("正在停止…")
        self.worker.stop()
        if not self.worker.wait(1500):
            self.statusBar().showMessage("等待 CAN 线程退出…")

    def on_connection_changed(self, connected: bool, detail: str) -> None:
        self.connected = connected
        self.connect_button.setEnabled(True)
        self.connect_button.setText("断开设备" if connected else "连接设备")
        self.statusBar().showMessage(detail)
        self._set_connection_chip(connected, detail)

    def on_worker_error(self, message: str) -> None:
        self.statusBar().showMessage(message, 10_000)
        QMessageBox.warning(self, "CAN 通信错误", message)

    def on_worker_finished(self) -> None:
        if self.worker is not None:
            self.worker.deleteLater()
        self.worker = None
        self.connected = False
        self.connect_button.setEnabled(True)
        self.connect_button.setText("连接设备")
        self.periodic_timer.stop()
        self.periodic_button.setText("周期发送")
        self._set_connection_chip(False, "未连接")

    def _set_connection_chip(self, connected: bool, detail: str) -> None:
        self.connection_status_chip.setText(
            f"● {'已连接' if connected else '未连接'}"
        )
        self.connection_status_chip.setStyleSheet(
            "background:#ECF8F2;color:#177A52;border:1px solid #BEE3D1;"
            "border-radius:12px;padding:5px 12px;font-weight:700;"
            if connected
            else "background:#FFF4F3;color:#C43E3E;border:1px solid #F0C4C1;"
            "border-radius:12px;padding:5px 12px;font-weight:700;"
        )
        self.page_chip.setText("在线通信" if connected else "等待通信")
        self.status_can.setText(
            f"CAN: ON  {self.connection_config['bitrate'] // 1000} kbps"
            if connected
            else "CAN: OFF"
        )

    def on_frame(self, frame: CanFrame) -> None:
        message = self.db.message_by_id(frame.frame_id)
        decoded = message.decode(frame.data) if message else {}
        if frame.direction == "TX":
            self.tx_count += 1
        else:
            self.rx_count += 1
            self.last_rx_time = time.monotonic()
        self._update_signal_state(message, decoded)
        self.pending_trace.append((frame, message, decoded))
        if self.log_writer:
            self.log_writer.writerow(
                [
                    datetime.fromtimestamp(frame.timestamp).isoformat(timespec="milliseconds"),
                    frame.direction,
                    f"0x{frame.frame_id:X}",
                    int(frame.extended),
                    len(frame.data),
                    frame.data.hex(" ").upper(),
                    message.name if message else "",
                    json.dumps(decoded, ensure_ascii=False),
                ]
            )

    def _update_signal_state(self, message: Optional[Message], decoded: Dict[str, float]) -> None:
        if not message:
            return
        self.last_signal.update(decoded)
        signals = [
            value
            for _, value in sorted(
                decoded.items(), key=lambda item: _signal_ordinal(item[0])
            )
        ]
        cell_offset = message.frame_id - CELL_VOLT_FIRST_ID
        if (
            0 <= cell_offset < CELL_VOLT_FRAME_COUNT * CAN_FRAME_STEP
            and cell_offset % CAN_FRAME_STEP == 0
        ):
            start = cell_offset // CAN_FRAME_STEP * 4
            self.cell_values[start : start + 4] = signals
        temp_offset = message.frame_id - CELL_TEMP_FIRST_ID
        if (
            0 <= temp_offset < CELL_TEMP_FRAME_COUNT * CAN_FRAME_STEP
            and temp_offset % CAN_FRAME_STEP == 0
        ):
            start = temp_offset // CAN_FRAME_STEP * 8
            self.temperature_values[start : start + 8] = signals

    def refresh_ui(self) -> None:
        self._append_trace_batch()
        self._refresh_overview()
        self._refresh_value_grids()
        self.trace_count_label.setText(
            f"RX {self.rx_count}  ·  TX {self.tx_count}  ·  "
            f"最近接收 {'--' if self.last_rx_time is None else f'{time.monotonic() - self.last_rx_time:.1f} s 前'}"
        )

    def _refresh_overview(self) -> None:
        soc = self.last_signal.get("BatSoc")
        state = self.last_signal.get("BatState")
        current = self.last_signal.get("BatCurrent")
        u1 = self.last_signal.get("BatVoltage")
        u2 = self.last_signal.get("Vout")
        cells = [value for value in self.cell_values if value is not None]
        total_voltage = u1
        if total_voltage is None and cells:
            total_voltage = sum(cells) / 1000.0
        temperatures = [
            value for value in self.temperature_values if value is not None
        ]
        max_temperature = max(temperatures) if temperatures else None

        self.soc_value.setText("--" if soc is None else f"{soc:.0f}%")
        self.soc_progress.setValue(0 if soc is None else int(round(soc)))
        state_text = (
            "--" if state is None else BMS_STATE_TEXT.get(int(state), str(int(state)))
        )
        request = self.last_signal.get("MainRlyCmd")
        request_text = (
            "--" if request is None else REQUEST_TEXT.get(int(request), "未知请求")
        )
        self.side_state_value.setText(f"{state_text} / {request_text}")
        self.side_current_value.setText(
            "--" if current is None else f"{current:+.2f} A"
        )
        self.side_voltage_value.setText(
            "--" if total_voltage is None else f"{total_voltage:.2f} V"
        )
        self.side_outer_value.setText("--" if u2 is None else f"{u2:.2f} V")

        self.voltage_gauge.set_value(total_voltage)
        self.current_gauge.set_value(current)
        self.soc_gauge.set_value(soc)
        self.temperature_gauge.set_value(max_temperature)

        if cells:
            minimum, maximum = min(cells), max(cells)
            average = sum(cells) / len(cells)
            min_index = self.cell_values.index(minimum)
            max_index = self.cell_values.index(maximum)
            min_channel = f"{min_index // 24 + 1}-{min_index % 24 + 1:02d}"
            max_channel = f"{max_index // 24 + 1}-{max_index % 24 + 1:02d}"
            self.voltage_summary.setText(
                f"最低 {minimum / 1000:.3f} V  [{min_channel}]\n"
                f"最高 {maximum / 1000:.3f} V  [{max_channel}]\n"
                f"压差 {maximum - minimum:.0f} mV  ·  平均 {average / 1000:.3f} V"
            )
            self.side_cell_min_value.setText(
                f"{minimum / 1000:.3f} V [{min_channel}]"
            )
            self.side_cell_max_value.setText(
                f"{maximum / 1000:.3f} V [{max_channel}]"
            )
        if temperatures:
            minimum, maximum = min(temperatures), max(temperatures)
            self.temperature_summary.setText(
                f"最低 {minimum:.1f} ℃  ·  最高 {maximum:.1f} ℃\n"
                f"温差 {maximum - minimum:.1f} ℃"
            )
            self.side_temp_min_value.setText(f"{minimum:.1f} ℃")
            self.side_temp_max_value.setText(f"{maximum:.1f} ℃")
        self.pack_summary.setText(
            f"单体通道 {len(cells)}/120  ·  温度通道 {len(temperatures)}/40\n"
            f"采样周期 100 ms  ·  报文总数 {len(self.db.messages)}"
        )
        self.connection_summary.setText(
            f"RX {self.rx_count}  ·  TX {self.tx_count}\n"
            + (
                "通信正常"
                if self.last_rx_time is not None
                and time.monotonic() - self.last_rx_time < 2
                else "等待实时报文"
            )
        )

        self.negative_lamp.set_closed(
            int(self.last_signal.get("NegRlyStr", 0)) == 1
        )
        self.positive_lamp.set_closed(
            int(self.last_signal.get("PosRlyStr", 0)) == 1
        )
        self.precharge_lamp.set_closed(
            int(self.last_signal.get("PreRlyStr", 0)) == 1
        )
        self.fan_lamp.set_closed(int(self.last_signal.get("CoolingCtl", 0)) == 1)
        active_faults = [
            label for name, label in FAULTS if self.last_signal.get(name, 0) >= 0.5
        ]
        for name, _ in FAULTS:
            active = self.last_signal.get(name, 0) >= 0.5
            chip = self.fault_chips[name]
            chip.setProperty("active", active)
            chip.style().unpolish(chip)
            chip.style().polish(chip)
        if self.last_signal.get("BatState") is None:
            self.fault_summary.setText("等待 BMS 状态报文")
            self.fault_summary.setStyleSheet(
                "background:#F2F5F8;color:#71818E;border:1px solid #DEE5EB;"
                "border-radius:5px;padding:8px;"
            )
        elif active_faults:
            self.fault_summary.setText("● " + " / ".join(active_faults))
            self.fault_summary.setStyleSheet(
                "background:#FFF0F0;color:#C43E3E;border:1px solid #E8B2B2;"
                "border-radius:5px;padding:8px;font-weight:700;"
            )
        else:
            self.fault_summary.setText("● 全部故障标志正常")
            self.fault_summary.setStyleSheet(
                "background:#ECF8F2;color:#177A52;border:1px solid #BEE3D1;"
                "border-radius:5px;padding:8px;font-weight:700;"
            )
        self.side_last_time_value.setText(
            "--"
            if self.last_rx_time is None
            else datetime.now().strftime("%H:%M:%S")
        )
        self.status_rx.setText(f"RxNum: {self.rx_count}")
        self.status_tx.setText(f"TxNum: {self.tx_count}")
        self.status_time.setText(
            "最后接收: --"
            if self.last_rx_time is None
            else f"最后接收: {max(0.0, time.monotonic() - self.last_rx_time):.1f} s 前"
        )

    def _refresh_value_grids(self) -> None:
        for cell, value in zip(self.voltage_cells, self.cell_values):
            cell.set_measurement(value)
        for cell, value in zip(self.temperature_cells, self.temperature_values):
            cell.set_measurement(value)

    def _append_trace_batch(self) -> None:
        if not self.pending_trace:
            return
        batch = list(self.pending_trace)
        self.pending_trace.clear()
        self.trace_table.setUpdatesEnabled(False)
        for frame, message, decoded in batch:
            row = self.trace_table.rowCount()
            self.trace_table.insertRow(row)
            timestamp = datetime.fromtimestamp(frame.timestamp).strftime("%H:%M:%S.%f")[:-3]
            values = [
                timestamp,
                frame.direction,
                f"0x{frame.frame_id:X}",
                message.name if message else "未定义",
                str(len(frame.data)),
                frame.data.hex(" ").upper(),
                ", ".join(f"{key}={value:g}" for key, value in decoded.items())[:500],
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 1:
                    item.setForeground(
                        QColor(COLORS["blue"] if frame.direction == "TX" else COLORS["green"])
                    )
                elif column == 5:
                    item.setFont(QFont("Consolas", 9))
                self.trace_table.setItem(row, column, item)
        while self.trace_table.rowCount() > 1000:
            self.trace_table.removeRow(0)
        self.trace_table.setUpdatesEnabled(True)
        self.trace_table.scrollToBottom()

    def clear_trace(self) -> None:
        self.trace_table.setRowCount(0)
        self.pending_trace.clear()

    def toggle_logging(self) -> None:
        if self.log_writer:
            self.stop_logging()
            return
        logs_dir = Path(__file__).resolve().parents[1] / "logs"
        logs_dir.mkdir(exist_ok=True)
        default_name = f"bms_can_{datetime.now():%Y%m%d_%H%M%S}.csv"
        filename, _ = QFileDialog.getSaveFileName(
            self, "保存 CAN 记录", str(logs_dir / default_name), "CSV (*.csv)"
        )
        if not filename:
            return
        self.log_file = open(filename, "w", newline="", encoding="utf-8-sig")
        self.log_writer = csv.writer(self.log_file)
        self.log_writer.writerow(
            ["时间", "方向", "CAN ID", "扩展帧", "DLC", "数据", "报文", "解码值"]
        )
        self.log_button.setText("停止记录 CSV")
        self.statusBar().showMessage(f"正在记录：{filename}")

    def stop_logging(self) -> None:
        if self.log_file:
            self.log_file.close()
        self.log_file = None
        self.log_writer = None
        self.log_button.setText("开始记录 CSV")

    def _populate_send_messages(self) -> None:
        self.send_message_combo.blockSignals(True)
        for message in sorted(self.db.messages.values(), key=lambda item: (item.frame_id, item.name)):
            suffix = "" if message.valid_can_id else "  [ID 超出 CAN 29 位]"
            self.send_message_combo.addItem(
                f"{message.id_text}  {message.name}{suffix}", message.frame_id
            )
        default_index = self.send_message_combo.findData(0x1801F340)
        self.send_message_combo.setCurrentIndex(max(default_index, 0))
        self.send_message_combo.blockSignals(False)
        self.load_send_message()

    def load_send_message(self) -> None:
        message_id = self.send_message_combo.currentData()
        message = self.db.message_by_id(message_id) if message_id is not None else None
        self.send_table.setRowCount(0)
        if not message:
            return
        self.send_id_label.setText(
            f"{message.id_text}   DLC {message.length}"
            + ("" if message.valid_can_id else "   ⚠ ID 无效")
        )
        for signal in message.signals.values():
            row = self.send_table.rowCount()
            self.send_table.insertRow(row)
            self.send_table.setItem(row, 0, QTableWidgetItem(signal.name))
            value = _signal_default(signal.name, signal.min_value, signal.max_value)
            value_item = QTableWidgetItem(f"{value:g}")
            value_item.setFlags(value_item.flags() | Qt.ItemIsEditable)
            self.send_table.setItem(row, 1, value_item)
            self.send_table.setItem(row, 2, QTableWidgetItem(signal.unit))
            self.send_table.setItem(row, 3, QTableWidgetItem(signal.display_range))

    def _values_from_send_table(self) -> Dict[str, float]:
        values = {}
        for row in range(self.send_table.rowCount()):
            name = self.send_table.item(row, 0).text()
            text = self.send_table.item(row, 1).text().strip()
            try:
                values[name] = float(text)
            except ValueError as exc:
                raise ValueError(f"{name} 的发送值不是数字：{text}") from exc
        return values

    def send_selected_message(self) -> None:
        message = self.db.message_by_id(self.send_message_combo.currentData())
        if not message:
            return
        try:
            frame = make_frame(message, self._values_from_send_table())
        except ValueError as exc:
            self.on_worker_error(str(exc))
            return
        if self.worker is None:
            self.statusBar().showMessage("未连接，无法发送", 5000)
            return
        self.worker.queue_transmit(frame)

    def toggle_periodic_send(self) -> None:
        if self.periodic_timer.isActive():
            self.periodic_timer.stop()
            self.periodic_button.setText("周期发送")
            return
        if self.worker is None:
            self.statusBar().showMessage("未连接，无法启动周期发送", 5000)
            return
        message = self.db.message_by_id(self.send_message_combo.currentData())
        if message and message.valid_can_id:
            self.periodic_timer.start(self.periodic_interval.value())
            self.periodic_button.setText("停止周期发送")

    def send_raw_frame(self) -> None:
        if self.worker is None:
            self.statusBar().showMessage("未连接，无法发送", 5000)
            return
        try:
            frame_id_text = self.raw_id_edit.text().strip()
            frame_id = int(frame_id_text, 16)
            if not 0 < frame_id <= 0x1FFFFFFF:
                raise ValueError("CAN ID 必须在 0x001~0x1FFFFFFF 之间")
            parts = self.raw_data_edit.text().replace(",", " ").split()
            data = bytes(int(part, 16) for part in parts)
            if len(data) > 8:
                raise ValueError("经典 CAN 数据最多 8 字节")
            if any(value > 0xFF for value in data):
                raise ValueError("数据字节必须在 00~FF 之间")
        except ValueError as exc:
            self.on_worker_error(f"原始帧格式错误：{exc}")
            return
        self.worker.queue_transmit(
            CanFrame(
                timestamp=time.time(),
                frame_id=frame_id,
                data=data,
                extended=frame_id > 0x7FF,
                direction="TX",
                channel=int(self.connection_config["channel"]),
            )
        )

    def closeEvent(self, event) -> None:
        self.stop_logging()
        if self.worker is not None:
            self.worker.stop()
            self.worker.wait(1500)
        event.accept()


def run(db_path: Optional[Path] = None) -> int:
    db_file = Path(db_path) if db_path else DEFAULT_DBC
    if not db_file.is_file():
        raise FileNotFoundError(f"DBC 文件不存在：{db_file}")
    db = Database.load(db_file)
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("BMS CAN 上位机")
    app.setStyle("Fusion")
    window = BmsCanWindow(db)
    window.show()
    return app.exec_()
