from TSMaster import *
import os
import time
import zlib


def color_rgb(red, green, blue):
    return int(red) + (int(green) << 8) + (int(blue) << 16)


COLOR_BG = color_rgb(221, 231, 243)
COLOR_WHITE = color_rgb(255, 255, 255)
COLOR_SOFT = color_rgb(242, 247, 253)
COLOR_HEADER_BG = color_rgb(234, 242, 251)
COLOR_BORDER = color_rgb(170, 190, 214)
COLOR_ACTIVE = color_rgb(231, 242, 255)
COLOR_TEXT = color_rgb(18, 28, 42)
COLOR_MUTED = color_rgb(66, 82, 100)
COLOR_NAVY = color_rgb(10, 38, 74)
COLOR_GREEN = color_rgb(0, 158, 76)
COLOR_OFF = color_rgb(200, 205, 212)
COLOR_AMBER = color_rgb(204, 122, 0)
COLOR_RED = color_rgb(210, 45, 45)
COLOR_BLUE = color_rgb(0, 96, 170)
COLOR_GREEN_BG = color_rgb(234, 247, 240)
COLOR_RED_BG = color_rgb(253, 238, 238)
COLOR_AMBER_BG = color_rgb(255, 247, 231)


UDS_NRC_NAMES = {
    0x10: "GeneralReject",
    0x11: "ServiceNotSupported",
    0x12: "SubFunctionNotSupported",
    0x13: "IncorrectMessageLengthOrInvalidFormat",
    0x22: "ConditionsNotCorrect",
    0x24: "RequestSequenceError",
    0x31: "RequestOutOfRange",
    0x33: "SecurityAccessDenied",
    0x35: "InvalidKey",
    0x36: "ExceedNumberOfAttempts",
    0x37: "RequiredTimeDelayNotExpired",
    0x78: "ResponsePending",
    0x7F: "ServiceNotSupportedInActiveSession",
}


def parse_uint(text_value, default=None):
    text = str(text_value).strip()
    if not text:
        return default
    try:
        return int(text, 0)
    except Exception:
        return default


def parse_hex_uint(text_value, default=None):
    text = str(text_value).strip()
    if text.lower().startswith("0x"):
        text = text[2:]
    if not text:
        return default
    try:
        return int(text, 16)
    except Exception:
        return default


def parse_hex_bytes(text_value):
    text = str(text_value).strip().replace("0x", "").replace("0X", "")
    text = text.replace(" ", "").replace(",", "").replace("_", "")
    if not text or len(text) % 2 != 0:
        return None
    try:
        return [int(text[idx:idx + 2], 16) for idx in range(0, len(text), 2)]
    except Exception:
        return None


def bytes_to_hex(data):
    return " ".join("%02X" % (int(value) & 0xFF) for value in data)


def stmin_to_seconds(value):
    value = int(value) & 0xFF
    if value <= 0x7F:
        return value / 1000.0
    if 0xF1 <= value <= 0xF9:
        return (value - 0xF0) * 0.0001
    return 0.001


def dtc_status_bits_text(status):
    definitions = [
        (0x01, "testFailed"),
        (0x02, "failedThisCycle"),
        (0x04, "pending"),
        (0x08, "confirmed"),
        (0x10, "notTestedSinceClear"),
        (0x20, "failedSinceClear"),
        (0x40, "notTestedThisCycle"),
        (0x80, "warningRequested"),
    ]
    active = [name for mask, name in definitions if status & mask]
    return ", ".join(active) if active else "none"


def compute_xor_key(seed, mask):
    mask_bytes = [
        (int(mask) >> 24) & 0xFF,
        (int(mask) >> 16) & 0xFF,
        (int(mask) >> 8) & 0xFF,
        int(mask) & 0xFF,
    ]
    return [(int(value) & 0xFF) ^ mask_bytes[idx % 4]
            for idx, value in enumerate(seed)]


