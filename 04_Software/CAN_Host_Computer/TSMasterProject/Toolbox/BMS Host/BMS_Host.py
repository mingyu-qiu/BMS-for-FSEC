from TSMaster import *
import time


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


class BMS_Host(frmTSForm):
    """FSEC BMS real-time CAN monitor and minimal XCP measurement/calibration panel."""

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
        self.Caption = "FSEC BMS 上位机 | CAN 实时监控与 XCP 标定"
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
        self.FPages = [self.pageMain, self.pageVolt, self.pageTemp,
                       self.pageAlarm, self.pageXcp]
        self.BuildMainPage()
        self.BuildVoltagePage()
        self.BuildTempPage()
        self.BuildAlarmPage()
        self.BuildXcpPage()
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
        self.AddLabel(pnl, "Battery Management System · 实时监控与在线标定",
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

    def BuildBottomBar(self):
        self.AddPanel(self, 12, 756, 1936, 1, COLOR_BORDER)
        self.lblBottomXcp = self.AddLabel(
            self, "XCP: 未连接", 14, 760, 220, 18,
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


if __name__ == "__main__":
    try:
        BMS_Host()
        Application.Run()
    except SystemExit:
        pass