class BMS_Host(frmTSForm):
    """FSEC BMS CAN monitor, XCP calibration, UDS diagnostics and Bootloader client."""

    DEFAULT_CELL_COUNT = 105
    DEFAULT_TEMP_COUNT = 35
    MAX_CELL_COUNT = 320
    MAX_TEMP_COUNT = 392
    MAX_CELL_FRAME_COUNT = 80
    MAX_TEMP_FRAME_COUNT = 49

    INFO_ID = 0x186040F3
    MAXV_ID = 0x186140F3
    MAXT_ID = 0x186240F3
    RELAY_ID = 0x186340F3
    POWER_ID = 0x186440F3
    ALARM_ID = 0x186540F3
    CELLV_BASE_ID = 0x180050F3
    CELLT_BASE_ID = 0x185050F3

    XCP_CRO_ID = 0x600
    XCP_RES_ID = 0x601
    XCP_MEAS_BASE = 0x20001000
    XCP_CAL_BASE = 0x20001040

    UDS_REQ_ID = 0x7E0
    UDS_RES_ID = 0x7E8
    UDS_FUNC_ID = 0x7DF
    UDS_DEFAULT_TIMEOUT_MS = 2000
    BOOT_DEFAULT_ADDRESS = 0x08010000
    BOOT_DEFAULT_BLOCK_SIZE = 128
    BOOT_DEFAULT_SECURITY_MASK = 0x5A5AA5A5

    BOOT_STEPS = [
        ("进入扩展会话", "0x10 03"),
        ("进入编程会话", "0x10 02"),
        ("安全访问", "0x27"),
        ("请求下载", "0x34"),
        ("传输数据", "0x36"),
        ("退出传输", "0x37"),
        ("复位/校验", "0x11 01"),
    ]

    ALARM_DEFS = [
        ("ALM_CELL_OV", 7, 2, "单体过压"),
        ("ALM_CELL_UV", 5, 2, "单体欠压"),
        ("ALM_CELL_OT", 3, 2, "单体过温"),
        ("ALM_CELL_UT", 1, 2, "单体低温"),
        ("ALM_CELL_LBK", 15, 1, "电压采样断线"),
        ("ALM_CELL_TBK", 14, 1, "温度采样断线"),
        ("ALM_BATT_DV", 13, 2, "电池组压差告警"),
        ("ALM_BATT_DT", 11, 2, "电池组温差告警"),
        ("ALM_BATT_OV", 9, 2, "电池组过压"),
        ("ALM_BATT_UV", 23, 2, "电池组欠压"),
        ("ALM_BATT_OC", 21, 2, "电池组过流"),
        ("ALM_BATT_UC", 19, 2, "电池组欠压充电"),
        ("ALM_CHRG_OCS", 17, 2, "充电过流短时"),
        ("ALM_DSCH_OCS", 31, 2, "放电过流短时"),
        ("ALM_CHRG_OCT", 29, 2, "充电过流瞬态"),
        ("ALM_DSCH_OCT", 27, 2, "放电过流瞬态"),
        ("ALM_BSU_OFFLINE", 25, 2, "BSU 离线"),
        ("ALM_BSU_FAULT", 39, 1, "BSU 故障"),
        ("ALM_LEAK_OC", 38, 2, "绝缘漏电流故障"),
        ("ALM_PRECHRG_FAIL", 36, 1, "预充失败"),
        ("ALM_AUX_FAIL", 35, 1, "辅助电源故障"),
        ("ALM_BMU_FAIL", 34, 1, "BMU 故障"),
        ("ALM_VCU_OFFLINE", 33, 2, "VCU 离线"),
        ("ALM_HVREL_FAIL", 47, 1, "高压继电器故障"),
        ("ALM_HALL_BREAK", 46, 1, "霍尔传感器断线"),
    ]

    XCP_MEASURE_DEFS = [
        ("PackVoltage_mV", 0x20001000, 4, "mV"),
        ("PackCurrent_mA", 0x20001004, 4, "mA"),
        ("PackSOC_Permille", 0x20001008, 2, "‰"),
        ("CellVoltMax_mV", 0x2000100A, 2, "mV"),
        ("CellVoltMin_mV", 0x2000100C, 2, "mV"),
        ("DerateFactor_Permille", 0x2000100E, 2, "‰"),
        ("FaultDebounceTicks", 0x20001010, 2, "ticks"),
        ("BmsState", 0x20001012, 1, "状态码"),
        ("FaultLevel", 0x20001013, 1, "0~3"),
        ("Heartbeat", 0x20001014, 4, "count"),
    ]

    XCP_CAL_DEFS = [
        ("cal_CellVoltHighL3_mV", 0x20001040, 2, "mV", 0, 5000),
        ("cal_CellVoltLowL3_mV", 0x20001042, 2, "mV", 0, 5000),
        ("cal_CellTempHighL3_C", 0x20001044, 2, "degC", -40, 120),
        ("cal_DerateL2Permille", 0x20001046, 2, "‰", 0, 1000),
        ("cal_ChgCurrentL3_mA", 0x20001048, 4, "mA", 0, 300000),
    ]

    def __init__(self):
        self.ExternalTypeName = type(self).__name__
        if not self.IsConfigurationLoaded:
            self.Left = 60
            self.Top = 28
        self.Caption = "FSEC BMS 上位机 | CAN 监控、XCP 标定与 UDS 升级"
        self.Color = COLOR_BG
        self.DoubleBuffered = True
        self.KeyPreview = True
        self.Position = "poDesigned"
        self.Visible = True
        self.Maintainer = "BMS_Team"
        self.Font.Charset = DEFAULT_CHARSET
        self.Font.Color = COLOR_TEXT
        self.Font.Height = -12
        self.Font.Name = "Microsoft YaHei UI"
        self.Font.Style = []

        self.FCellVoltCount = self.DEFAULT_CELL_COUNT
        self.FCellTempCount = self.DEFAULT_TEMP_COUNT
        self.InitRuntimeState()
        self.BuildUi()
        self.LoadChannelConfig()
        self.ClientWidth = 1960
        self.ClientHeight = 780

        self.FTimer = Timer(self)
        self.FTimer.Interval = 50
        self.FTimer.OnTimer = self.OnUiTimer
        self.FTimer.Enabled = True

        self.OnRawCANEvent = self.HandleRawCANEvent
        self.OnMeasurementStartedEvent = self.OnBusStarted
        self.OnMeasurementStoppedEvent = self.OnBusStopped

        app.set_current_application("TSMaster")
        self.RefreshBusState()
        self.RefreshAllUi(True)
        self.log_hint("提示：显示通道数量仅影响上位机显示，请确认与实际电池包配置一致")

    # ------------------------------------------------------------------
    # Runtime state
    # ------------------------------------------------------------------

    def InitRuntimeState(self):
        self.FRxCount = 0
        self.FLastRxTime = 0.0
        self.FDirtyMain = True
        self.FCellVoltDirty = True
        self.FCellTempDirty = True
        self.FAlarmDirty = True
        self.FXcpDirty = True
        self.FLastGridRefresh = 0.0
        self.FLastMainRefresh = 0.0

        self.FInfo = {
            "packVoltage": None,
            "packCurrent": None,
            "soc": None,
            "batState": None,
            "alarmLevel": None,
        }
        self.FMaxV = {
            "maxVolt": None,
            "minVolt": None,
            "maxNo": None,
            "minNo": None,
        }
        self.FMaxT = {
            "maxTemp": None,
            "minTemp": None,
            "maxNo": None,
            "minNo": None,
            "cooling": None,
        }
        self.FRelay = {
            "pos": None,
            "neg": None,
            "pre": None,
            "chrState": None,
            "chrComm": None,
            "reqVolt": None,
            "reqCurr": None,
        }
        self.FPower = {
            "maxChrCurrent": None,
            "maxDisCurrent": None,
            "maxChrPower": None,
            "maxDisPower": None,
        }
        self.FAlarms = {}
        self.FMessageTimes = {}
        self.FMessageCounts = {}

        self.FCellVoltages = [None for _ in range(self.MAX_CELL_COUNT)]
        self.FCellTemps = [None for _ in range(self.MAX_TEMP_COUNT)]
        self.FCellVoltSeen = [False for _ in range(self.MAX_CELL_COUNT)]
        self.FCellTempSeen = [False for _ in range(self.MAX_TEMP_COUNT)]
        self.FCellVoltTimes = [0.0 for _ in range(self.MAX_CELL_COUNT)]
        self.FCellTempTimes = [0.0 for _ in range(self.MAX_TEMP_COUNT)]
        self.FCellVoltLast = 0.0
        self.FCellTempLast = 0.0

        self.FXcpConnected = False
        self.FXcpPending = None
        self.FXcpActive = None
        self.FXcpQueue = []
        self.FXcpValues = {}
        self.FXcpCalValues = {}
        self.FXcpCalDirty = False
        self.FXcpReadCalAfterWrite = False
        self.FXcpStatusText = "XCP 未连接"

        self.FUdsDirty = True
        self.FUdsStatusText = "UDS 空闲"
        self.FUdsSessionText = "当前会话：未知"
        self.FUdsSecurityText = "安全访问：未解锁"
        self.FUdsSecurityLevel = 1
        self.FUdsSecurityUnlocked = False
        self.FUdsPending = None
        self.FUdsTxState = None
        self.FUdsTxPayload = []
        self.FUdsTxOffset = 0
        self.FUdsTxSeq = 1
        self.FUdsRxBuffer = []
        self.FUdsRxExpected = 0
        self.FUdsRxNextSeq = 1
        self.FUdsTrace = []
        self.FUdsTraceSeq = 0
        self.FUdsDtcRows = []
        self.FUdsLastResult = "等待诊断请求"
        self.FUdsLastSeed = []

        self.FBootDirty = True
        self.FBootStatusText = "Bootloader 未开始"
        self.FBootStatusColor = COLOR_MUTED
        self.FBootLoaded = False
        self.FBootFileName = ""
        self.FBootImage = b""
        self.FBootCrc32 = 0
        self.FBootUpgradeActive = False
        self.FBootStep = -1
        self.FBootStepStates = [("待执行", "") for _ in range(len(self.BOOT_STEPS))]
        self.FBootProgress = 0
        self.FBootAddress = self.BOOT_DEFAULT_ADDRESS
        self.FBootConfiguredBlockSize = self.BOOT_DEFAULT_BLOCK_SIZE
        self.FBootChunkSize = self.BOOT_DEFAULT_BLOCK_SIZE
        self.FBootSecurityLevel = 0
        self.FBootSecurityMask = self.BOOT_DEFAULT_SECURITY_MASK
        self.FBootSecurityKey = []
        self.FBootSecuritySubstep = 0
        self.FBootTimeoutSec = 5.0
        self.FBootOffset = 0
        self.FBootNextOffset = 0
        self.FBootSequence = 1
        self.FBootLastSequence = 0
        self.FBootExpectedTotal = 0

    # ------------------------------------------------------------------
    # UI construction helpers
    # ------------------------------------------------------------------

    def AddLabel(self, parent, caption, left, top, width, height=20,
                 bold=False, color=COLOR_TEXT, height_px=-12, word_wrap=False,
                 align="left"):
        ctl = Label(parent)
        ctl.Parent = parent
        ctl.AutoSize = False
        ctl.WordWrap = bool(word_wrap)
        ctl.Transparent = True
        ctl.Font.Color = color
        ctl.Font.Height = height_px
        ctl.Font.Style = ["fsBold"] if bold else []
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.Caption = caption
        ctl.Width = width
        ctl.Height = height
        if align == "center":
            ctl.Alignment = "taCenter"
        elif align == "right":
            ctl.Alignment = "taRightJustify"
        return ctl

    def AddPanel(self, parent, left, top, width, height, color=COLOR_WHITE):
        ctl = Panel(parent)
        ctl.Parent = parent
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.ParentColor = False
        ctl.ParentBackground = False
        ctl.Color = color
        ctl.BevelOuter = "bvNone"
        return ctl

    def AddCard(self, parent, left, top, width, height,
                color=COLOR_WHITE, border=COLOR_BORDER, frame_width=1):
        outer = self.AddPanel(parent, left, top, width, height, border)
        inner_width = width - frame_width * 2
        inner_height = height - frame_width * 2
        return self.AddPanel(outer, frame_width, frame_width,
                             inner_width, inner_height, color)

    def AddCardHeader(self, card, title, width, height=38):
        header = self.AddPanel(card, 0, 0, width, height, COLOR_HEADER_BG)
        self.AddPanel(header, 0, 0, 4, height, COLOR_BLUE)
        self.AddPanel(card, 0, height, width, 1, COLOR_BORDER)
        self.AddLabel(header, title, 16, 6, width - 32, 26,
                      bold=True, color=COLOR_NAVY, height_px=-16)
        return header

    def AddEdit(self, parent, text_value, left, top, width, height=26):
        ctl = Edit(parent)
        ctl.Parent = parent
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.Text = str(text_value)
        return ctl

    def AddCheckBox(self, parent, caption, left, top, width, checked=False, height=24):
        ctl = CheckBox(parent)
        ctl.Parent = parent
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.Caption = caption
        ctl.Checked = bool(checked)
        ctl.State = "cbChecked" if checked else "cbUnchecked"
        return ctl

    def AddButton(self, parent, caption, left, top, width, height=30, handler=None):
        ctl = TSBitBtn(parent)
        ctl.Parent = parent
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.Caption = caption
        if handler is not None:
            ctl.OnClick = handler
        return ctl

    def AddFlatButton(self, parent, caption, left, top, width, height=32,
                      background=COLOR_BLUE, foreground=COLOR_WHITE,
                      handler=None, align="center", bold=True, framed=False):
        if framed:
            panel = self.AddCard(parent, left, top, width, height, background)
        else:
            panel = self.AddPanel(parent, left, top, width, height, background)
        text_left = 12 if align == "left" else 0
        text_width = width - 24 if align == "left" else width
        label = self.AddLabel(panel, caption, text_left, (height - 20) // 2,
                              text_width, 20, bold=bold, color=foreground,
                              align=align)
        if handler is not None:
            panel.OnClick = handler
            label.OnClick = handler
        return panel, label

    def AddGauge(self, parent, title, key, accent, unit, left, top,
                 gauge_width=188, ring_size=118):
        ring_left = left + (gauge_width - ring_size) // 2
        ring_center_y = top + 26 + ring_size // 2
        self.AddLabel(parent, title, left, top, gauge_width, 24, bold=True,
                      color=COLOR_NAVY, height_px=-15, align="center")
        ring = Shape(parent)
        ring.Parent = parent
        ring.Left = ring_left
        ring.Top = top + 26
        ring.Width = ring_size
        ring.Height = ring_size
        ring.Shape = "stEllipse"
        ring.Brush.Color = COLOR_WHITE
        ring.Pen.Color = accent
        ring.Pen.Width = 9 if ring_size >= 140 else 8
        value = self.AddLabel(parent, "--", ring_left + 10, ring_center_y - 30,
                              ring_size - 20, 40,
                              bold=True, color=COLOR_NAVY,
                              height_px=-30 if ring_size >= 140 else -24,
                              align="center")
        self.AddLabel(parent, unit, ring_left + 10, ring_center_y + 12,
                      ring_size - 20, 18,
                      bold=True, color=COLOR_TEXT, height_px=-13,
                      align="center")
        self.FCards[key] = value
        return value

    def AddMetricLine(self, parent, top, caption, key, value_width=270):
        self.AddLabel(parent, caption, 12, top - 2, 118, 24,
                      color=COLOR_MUTED, height_px=-14)
        value = self.AddLabel(parent, "--", 132, top - 5, value_width, 30,
                              bold=True, color=COLOR_NAVY,
                              height_px=-19, align="right")
        self.FMiniLabels[key] = value
        return value

    def AddStatusRow(self, parent, top, caption, key, width=324):
        row = self.AddCard(parent, 14, top, width, 36, COLOR_SOFT)
        self.AddLabel(row, caption, 12, 7, 110, 24,
                      color=COLOR_MUTED, height_px=-14)
        value = self.AddLabel(row, "--", 116, 4, width - 128, 28,
                              bold=True, color=COLOR_NAVY,
                              height_px=-19, align="right")
        self.FSideLabels[key] = value
        return value

    def AddGrid(self, parent, left, top, width, height, row_count, col_count,
                column_widths=None, row_height=23, font_height=-13):
        grd = StringGrid(parent)
        grd.Parent = parent
        grd.Left = left
        grd.Top = top
        grd.Width = width
        grd.Height = height
        grd.ColCount = col_count
        grd.RowCount = row_count
        grd.FixedCols = 0
        grd.FixedRows = 1
        grd.DefaultRowHeight = row_height
        grd.DefaultColWidth = max(60, (width - 22) // col_count)
        grd.ParentFont = False
        grd.Font.Name = "Microsoft YaHei UI"
        grd.Font.Height = font_height
        grd.Font.Color = COLOR_TEXT
        grd.ScrollBars = "ssVertical"
        grd.Options = [
            "goFixedVertLine",
            "goFixedHorzLine",
            "goVertLine",
            "goHorzLine",
            "goRangeSelect",
            "goRowSelect",
            "goFixedRowDefAlign",
        ]
        if column_widths:
            try:
                for idx, col_width in enumerate(column_widths):
                    grd.ColWidths[idx] = col_width
            except Exception:
                try:
                    grd.ColWidths = column_widths
                except Exception:
                    pass
        return grd

    def AddIndicator(self, parent, key, caption, left, top, width):
        pill = self.AddCard(parent, left, top, width, 40, COLOR_SOFT)
        shape = Shape(pill)
        shape.Parent = pill
        shape.Left = 10
        shape.Top = 10
        shape.Width = 20
        shape.Height = 20
        shape.Shape = "stEllipse"
        shape.Brush.Color = COLOR_OFF
        shape.Pen.Color = COLOR_OFF

        self.AddLabel(pill, caption, 38, 8, width - 104, 24,
                      bold=True, color=COLOR_TEXT, height_px=-14)
        state_label = self.AddLabel(pill, "待接收", width - 62, 9, 54, 22,
                                    bold=True, color=COLOR_MUTED,
                                    height_px=-13, align="right")
        self.FIndicators[key] = (pill, shape, state_label)

    def SetIndicator(self, key, color, text, text_color=None):
        if key not in self.FIndicators:
            return
        pill, shape, label = self.FIndicators[key]
        if color == COLOR_GREEN:
            pill.Color = COLOR_GREEN_BG
        elif color == COLOR_RED:
            pill.Color = COLOR_RED_BG
        else:
            pill.Color = COLOR_SOFT
        shape.Brush.Color = color
        shape.Pen.Color = color
        label.Caption = text
        label.Font.Color = COLOR_TEXT if text_color is None else text_color

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def BuildUi(self):
        self.FIndicators = {}
        self.FCards = {}
        self.FMiniLabels = {}
        self.FSideLabels = {}
        self.FPages = []
        self.FNavItems = []

        self.BuildHeader()
        self.BuildSidebar()
        self.pageMain = self.AddPanel(self, 206, 64, 1742, 690, COLOR_BG)
        self.pageVolt = self.AddPanel(self, 206, 64, 1742, 690, COLOR_BG)
        self.pageTemp = self.AddPanel(self, 206, 64, 1742, 690, COLOR_BG)
        self.pageAlarm = self.AddPanel(self, 206, 64, 1742, 690, COLOR_BG)
        self.pageXcp = self.AddPanel(self, 206, 64, 1742, 690, COLOR_BG)
        self.pageUds = self.AddPanel(self, 206, 64, 1742, 690, COLOR_BG)
        self.pageBoot = self.AddPanel(self, 206, 64, 1742, 690, COLOR_BG)
        self.FPages = [self.pageMain, self.pageVolt, self.pageTemp,
                       self.pageAlarm, self.pageXcp, self.pageUds, self.pageBoot]
        self.BuildMainPage()
        self.BuildVoltagePage()
        self.BuildTempPage()
        self.BuildAlarmPage()
        self.BuildXcpPage()
        self.BuildUdsPage()
        self.BuildBootPage()
        self.BuildBottomBar()
        self.BuildChannelConfigModal()
        self.SwitchPage(0)

    def BuildHeader(self):
        pnl = self.AddCard(self, 12, 6, 1936, 52, COLOR_WHITE, frame_width=2)
        logo = Shape(pnl)
        logo.Parent = pnl
        logo.Left = 14
        logo.Top = 7
        logo.Width = 38
        logo.Height = 38
        logo.Shape = "stEllipse"
        logo.Brush.Color = COLOR_BLUE
        logo.Pen.Color = COLOR_BLUE
        self.AddLabel(pnl, "Q", 14, 13, 38, 26, bold=True, color=COLOR_WHITE,
                      height_px=-16, align="center")
        self.AddLabel(pnl, "FSEC BMS 调试软件", 64, 3, 360, 26,
                      bold=True, color=COLOR_NAVY, height_px=-16)
        self.AddLabel(pnl, "Battery Management System · 监控、标定与诊断升级",
                      64, 28, 560, 18, color=COLOR_MUTED, height_px=-11)

        self.lblBusState = self.AddLabel(pnl, "总线：未启动", 1360, 14, 150, 24,
                                         bold=True, color=COLOR_RED, align="center")

        self.btnStartBus, _ = self.AddFlatButton(
            pnl, "启动采集", 1544, 10, 104, 32, COLOR_BLUE, COLOR_WHITE,
            self.OnStartBusClick)
        self.btnStopBus, _ = self.AddFlatButton(
            pnl, "停止", 1656, 10, 70, 32, COLOR_SOFT, COLOR_NAVY,
            self.OnStopBusClick)
        self.btnNativeCal, _ = self.AddFlatButton(
            pnl, "原生 XCP", 1734, 10, 96, 32, COLOR_SOFT, COLOR_NAVY,
            self.OnOpenNativeCalibrationClick)
        self.btnClosePanel, _ = self.AddFlatButton(
            pnl, "关闭", 1838, 10, 72, 32, COLOR_SOFT, COLOR_NAVY,
            self.OnClosePanelClick)

    def BuildSidebar(self):
        pnl = self.AddCard(self, 12, 64, 184, 690, COLOR_WHITE, frame_width=2)
        self.AddLabel(pnl, "BMS", 16, 12, 120, 26, bold=True, color=COLOR_NAVY,
                      height_px=-15)
        self.AddLabel(pnl, "功能导航", 16, 36, 120, 18, color=COLOR_MUTED,
                      height_px=-11)

        nav_items = [
            "综合信息",
            "单体电压",
            "温度采集",
            "故障与告警",
            "XCP 标定与测量",
            "UDS 诊断",
            "Bootloader 升级",
        ]
        for idx, caption in enumerate(nav_items):
            item_panel, item_label = self.AddFlatButton(
                pnl, caption, 12, 58 + idx * 40, 160, 34,
                COLOR_WHITE, COLOR_TEXT,
                lambda sender, page_idx=idx: self.SwitchPage(page_idx),
                align="left", bold=False, framed=True)
            item_label.Font.Height = -13
            self.FNavItems.append((item_panel, item_label))

        self.AddPanel(pnl, 16, 520, 152, 1, COLOR_BORDER)
        self.AddLabel(pnl, "主控：STM32H7", 16, 532, 152, 20,
                      color=COLOR_MUTED, height_px=-11)
        self.AddLabel(pnl, "接口：TC1013 / CAN1", 16, 558, 152, 20,
                      color=COLOR_MUTED, height_px=-11)
        self.AddLabel(pnl, "DBC：FSEC_BMS_CAN_ANSI", 16, 584, 152, 20,
                      color=COLOR_MUTED, height_px=-11)
        self.AddLabel(pnl, "XCP：0x600 / 0x601", 16, 610, 152, 20,
                      color=COLOR_MUTED, height_px=-11)
        self.AddLabel(pnl, "UDS：0x7E0 / 0x7E8", 16, 636, 152, 20,
                      color=COLOR_MUTED, height_px=-11)

    def SwitchPage(self, page_index):
        for idx, page in enumerate(self.FPages):
            page.Visible = (idx == page_index)
        for idx, (panel, label) in enumerate(self.FNavItems):
            if idx == page_index:
                panel.Color = COLOR_ACTIVE
                label.Font.Color = COLOR_NAVY
                label.Font.Style = ["fsBold"]
            else:
                panel.Color = COLOR_WHITE
                label.Font.Color = COLOR_TEXT
                label.Font.Style = []

    def OnOpenFaultPageClick(self, sender):
        self.SwitchPage(3)

    def BuildMainPage(self):
        overview = self.AddCard(self.pageMain, 0, 0, 1290, 250, COLOR_WHITE,
                                frame_width=2)
        overview_header = self.AddPanel(overview, 0, 0, 1286, 44, COLOR_HEADER_BG)
        self.AddPanel(overview_header, 0, 0, 4, 44, COLOR_BLUE)
        self.AddPanel(overview, 0, 44, 1286, 1, COLOR_BORDER)
        self.AddLabel(overview_header, "BMS 主控 / 综合信息", 16, 5, 520, 20,
                      bold=True, color=COLOR_NAVY, height_px=-15)
        self.AddLabel(overview_header, "电池包运行参数与控制状态总览",
                      16, 25, 520, 15, color=COLOR_MUTED, height_px=-10)

        gauges = [
            ("电池总压", "lblPackVolt", COLOR_BLUE, "V"),
            ("电池电流", "lblPackCurrent", COLOR_AMBER, "A"),
            ("SOC", "lblSoc", COLOR_GREEN, "%"),
            ("最高温度", "lblMaxTemp", COLOR_RED, "°C"),
        ]
        for idx, (title, key, accent, unit) in enumerate(gauges):
            self.AddGauge(overview, title, key, accent, unit,
                          8 + idx * 319, 48,
                          gauge_width=310, ring_size=150)

        summary = self.AddCard(self.pageMain, 0, 264, 908, 410, COLOR_WHITE,
                               frame_width=2)
        summary_header = self.AddPanel(summary, 0, 0, 904, 38, COLOR_HEADER_BG)
        self.AddPanel(summary_header, 0, 0, 4, 38, COLOR_BLUE)
        self.AddPanel(summary, 0, 38, 904, 1, COLOR_BORDER)
        self.AddLabel(summary_header, "电池数据概况", 16, 6, 150, 24,
                      bold=True, color=COLOR_NAVY, height_px=-16)
        self.AddLabel(
            summary_header, "提示：通道数仅用于上位机显示，请核对电池包配置",
            174, 8, 360, 22, bold=True, color=COLOR_AMBER, height_px=-12)
        self.lblChannelConfig = self.AddLabel(
            summary_header, "显示通道：105 / 35", 542, 7, 244, 22,
            bold=True, color=COLOR_NAVY, height_px=-12, align="right")
        self.btnChannelConfig, _ = self.AddFlatButton(
            summary_header, "修改", 798, 6, 88, 26,
            COLOR_BLUE, COLOR_WHITE, self.OnOpenChannelConfigClick)

        def add_subcard(left, top, title, title_color):
            card = self.AddCard(summary, left, top, 430, 172, COLOR_SOFT)
            self.AddLabel(card, title, 16, 7, 390, 22, bold=True,
                          color=title_color, height_px=-16)
            self.AddPanel(card, 14, 32, 400, 1, COLOR_BORDER)
            return card

        cell_card = add_subcard(14, 44, "单体电压", COLOR_BLUE)
        self.AddMetricLine(cell_card, 42, "最低单体（序号）", "minCell")
        self.AddMetricLine(cell_card, 82, "最高单体（序号）", "maxCell")
        self.AddMetricLine(cell_card, 122, "单体压差", "cellDelta")

        temp_card = add_subcard(460, 44, "温度", COLOR_BLUE)
        self.AddMetricLine(temp_card, 42, "最高温度（序号）", "maxTemp")
        self.AddMetricLine(temp_card, 82, "最低温度（序号）", "minTemp")
        self.AddMetricLine(temp_card, 122, "温差", "tempDelta")

        pack_card = add_subcard(14, 228, "电池组", COLOR_GREEN)
        self.AddMetricLine(pack_card, 46, "当前功率", "packPowerMini")
        self.AddMetricLine(pack_card, 84, "电压通道", "voltChannelMini")
        self.AddMetricLine(pack_card, 122, "温度通道", "tempChannelMini")

        comm_card = add_subcard(460, 228, "通信", COLOR_AMBER)
        self.AddMetricLine(comm_card, 44, "在线报文", "msgHealthMini")
        self.AddMetricLine(comm_card, 84, "累计接收", "rxTotalMini")
        self.AddMetricLine(comm_card, 122, "最近接收", "lastRxMini")

        fault_panel = self.AddCard(self.pageMain, 920, 264, 370, 410, COLOR_WHITE,
                                   frame_width=2)
        self.AddCardHeader(fault_panel, "故障状态", 366, 38)
        self.FFaultLevelPanel = self.AddCard(
            fault_panel, 16, 58, 338, 160, COLOR_SOFT)
        self.AddLabel(self.FFaultLevelPanel, "当前故障等级", 12, 12, 314, 20,
                      bold=True, color=COLOR_MUTED, height_px=-12, align="center")
        self.lblMainFaultLevel = self.AddLabel(
            self.FFaultLevelPanel, "--", 12, 42, 314, 62,
            bold=True, color=COLOR_NAVY, height_px=-40, align="center")
        self.lblMainFaultDesc = self.AddLabel(
            self.FFaultLevelPanel, "等待 BMS 数据", 12, 112, 314, 40,
            bold=True, color=COLOR_MUTED, height_px=-13,
            word_wrap=True, align="center")
        self.btnFaultDetails, _ = self.AddFlatButton(
            fault_panel, "查看故障详情", 16, 234, 338, 40,
            COLOR_BLUE, COLOR_WHITE, self.OnOpenFaultPageClick)
        self.AddLabel(
            fault_panel,
            "详细故障项、等级及说明\n请在“故障与告警”页面查看",
            16, 294, 338, 72, color=COLOR_MUTED,
            height_px=-11, word_wrap=True, align="center")

        status_panel = self.AddCard(self.pageMain, 1302, 0, 440, 166, COLOR_WHITE,
                                    frame_width=2)
        self.AddCardHeader(status_panel, "电池状态", 436, 38)
        status_rows = [
            ("batState", "BMS 状态"),
            ("chrState", "充电状态"),
        ]
        for idx, (key, caption) in enumerate(status_rows):
            self.AddStatusRow(status_panel, 62 + idx * 43, caption, key,
                              width=408)

        accessory_panel = self.AddCard(
            self.pageMain, 1302, 174, 440, 208, COLOR_WHITE, frame_width=2)
        self.AddCardHeader(accessory_panel, "高压室附件", 436, 38)
        relay_items = [
            ("pos", "主正"),
            ("neg", "主负"),
            ("pre", "预充"),
            ("cooling", "冷却风扇"),
        ]
        for idx, (key, caption) in enumerate(relay_items):
            col = idx % 2
            row = idx // 2
            self.AddIndicator(accessory_panel, key, caption,
                              14 + col * 206, 54 + row * 46, 196)
        self.AddIndicator(accessory_panel, "chrComm", "充电通信",
                          14, 146, 196)

        power_panel = self.AddCard(
            self.pageMain, 1302, 390, 440, 284, COLOR_WHITE, frame_width=2)
        self.AddCardHeader(power_panel, "功率限制与充电请求", 436, 38)

        self.FPowerVals = {}

        def add_power_block(top, title, accent, first_caption, first_key,
                            second_caption, second_key):
            block = self.AddCard(power_panel, 14, top, 408, 64, COLOR_SOFT)
            self.AddPanel(block, 0, 0, 4, 62, accent)
            self.AddLabel(block, title, 18, 4, 220, 20, bold=True,
                          color=accent, height_px=-16)
            self.AddLabel(block, first_caption, 18, 31, 58, 20,
                          color=COLOR_MUTED, height_px=-13)
            self.FPowerVals[first_key] = self.AddLabel(
                block, "--", 78, 21, 132, 34, bold=True,
                color=COLOR_NAVY, height_px=-21)
            self.AddLabel(block, second_caption, 244, 31, 60, 20,
                          color=COLOR_MUTED, height_px=-13)
            self.FPowerVals[second_key] = self.AddLabel(
                block, "--", 308, 21, 96, 34, bold=True,
                color=COLOR_NAVY, height_px=-21)

        add_power_block(56, "充电限制", COLOR_BLUE,
                        "电流", "chgCurrent", "功率", "chgPower")
        add_power_block(128, "放电限制", COLOR_AMBER,
                        "电流", "disCurrent", "功率", "disPower")
        add_power_block(200, "充电请求", COLOR_GREEN,
                        "电压", "reqVolt", "电流", "reqCurr")

    def BuildVoltagePage(self):
        pnl = self.AddCard(self.pageVolt, 0, 0, 1742, 54, COLOR_WHITE,
                           frame_width=2)
        self.lblVoltMax = self.AddLabel(pnl, "最高单体（序号）：--", 14, 5, 370, 24,
                                        bold=True, color=COLOR_NAVY,
                                        height_px=-17)
        self.lblVoltMin = self.AddLabel(pnl, "最低单体（序号）：--", 394, 5, 330, 24,
                                        bold=True, color=COLOR_NAVY,
                                        height_px=-17)
        self.lblVoltDelta = self.AddLabel(pnl, "压差：--", 740, 5, 250, 24,
                                          bold=True, color=COLOR_NAVY,
                                          height_px=-17)
        self.lblVoltUpdate = self.AddLabel(pnl, "刷新：待接收", 1020, 5, 480, 24,
                                           color=COLOR_MUTED, align="right",
                                           height_px=-13)
        self.AddLabel(pnl, "每帧 4 节，共 105 节；未收到的通道显示“待接收”。",
                      14, 31, 700, 16, color=COLOR_MUTED, height_px=-10)

        self.grdVolt = self.AddGrid(self.pageVolt, 0, 64, 1742, 620,
                                    self.FCellVoltCount + 1, 4,
                                    column_widths=[100, 500, 320, 800],
                                    row_height=32,
                                    font_height=-16)
        headers = ["序号", "单体电压（mV）", "状态", "最近更新"]
        for col, text in enumerate(headers):
            self.grdVolt.SetCell(col, 0, text)
        for idx in range(self.FCellVoltCount):
            row = idx + 1
            self.grdVolt.SetCell(0, row, "Cell %03d" % (idx + 1))
            self.grdVolt.SetCell(1, row, "--")
            self.grdVolt.SetCell(2, row, "待接收")
            self.grdVolt.SetCell(3, row, "--")

    def BuildTempPage(self):
        pnl = self.AddCard(self.pageTemp, 0, 0, 1742, 54, COLOR_WHITE,
                           frame_width=2)
        self.lblTempMax = self.AddLabel(pnl, "最高温度（序号）：--", 14, 5, 370, 24,
                                        bold=True, color=COLOR_NAVY,
                                        height_px=-17)
        self.lblTempMin = self.AddLabel(pnl, "最低温度（序号）：--", 394, 5, 330, 24,
                                        bold=True, color=COLOR_NAVY,
                                        height_px=-17)
        self.lblTempDelta = self.AddLabel(pnl, "温差：--", 740, 5, 250, 24,
                                          bold=True, color=COLOR_NAVY,
                                          height_px=-17)
        self.lblTempUpdate = self.AddLabel(pnl, "刷新：待接收", 1020, 5, 480, 24,
                                           color=COLOR_MUTED, align="right",
                                           height_px=-13)
        self.AddLabel(pnl, "每帧 8 点，共 35 点；原始值偏移 -40 °C。",
                      14, 31, 700, 16, color=COLOR_MUTED, height_px=-10)

        self.grdTemp = self.AddGrid(self.pageTemp, 0, 64, 1742, 620,
                                    self.FCellTempCount + 1, 4,
                                    column_widths=[100, 500, 320, 800],
                                    row_height=32,
                                    font_height=-16)
        headers = ["序号", "温度（°C）", "状态", "最近更新"]
        for col, text in enumerate(headers):
            self.grdTemp.SetCell(col, 0, text)
        for idx in range(self.FCellTempCount):
            row = idx + 1
            self.grdTemp.SetCell(0, row, "Temp %02d" % (idx + 1))
            self.grdTemp.SetCell(1, row, "--")
            self.grdTemp.SetCell(2, row, "待接收")
            self.grdTemp.SetCell(3, row, "--")

    def BuildAlarmPage(self):
        pnl = self.AddCard(self.pageAlarm, 0, 0, 1742, 54, COLOR_WHITE,
                           frame_width=2)
        self.lblAlarmSummary = self.AddLabel(pnl, "BMS_HCU_ALARM：待接收", 14, 7, 900, 22,
                                             bold=True, color=COLOR_NAVY,
                                             height_px=-17)
        self.AddLabel(pnl, "等级来自 DBC 原始值：0 = 正常，1/2/3 对应 L1/L2/L3。",
                      14, 29, 800, 16, color=COLOR_MUTED, height_px=-10)

        self.grdAlarm = self.AddGrid(self.pageAlarm, 0, 64, 1742, 620,
                                     len(self.ALARM_DEFS) + 1, 4,
                                     column_widths=[70, 420, 110, 1120],
                                     row_height=32,
                                     font_height=-16)
        headers = ["序号", "故障信号", "等级", "说明"]
        for col, text in enumerate(headers):
            self.grdAlarm.SetCell(col, 0, text)
        for idx, (name, start_bit, length, desc) in enumerate(self.ALARM_DEFS):
            row = idx + 1
            self.grdAlarm.SetCell(0, row, str(idx + 1))
            self.grdAlarm.SetCell(1, row, name)
            self.grdAlarm.SetCell(2, row, "待接收")
            self.grdAlarm.SetCell(3, row, desc)

    def BuildXcpPage(self):
        pnl = self.AddCard(self.pageXcp, 0, 0, 1742, 68, COLOR_WHITE,
                           frame_width=2)
        self.AddLabel(pnl, "XCP on CAN · 内部量测量与 RAM 标定",
                      14, 8, 500, 24, bold=True, color=COLOR_NAVY, height_px=-14)
        self.btnXcpConnect = self.AddButton(pnl, "连接 XCP", 14, 34, 104, 28,
                                            self.OnXcpConnectClick)
        self.btnXcpDisconnect = self.AddButton(pnl, "断开 XCP", 126, 34, 104, 28,
                                               self.OnXcpDisconnectClick)
        self.chkXcpAuto = self.AddCheckBox(pnl, "自动刷新内部量（0.5 s）",
                                           242, 35, 220, True)
        self.btnXcpRefresh = self.AddButton(pnl, "立即刷新", 470, 34, 104, 28,
                                            self.OnXcpRefreshClick)
        self.lblXcpState = self.AddLabel(pnl, self.FXcpStatusText, 590, 37, 320, 24,
                                         bold=True, color=COLOR_MUTED)
        self.AddLabel(pnl, "A2L 地址：0x20001000 / 0x20001040",
                      1340, 39, 380, 20, color=COLOR_MUTED, align="right")

        meas_pnl = self.AddCard(self.pageXcp, 0, 80, 820, 600, COLOR_WHITE,
                                frame_width=2)
        self.AddCardHeader(meas_pnl, "内部量测量（SHORT_UPLOAD）", 816, 38)
        self.grdXcpMeas = self.AddGrid(meas_pnl, 10, 44, 800, 540,
                                       len(self.XCP_MEASURE_DEFS) + 1, 3,
                                       column_widths=[330, 300, 150],
                                       row_height=28)
        headers = ["变量", "原始值", "单位"]
        for col, text in enumerate(headers):
            self.grdXcpMeas.SetCell(col, 0, text)
        for idx, (name, addr, size, unit) in enumerate(self.XCP_MEASURE_DEFS):
            row = idx + 1
            self.grdXcpMeas.SetCell(0, row, name)
            self.grdXcpMeas.SetCell(1, row, "--")
            self.grdXcpMeas.SetCell(2, row, unit)

        cal_pnl = self.AddCard(self.pageXcp, 834, 80, 908, 600, COLOR_WHITE,
                               frame_width=2)
        self.AddCardHeader(cal_pnl, "在线标定量（RAM 写入）", 904, 38)
        self.AddLabel(cal_pnl, "字段为整数原始值，与 A2L 类型一致。",
                      14, 41, 400, 18, color=COLOR_MUTED)

        self.FXcpCalEdits = {}
        for idx, (name, addr, size, unit, low, high) in enumerate(self.XCP_CAL_DEFS):
            top = 60 + idx * 48
            self.AddLabel(cal_pnl, name, 18, top, 310, 20,
                          bold=True, color=COLOR_TEXT)
            edit = self.AddEdit(cal_pnl, "--", 340, top - 3, 300, 26)
            self.AddLabel(cal_pnl, "%s  [%d..%d]" % (unit, low, high),
                          654, top, 220, 20, color=COLOR_MUTED)
            self.FXcpCalEdits[name] = edit

        self.btnXcpReadCal = self.AddButton(cal_pnl, "读取全部标定量", 18, 326, 160, 32,
                                            self.OnXcpReadCalibrationClick)
        self.btnXcpWriteCal = self.AddButton(cal_pnl, "写入全部标定量", 188, 326, 160, 32,
                                             self.OnXcpWriteCalibrationClick)

        self.AddLabel(
            cal_pnl,
            "说明：\n"
            "1. 先在上方点击“启动总线采集”，并确认 TC1013 已连接 BMS 总线。\n"
            "2. 点击“连接 XCP”后，使用 VIN 地址发送 XCP CONNECT（0x600 -> 0x601）。\n"
            "3. 写入采用 SET_MTA + DOWNLOAD；写入前必须停止 TSMaster 原生标定窗口对同一 ECU 的连接。\n"
            "4. 当前地址与 BSW/xcp 的虚拟 RAM 映射一致；接入真实工程后请同步更新 A2L 和本页地址。",
            18, 382, 870, 180, color=COLOR_MUTED, word_wrap=True,
            height_px=-11)

    def BuildUdsPage(self):
        top = self.AddCard(self.pageUds, 0, 0, 1742, 68, COLOR_WHITE,
                           frame_width=2)
        self.AddLabel(top, "UDS on ISO-TP · ISO 14229 诊断服务",
                      14, 8, 640, 24, bold=True, color=COLOR_NAVY,
                      height_px=-14)
        self.AddLabel(
            top,
            "物理请求 0x7E0  ·  物理响应 0x7E8  ·  功能请求 0x7DF  ·  Classic CAN 11-bit",
            14, 36, 760, 18, color=COLOR_MUTED, height_px=-11)
        self.lblUdsState = self.AddLabel(
            top, self.FUdsStatusText, 980, 22, 740, 24,
            bold=True, color=COLOR_MUTED, align="right")

        left = self.AddCard(self.pageUds, 0, 80, 560, 600,
                            COLOR_WHITE, frame_width=2)
        self.AddCardHeader(left, "诊断会话、DID 与安全访问", 556, 38)

        self.AddLabel(left, "会话控制", 18, 50, 160, 20,
                      bold=True, color=COLOR_NAVY)
        self.btnUdsTest = self.AddButton(
            left, "检测在线", 18, 76, 118, 30, self.OnUdsTestClick)
        self.btnUdsDefault = self.AddButton(
            left, "默认会话", 142, 76, 118, 30, self.OnUdsDefaultSessionClick)
        self.btnUdsExtended = self.AddButton(
            left, "扩展会话", 266, 76, 118, 30, self.OnUdsExtendedSessionClick)
        self.btnUdsTester = self.AddButton(
            left, "TesterPresent", 390, 76, 146, 30, self.OnUdsTesterPresentClick)
        self.lblUdsSession = self.AddLabel(
            left, self.FUdsSessionText, 18, 112, 520, 20,
            bold=True, color=COLOR_TEXT)
        self.AddPanel(left, 18, 140, 520, 1, COLOR_BORDER)

        self.AddLabel(left, "读取 DID", 18, 154, 96, 20,
                      bold=True, color=COLOR_NAVY)
        self.AddLabel(left, "DID(Hex)", 112, 158, 70, 18,
                      color=COLOR_MUTED, height_px=-11)
        self.edtUdsDid = self.AddEdit(left, "F190", 184, 150, 130, 28)
        self.btnUdsReadDid = self.AddButton(
            left, "读取 DID", 326, 148, 140, 30, self.OnUdsReadDidClick)
        self.lblUdsDidResult = self.AddLabel(
            left, "未读取", 18, 186, 520, 46, color=COLOR_TEXT,
            word_wrap=True, height_px=-11)

        self.AddPanel(left, 18, 236, 520, 1, COLOR_BORDER)
        self.AddLabel(left, "安全访问", 18, 248, 100, 20,
                      bold=True, color=COLOR_NAVY)
        self.AddLabel(left, "Level", 112, 252, 46, 18,
                      color=COLOR_MUTED, height_px=-11)
        self.edtUdsSecurityLevel = self.AddEdit(left, "01", 160, 244, 64, 28)
        self.btnUdsRequestSeed = self.AddButton(
            left, "请求种子 0x27", 236, 242, 160, 30,
            self.OnUdsRequestSeedClick)
        self.AddLabel(left, "Seed", 18, 286, 70, 18,
                      color=COLOR_MUTED, height_px=-11)
        self.edtUdsSeed = self.AddEdit(left, "", 100, 278, 250, 28)
        self.AddLabel(left, "Key", 18, 320, 70, 18,
                      color=COLOR_MUTED, height_px=-11)
        self.edtUdsKey = self.AddEdit(left, "", 100, 312, 230, 28)
        self.btnUdsSendKey = self.AddButton(
            left, "发送密钥", 340, 310, 140, 30, self.OnUdsSendKeyClick)
        self.lblUdsSecurity = self.AddLabel(
            left, self.FUdsSecurityText, 18, 348, 500, 20,
            bold=True, color=COLOR_TEXT)

        self.AddPanel(left, 18, 378, 520, 1, COLOR_BORDER)
        self.chkUdsClearSafe = self.AddCheckBox(
            left, "清除 DTC 安全条件：高压断开、未充电、车辆静止",
            18, 388, 510, False)
        self.btnUdsReadDtc = self.AddButton(
            left, "读取 DTC 0x19", 18, 422, 150, 32,
            self.OnUdsReadDtcClick)
        self.btnUdsClearDtc = self.AddButton(
            left, "清除 DTC 0x14", 178, 422, 150, 32,
            self.OnUdsClearDtcClick)
        self.lblUdsResult = self.AddLabel(
            left, self.FUdsLastResult, 18, 466, 520, 112,
            color=COLOR_TEXT, word_wrap=True, height_px=-12)

        right = self.AddCard(self.pageUds, 574, 80, 1168, 600,
                             COLOR_WHITE, frame_width=2)
        self.AddCardHeader(right, "DTC 列表与 UDS 报文跟踪", 1164, 38)
        self.AddLabel(right, "DTC 列表（0x19 02 FF）", 14, 48, 320, 20,
                      bold=True, color=COLOR_NAVY)
        self.grdUdsDtc = self.AddGrid(
            right, 12, 72, 1140, 230, 10, 4,
            column_widths=[130, 120, 320, 568],
            row_height=23, font_height=-13)
        for col, text in enumerate(["DTC", "状态字节", "状态位", "说明"]):
            self.grdUdsDtc.SetCell(col, 0, text)
        for row in range(1, 10):
            for col in range(4):
                self.grdUdsDtc.SetCell(col, row, "")

        self.AddLabel(right, "UDS 报文跟踪（最近 9 条）", 14, 312, 320, 20,
                      bold=True, color=COLOR_NAVY)
        self.grdUdsTrace = self.AddGrid(
            right, 12, 338, 1140, 250, 10, 4,
            column_widths=[60, 80, 570, 428],
            row_height=25, font_height=-12)
        for col, text in enumerate(["序号", "方向", "数据(Hex)", "说明"]):
            self.grdUdsTrace.SetCell(col, 0, text)
        for row in range(1, 10):
            for col in range(4):
                self.grdUdsTrace.SetCell(col, row, "")

    def BuildBootPage(self):
        top = self.AddCard(self.pageBoot, 0, 0, 1742, 68, COLOR_WHITE,
                           frame_width=2)
        self.AddLabel(top, "UDS Bootloader 升级 · 固件写入客户端",
                      14, 8, 760, 24, bold=True, color=COLOR_NAVY,
                      height_px=-14)
        self.AddLabel(
            top,
            "上位机负责 UDS 下载流程；Flash 擦写、校验与跳转由独立 Bootloader 固件实现",
            14, 36, 880, 18, color=COLOR_MUTED, height_px=-11)
        self.lblBootTopState = self.AddLabel(
            top, self.FBootStatusText, 980, 22, 740, 24,
            bold=True, color=self.FBootStatusColor, align="right")

        left = self.AddCard(self.pageBoot, 0, 80, 760, 600,
                            COLOR_WHITE, frame_width=2)
        self.AddCardHeader(left, "1. 固件镜像与升级参数", 756, 38)
        self.AddLabel(left, "固件文件(.bin)", 18, 56, 130, 20,
                      color=COLOR_MUTED)
        self.edtBootFile = self.AddEdit(left, "", 166, 48, 450, 28)
        self.btnBootLoadFile = self.AddButton(
            left, "读取镜像", 626, 46, 116, 30, self.OnBootLoadFileClick)
        self.lblBootFileInfo = self.AddLabel(
            left, "未加载镜像", 18, 82, 720, 40, color=COLOR_TEXT,
            word_wrap=True, height_px=-11)

        self.AddLabel(left, "写入地址(Hex)", 18, 132, 130, 20,
                      color=COLOR_MUTED)
        self.edtBootAddress = self.AddEdit(
            left, "0x%08X" % self.BOOT_DEFAULT_ADDRESS, 166, 126, 220, 28)
        self.AddLabel(left, "必须与 Bootloader/链接脚本的 App 分区一致",
                      398, 132, 340, 20, color=COLOR_AMBER,
                      height_px=-11)

        self.AddLabel(left, "数据块大小(Byte)", 18, 170, 130, 20,
                      color=COLOR_MUTED)
        self.edtBootBlockSize = self.AddEdit(
            left, str(self.BOOT_DEFAULT_BLOCK_SIZE), 166, 164, 100, 28)
        self.AddLabel(left, "每块 16~1024；实际值不超过 ECU 允许的最大块长",
                      286, 170, 450, 20, color=COLOR_MUTED,
                      height_px=-11)

        self.AddLabel(left, "安全等级(0=跳过)", 18, 208, 130, 20,
                      color=COLOR_MUTED)
        self.edtBootSecurityLevel = self.AddEdit(left, "0", 166, 202, 100, 28)
        self.AddLabel(left, "开发阶段可填 0；正式 Bootloader 建议启用 0x27",
                      286, 208, 450, 20, color=COLOR_MUTED,
                      height_px=-11)

        self.AddLabel(left, "Key Mask(Hex)", 18, 246, 130, 20,
                      color=COLOR_MUTED)
        self.edtBootKeyMask = self.AddEdit(
            left, "%08X" % self.BOOT_DEFAULT_SECURITY_MASK,
            166, 240, 170, 28)
        self.AddLabel(left, "占位算法：Key[i] = Seed[i] XOR Mask 大端字节",
                      350, 246, 386, 20, color=COLOR_AMBER,
                      height_px=-11)

        self.AddLabel(left, "UDS 超时(ms)", 18, 284, 130, 20,
                      color=COLOR_MUTED)
        self.edtBootTimeout = self.AddEdit(left, "5000", 166, 278, 100, 28)
        self.AddLabel(left, "擦写 Flash 可适当增大；NRC 0x78 会自动延长等待",
                      286, 284, 450, 20, color=COLOR_MUTED,
                      height_px=-11)

        self.chkBootSafe = self.AddCheckBox(
            left, "已确认：高压断开、未充电、车辆静止，允许进入 Bootloader",
            18, 322, 716, False)
        self.chkBootReset = self.AddCheckBox(
            left, "RequestTransferExit 后发送 ECU Reset (0x11 01)",
            18, 356, 520, True)
        self.btnBootStart = self.AddButton(
            left, "开始升级", 18, 404, 168, 38, self.OnBootStartClick)
        self.btnBootCancel = self.AddButton(
            left, "停止升级", 198, 404, 128, 38, self.OnBootCancelClick)
        self.AddLabel(
            left,
            "注意：\n"
            "1. 当前面板是 UDS Bootloader 客户端，不是 Bootloader 本体。\n"
            "2. 只有 ECU/Bootloader 已实现 0x10/0x27/0x34/0x36/0x37/0x11 时才能完成升级。\n"
            "3. 升级中断可能留下未完成镜像，取消后不要直接复位或断电。\n"
            "4. 写入地址、安全算法和块大小必须与最终 Bootloader 协议一致。",
            18, 458, 720, 128, color=COLOR_AMBER, word_wrap=True,
            height_px=-11)

        right = self.AddCard(self.pageBoot, 774, 80, 968, 600,
                             COLOR_WHITE, frame_width=2)
        self.AddCardHeader(right, "2. Bootloader 升级流程（UDS 客户端）", 964, 38)
        self.lblBootStatus = self.AddLabel(
            right, self.FBootStatusText, 18, 48, 928, 44,
            bold=True, color=self.FBootStatusColor, word_wrap=True,
            height_px=-14)
        self.bootProgressBg = self.AddPanel(
            right, 18, 106, 928, 20, COLOR_OFF)
        self.bootProgressFill = self.AddPanel(
            self.bootProgressBg, 0, 0, 0, 20, COLOR_BLUE)
        self.lblBootProgress = self.AddLabel(
            right, "0%", 820, 130, 126, 20, bold=True,
            color=COLOR_NAVY, align="right")

        self.grdBootSteps = self.AddGrid(
            right, 18, 160, 928, 310, 8, 5,
            column_widths=[50, 180, 140, 110, 446],
            row_height=38, font_height=-13)
        for col, text in enumerate(["序号", "阶段", "UDS 服务", "状态", "说明"]):
            self.grdBootSteps.SetCell(col, 0, text)
        for idx, (stage, service) in enumerate(self.BOOT_STEPS):
            row = idx + 1
            self.grdBootSteps.SetCell(0, row, str(idx + 1))
            self.grdBootSteps.SetCell(1, row, stage)
            self.grdBootSteps.SetCell(2, row, service)
            self.grdBootSteps.SetCell(3, row, "待执行")
            self.grdBootSteps.SetCell(4, row, "")

        self.AddLabel(
            right,
            "流程：扩展会话 → 编程会话 → SecurityAccess → RequestDownload → "
            "TransferData 分块 → RequestTransferExit → ECU Reset。\n"
            "Bootloader 是独立固件组件；UDS 只是升级使用的标准服务接口。",
            18, 486, 928, 82, color=COLOR_MUTED, word_wrap=True,
            height_px=-11)

    def BuildBottomBar(self):
        self.AddPanel(self, 12, 756, 1936, 1, COLOR_BORDER)
        self.lblBottomXcp = self.AddLabel(
            self, "XCP: 未连接", 14, 760, 200, 18,
            color=COLOR_MUTED, height_px=-11)
        self.lblBottomUds = self.AddLabel(
            self, "UDS: 空闲", 224, 760, 250, 18,
            color=COLOR_MUTED, height_px=-11)
        self.lblBottomBoot = self.AddLabel(
            self, "Boot: 未开始", 486, 760, 300, 18,
            color=COLOR_MUTED, height_px=-11)
        self.AddLabel(
            self, "Designed By QMY And Codex", 1300, 760, 648, 18,
            color=COLOR_MUTED, height_px=-11, align="right")

    def BuildChannelConfigModal(self):
        self.pnlChannelModal = self.AddPanel(
            self, 0, 0, 1960, 780, COLOR_BG)
        modal = self.AddCard(
            self.pnlChannelModal, 540, 220, 880, 340, COLOR_WHITE,
            frame_width=2)
        self.AddCardHeader(modal, "显示通道配置", 876, 42)

        warn = self.AddPanel(modal, 24, 58, 828, 70, COLOR_AMBER_BG)
        self.AddLabel(
            warn,
            "仅修改上位机显示范围，不会修改 BMS 内部参数。\n"
            "更换电池包时，请同步确认 BMS 固件中的通道配置。",
            12, 10, 804, 50, bold=True, color=COLOR_AMBER,
            height_px=-13, word_wrap=True, align="center")

        self.AddLabel(modal, "电压通道数", 48, 154, 220, 24, bold=True,
                      color=COLOR_NAVY, height_px=-15)
        self.edtCfgCellCount = self.AddEdit(modal, "105", 290, 146, 180, 34)
        self.AddLabel(modal, "范围 1 ~ %d" % self.MAX_CELL_COUNT,
                      486, 154, 260, 22, color=COLOR_MUTED,
                      height_px=-12)

        self.AddLabel(modal, "温度通道数", 48, 210, 220, 24, bold=True,
                      color=COLOR_NAVY, height_px=-15)
        self.edtCfgTempCount = self.AddEdit(modal, "35", 290, 202, 180, 34)
        self.AddLabel(modal, "范围 1 ~ %d" % self.MAX_TEMP_COUNT,
                      486, 210, 260, 22, color=COLOR_MUTED,
                      height_px=-12)

        self.lblChannelConfigError = self.AddLabel(
            modal, "", 48, 250, 780, 20, bold=True,
            color=COLOR_RED, height_px=-12, align="center")

        self.btnCfgCancel, _ = self.AddFlatButton(
            modal, "取消", 458, 282, 140, 38,
            COLOR_SOFT, COLOR_NAVY, self.OnCancelChannelConfigClick)
        self.btnCfgConfirm, _ = self.AddFlatButton(
            modal, "确认应用", 282, 282, 160, 38,
            COLOR_BLUE, COLOR_WHITE, self.OnConfirmChannelConfigClick)

        self.pnlChannelModal.Visible = False

    def LoadChannelConfig(self):
        try:
            cell_count = int(self.GetConfiguration(
                "cell_volt_count", str(self.DEFAULT_CELL_COUNT)))
        except Exception:
            cell_count = self.DEFAULT_CELL_COUNT
        try:
            temp_count = int(self.GetConfiguration(
                "cell_temp_count", str(self.DEFAULT_TEMP_COUNT)))
        except Exception:
            temp_count = self.DEFAULT_TEMP_COUNT

        self.FCellVoltCount = max(1, min(self.MAX_CELL_COUNT, cell_count))
        self.FCellTempCount = max(1, min(self.MAX_TEMP_COUNT, temp_count))
        self.grdVolt.RowCount = self.FCellVoltCount + 1
        self.grdTemp.RowCount = self.FCellTempCount + 1
        self.FCellVoltDirty = True
        self.FCellTempDirty = True
        self.UpdateChannelConfigLabels()

    def UpdateChannelConfigLabels(self):
        self.lblChannelConfig.Caption = "显示通道：%d / %d" % (
            self.FCellVoltCount, self.FCellTempCount)

    def OnOpenChannelConfigClick(self, sender):
        self.edtCfgCellCount.Text = str(self.FCellVoltCount)
        self.edtCfgTempCount.Text = str(self.FCellTempCount)
        self.lblChannelConfigError.Caption = ""
        self.pnlChannelModal.Visible = True
        self.pnlChannelModal.BringToFront()

    def OnCancelChannelConfigClick(self, sender):
        self.pnlChannelModal.Visible = False

    def OnConfirmChannelConfigClick(self, sender):
        try:
            cell_count = int(self.edtCfgCellCount.Text.strip())
            temp_count = int(self.edtCfgTempCount.Text.strip())
        except Exception:
            self.lblChannelConfigError.Caption = "请输入有效的整数通道数量"
            return

        if cell_count < 1 or cell_count > self.MAX_CELL_COUNT:
            self.lblChannelConfigError.Caption = \
                "电压通道数必须在 1 ~ %d 之间" % self.MAX_CELL_COUNT
            return
        if temp_count < 1 or temp_count > self.MAX_TEMP_COUNT:
            self.lblChannelConfigError.Caption = \
                "温度通道数必须在 1 ~ %d 之间" % self.MAX_TEMP_COUNT
            return

        self.FCellVoltCount = cell_count
        self.FCellTempCount = temp_count
        self.grdVolt.RowCount = self.FCellVoltCount + 1
        self.grdTemp.RowCount = self.FCellTempCount + 1
        self.FCellVoltDirty = True
        self.FCellTempDirty = True
        self.UpdateChannelConfigLabels()

        try:
            self.SetConfiguration("cell_volt_count", str(cell_count))
            self.SetConfiguration("cell_temp_count", str(temp_count))
            self.SaveConfigurations()
        except Exception:
            pass

        now = time.time()
        self.RefreshVoltageGrid(now)
        self.RefreshTempGrid(now)
        self.RefreshSummaryPanel(now)
        self.pnlChannelModal.Visible = False
        self.log_ok("显示通道配置已更新：电压 %d / 温度 %d（仅上位机）" % (
            self.FCellVoltCount, self.FCellTempCount))

    # ------------------------------------------------------------------
    # Generic bus/XCP actions
    # ------------------------------------------------------------------

    def OnStartBusClick(self, sender):
        if app.is_connected():
            self.log_hint("总线采集已经运行")
            self.RefreshBusState()
            return
        if 0 == app.connect():
            self.log_ok("总线采集已启动")
        else:
            self.log_error("启动总线采集失败，请检查 TSMaster 硬件通道")
        self.RefreshBusState()

    def OnStopBusClick(self, sender):
        if self.FXcpConnected:
            self.XcpDisconnect(silent=True)
        if app.is_connected():
            app.disconnect()
        self.log_hint("总线采集已停止")
        self.RefreshBusState()

    def OnBusStarted(self):
        self.RefreshBusState()

    def OnBusStopped(self):
        self.FXcpConnected = False
        self.FXcpPending = None
        self.FXcpActive = None
        self.FXcpQueue = []
        self.FXcpStatusText = "XCP 已断开（总线停止）"
        self.UdsResetTransport("总线停止")
        self.FUdsSessionText = "当前会话：未知"
        self.FUdsSecurityText = "安全访问：未解锁"
        self.FUdsSecurityUnlocked = False
        if self.FBootUpgradeActive:
            if 0 <= self.FBootStep < len(self.FBootStepStates):
                self.FBootStepStates[self.FBootStep] = ("已停止", "总线采集停止")
            self.FBootUpgradeActive = False
            self.FBootStatusText = "升级已停止（总线停止）"
            self.FBootStatusColor = COLOR_RED
            self.FBootDirty = True
        self.FDirtyMain = True
        self.FXcpDirty = True
        self.RefreshBusState()

    def RefreshBusState(self):
        if app.is_connected():
            self.lblBusState.Caption = "总线：采集中"
            self.lblBusState.Font.Color = COLOR_GREEN
        else:
            self.lblBusState.Caption = "总线：未启动"
            self.lblBusState.Font.Color = COLOR_RED

    def OnClosePanelClick(self, sender):
        self.FTimer.Enabled = False
        self.Close()

    def OnOpenNativeCalibrationClick(self, sender):
        try:
            app.ui_create_form("TfrmCalibration", True)
            app.ui_show_form("标定")
            self.log_hint("已打开 TSMaster 原生 XCP 标定窗口")
        except Exception as ex:
            self.log_error("打开原生标定窗口失败: %s" % ex)

    # ------------------------------------------------------------------
    # CAN parsing
    # ------------------------------------------------------------------

    def HandleRawCANEvent(self, ACAN):
        try:
            can_id = int(ACAN.id)
        except Exception:
            return

        data = list(ACAN.data)
        if len(data) < 8:
            data.extend([0] * (8 - len(data)))

        is_std = bool(getattr(ACAN, "is_std", False))
        if is_std and can_id == self.XCP_RES_ID:
            self.HandleXcpResponse(data)
            return
        if is_std and can_id == self.UDS_RES_ID:
            self.HandleUdsCanFrame(data)
            return

        now = time.time()
        self.FRxCount += 1
        self.FLastRxTime = now

        if can_id == self.INFO_ID and len(data) >= 8:
            self.ParseInfo(data, now)
        elif can_id == self.MAXV_ID and len(data) >= 8:
            self.ParseMaxV(data, now)
        elif can_id == self.MAXT_ID and len(data) >= 8:
            self.ParseMaxT(data, now)
        elif can_id == self.RELAY_ID and len(data) >= 8:
            self.ParseRelay(data, now)
        elif can_id == self.POWER_ID and len(data) >= 8:
            self.ParsePower(data, now)
        elif can_id == self.ALARM_ID and len(data) >= 8:
            self.ParseAlarm(data, now)
        elif can_id >= self.CELLV_BASE_ID and can_id < self.CELLT_BASE_ID:
            self.ParseCellVoltageFrame(can_id, data, now)
        elif can_id >= self.CELLT_BASE_ID:
            self.ParseCellTempFrame(can_id, data, now)

        self.FDirtyMain = True

    def MarkMessage(self, key, now):
        self.FMessageTimes[key] = now
        self.FMessageCounts[key] = self.FMessageCounts.get(key, 0) + 1

    def ExtractMotorola(self, data, start_bit, length):
        value = 0
        pos = start_bit
        for _ in range(length):
            byte_idx = pos // 8
            bit_idx = pos % 8
            if byte_idx >= len(data):
                return 0
            value = (value << 1) | ((data[byte_idx] >> bit_idx) & 1)
            if bit_idx == 0:
                pos = (byte_idx + 1) * 8 + 7
            else:
                pos -= 1
        return value

    def ParseInfo(self, data, now):
        self.MarkMessage("info", now)
        self.FInfo["packVoltage"] = self.ExtractMotorola(data, 7, 16) * 0.1
        self.FInfo["packCurrent"] = self.ExtractMotorola(data, 23, 16) * 0.1 - 1000.0
        self.FInfo["soc"] = self.ExtractMotorola(data, 39, 8)
        self.FInfo["batState"] = self.ExtractMotorola(data, 55, 4)
        self.FInfo["alarmLevel"] = self.ExtractMotorola(data, 51, 4)

    def ParseMaxV(self, data, now):
        self.MarkMessage("maxv", now)
        self.FMaxV["maxVolt"] = self.ExtractMotorola(data, 7, 16)
        self.FMaxV["minVolt"] = self.ExtractMotorola(data, 23, 16)
        self.FMaxV["maxNo"] = self.ExtractMotorola(data, 39, 8)
        self.FMaxV["minNo"] = self.ExtractMotorola(data, 47, 8)

    def ParseMaxT(self, data, now):
        self.MarkMessage("maxt", now)
        self.FMaxT["maxTemp"] = self.ExtractMotorola(data, 7, 8) - 40
        self.FMaxT["minTemp"] = self.ExtractMotorola(data, 15, 8) - 40
        self.FMaxT["maxNo"] = self.ExtractMotorola(data, 23, 8)
        self.FMaxT["minNo"] = self.ExtractMotorola(data, 31, 8)
        self.FMaxT["cooling"] = self.ExtractMotorola(data, 39, 8)

    def ParseRelay(self, data, now):
        self.MarkMessage("relay", now)
        self.FRelay["pos"] = self.ExtractMotorola(data, 7, 2)
        self.FRelay["neg"] = self.ExtractMotorola(data, 5, 2)
        self.FRelay["pre"] = self.ExtractMotorola(data, 3, 2)
        self.FRelay["chrState"] = self.ExtractMotorola(data, 23, 4)
        self.FRelay["chrComm"] = self.ExtractMotorola(data, 19, 1)
        self.FRelay["reqVolt"] = self.ExtractMotorola(data, 39, 16) * 0.1
        self.FRelay["reqCurr"] = self.ExtractMotorola(data, 55, 16) * 0.1

    def ParsePower(self, data, now):
        self.MarkMessage("power", now)
        self.FPower["maxChrCurrent"] = self.ExtractMotorola(data, 7, 16)
        self.FPower["maxDisCurrent"] = self.ExtractMotorola(data, 23, 16)
        self.FPower["maxChrPower"] = self.ExtractMotorola(data, 39, 16) * 0.1
        self.FPower["maxDisPower"] = self.ExtractMotorola(data, 55, 16) * 0.1

    def ParseAlarm(self, data, now):
        self.MarkMessage("alarm", now)
        for name, start_bit, length, desc in self.ALARM_DEFS:
            self.FAlarms[name] = self.ExtractMotorola(data, start_bit, length)
        self.FAlarmDirty = True

    def ParseCellVoltageFrame(self, can_id, data, now):
        delta = can_id - self.CELLV_BASE_ID
        if delta < 0 or (delta % 0x10000) != 0:
            return
        frame_idx = delta // 0x10000
        if frame_idx < 0 or frame_idx >= self.MAX_CELL_FRAME_COUNT:
            return
        for lane in range(4):
            cell_idx = frame_idx * 4 + lane
            if cell_idx >= self.MAX_CELL_COUNT:
                break
            raw = (data[lane * 2] << 8) | data[lane * 2 + 1]
            if raw == 0xFFFF:
                continue
            self.FCellVoltages[cell_idx] = raw
            self.FCellVoltTimes[cell_idx] = now
            if not self.FCellVoltSeen[cell_idx]:
                self.FCellVoltSeen[cell_idx] = True
        self.FCellVoltLast = now
        self.FCellVoltDirty = True

    def ParseCellTempFrame(self, can_id, data, now):
        delta = can_id - self.CELLT_BASE_ID
        if delta < 0 or (delta % 0x10000) != 0:
            return
        frame_idx = delta // 0x10000
        if frame_idx < 0 or frame_idx >= self.MAX_TEMP_FRAME_COUNT:
            return
        for lane in range(8):
            temp_idx = frame_idx * 8 + lane
            if temp_idx >= self.MAX_TEMP_COUNT:
                break
            raw = data[lane]
            if raw == 0xFF:
                continue
            self.FCellTemps[temp_idx] = raw - 40
            self.FCellTempTimes[temp_idx] = now
            if not self.FCellTempSeen[temp_idx]:
                self.FCellTempSeen[temp_idx] = True
        self.FCellTempLast = now
        self.FCellTempDirty = True

    # ------------------------------------------------------------------
    # UI refresh
    # ------------------------------------------------------------------

    def FormatValue(self, value, fmt, unit=""):
        if value is None:
            return "--"
        return (fmt % value) + ((" " + unit) if unit else "")

    def FormatAge(self, timestamp, empty_text="待接收"):
        if timestamp <= 0.0:
            return empty_text
        age = max(0.0, time.time() - timestamp)
        if age < 1.0:
            return "%d ms" % int(age * 1000.0)
        return "%.1f s" % age

    def OnUiTimer(self, sender):
        now = time.time()
        self.CheckUdsTimeout(now)
        self.CheckXcpTimeout(now)
        self.ProcessXcpQueue(now)
        self.RefreshAllUi(False)

    def RefreshAllUi(self, force=False):
        now = time.time()
        if force or self.FDirtyMain or (now - self.FLastMainRefresh) >= 0.25:
            self.RefreshMainUi(now)
            self.FDirtyMain = False
            self.FLastMainRefresh = now

        has_sample_data = (self.FCellVoltLast > 0.0) or (self.FCellTempLast > 0.0)
        if (force or self.FCellVoltDirty or self.FCellTempDirty or self.FAlarmDirty or has_sample_data) \
                and (now - self.FLastGridRefresh) >= 0.5:
            if force or self.FCellVoltDirty or self.FCellVoltLast > 0.0:
                self.RefreshVoltageGrid(now)
                self.FCellVoltDirty = False
            if force or self.FCellTempDirty or self.FCellTempLast > 0.0:
                self.RefreshTempGrid(now)
                self.FCellTempDirty = False
            if force or self.FAlarmDirty:
                self.RefreshAlarmGrid()
                self.FAlarmDirty = False
            self.FLastGridRefresh = now

        if force or self.FXcpDirty:
            self.RefreshXcpUi()
            self.FXcpDirty = False

        if force or self.FUdsDirty:
            self.RefreshUdsUi()
            self.FUdsDirty = False

        if force or self.FBootDirty:
            self.RefreshBootUi()
            self.FBootDirty = False

    def RefreshMainUi(self, now):
        self.FCards["lblPackVolt"].Caption = self.FormatValue(
            self.FInfo["packVoltage"], "%.1f")
        self.FCards["lblPackCurrent"].Caption = self.FormatValue(
            self.FInfo["packCurrent"], "%.1f")
        self.FCards["lblSoc"].Caption = self.FormatValue(
            self.FInfo["soc"], "%.0f")
        self.FCards["lblMaxTemp"].Caption = self.FormatValue(
            self.FMaxT["maxTemp"], "%.0f")

        self.RefreshSideStatus()
        self.RefreshIndicators()
        self.RefreshPowerPanel()
        self.RefreshSummaryPanel(now)
        self.RefreshCommunicationPanel(now)
        self.RefreshFaultLevel()

    def RefreshSideStatus(self):
        labels = self.FSideLabels
        state_map = {
            1: "Sleep",
            2: "Power Up",
            3: "Standby",
            4: "Pre-charge",
            5: "Run",
            6: "Shutdown",
            7: "Error",
        }
        bat_state = self.FInfo["batState"]
        if bat_state is None:
            labels["batState"].Caption = "--"
        else:
            labels["batState"].Caption = state_map.get(
                bat_state, "Unknown (%d)" % bat_state)

        labels["chrState"].Caption = "--" if self.FRelay["chrState"] is None \
            else str(self.FRelay["chrState"])

    def RefreshIndicators(self):
        relay_map = [
            ("pos", "pos"),
            ("neg", "neg"),
            ("pre", "pre"),
        ]
        for key, field in relay_map:
            value = self.FRelay[field]
            if value is None:
                self.SetIndicator(key, COLOR_OFF, "待接收", COLOR_MUTED)
            elif value == 1:
                self.SetIndicator(key, COLOR_GREEN, "闭合", COLOR_GREEN)
            elif value == 0:
                self.SetIndicator(key, COLOR_OFF, "断开", COLOR_MUTED)
            else:
                self.SetIndicator(key, COLOR_RED, "异常", COLOR_RED)

        cooling = self.FMaxT["cooling"]
        if cooling is None:
            self.SetIndicator("cooling", COLOR_OFF, "待接收", COLOR_MUTED)
        elif cooling != 0:
            self.SetIndicator("cooling", COLOR_GREEN, "开启", COLOR_GREEN)
        else:
            self.SetIndicator("cooling", COLOR_OFF, "关闭", COLOR_MUTED)

        comm = self.FRelay["chrComm"]
        if comm is None:
            self.SetIndicator("chrComm", COLOR_OFF, "待接收", COLOR_MUTED)
        elif comm != 0:
            self.SetIndicator("chrComm", COLOR_GREEN, "在线", COLOR_GREEN)
        else:
            self.SetIndicator("chrComm", COLOR_OFF, "离线", COLOR_MUTED)

    def RefreshPowerPanel(self):
        def fmt(value, pattern, unit):
            if value is None:
                return "-- " + unit
            return (pattern % value) + " " + unit

        self.FPowerVals["chgCurrent"].Caption = fmt(
            self.FPower["maxChrCurrent"], "%.0f", "A")
        self.FPowerVals["chgPower"].Caption = fmt(
            self.FPower["maxChrPower"], "%.1f", "kW")
        self.FPowerVals["disCurrent"].Caption = fmt(
            self.FPower["maxDisCurrent"], "%.0f", "A")
        self.FPowerVals["disPower"].Caption = fmt(
            self.FPower["maxDisPower"], "%.1f", "kW")
        self.FPowerVals["reqVolt"].Caption = fmt(
            self.FRelay["reqVolt"], "%.1f", "V")
        self.FPowerVals["reqCurr"].Caption = fmt(
            self.FRelay["reqCurr"], "%.1f", "A")

    def RefreshSummaryPanel(self, now):
        max_v = self.FMaxV["maxVolt"]
        min_v = self.FMaxV["minVolt"]
        max_t = self.FMaxT["maxTemp"]
        min_t = self.FMaxT["minTemp"]
        labels = self.FMiniLabels

        if max_v is None:
            labels["maxCell"].Caption = "--"
        elif self.FMaxV["maxNo"] is None:
            labels["maxCell"].Caption = "%d mV" % max_v
        else:
            labels["maxCell"].Caption = "%d mV（电芯 %03d）" % (
                max_v, self.FMaxV["maxNo"])

        if min_v is None:
            labels["minCell"].Caption = "--"
        elif self.FMaxV["minNo"] is None:
            labels["minCell"].Caption = "%d mV" % min_v
        else:
            labels["minCell"].Caption = "%d mV（电芯 %03d）" % (
                min_v, self.FMaxV["minNo"])
        labels["cellDelta"].Caption = "--" if max_v is None or min_v is None else \
            "%d mV" % (max_v - min_v)
        if max_t is None:
            labels["maxTemp"].Caption = "--"
        elif self.FMaxT["maxNo"] is None:
            labels["maxTemp"].Caption = "%d °C" % max_t
        else:
            labels["maxTemp"].Caption = "%d °C（温度点 %02d）" % (
                max_t, self.FMaxT["maxNo"])
        if min_t is None:
            labels["minTemp"].Caption = "--"
        elif self.FMaxT["minNo"] is None:
            labels["minTemp"].Caption = "%d °C" % min_t
        else:
            labels["minTemp"].Caption = "%d °C（温度点 %02d）" % (
                min_t, self.FMaxT["minNo"])
        labels["tempDelta"].Caption = "--" if max_t is None or min_t is None else \
            "%d °C" % (max_t - min_t)

        pack_volt = self.FInfo["packVoltage"]
        pack_curr = self.FInfo["packCurrent"]
        labels["packPowerMini"].Caption = \
            "--" if pack_volt is None or pack_curr is None else \
            "%.2f kW" % (pack_volt * pack_curr / 1000.0)
        volt_seen = sum(1 for seen in self.FCellVoltSeen[:self.FCellVoltCount] if seen)
        temp_seen = sum(1 for seen in self.FCellTempSeen[:self.FCellTempCount] if seen)
        labels["voltChannelMini"].Caption = "%d / %d" % (
            volt_seen, self.FCellVoltCount)
        labels["tempChannelMini"].Caption = "%d / %d" % (
            temp_seen, self.FCellTempCount)

        online_count = 0
        for key in ("info", "maxv", "maxt", "relay", "power", "alarm"):
            ts = self.FMessageTimes.get(key, 0.0)
            if ts > 0.0 and now - ts <= 1.5:
                online_count += 1
        labels["msgHealthMini"].Caption = "%d / 6" % online_count
        labels["rxTotalMini"].Caption = "%d 帧" % self.FRxCount
        labels["lastRxMini"].Caption = self.FormatAge(self.FLastRxTime, "--")

    def RefreshCommunicationPanel(self, now):
        self.lblBottomXcp.Caption = "XCP: 已连接" if self.FXcpConnected \
            else "XCP: 未连接"
        self.lblBottomXcp.Font.Color = COLOR_GREEN if self.FXcpConnected \
            else COLOR_MUTED
        self.lblBottomUds.Caption = self.FUdsStatusText \
            if self.FUdsStatusText.startswith("UDS") \
            else "UDS: " + self.FUdsStatusText
        if "失败" in self.FUdsStatusText or "超时" in self.FUdsStatusText \
                or "错误" in self.FUdsStatusText:
            self.lblBottomUds.Font.Color = COLOR_RED
        elif "在线" in self.FUdsStatusText or "正常" in self.FUdsStatusText:
            self.lblBottomUds.Font.Color = COLOR_GREEN
        else:
            self.lblBottomUds.Font.Color = COLOR_MUTED
        if self.FBootUpgradeActive:
            boot_text = "升级中 %d%%" % self.FBootProgress
        elif self.FBootStatusColor == COLOR_GREEN:
            boot_text = "已完成"
        elif self.FBootStatusColor == COLOR_RED:
            boot_text = "异常"
        elif self.FBootStatusColor == COLOR_BLUE:
            boot_text = "待升级"
        else:
            boot_text = "未开始"
        self.lblBottomBoot.Caption = "Boot: " + boot_text
        self.lblBottomBoot.Font.Color = self.FBootStatusColor

    def RefreshFaultLevel(self):
        level = self.FInfo["alarmLevel"]
        if level is None:
            values = [value for value in self.FAlarms.values()
                      if value is not None]
            if values:
                level = max(values)

        if level is None:
            self.FFaultLevelPanel.Color = COLOR_SOFT
            self.lblMainFaultLevel.Caption = "--"
            self.lblMainFaultLevel.Font.Color = COLOR_MUTED
            self.lblMainFaultDesc.Caption = "等待 BMS 数据"
            self.lblMainFaultDesc.Font.Color = COLOR_MUTED
        elif level == 0:
            self.FFaultLevelPanel.Color = COLOR_GREEN_BG
            self.lblMainFaultLevel.Caption = "L0"
            self.lblMainFaultLevel.Font.Color = COLOR_GREEN
            self.lblMainFaultDesc.Caption = "无故障\n正常运行"
            self.lblMainFaultDesc.Font.Color = COLOR_GREEN
        elif level == 1:
            self.FFaultLevelPanel.Color = COLOR_AMBER_BG
            self.lblMainFaultLevel.Caption = "L1"
            self.lblMainFaultLevel.Font.Color = COLOR_AMBER
            self.lblMainFaultDesc.Caption = "一级告警\n仅提示，不限制功率"
            self.lblMainFaultDesc.Font.Color = COLOR_AMBER
        elif level == 2:
            self.FFaultLevelPanel.Color = COLOR_AMBER_BG
            self.lblMainFaultLevel.Caption = "L2"
            self.lblMainFaultLevel.Font.Color = COLOR_AMBER
            self.lblMainFaultDesc.Caption = "二级告警\n整车降功率"
            self.lblMainFaultDesc.Font.Color = COLOR_AMBER
        else:
            self.FFaultLevelPanel.Color = COLOR_RED_BG
            self.lblMainFaultLevel.Caption = "L3"
            self.lblMainFaultLevel.Font.Color = COLOR_RED
            self.lblMainFaultDesc.Caption = "三级告警\n严重故障，请求下高压"
            self.lblMainFaultDesc.Font.Color = COLOR_RED

    def RefreshVoltageGrid(self, now):
        for idx in range(self.FCellVoltCount):
            value = self.FCellVoltages[idx]
            ts = self.FCellVoltTimes[idx]
            row = idx + 1
            self.grdVolt.SetCell(0, row, "Cell %03d" % (idx + 1))
            if value is None:
                self.grdVolt.SetCell(1, row, "--")
                self.grdVolt.SetCell(2, row, "待接收")
                self.grdVolt.SetCell(3, row, "--")
                continue

            self.grdVolt.SetCell(1, row, str(value))
            self.grdVolt.SetCell(2, row, "在线" if now - ts <= 1.5 else "超时")
            self.grdVolt.SetCell(3, row, self.FormatAge(ts))

        max_value = self.FMaxV["maxVolt"]
        min_value = self.FMaxV["minVolt"]
        max_no = self.FMaxV["maxNo"]
        min_no = self.FMaxV["minNo"]
        if max_value is None or min_value is None:
            self.lblVoltMax.Caption = "最高单体（序号）：--"
            self.lblVoltMin.Caption = "最低单体（序号）：--"
            self.lblVoltDelta.Caption = "压差：--"
        else:
            max_text = "%d mV" % max_value
            min_text = "%d mV" % min_value
            if max_no is not None:
                max_text += "（电芯 %03d）" % max_no
            if min_no is not None:
                min_text += "（电芯 %03d）" % min_no
            self.lblVoltMax.Caption = "最高单体（序号）：" + max_text
            self.lblVoltMin.Caption = "最低单体（序号）：" + min_text
            self.lblVoltDelta.Caption = "压差：%d mV" % (max_value - min_value)
        volt_seen = sum(1 for seen in self.FCellVoltSeen[:self.FCellVoltCount] if seen)
        self.lblVoltUpdate.Caption = "已接收 %d / %d 点   |   刷新：%s" % (
            volt_seen, self.FCellVoltCount, self.FormatAge(self.FCellVoltLast))

    def RefreshTempGrid(self, now):
        for idx in range(self.FCellTempCount):
            value = self.FCellTemps[idx]
            ts = self.FCellTempTimes[idx]
            row = idx + 1
            self.grdTemp.SetCell(0, row, "Temp %02d" % (idx + 1))
            if value is None:
                self.grdTemp.SetCell(1, row, "--")
                self.grdTemp.SetCell(2, row, "待接收")
                self.grdTemp.SetCell(3, row, "--")
                continue

            self.grdTemp.SetCell(1, row, str(value))
            self.grdTemp.SetCell(2, row, "在线" if now - ts <= 1.5 else "超时")
            self.grdTemp.SetCell(3, row, self.FormatAge(ts))

        max_value = self.FMaxT["maxTemp"]
        min_value = self.FMaxT["minTemp"]
        max_no = self.FMaxT["maxNo"]
        min_no = self.FMaxT["minNo"]
        if max_value is None or min_value is None:
            self.lblTempMax.Caption = "最高温度（序号）：--"
            self.lblTempMin.Caption = "最低温度（序号）：--"
            self.lblTempDelta.Caption = "温差：--"
        else:
            max_text = "%d °C" % max_value
            min_text = "%d °C" % min_value
            if max_no is not None:
                max_text += "（温度点 %02d）" % max_no
            if min_no is not None:
                min_text += "（温度点 %02d）" % min_no
            self.lblTempMax.Caption = "最高温度（序号）：" + max_text
            self.lblTempMin.Caption = "最低温度（序号）：" + min_text
            self.lblTempDelta.Caption = "温差：%d °C" % (max_value - min_value)
        temp_seen = sum(1 for seen in self.FCellTempSeen[:self.FCellTempCount] if seen)
        self.lblTempUpdate.Caption = "已接收 %d / %d 点   |   刷新：%s" % (
            temp_seen, self.FCellTempCount, self.FormatAge(self.FCellTempLast))

    def RefreshAlarmGrid(self):
        active_count = 0
        received_count = 0
        for idx, (name, start_bit, length, desc) in enumerate(self.ALARM_DEFS):
            row = idx + 1
            value = self.FAlarms.get(name)
            self.grdAlarm.SetCell(0, row, str(idx + 1))
            self.grdAlarm.SetCell(1, row, name)
            if value is None:
                self.grdAlarm.SetCell(2, row, "待接收")
            elif value == 0:
                received_count += 1
                self.grdAlarm.SetCell(2, row, "正常")
            else:
                received_count += 1
                active_count += 1
                self.grdAlarm.SetCell(2, row, "L%d" % value if length == 2 else "触发")
            self.grdAlarm.SetCell(3, row, desc)
        if received_count == 0:
            self.lblAlarmSummary.Caption = "BMS_HCU_ALARM：待接收"
        else:
            self.lblAlarmSummary.Caption = "BMS_HCU_ALARM：%d 项处于告警/触发状态" % active_count

    # ------------------------------------------------------------------
    # Minimal XCP master for the local BSW/XCP demo RAM map
    # ------------------------------------------------------------------

    def OnXcpConnectClick(self, sender):
        if not app.is_connected():
            self.log_error("请先启动总线采集，再连接 XCP")
            return
        self.FXcpQueue = []
        self.FXcpActive = None
        self.FXcpPending = None
        self.FXcpQueue.append({"kind": "connect"})
        self.FXcpStatusText = "正在连接 XCP..."
        self.FXcpDirty = True
        self.ProcessXcpQueue(time.time())

    def OnXcpDisconnectClick(self, sender):
        self.XcpDisconnect(silent=False)

    def XcpDisconnect(self, silent=False):
        if app.is_connected() and self.FXcpConnected:
            try:
                self.XcpSendFrame([0xFE])
            except Exception:
                pass
        self.FXcpConnected = False
        self.FXcpPending = None
        self.FXcpActive = None
        self.FXcpQueue = []
        self.FXcpStatusText = "XCP 未连接"
        self.FXcpDirty = True
        if not silent:
            self.log_hint("XCP 已断开")

    def OnXcpRefreshClick(self, sender):
        if not self.FXcpConnected:
            self.log_error("XCP 尚未连接")
            return
        self.FXcpQueue = []
        self.QueueMeasurementReads()
        self.FXcpStatusText = "正在读取内部量..."
        self.FXcpDirty = True

    def OnXcpReadCalibrationClick(self, sender):
        if not self.FXcpConnected:
            self.log_error("XCP 尚未连接")
            return
        self.FXcpQueue = []
        self.QueueCalibrationReads()
        self.FXcpStatusText = "正在读取标定量..."
        self.FXcpDirty = True

    def OnXcpWriteCalibrationClick(self, sender):
        if not self.FXcpConnected:
            self.log_error("XCP 尚未连接")
            return

        write_ops = []
        for name, addr, size, unit, low, high in self.XCP_CAL_DEFS:
            text = self.FXcpCalEdits[name].Text.strip()
            try:
                value = int(float(text))
            except Exception:
                self.log_error("%s 输入无效：%s" % (name, text))
                return
            if value < low or value > high:
                self.log_error("%s 超出范围 %d..%d" % (name, low, high))
                return
            write_ops.append({
                "kind": "set_mta",
                "target": "cal_write",
                "name": name,
                "address": addr,
                "size": size,
                "value": value,
            })

        self.chkXcpAuto.Checked = False
        self.chkXcpAuto.State = "cbUnchecked"
        self.FXcpQueue = write_ops
        self.FXcpReadCalAfterWrite = True
        self.FXcpStatusText = "正在写入标定量..."
        self.FXcpDirty = True

    def QueueMeasurementReads(self):
        for name, addr, size, unit in self.XCP_MEASURE_DEFS:
            self.FXcpQueue.append({
                "kind": "short_upload",
                "target": "meas",
                "name": name,
                "address": addr,
                "size": size,
            })

    def QueueCalibrationReads(self):
        for name, addr, size, unit, low, high in self.XCP_CAL_DEFS:
            self.FXcpQueue.append({
                "kind": "short_upload",
                "target": "cal",
                "name": name,
                "address": addr,
                "size": size,
            })

    def ProcessXcpQueue(self, now):
        if not app.is_connected():
            return
        if self.FXcpPending is not None:
            return

        if self.FXcpActive is not None:
            self.SendActiveXcpFrame(now)
            return

        if not self.FXcpQueue:
            if not self.FXcpConnected:
                return
            if self.FXcpReadCalAfterWrite:
                self.FXcpReadCalAfterWrite = False
                self.QueueCalibrationReads()
                self.FXcpStatusText = "标定写入完成，正在回读..."
                self.FXcpDirty = True
            elif self.chkXcpAuto.Checked and self.FXcpConnected:
                self.QueueMeasurementReads()
            else:
                return

        op = self.FXcpQueue.pop(0)
        self.FXcpActive = op
        self.SendActiveXcpFrame(now)

    def SendActiveXcpFrame(self, now):
        op = self.FXcpActive
        if op is None:
            return

        kind = op["kind"]
        if kind == "connect":
            frame_data = [0xFF, 0x00]
        elif kind == "short_upload":
            addr = op["address"]
            frame_data = [0xF4, op["size"], 0, 0,
                          addr & 0xFF, (addr >> 8) & 0xFF,
                          (addr >> 16) & 0xFF, (addr >> 24) & 0xFF]
        elif kind == "set_mta":
            addr = op["address"]
            frame_data = [0xF6, 0, 0, 0,
                          addr & 0xFF, (addr >> 8) & 0xFF,
                          (addr >> 16) & 0xFF, (addr >> 24) & 0xFF]
        elif kind == "download":
            payload = self.EncodeLe(op["value"], op["size"])
            frame_data = [0xF0, op["size"]] + payload
        else:
            self.FXcpActive = None
            return

        try:
            self.XcpSendFrame(frame_data)
            self.FXcpPending = {
                "kind": kind,
                "sent": now,
            }
        except Exception as ex:
            self.log_error("XCP 发送失败: %s" % ex)
            self.FXcpPending = None
            self.FXcpActive = None
            self.FXcpStatusText = "XCP 发送失败"
            self.FXcpDirty = True

    def XcpSendFrame(self, data):
        payload = list(data)
        if len(payload) < 8:
            payload.extend([0] * (8 - len(payload)))
        payload = payload[:8]
        can = RawCAN(self.XCP_CRO_ID, 8)
        can.is_data = True
        can.is_std = True
        can.is_edl = False
        can.idx_chn = 0
        can.data = payload
        result = com.transmit_can_async(can)
        if result != 0:
            raise RuntimeError("CAN transmit returned %d" % result)

    def CheckXcpTimeout(self, now):
        if self.FXcpPending is None:
            return
        if now - self.FXcpPending["sent"] > 1.0:
            self.FXcpPending = None
            self.FXcpActive = None
            self.FXcpStatusText = "XCP 响应超时"
            self.FXcpDirty = True
            self.log_error("XCP 响应超时，已停止当前请求")

    def HandleXcpResponse(self, data):
        pid = data[0]
        if pid == 0xFE:
            code = data[1] if len(data) > 1 else 0
            op = self.FXcpActive
            self.FXcpPending = None
            self.FXcpActive = None
            if op is not None and op.get("target") == "cal_write":
                self.FXcpQueue = []
                self.FXcpReadCalAfterWrite = False
                self.FXcpStatusText = "XCP 标定写入失败"
            else:
                self.FXcpStatusText = "XCP 错误 0x%02X" % code
            self.FXcpDirty = True
            self.log_error("XCP 负响应 0x%02X" % code)
            return

        if pid != 0xFF:
            return

        op = self.FXcpActive
        if op is None:
            return

        kind = op["kind"]
        if kind == "connect":
            self.FXcpConnected = True
            self.FXcpPending = None
            self.FXcpActive = None
            self.FXcpStatusText = "XCP 已连接"
            self.FXcpDirty = True
            self.log_ok("XCP 已连接")
            return

        if kind == "short_upload":
            size = op["size"]
            raw = self.DecodeLe(data[1:1 + size], op["name"] == "PackCurrent_mA")
            if op["target"] == "meas":
                self.FXcpValues[op["name"]] = raw
            else:
                self.FXcpCalValues[op["name"]] = raw
                self.FXcpCalDirty = True
            self.FXcpPending = None
            self.FXcpActive = None
            self.FXcpStatusText = "XCP 通讯正常"
            self.FXcpDirty = True
            return

        if kind == "set_mta":
            op["kind"] = "download"
            self.FXcpPending = None
            self.FXcpActive = op
            return

        if kind == "download":
            name = op["name"]
            self.FXcpCalValues[name] = op["value"]
            self.FXcpCalDirty = True
            self.FXcpPending = None
            self.FXcpActive = None
            self.FXcpStatusText = "XCP 标定写入成功"
            self.FXcpDirty = True

    def DecodeLe(self, data, signed=False):
        value = 0
        for idx, byte_value in enumerate(data):
            value |= (int(byte_value) & 0xFF) << (8 * idx)
        if signed and data and (value & (1 << (8 * len(data) - 1))):
            value -= 1 << (8 * len(data))
        return value

    def EncodeLe(self, value, size):
        if value < 0:
            value += 1 << (8 * size)
        return [(value >> (8 * idx)) & 0xFF for idx in range(size)]

    def RefreshXcpUi(self):
        self.lblXcpState.Caption = self.FXcpStatusText
        self.lblXcpState.Font.Color = COLOR_GREEN if self.FXcpConnected else COLOR_MUTED
        self.lblBottomXcp.Caption = "XCP: 已连接" if self.FXcpConnected \
            else "XCP: 未连接"
        self.lblBottomXcp.Font.Color = COLOR_GREEN if self.FXcpConnected \
            else COLOR_MUTED
        for idx, (name, addr, size, unit) in enumerate(self.XCP_MEASURE_DEFS):
            row = idx + 1
            value = self.FXcpValues.get(name)
            self.grdXcpMeas.SetCell(0, row, name)
            self.grdXcpMeas.SetCell(1, row, "--" if value is None else str(value))
            self.grdXcpMeas.SetCell(2, row, unit)
        if self.FXcpCalDirty:
            for name, addr, size, unit, low, high in self.XCP_CAL_DEFS:
                value = self.FXcpCalValues.get(name)
                if value is not None:
                    self.FXcpCalEdits[name].Text = str(value)
            self.FXcpCalDirty = False

    # ------------------------------------------------------------------
    # UDS on ISO-TP client and diagnostic handlers
    # ------------------------------------------------------------------

    def SendStdCanFrame(self, can_id, data):
        payload = [int(value) & 0xFF for value in data]
        if len(payload) > 8:
            raise ValueError("CAN frame length exceeds 8 bytes")
        payload.extend([0] * (8 - len(payload)))
        can = RawCAN(can_id, 8)
        can.is_data = True
        can.is_std = True
        can.is_edl = False
        can.idx_chn = 0
        can.data = payload
        result = com.transmit_can_async(can)
        if result != 0:
            raise RuntimeError("CAN transmit returned %d" % result)

    def AddUdsTrace(self, direction, data, note):
        self.FUdsTraceSeq += 1
        self.FUdsTrace.append((
            self.FUdsTraceSeq,
            direction,
            bytes_to_hex(data),
            note,
        ))
        if len(self.FUdsTrace) > 40:
            self.FUdsTrace = self.FUdsTrace[-40:]
        self.FUdsDirty = True

    def UdsResetTransport(self, reason="UDS 空闲"):
        self.FUdsPending = None
        self.FUdsTxState = None
        self.FUdsTxPayload = []
        self.FUdsTxOffset = 0
        self.FUdsTxSeq = 1
        self.FUdsRxBuffer = []
        self.FUdsRxExpected = 0
        self.FUdsRxNextSeq = 1
        self.FUdsStatusText = reason
        self.FUdsDirty = True

    def UdsIsPositive(self, response, request_sid):
        return bool(response) and response[0] == ((request_sid + 0x40) & 0xFF)

    def UdsErrorText(self, response):
        if len(response) >= 3 and response[0] == 0x7F:
            sid = response[1]
            nrc = response[2]
            return "UDS 负响应：SID 0x%02X，NRC 0x%02X（%s）" % (
                sid, nrc, UDS_NRC_NAMES.get(nrc, "Unknown"))
        return "UDS 响应格式异常：%s" % bytes_to_hex(response)

    def UdsSetResult(self, text, status_text=None):
        self.FUdsLastResult = text
        if status_text is not None:
            self.FUdsStatusText = status_text
        self.FUdsDirty = True

    def FailUdsPending(self, message, invoke_error=True):
        pending = self.FUdsPending
        self.UdsResetTransport(message)
        self.AddUdsTrace("ERR", [], message)
        self.log_error(message)
        if invoke_error and pending is not None and pending.get("on_error"):
            pending["on_error"](message)

    def CheckUdsTimeout(self, now):
        pending = self.FUdsPending
        if pending is None:
            return
        if now - pending["last_activity"] > pending["timeout"]:
            self.FailUdsPending("UDS 响应超时（%s）" % pending.get("note", "请求"))

    def SendUdsRequest(self, payload, callback, note="", timeout=None,
                       on_error=None):
        if not app.is_connected():
            self.log_error("请先启动总线采集，再发送 UDS 请求")
            return False
        if self.FUdsPending is not None or self.FUdsTxState is not None:
            self.log_error("UDS 上一条请求尚未结束，请等待响应或超时")
            return False

        payload = [int(value) & 0xFF for value in payload]
        if not payload:
            self.log_error("UDS 请求不能为空")
            return False
        if len(payload) > 0xFFF:
            self.log_error("当前 ISO-TP 客户端仅支持 4095 字节以内的请求")
            return False

        now = time.time()
        timeout_sec = 2.0 if timeout is None else float(timeout)
        request_note = note or ("UDS 0x%02X" % payload[0])
        self.FUdsPending = {
            "payload": payload,
            "callback": callback,
            "on_error": on_error,
            "note": request_note,
            "request_sid": payload[0],
            "timeout": timeout_sec,
            "last_activity": now,
        }
        self.FUdsRxBuffer = []
        self.FUdsRxExpected = 0
        self.FUdsRxNextSeq = 1
        self.AddUdsTrace("TX", payload, request_note)
        self.FUdsStatusText = "等待 UDS 响应（%s）" % request_note
        self.FUdsDirty = True

        try:
            if len(payload) <= 7:
                frame = [(len(payload) & 0x0F)] + payload
                self.FUdsTxState = "wait_response"
                self.SendStdCanFrame(self.UDS_REQ_ID, frame)
            else:
                length = len(payload)
                frame = [0x10 | ((length >> 8) & 0x0F), length & 0xFF]
                frame.extend(payload[:6])
                self.FUdsTxPayload = payload
                self.FUdsTxOffset = 6
                self.FUdsTxSeq = 1
                self.FUdsTxState = "wait_fc"
                self.SendStdCanFrame(self.UDS_REQ_ID, frame)
            return True
        except Exception as ex:
            self.FailUdsPending("UDS 发送失败：%s" % ex)
            return False

    def SendUdsConsecutiveFrames(self, block_size, stmin_sec):
        sent_in_block = 0
        while self.FUdsTxOffset < len(self.FUdsTxPayload):
            if block_size > 0 and sent_in_block >= block_size:
                self.FUdsTxState = "wait_fc"
                self.FUdsPending["last_activity"] = time.time()
                self.FUdsStatusText = "等待 ISO-TP 下一帧流控"
                self.FUdsDirty = True
                return
            chunk = self.FUdsTxPayload[
                self.FUdsTxOffset:self.FUdsTxOffset + 7]
            frame = [0x20 | (self.FUdsTxSeq & 0x0F)] + chunk
            self.SendStdCanFrame(self.UDS_REQ_ID, frame)
            self.FUdsTxOffset += len(chunk)
            self.FUdsTxSeq = (self.FUdsTxSeq + 1) & 0x0F
            sent_in_block += 1
            if self.FUdsTxOffset < len(self.FUdsTxPayload) and stmin_sec > 0:
                time.sleep(stmin_sec)
        self.FUdsTxState = "wait_response"
        self.FUdsPending["last_activity"] = time.time()
        self.FUdsStatusText = "等待 UDS 响应"
        self.FUdsDirty = True

    def CompleteUdsResponse(self, response):
        pending = self.FUdsPending
        if pending is None:
            return
        response = [int(value) & 0xFF for value in response]

        if len(response) >= 3 and response[0] == 0x7F and response[2] == 0x78:
            pending["last_activity"] = time.time()
            self.FUdsTxState = None
            self.FUdsRxBuffer = []
            self.FUdsRxExpected = 0
            self.AddUdsTrace("RX", response, "ResponsePending (0x78)")
            self.FUdsStatusText = "ECU 响应挂起 0x78，继续等待"
            self.FUdsDirty = True
            return

        self.FUdsPending = None
        self.FUdsTxState = None
        self.FUdsTxPayload = []
        self.FUdsTxOffset = 0
        self.FUdsRxBuffer = []
        self.FUdsRxExpected = 0
        self.FUdsRxNextSeq = 1

        note = pending.get("note", "")
        if len(response) >= 3 and response[0] == 0x7F:
            note = "NRC 0x%02X %s" % (
                response[2], UDS_NRC_NAMES.get(response[2], "Unknown"))
        self.AddUdsTrace("RX", response, note)
        self.FUdsStatusText = "UDS 通信正常"
        self.FUdsDirty = True
        if pending.get("callback") is not None:
            pending["callback"](response)

    def HandleUdsCanFrame(self, data):
        if self.FUdsPending is None:
            return
        pci = data[0] & 0xF0

        if self.FUdsTxState == "wait_fc" and pci == 0x30:
            self.FUdsPending["last_activity"] = time.time()
            flow_status = data[0] & 0x0F
            if flow_status == 0:
                block_size = int(data[1])
                stmin_sec = stmin_to_seconds(data[2])
                self.FUdsTxState = "sending_cf"
                try:
                    self.SendUdsConsecutiveFrames(block_size, stmin_sec)
                except Exception as ex:
                    self.FailUdsPending("ISO-TP 连续帧发送失败：%s" % ex)
            elif flow_status == 1:
                self.FUdsStatusText = "ECU 请求继续等待流控"
                self.FUdsDirty = True
            else:
                self.FailUdsPending("ISO-TP 流控溢出或非法状态 0x%X" % flow_status)
            return

        if pci == 0x00:
            length = data[0] & 0x0F
            if length == 0 or length > 7:
                self.FailUdsPending("ISO-TP 单帧长度非法")
                return
            self.CompleteUdsResponse(data[1:1 + length])
            return

        if pci == 0x10:
            if self.FUdsTxState == "wait_fc":
                self.FailUdsPending("多帧请求未完成时收到异常响应")
                return
            length = ((data[0] & 0x0F) << 8) | data[1]
            if length <= 7:
                self.FailUdsPending("ISO-TP 首帧长度非法")
                return
            self.FUdsRxBuffer = data[2:8]
            self.FUdsRxExpected = length
            self.FUdsRxNextSeq = 1
            self.FUdsTxState = "rx_multi"
            self.FUdsPending["last_activity"] = time.time()
            try:
                self.SendStdCanFrame(self.UDS_REQ_ID, [0x30, 0x00, 0x00])
            except Exception as ex:
                self.FailUdsPending("ISO-TP 流控帧发送失败：%s" % ex)
                return
            self.FUdsStatusText = "接收 ISO-TP 多帧响应（%d 字节）" % length
            self.FUdsDirty = True
            return

        if pci == 0x20:
            if self.FUdsRxExpected <= 0:
                self.FailUdsPending("收到无效的 ISO-TP 连续帧")
                return
            sequence = data[0] & 0x0F
            if sequence != self.FUdsRxNextSeq:
                self.FailUdsPending(
                    "ISO-TP 序号错误：期望 %d，收到 %d" % (
                        self.FUdsRxNextSeq, sequence))
                return
            self.FUdsRxBuffer.extend(data[1:8])
            self.FUdsRxNextSeq = (self.FUdsRxNextSeq + 1) & 0x0F
            self.FUdsPending["last_activity"] = time.time()
            if len(self.FUdsRxBuffer) >= self.FUdsRxExpected:
                response = self.FUdsRxBuffer[:self.FUdsRxExpected]
                self.CompleteUdsResponse(response)
            else:
                self.FUdsDirty = True

    def RefreshUdsUi(self):
        if hasattr(self, "lblUdsState"):
            self.lblUdsState.Caption = self.FUdsStatusText
            if "失败" in self.FUdsStatusText or "超时" in self.FUdsStatusText:
                self.lblUdsState.Font.Color = COLOR_RED
            elif "等待" in self.FUdsStatusText:
                self.lblUdsState.Font.Color = COLOR_BLUE
            elif "正常" in self.FUdsStatusText or "在线" in self.FUdsStatusText:
                self.lblUdsState.Font.Color = COLOR_GREEN
            else:
                self.lblUdsState.Font.Color = COLOR_MUTED
        if hasattr(self, "lblUdsSession"):
            self.lblUdsSession.Caption = self.FUdsSessionText
        if hasattr(self, "lblUdsSecurity"):
            self.lblUdsSecurity.Caption = self.FUdsSecurityText
            self.lblUdsSecurity.Font.Color = COLOR_GREEN \
                if self.FUdsSecurityUnlocked else COLOR_TEXT
        if hasattr(self, "lblUdsResult"):
            self.lblUdsResult.Caption = self.FUdsLastResult

        if hasattr(self, "grdUdsDtc"):
            wanted_rows = max(6, min(10, len(self.FUdsDtcRows) + 1))
            if self.grdUdsDtc.RowCount != wanted_rows:
                self.grdUdsDtc.RowCount = wanted_rows
            for row in range(1, wanted_rows):
                item = self.FUdsDtcRows[row - 1] if row - 1 < len(self.FUdsDtcRows) else None
                self.grdUdsDtc.SetCell(0, row, "" if item is None else "0x%06X" % item[0])
                self.grdUdsDtc.SetCell(1, row, "" if item is None else "0x%02X" % item[1])
                self.grdUdsDtc.SetCell(2, row, "" if item is None else item[2])
                self.grdUdsDtc.SetCell(3, row, "" if item is None else item[3])

        if hasattr(self, "grdUdsTrace"):
            visible = self.FUdsTrace[-9:]
            wanted_rows = max(6, min(10, len(visible) + 1))
            if self.grdUdsTrace.RowCount != wanted_rows:
                self.grdUdsTrace.RowCount = wanted_rows
            for row in range(1, wanted_rows):
                item = visible[row - 1] if row - 1 < len(visible) else None
                self.grdUdsTrace.SetCell(0, row, "" if item is None else str(item[0]))
                self.grdUdsTrace.SetCell(1, row, "" if item is None else item[1])
                self.grdUdsTrace.SetCell(2, row, "" if item is None else item[2])
                self.grdUdsTrace.SetCell(3, row, "" if item is None else item[3])

    def OnUdsTestClick(self, sender):
        self.SendUdsRequest(
            [0x3E, 0x00],
            self.HandleUdsTestResponse,
            "TesterPresent 检测在线")

    def OnUdsTesterPresentClick(self, sender):
        self.SendUdsRequest(
            [0x3E, 0x00],
            self.HandleUdsTestResponse,
            "TesterPresent 0x3E 00")

    def HandleUdsTestResponse(self, response):
        if self.UdsIsPositive(response, 0x3E):
            self.FUdsLastResult = "ECU 响应 TesterPresent，UDS 通信正常"
            self.FUdsStatusText = "UDS ECU 在线"
            self.log_ok("UDS ECU 在线")
            self.FUdsDirty = True
        else:
            message = self.UdsErrorText(response)
            self.FUdsLastResult = message
            self.FUdsStatusText = "UDS 检测失败"
            self.log_error(message)
            self.FUdsDirty = True

    def SendUdsSession(self, session):
        self.SendUdsRequest(
            [0x10, session],
            lambda response, s=session: self.HandleUdsSessionResponse(s, response),
            "DiagnosticSessionControl 0x%02X" % session)

    def OnUdsDefaultSessionClick(self, sender):
        self.SendUdsSession(0x01)

    def OnUdsExtendedSessionClick(self, sender):
        self.SendUdsSession(0x03)

    def HandleUdsSessionResponse(self, session, response):
        if not self.UdsIsPositive(response, 0x10) or len(response) < 2 \
                or response[1] != session:
            message = self.UdsErrorText(response)
            self.FUdsLastResult = message
            self.FUdsStatusText = "会话切换失败"
            self.log_error(message)
            self.FUdsDirty = True
            return
        names = {0x01: "Default", 0x02: "Programming", 0x03: "Extended"}
        self.FUdsSessionText = "当前会话：%s (0x%02X)" % (
            names.get(session, "Unknown"), session)
        self.FUdsSecurityUnlocked = False
        self.FUdsSecurityText = "安全访问：未解锁"
        self.FUdsLastResult = "会话切换成功：%s" % names.get(session, "Unknown")
        self.FUdsStatusText = "UDS 通信正常"
        self.FUdsDirty = True

    def OnUdsReadDidClick(self, sender):
        did = parse_hex_uint(self.edtUdsDid.Text)
        if did is None or did < 0 or did > 0xFFFF:
            message = "DID 必须是 16 位十六进制数，例如 F190"
            self.UdsSetResult(message, "DID 参数错误")
            self.log_error(message)
            return
        self.SendUdsRequest(
            [0x22, (did >> 8) & 0xFF, did & 0xFF],
            self.HandleUdsReadDidResponse,
            "ReadDataByIdentifier 0x%04X" % did)

    def HandleUdsReadDidResponse(self, response):
        if not self.UdsIsPositive(response, 0x22) or len(response) < 3:
            message = self.UdsErrorText(response)
            self.UdsSetResult(message, "读取 DID 失败")
            self.log_error(message)
            return
        did = (response[1] << 8) | response[2]
        data = response[3:]
        hex_text = bytes_to_hex(data)
        if data and all(32 <= value <= 126 for value in data):
            value_text = "ASCII: %s" % "".join(chr(value) for value in data)
        elif 0 < len(data) <= 4:
            numeric = 0
            for value in data:
                numeric = (numeric << 8) | value
            value_text = "数值: %d (0x%X)" % (numeric, numeric)
        else:
            value_text = "HEX: %s" % hex_text
        result = "DID 0x%04X 长度 %d\n%s\nHEX: %s" % (
            did, len(data), value_text, hex_text)
        self.UdsSetResult(result, "UDS 通信正常")
        self.lblUdsDidResult.Caption = result
        self.FUdsDirty = True

    def OnUdsRequestSeedClick(self, sender):
        level = parse_hex_uint(self.edtUdsSecurityLevel.Text)
        if level is None or level < 1 or level > 0x7E or (level & 1) == 0:
            message = "请求种子等级必须是 1~0x7E 的奇数，例如 01"
            self.UdsSetResult(message, "安全等级错误")
            self.log_error(message)
            return
        self.FUdsSecurityLevel = level
        self.SendUdsRequest(
            [0x27, level],
            lambda response, lv=level: self.HandleUdsRequestSeedResponse(lv, response),
            "SecurityAccess RequestSeed level 0x%02X" % level)

    def HandleUdsRequestSeedResponse(self, level, response):
        if not self.UdsIsPositive(response, 0x27) or len(response) < 3 \
                or response[1] != level:
            message = self.UdsErrorText(response)
            self.UdsSetResult(message, "请求种子失败")
            self.log_error(message)
            return
        seed = response[2:]
        self.FUdsLastSeed = seed
        self.edtUdsSeed.Text = bytes_to_hex(seed)
        default_key = compute_xor_key(seed, self.BOOT_DEFAULT_SECURITY_MASK)
        self.edtUdsKey.Text = bytes_to_hex(default_key)
        self.FUdsSecurityUnlocked = False
        self.FUdsSecurityText = "安全访问：已获取种子，等待发送密钥"
        self.UdsSetResult(
            "Seed: %s\n已按占位算法 Seed XOR 0x%08X 生成 Key，可按实际算法覆盖后发送" % (
                bytes_to_hex(seed), self.BOOT_DEFAULT_SECURITY_MASK),
            "UDS 通信正常")
        self.log_hint("已读取 SecurityAccess Seed")

    def OnUdsSendKeyClick(self, sender):
        level = parse_hex_uint(self.edtUdsSecurityLevel.Text)
        key = parse_hex_bytes(self.edtUdsKey.Text)
        if level is None or level < 1 or level > 0x7E or (level & 1) == 0:
            message = "SecurityAccess 请求等级必须是奇数"
            self.UdsSetResult(message, "安全等级错误")
            self.log_error(message)
            return
        if not key:
            message = "Key 必须是偶数位十六进制字节串"
            self.UdsSetResult(message, "Key 格式错误")
            self.log_error(message)
            return
        self.FUdsSecurityLevel = level
        self.SendUdsRequest(
            [0x27, level + 1] + key,
            lambda response, lv=level: self.HandleUdsSendKeyResponse(lv, response),
            "SecurityAccess SendKey level 0x%02X" % (level + 1))

    def HandleUdsSendKeyResponse(self, level, response):
        if not self.UdsIsPositive(response, 0x27) or len(response) < 2 \
                or response[1] != level + 1:
            self.FUdsSecurityUnlocked = False
            self.FUdsSecurityText = "安全访问：未解锁"
            message = self.UdsErrorText(response)
            self.UdsSetResult(message, "发送密钥失败")
            self.log_error(message)
            return
        self.FUdsSecurityUnlocked = True
        self.FUdsSecurityText = "安全访问：已解锁（Level %d）" % level
        self.UdsSetResult("安全访问已解锁", "UDS 通信正常")
        self.log_ok("UDS SecurityAccess 解锁成功")

    def OnUdsReadDtcClick(self, sender):
        self.SendUdsRequest(
            [0x19, 0x02, 0xFF],
            self.HandleUdsReadDtcResponse,
            "ReadDTCInformation reportDTCByStatusMask")

    def HandleUdsReadDtcResponse(self, response):
        if not self.UdsIsPositive(response, 0x19) or len(response) < 3 \
                or response[1] != 0x02:
            message = self.UdsErrorText(response)
            self.UdsSetResult(message, "读取 DTC 失败")
            self.log_error(message)
            return
        availability = response[2]
        payload = response[3:]
        rows = []
        if len(payload) % 4 != 0:
            message = "0x19 02 响应的 DTC 记录长度不是 4 的整数倍"
            self.UdsSetResult(message, "DTC 响应格式错误")
            self.log_error(message)
            return
        for idx in range(0, len(payload), 4):
            dtc = (payload[idx] << 16) | (payload[idx + 1] << 8) | payload[idx + 2]
            status = payload[idx + 3]
            rows.append((
                dtc,
                status,
                dtc_status_bits_text(status),
                "DTC 0x%06X" % dtc,
            ))
        self.FUdsDtcRows = rows
        if rows:
            self.FUdsLastResult = "读取 DTC 成功：%d 条，当前状态掩码 0x%02X" % (
                len(rows), availability)
        else:
            self.FUdsLastResult = "读取 DTC 成功：无匹配 DTC，当前状态掩码 0x%02X" % availability
        self.FUdsStatusText = "UDS 通信正常"
        self.FUdsDirty = True

    def OnUdsClearDtcClick(self, sender):
        if not self.chkUdsClearSafe.Checked:
            message = "清除 DTC 前必须确认：高压断开、未充电、车辆静止"
            self.UdsSetResult(message, "清除 DTC 被阻止")
            self.log_error(message)
            return
        if not self.FUdsSecurityUnlocked:
            message = "清除 DTC 前必须先通过 SecurityAccess 解锁"
            self.UdsSetResult(message, "清除 DTC 被阻止")
            self.log_error(message)
            return
        self.SendUdsRequest(
            [0x14, 0xFF, 0xFF, 0xFF],
            self.HandleUdsClearDtcResponse,
            "ClearDiagnosticInformation")

    def HandleUdsClearDtcResponse(self, response):
        if not self.UdsIsPositive(response, 0x14):
            message = self.UdsErrorText(response)
            self.UdsSetResult(message, "清除 DTC 失败")
            self.log_error(message)
            return
        self.FUdsDtcRows = []
        self.UdsSetResult("历史 DTC 已清除；3 级物理锁存故障不会由此清除",
                          "UDS 通信正常")
        self.log_ok("UDS 清除 DTC 成功")

    # ------------------------------------------------------------------
    # UDS Bootloader download client
    # ------------------------------------------------------------------

    def BootSetStep(self, index, status, note=None):
        if index < 0 or index >= len(self.FBootStepStates):
            return
        old_status, old_note = self.FBootStepStates[index]
        self.FBootStepStates[index] = (
            status, old_note if note is None else note)
        self.FBootDirty = True

    def BootSetProgress(self, sent_bytes, total_bytes):
        if total_bytes <= 0:
            self.FBootProgress = 0
        else:
            self.FBootProgress = max(
                0, min(100, int(sent_bytes * 100 / total_bytes)))
        self.FBootDirty = True

    def BootOnRequestError(self, message):
        self.FBootFail(message)

    def BootFail(self, message):
        self.FBootUpgradeActive = False
        if 0 <= self.FBootStep < len(self.FBootStepStates):
            self.FBootStepStates[self.FBootStep] = (
                "失败", str(message)[:100])
        self.FBootStatusText = str(message)
        self.FBootStatusColor = COLOR_RED
        self.FBootDirty = True
        self.log_error("Bootloader: " + str(message))

    def BootComplete(self, message):
        self.FBootUpgradeActive = False
        self.FBootProgress = 100
        self.FBootStatusText = message
        self.FBootStatusColor = COLOR_GREEN
        self.FBootDirty = True
        self.log_ok("Bootloader: " + message)

    def OnBootLoadFileClick(self, sender):
        path = self.edtBootFile.Text.strip().strip('"')
        if not path:
            self.log_error("请输入 .bin 固件文件路径")
            return
        if not os.path.isfile(path):
            self.log_error("固件文件不存在：%s" % path)
            return
        if os.path.splitext(path)[1].lower() != ".bin":
            self.log_error("当前升级页只接受原始 .bin 镜像")
            return
        try:
            with open(path, "rb") as stream:
                image = stream.read()
        except Exception as ex:
            self.log_error("读取固件失败：%s" % ex)
            return
        if not image:
            self.log_error("固件文件为空")
            return
        self.FBootImage = image
        self.FBootFileName = os.path.basename(path)
        self.FBootCrc32 = zlib.crc32(image) & 0xFFFFFFFF
        self.FBootLoaded = True
        self.FBootProgress = 0
        self.FBootStatusText = "镜像已加载，等待开始升级"
        self.FBootStatusColor = COLOR_BLUE
        self.FBootDirty = True
        self.log_ok("已加载固件：%s（%d 字节，CRC32=0x%08X）" % (
            self.FBootFileName, len(image), self.FBootCrc32))

    def ReadBootParameters(self):
        address = parse_hex_uint(self.edtBootAddress.Text)
        block_size = parse_uint(self.edtBootBlockSize.Text)
        security_level = parse_uint(self.edtBootSecurityLevel.Text)
        security_mask = parse_hex_uint(self.edtBootKeyMask.Text)
        timeout_ms = parse_uint(self.edtBootTimeout.Text)

        if address is None or address < 0 or address > 0xFFFFFFFF:
            raise ValueError("写入地址必须是 32 位十六进制数")
        if block_size is None or block_size < 16 or block_size > 1024:
            raise ValueError("数据块大小必须在 16~1024 字节之间")
        if security_level is None or security_level < 0 or security_level > 0x7E \
                or (security_level != 0 and (security_level & 1) == 0):
            raise ValueError("安全等级必须为 0（跳过）或 1~0x7E 的奇数")
        if security_mask is None or security_mask < 0 or security_mask > 0xFFFFFFFF:
            raise ValueError("Key Mask 必须是 32 位十六进制数")
        if timeout_ms is None or timeout_ms < 100 or timeout_ms > 60000:
            raise ValueError("UDS 超时必须在 100~60000 ms 之间")
        return address, block_size, security_level, security_mask, timeout_ms

    def OnBootStartClick(self, sender):
        if not app.is_connected():
            self.log_error("请先启动总线采集，再开始 Bootloader 升级")
            return
        if self.FBootUpgradeActive:
            self.log_error("Bootloader 升级已在运行")
            return
        if self.FUdsPending is not None or self.FUdsTxState is not None:
            self.log_error("UDS 仍有请求在进行中，等待完成后再升级")
            return
        if not self.chkBootSafe.Checked:
            message = "升级前必须确认：高压断开、未充电、车辆静止"
            self.FBootStatusText = message
            self.FBootStatusColor = COLOR_RED
            self.FBootDirty = True
            self.log_error(message)
            return
        if not self.FBootLoaded:
            self.log_error("请先读取 .bin 固件镜像")
            return
        try:
            address, block_size, security_level, security_mask, timeout_ms = \
                self.ReadBootParameters()
        except ValueError as ex:
            self.log_error(str(ex))
            return

        self.FBootAddress = address
        self.FBootConfiguredBlockSize = block_size
        self.FBootSecurityLevel = security_level
        self.FBootSecurityMask = security_mask
        self.FBootTimeoutSec = timeout_ms / 1000.0
        self.FBootUpgradeActive = True
        self.FBootStep = -1
        self.FBootStepStates = [("待执行", "") for _ in self.BOOT_STEPS]
        self.FBootProgress = 0
        self.FBootSecuritySubstep = 0
        self.FBootOffset = 0
        self.FBootNextOffset = 0
        self.FBootSequence = 1
        self.FBootLastSequence = 0
        self.FBootExpectedTotal = len(self.FBootImage)
        self.FBootStatusText = "Bootloader 升级进行中"
        self.FBootStatusColor = COLOR_AMBER
        self.FBootDirty = True
        self.log_hint("开始 UDS Bootloader 升级流程")
        self.BootStartStep(0)

    def BootStartStep(self, step):
        if not self.FBootUpgradeActive:
            return
        self.FBootStep = step

        if step == 2 and self.FBootSecurityLevel == 0:
            self.FBootStepStates[step] = (
                "跳过", "Security Level = 0（仅开发模式）")
            self.FBootDirty = True
            self.BootStartStep(3)
            return

        self.BootSetStep(step, "进行中")

        if step == 0:
            self.BootSendRequest(
                [0x10, 0x03], step, "Bootloader: 进入扩展会话")
            return

        if step == 1:
            self.BootSendRequest(
                [0x10, 0x02], step, "Bootloader: 进入编程会话")
            return

        if step == 2:
            if self.FBootSecuritySubstep == 0:
                self.BootSendRequest(
                    [0x27, self.FBootSecurityLevel & 0xFF],
                    step,
                    "Bootloader: SecurityAccess RequestSeed")
            else:
                self.BootSendRequest(
                    [0x27, (self.FBootSecurityLevel + 1) & 0xFF]
                    + list(self.FBootSecurityKey),
                    step,
                    "Bootloader: SecurityAccess SendKey")
            return

        if step == 3:
            image_size = len(self.FBootImage)
            addr = self.FBootAddress
            payload = [
                0x34, 0x00, 0x44,
                (addr >> 24) & 0xFF,
                (addr >> 16) & 0xFF,
                (addr >> 8) & 0xFF,
                addr & 0xFF,
                (image_size >> 24) & 0xFF,
                (image_size >> 16) & 0xFF,
                (image_size >> 8) & 0xFF,
                image_size & 0xFF,
            ]
            self.BootSendRequest(
                payload, step, "Bootloader: RequestDownload 0x%08X / %d B" % (
                    addr, image_size))
            return

        if step == 4:
            if self.FBootOffset >= len(self.FBootImage):
                self.BootStartStep(5)
                return
            chunk = self.FBootImage[
                self.FBootOffset:self.FBootOffset + self.FBootChunkSize]
            sequence = self.FBootSequence & 0xFF
            self.FBootLastSequence = sequence
            self.FBootNextOffset = self.FBootOffset + len(chunk)
            payload = [0x36, sequence] + list(chunk)
            self.BootSendRequest(
                payload,
                step,
                "Bootloader: TransferData 0x%02X (%d/%d)" % (
                    sequence, self.FBootNextOffset, len(self.FBootImage)))
            return

        if step == 5:
            self.BootSendRequest(
                [0x37], step, "Bootloader: RequestTransferExit")
            return

        if step == 6:
            if not self.chkBootReset.Checked:
                self.FBootStepStates[step] = (
                    "跳过", "未请求 ECU Reset，请手动重新上电")
                self.BootComplete("固件传输完成，等待手动复位和启动校验")
                return
            self.BootSendRequest(
                [0x11, 0x01], step, "Bootloader: ECU Reset")

    def BootSendRequest(self, payload, step, note):
        ok = self.SendUdsRequest(
            payload,
            lambda response, current_step=step:
                self.BootHandleResponse(current_step, response),
            note=note,
            timeout=self.FBootTimeoutSec,
            on_error=self.BootOnRequestError)
        if not ok:
            self.BootFail("UDS 请求发送失败")

    def BootHandleResponse(self, step, response):
        if not self.FBootUpgradeActive:
            return
        if len(response) >= 3 and response[0] == 0x7F:
            self.BootFail(self.UdsErrorText(response))
            return

        if step == 0:
            if len(response) < 2 or response[0] != 0x50 or response[1] != 0x03:
                self.BootFail(self.UdsErrorText(response))
                return
            self.FUdsSessionText = "当前会话：Extended (0x03)"
            self.FUdsSecurityUnlocked = False
            self.FUdsSecurityText = "安全访问：未解锁"
            self.BootSetStep(step, "完成")
            self.BootStartStep(1)
            return

        if step == 1:
            if len(response) < 2 or response[0] != 0x50 or response[1] != 0x02:
                self.BootFail(self.UdsErrorText(response))
                return
            self.FUdsSessionText = "当前会话：Programming (0x02)"
            self.FUdsSecurityUnlocked = False
            self.FUdsSecurityText = "安全访问：未解锁"
            self.BootSetStep(step, "完成")
            self.BootStartStep(2)
            return

        if step == 2:
            if self.FBootSecuritySubstep == 0:
                if len(response) < 2 or response[0] != 0x67 \
                        or response[1] != self.FBootSecurityLevel:
                    self.BootFail(self.UdsErrorText(response))
                    return
                seed = response[2:]
                if not seed:
                    self.BootFail("Bootloader 返回空 Seed")
                    return
                self.FBootSecurityKey = compute_xor_key(
                    seed, self.FBootSecurityMask)
                self.FBootSecuritySubstep = 1
                self.BootSetStep(
                    step, "进行中", "Seed=%s，发送 Key" % bytes_to_hex(seed))
                self.BootStartStep(2)
                return

            if len(response) < 2 or response[0] != 0x67 \
                    or response[1] != self.FBootSecurityLevel + 1:
                self.BootFail(self.UdsErrorText(response))
                return
            self.FUdsSecurityUnlocked = True
            self.FUdsSecurityText = "安全访问：已解锁（Level %d）" % \
                self.FBootSecurityLevel
            self.BootSetStep(step, "完成", "SecurityAccess OK")
            self.BootStartStep(3)
            return

        if step == 3:
            if len(response) < 3 or response[0] != 0x74:
                self.BootFail(self.UdsErrorText(response))
                return
            length_format = response[1]
            max_block_length = 0
            byte_count = (length_format >> 4) & 0x0F
            if byte_count < 1 or byte_count > 4 or len(response) < 2 + byte_count:
                self.BootFail("RequestDownload 响应的 maxNumberOfBlockLength 非法")
                return
            for value in response[2:2 + byte_count]:
                max_block_length = (max_block_length << 8) | value
            if max_block_length <= 2:
                self.BootFail("Bootloader 返回的 maxNumberOfBlockLength 太小")
                return
            data_limit = max_block_length - 2
            self.FBootChunkSize = min(
                self.FBootConfiguredBlockSize, data_limit)
            self.FBootOffset = 0
            self.FBootSequence = 1
            self.BootSetStep(
                step, "进行中", "maxBlock=%d，实际块=%d" % (
                    max_block_length, self.FBootChunkSize))
            self.BootStartStep(4)
            return

        if step == 4:
            if len(response) < 2 or response[0] != 0x76 \
                    or response[1] != self.FBootLastSequence:
                self.BootFail(self.UdsErrorText(response))
                return
            self.FBootOffset = self.FBootNextOffset
            self.FBootSequence = (self.FBootSequence + 1) & 0xFF
            self.BootSetProgress(
                self.FBootOffset, len(self.FBootImage))
            self.BootSetStep(
                step, "进行中", "%d/%d B" % (
                    self.FBootOffset, len(self.FBootImage)))
            if self.FBootOffset < len(self.FBootImage):
                self.BootStartStep(4)
            else:
                self.BootSetStep(step, "完成", "全部数据块已确认")
                self.BootStartStep(5)
            return

        if step == 5:
            if not self.UdsIsPositive(response, 0x37):
                self.BootFail(self.UdsErrorText(response))
                return
            self.BootSetStep(step, "完成")
            if self.chkBootReset.Checked:
                self.BootStartStep(6)
            else:
                self.BootComplete("固件传输完成，等待手动复位和启动校验")
            return

        if step == 6:
            if len(response) < 2 or response[0] != 0x51 or response[1] != 0x01:
                self.BootFail(self.UdsErrorText(response))
                return
            self.FUdsSessionText = "当前会话：未知（ECU复位）"
            self.FUdsSecurityUnlocked = False
            self.FUdsSecurityText = "安全访问：未解锁"
            self.BootSetStep(step, "完成")
            self.BootComplete("升级流程结束，ECU 正在复位并启动新固件")

    def OnBootCancelClick(self, sender):
        if not self.FBootUpgradeActive:
            self.log_hint("当前没有正在执行的 Bootloader 升级")
            return
        if 0 <= self.FBootStep < len(self.FBootStepStates):
            self.FBootStepStates[self.FBootStep] = ("已取消", "")
        self.FBootUpgradeActive = False
        self.UdsResetTransport("Bootloader 升级已停止")
        self.FBootStatusText = (
            "升级已停止；若已开始擦写，请勿直接复位或断电，"
            "让 ECU 保持 Bootloader 后重新刷写完整镜像")
        self.FBootStatusColor = COLOR_RED
        self.FBootDirty = True
        self.log_hint("Bootloader 升级已停止")

    def RefreshBootUi(self):
        if hasattr(self, "lblBootTopState"):
            self.lblBootTopState.Caption = self.FBootStatusText
            self.lblBootTopState.Font.Color = self.FBootStatusColor
        if hasattr(self, "lblBootStatus"):
            self.lblBootStatus.Caption = self.FBootStatusText
            self.lblBootStatus.Font.Color = self.FBootStatusColor
        if hasattr(self, "bootProgressFill"):
            self.bootProgressFill.Width = int(
                928 * max(0, min(100, self.FBootProgress)) / 100)
            if self.FBootStatusColor == COLOR_GREEN:
                self.bootProgressFill.Color = COLOR_GREEN
            elif self.FBootStatusColor == COLOR_RED:
                self.bootProgressFill.Color = COLOR_RED
            else:
                self.bootProgressFill.Color = COLOR_BLUE
        if hasattr(self, "lblBootProgress"):
            self.lblBootProgress.Caption = "%d%%" % self.FBootProgress
        if hasattr(self, "lblBootFileInfo"):
            if self.FBootLoaded:
                self.lblBootFileInfo.Caption = (
                    "文件：%s  ·  %d 字节  ·  CRC32 0x%08X" % (
                        self.FBootFileName, len(self.FBootImage),
                        self.FBootCrc32))
            else:
                self.lblBootFileInfo.Caption = "未加载镜像"
        if hasattr(self, "grdBootSteps"):
            for idx, (stage, service) in enumerate(self.BOOT_STEPS):
                row = idx + 1
                status, note = self.FBootStepStates[idx]
                self.grdBootSteps.SetCell(0, row, str(idx + 1))
                self.grdBootSteps.SetCell(1, row, stage)
                self.grdBootSteps.SetCell(2, row, service)
                self.grdBootSteps.SetCell(3, row, status)
                self.grdBootSteps.SetCell(4, row, note)


if __name__ == "__main__":
    try:
        BMS_Host()
        Application.Run()
    except SystemExit:
        pass
