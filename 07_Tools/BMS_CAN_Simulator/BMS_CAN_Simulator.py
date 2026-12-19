from TSMaster import *


class BMS_CAN_Simulator(frmTSForm):
    """TC1013 + TSMaster BMS CAN measurement simulator.

    Hardware setup:
      - TSMaster Hardware: TC1013 channel 1, Classic CAN, 500 kbit/s
      - DBC mapping: FSEC_BMS_CAN_ANSI.dbc
    """

    CELL_COUNT = 105
    TEMP_COUNT = 35
    CELL_VOLT_MIN = 0
    CELL_VOLT_MAX = 5000
    TEMP_MIN = -40
    TEMP_MAX = 120

    def __init__(self):
        self.ExternalTypeName = type(self).__name__
        if not self.IsConfigurationLoaded:
            self.Left = 80
            self.Top = 40
        self.Caption = "BMS CAN 模拟器 | TC1013 · CAN1 · 500 kbit/s"
        self.Color = clBtnFace
        self.DoubleBuffered = True
        self.Font.Charset = DEFAULT_CHARSET
        self.Font.Color = clWindowText
        self.Font.Height = -12
        self.Font.Name = "Microsoft YaHei UI"
        self.KeyPreview = True
        self.Position = "poDesigned"
        self.Visible = True
        self.Maintainer = "BMS_Tools"

        self.FChannelIndex = 0
        self.FCycleCount = 0
        self.FFrameCount = 0
        self.FErrorCount = 0
        self.FChargeAs = 0.0
        self.FIvtCounters = {0x521: 0, 0x522: 0, 0x523: 0, 0x526: 0, 0x527: 0}
        self.FRunning = False
        self.FCellVoltages = [3700 for _ in range(self.CELL_COUNT)]
        self.FCellTemps = [25 for _ in range(self.TEMP_COUNT)]

        self.BuildUi()
        self.ClientWidth = 1220
        self.ClientHeight = 762

        self.FTimer = Timer(self)
        self.FTimer.Interval = 100
        self.FTimer.Enabled = False
        self.FTimer.OnTimer = self.OnTimer

        app.set_current_application("TSMaster")
        self.ResetToNormal()
        self.log_hint("TSMaster 工程已预配置 TC1013 / CAN1 / 500 kbit/s；连接后可逐项修改参数。")

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def AddLabel(self, parent, caption, left, top, width, height=20, word_wrap=False):
        ctl = Label(parent)
        ctl.Parent = parent
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.Caption = caption
        ctl.AutoSize = False
        ctl.WordWrap = bool(word_wrap)
        return ctl

    def AddEdit(self, parent, text_value, left, top, width, height=24):
        ctl = Edit(parent)
        ctl.Parent = parent
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.Text = str(text_value)
        return ctl

    def AddCheckBox(self, parent, caption, left, top, width, checked=False, height=22):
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

    def AddGroupBox(self, parent, caption, left, top, width, height):
        ctl = GroupBox(parent)
        ctl.Parent = parent
        ctl.Left = left
        ctl.Top = top
        ctl.Width = width
        ctl.Height = height
        ctl.Caption = caption
        return ctl

    def AddGrid(self, parent, left, top, width, height, row_count, col_widths):
        grd = StringGrid(parent)
        grd.Parent = parent
        grd.Left = left
        grd.Top = top
        grd.Width = width
        grd.Height = height
        grd.ColCount = len(col_widths)
        grd.RowCount = row_count
        grd.DefaultRowHeight = 23
        grd.DefaultColWidth = max(80, (width - 22) // len(col_widths))
        grd.FixedCols = 1
        grd.FixedRows = 1
        grd.ScrollBars = "ssVertical"
        grd.Options = [
            "goFixedVertLine",
            "goFixedHorzLine",
            "goVertLine",
            "goHorzLine",
            "goRangeSelect",
            "goEditing",
            "goFixedRowDefAlign",
        ]
        return grd

    def BuildUi(self):
        self.BuildHeader()
        self.BuildTabs()
        self.BuildBottom()

    def BuildHeader(self):
        self.grpConn = self.AddGroupBox(self, "连接与发送", 8, 8, 1200, 108)
        grp = self.grpConn

        self.AddLabel(grp, "TC1013 通道", 16, 26, 96)
        self.edtChannel = self.AddEdit(grp, "1", 114, 22, 54)
        self.AddLabel(grp, "波特率：500 kbit/s（Classic CAN）", 186, 26, 272)
        self.AddLabel(grp, "发送周期", 458, 26, 68)
        self.edtCycleMs = self.AddEdit(grp, "100", 530, 22, 68)
        self.AddLabel(grp, "ms", 602, 26, 30)
        self.lblConnState = self.AddLabel(grp, "状态：未连接", 660, 26, 300)

        self.btnConnect = self.AddButton(grp, "连接 TC1013", 16, 64, 130, 30, self.OnConnectClick)
        self.btnDisconnect = self.AddButton(grp, "断开", 156, 64, 100, 30, self.OnDisconnectClick)
        self.btnStart = self.AddButton(grp, "开始周期发送", 266, 64, 150, 30, self.OnStartClick)
        self.btnStop = self.AddButton(grp, "停止发送", 426, 64, 110, 30, self.OnStopClick)
        self.btnClosePanel = self.AddButton(grp, "关闭模拟器", 1040, 64, 140, 30, self.OnClosePanelClick)

        self.AddLabel(grp, "发送开关已放到对应分页\n关闭模拟器会停止发送并断开连接", 976, 20, 214, 40, True)

    def BuildTabs(self):
        self.pgTabs = PageControl(self)
        self.pgTabs.Parent = self
        self.pgTabs.Left = 8
        self.pgTabs.Top = 124
        self.pgTabs.Width = 1200
        self.pgTabs.Height = 514
        self.pgTabs.TabOrder = 1

        self.shtIvt = TabSheet(self)
        self.shtIvt.PageControl = self.pgTabs
        self.shtIvt.Caption = "1. IVT-S 电气量"

        self.shtCellVolt = TabSheet(self)
        self.shtCellVolt.PageControl = self.pgTabs
        self.shtCellVolt.Caption = "2. 单体电压（105）"

        self.shtCellTemp = TabSheet(self)
        self.shtCellTemp.PageControl = self.pgTabs
        self.shtCellTemp.Caption = "3. 温度采样（35）"

        self.shtHelp = TabSheet(self)
        self.shtHelp.PageControl = self.pgTabs
        self.shtHelp.Caption = "4. 报文与提示"

        self.BuildIvtPage()
        self.BuildCellVoltagePage()
        self.BuildCellTempPage()
        self.BuildHelpPage()
        self.pgTabs.ActivePageIndex = 0

    def BuildIvtPage(self):
        grp = self.AddGroupBox(self.shtIvt, "IVT-S 各物理量独立设置（运行中修改，下一发送周期生效）", 4, 4, 1180, 440)

        self.AddLabel(grp, "物理量", 18, 18, 220)
        self.AddLabel(grp, "设定值", 255, 18, 140)
        self.AddLabel(grp, "单位 / 说明", 412, 18, 340)
        self.AddLabel(grp, "自动方式", 600, 18, 180)
        self.AddLabel(grp, "发送帧", 830, 18, 140)

        self.AddLabel(grp, "电池组电流 PackCurrent", 18, 54, 230)
        self.edtCurrent = self.AddEdit(grp, "0", 255, 50, 145)
        self.AddLabel(grp, "A（充电为正 / 放电为负）", 412, 54, 330)
        self.chkIvtI = self.AddCheckBox(grp, "发送 0x521", 830, 52, 140, True)

        self.AddLabel(grp, "IVT 电压 U1（内侧）", 18, 94, 230)
        self.edtU1 = self.AddEdit(grp, "388.5", 255, 90, 145)
        self.AddLabel(grp, "V（继电器内侧电压）", 412, 94, 330)
        self.chkIvtU1 = self.AddCheckBox(grp, "发送 0x522", 830, 92, 140, True)

        self.AddLabel(grp, "IVT 电压 U2（外侧）", 18, 134, 230)
        self.edtU2 = self.AddEdit(grp, "388.5", 255, 130, 145)
        self.AddLabel(grp, "V（继电器外侧电压）", 412, 134, 330)
        self.chkIvtU2 = self.AddCheckBox(grp, "发送 0x523", 830, 132, 140, True)

        self.AddLabel(grp, "功率 Power", 18, 174, 230)
        self.edtPower = self.AddEdit(grp, "0", 255, 170, 145)
        self.AddLabel(grp, "W", 412, 174, 150)
        self.chkAutoPower = self.AddCheckBox(grp, "自动 U1 × 电流", 600, 172, 190, True)
        self.chkAutoPower.OnClick = self.OnAutoModeClick
        self.chkIvtW = self.AddCheckBox(grp, "发送 0x526", 830, 172, 140, True)

        self.AddLabel(grp, "安秒积分 ChargeAs", 18, 214, 230)
        self.edtChargeAs = self.AddEdit(grp, "0", 255, 210, 145)
        self.AddLabel(grp, "As", 412, 214, 150)
        self.chkAutoAs = self.AddCheckBox(grp, "按电流自动积分", 600, 212, 170, True)
        self.chkAutoAs.OnClick = self.OnAutoModeClick
        self.btnResetAs = self.AddButton(grp, "清零积分", 770, 207, 105, 28, self.OnResetAsClick)
        self.chkIvtAs = self.AddCheckBox(grp, "发送 0x527", 890, 212, 140, True)

        self.chkIvtError = self.AddCheckBox(
            grp,
            "IVT-S 错误位置 1（启用帧均模拟无效数据）",
            18,
            254,
            470,
            False,
        )

        self.AddLabel(grp, "当前周期将发送：", 18, 292, 260)
        self.lblIvtPreview = self.AddLabel(grp, "", 18, 316, 1140, 44, True)
        self.AddLabel(
            grp,
            "说明：取消“自动 U1 × 电流”后可直接填写功率；取消“按电流自动积分”后可直接填写安秒。",
            18,
            370,
            1140,
            20,
        )
        self.AddLabel(
            grp,
            "每个物理量可独立开关发送；错误位置位时，所有启用的 IVT-S 帧都会携带错误标志。",
            18,
            398,
            1140,
            20,
        )

    def BuildCellVoltagePage(self):
        ctl = self.AddGroupBox(self.shtCellVolt, "发送开关与统一填充", 4, 4, 320, 444)
        self.chkSendCellVolt = self.AddCheckBox(ctl, "发送单体电压帧（27 帧 / 105 节）", 16, 24, 286, True)
        self.AddLabel(ctl, "统一填充值", 16, 58, 105)
        self.edtBaseCellVolt = self.AddEdit(ctl, "3700", 126, 54, 110)
        self.AddLabel(ctl, "mV", 244, 58, 50)
        self.btnCellFillAll = self.AddButton(ctl, "填充全部 105 节", 16, 86, 286, 32, self.OnFillCellVoltages)
        self.btnCellReset = self.AddButton(ctl, "恢复 3700 mV", 16, 124, 140, 28, self.OnResetCellVoltages)
        self.lblCellVoltState = self.AddLabel(ctl, "", 16, 166, 286, 64, True)
        self.AddLabel(
            ctl,
            "逐点修改方法：\n"
            "1. 右侧“序号”列为固定列，不可误改；\n"
            "2. 选中或双击“单体电压”单元格直接输入 mV；\n"
            "3. 允许范围 0~5000 mV，越界会自动限制；\n"
            "4. 每节电池的值独立保存，下一周期生效；\n"
            "5. 共 105 节，发 27 帧，每帧 4 节，空余通道填 0xFFFF。",
            16,
            236,
            286,
            190,
            True,
        )

        grp = self.AddGroupBox(self.shtCellVolt, "单体电压逐点编辑（105 节）", 332, 4, 850, 444)
        self.grdCellVolt = self.AddGrid(grp, 10, 24, 830, 408, self.CELL_COUNT + 1, [130, 690])
        self.grdCellVolt.SetCell(0, 0, "序号")
        self.grdCellVolt.SetCell(1, 0, "单体电压（mV）")
        self.grdCellVolt.OnSetEditText = self.OnCellVoltEdit
        self.PopulateCellVoltageGrid()

    def BuildCellTempPage(self):
        ctl = self.AddGroupBox(self.shtCellTemp, "发送开关与统一填充", 4, 4, 320, 444)
        self.chkSendCellTemp = self.AddCheckBox(ctl, "发送温度帧（5 帧 / 35 点）", 16, 24, 286, True)
        self.AddLabel(ctl, "统一填充值", 16, 58, 105)
        self.edtBaseCellTemp = self.AddEdit(ctl, "25", 126, 54, 110)
        self.AddLabel(ctl, "°C", 244, 58, 50)
        self.btnTempFillAll = self.AddButton(ctl, "填充全部 35 点", 16, 86, 286, 32, self.OnFillCellTemps)
        self.btnTempReset = self.AddButton(ctl, "恢复 25 °C", 16, 124, 140, 28, self.OnResetCellTemps)
        self.lblCellTempState = self.AddLabel(ctl, "", 16, 166, 286, 64, True)
        self.AddLabel(
            ctl,
            "逐点修改方法：\n"
            "1. 右侧“序号”列为固定列，不可误改；\n"
            "2. 选中或双击“温度”单元格直接输入 °C；\n"
            "3. 允许范围 -40~120 °C，越界会自动限制；\n"
            "4. 每个温点独立保存，下一周期生效；\n"
            "5. 共 35 点，发 5 帧，每帧 8 点，空余通道填 0xFF。",
            16,
            236,
            286,
            190,
            True,
        )

        grp = self.AddGroupBox(self.shtCellTemp, "温度采样点逐点编辑（35 点）", 332, 4, 850, 444)
        self.grdCellTemp = self.AddGrid(grp, 10, 24, 830, 408, self.TEMP_COUNT + 1, [130, 690])
        self.grdCellTemp.SetCell(0, 0, "序号")
        self.grdCellTemp.SetCell(1, 0, "温度（°C）")
        self.grdCellTemp.OnSetEditText = self.OnCellTempEdit
        self.PopulateCellTempGrid()

    def BuildHelpPage(self):
        grp = self.AddGroupBox(self.shtHelp, "报文映射与实测提示", 4, 4, 1188, 444)
        self.memoHelp = Memo(grp)
        self.memoHelp.Parent = grp
        self.memoHelp.Left = 12
        self.memoHelp.Top = 24
        self.memoHelp.Width = 1164
        self.memoHelp.Height = 408
        self.memoHelp.ReadOnly = True
        self.memoHelp.ScrollBars = "ssVertical"
        self.memoHelp.WordWrap = True
        self.memoHelp.Lines.Assign([
            "BMS CAN 模拟器 | TC1013 · CAN1 · Classic CAN · 500 kbit/s",
            "",
            "一、IVT-S 模拟报文（标准帧，DLC=6）",
            "  0x521  IVT_Msg_Result_I   ：电流，单位 mA，充电为正、放电为负",
            "  0x522  IVT_Msg_Result_U1  ：U1 电压，单位 mV，继电器内侧电压",
            "  0x523  IVT_Msg_Result_U2  ：U2 电压，单位 mV，继电器外侧电压",
            "  0x526  IVT_Msg_Result_W   ：功率，单位 W",
            "  0x527  IVT_Msg_Result_As  ：安秒积分，单位 As",
            "  帧布局：Byte0 为通道 ID，Byte1 高 4 位为错误标志、低 4 位为消息计数，Byte2~5 为 32 位有符号大端数值。",
            "",
            "二、单体电压模拟",
            "  BMS_HCU_CELLV_01 ~ CELLV_27，扩展帧，每帧 4 个 16 位大端电压值，单位 mV，共 105 节。",
            "  首帧 ID = 0x180050F3，后续每帧 ID 增加 0x00010000；未使用通道发 0xFFFF。",
            "",
            "三、温度模拟",
            "  BMS_HCU_CELLT_01 ~ CELLT_05，扩展帧，每帧 8 个 8 位温度值，共 35 点。",
            "  编码原始值 = 温度(°C) + 40；首帧 ID = 0x185050F3，后续每帧 ID 增加 0x00010000；未使用通道发 0xFF。",
            "",
            "四、实测注意事项",
            "  1. 被测 BMS 如果也会发送相同的 BMS_HCU_CELLV/CELLT ID，请取消顶部“发送单体电压帧”或“发送温度帧”，避免总线仲裁冲突。",
            "  2. 首次连接先确认通道为 TC1013 CAN1、Classic CAN、500 kbit/s、CAN FD 关闭。",
            "  3. 修改任意物理量后无需停止发送，下一发送周期自动采用新值。",
            "  4. 停止发送可用于验证 BMS 的通讯丢帧与超时逻辑。",
            "  5. 安秒积分仅在本软件内部累计，清零只影响模拟器发送值，不改变 IVT-S 实物。",
        ])

    def BuildBottom(self):
        grpPreset = self.AddGroupBox(self, "快速验证工况（点击会重置下方参数）", 8, 646, 600, 108)
        self.AddButton(grpPreset, "正常工况", 12, 34, 100, 32, self.ApplyNormal)
        self.AddButton(grpPreset, "L3过压 4300mV", 118, 34, 120, 32, self.ApplyOverVoltage)
        self.AddButton(grpPreset, "L3欠压 2700mV", 244, 34, 120, 32, self.ApplyUnderVoltage)
        self.AddButton(grpPreset, "L3过温 60°C", 370, 34, 110, 32, self.ApplyOverTemp)
        self.AddButton(grpPreset, "过流 170A", 486, 34, 100, 32, self.ApplyOverCurrent)

        grpStatus = self.AddGroupBox(self, "实时发送状态", 616, 646, 592, 108)
        self.lblStats = self.AddLabel(grpStatus, "", 14, 24, 564, 24)
        self.lblPreview = self.AddLabel(grpStatus, "", 14, 50, 564, 48, True)

    # ------------------------------------------------------------------
    # Initialisation and parsing helpers
    # ------------------------------------------------------------------

    def ParseInt(self, edit, default, low, high):
        try:
            value = int(float(edit.Text.strip()))
        except Exception:
            return default
        if value < low:
            return low
        if value > high:
            return high
        return value

    def ParseFloat(self, edit, default, low, high):
        try:
            value = float(edit.Text.strip())
        except Exception:
            return default
        if value < low:
            return low
        if value > high:
            return high
        return value

    def SetCheckbox(self, checkbox, checked):
        checkbox.Checked = bool(checked)
        checkbox.State = "cbChecked" if checked else "cbUnchecked"

    def PopulateCellVoltageGrid(self):
        for idx in range(self.CELL_COUNT):
            self.grdCellVolt.SetCell(0, idx + 1, "Cell %d" % (idx + 1))
            self.grdCellVolt.SetCell(1, idx + 1, str(self.FCellVoltages[idx]))
        self.UpdateCellVoltageSummary()

    def RefreshCellVoltageGrid(self):
        for idx in range(self.CELL_COUNT):
            self.grdCellVolt.SetCell(1, idx + 1, str(self.FCellVoltages[idx]))
        self.UpdateCellVoltageSummary()

    def PopulateCellTempGrid(self):
        for idx in range(self.TEMP_COUNT):
            self.grdCellTemp.SetCell(0, idx + 1, "Temp %d" % (idx + 1))
            self.grdCellTemp.SetCell(1, idx + 1, str(self.FCellTemps[idx]))
        self.UpdateCellTempSummary()

    def RefreshCellTempGrid(self):
        for idx in range(self.TEMP_COUNT):
            self.grdCellTemp.SetCell(1, idx + 1, str(self.FCellTemps[idx]))
        self.UpdateCellTempSummary()

    def UpdateCellVoltageSummary(self):
        min_v = min(self.FCellVoltages)
        max_v = max(self.FCellVoltages)
        changed = sum(1 for v in self.FCellVoltages if v != 3700)
        self.lblCellVoltState.Caption = (
            "当前 105 节：最小 %d mV，最大 %d mV\n非默认值点数：%d" % (min_v, max_v, changed)
        )

    def UpdateCellTempSummary(self):
        min_t = min(self.FCellTemps)
        max_t = max(self.FCellTemps)
        changed = sum(1 for v in self.FCellTemps if v != 25)
        self.lblCellTempState.Caption = (
            "当前 35 点：最小 %d °C，最大 %d °C\n非默认值点数：%d" % (min_t, max_t, changed)
        )

    # ------------------------------------------------------------------
    # Connection and timer
    # ------------------------------------------------------------------

    def OnConnectClick(self, sender):
        self.FChannelIndex = self.ParseInt(self.edtChannel, 1, 1, 32) - 1
        if app.is_connected():
            self.lblConnState.Caption = "状态：已连接"
            self.log_hint("TSMaster 已连接")
            return
        if 0 == app.connect():
            self.lblConnState.Caption = "状态：已连接，等待开始发送"
            self.log_ok("TC1013 / TSMaster 已连接")
        else:
            self.lblConnState.Caption = "状态：连接失败（检查 TC1013 与通道映射）"
            self.log_error("连接失败，请检查 TC1013 和 TSMaster 硬件映射")

    def OnClosePanelClick(self, sender):
        self.StopTimer()
        if app.is_connected():
            app.disconnect()
        self.log_hint("BMS CAN 模拟器面板已关闭")
        self.Close()

    def OnDisconnectClick(self, sender):
        self.StopTimer()
        if app.is_connected():
            app.disconnect()
        self.lblConnState.Caption = "状态：未连接"
        self.log_hint("TSMaster 已断开")

    def OnStartClick(self, sender):
        if not app.is_connected():
            if 0 != app.connect():
                self.log_error("尚未连接 TC1013，无法开始发送")
                self.lblConnState.Caption = "状态：未连接"
                return
        self.FChannelIndex = self.ParseInt(self.edtChannel, 1, 1, 32) - 1
        cycle_ms = self.ParseInt(self.edtCycleMs, 100, 20, 1000)
        self.FTimer.Interval = cycle_ms
        self.FRunning = True
        self.FTimer.Enabled = True
        self.lblConnState.Caption = "状态：正在周期发送"
        self.log_ok("开始发送，周期 %d ms" % cycle_ms)

    def OnStopClick(self, sender):
        self.StopTimer()
        self.lblConnState.Caption = "状态：已停止发送"
        self.log_hint("已停止周期发送")
        self.UpdateStatistics()

    def StopTimer(self):
        self.FRunning = False
        self.FTimer.Enabled = False

    def OnTimer(self, sender):
        if not self.FRunning or not app.is_connected():
            return
        try:
            cycle_ms = self.ParseInt(self.edtCycleMs, 100, 20, 1000)
            if self.FTimer.Interval != cycle_ms:
                self.FTimer.Interval = cycle_ms
            self.FChannelIndex = self.ParseInt(self.edtChannel, 1, 1, 32) - 1
            self.SendAllFrames(cycle_ms)
        except Exception as ex:
            self.FErrorCount += 1
            self.lblConnState.Caption = "状态：发送异常"
            self.log_error(str(ex))

    # ------------------------------------------------------------------
    # IVT-S values and sending
    # ------------------------------------------------------------------

    def OnAutoModeClick(self, sender):
        self.UpdateAutoModes()
        self.UpdateIvtPreview()

    def UpdateAutoModes(self):
        self.edtPower.Enabled = not self.chkAutoPower.Checked
        self.edtChargeAs.Enabled = not self.chkAutoAs.Checked

    def ReadIvtSettings(self):
        current_a = self.ParseFloat(self.edtCurrent, 0.0, -1000.0, 1000.0)
        u1_v = self.ParseFloat(self.edtU1, 388.5, -10000.0, 10000.0)
        u2_v = self.ParseFloat(self.edtU2, 388.5, -10000.0, 10000.0)

        if self.chkAutoPower.Checked:
            power_w = int(round(u1_v * current_a))
        else:
            power_w = self.ParseInt(self.edtPower, 0, -2147483648, 2147483647)

        if self.chkAutoAs.Checked:
            charge_as = int(round(max(-2147483648.0, min(2147483647.0, self.FChargeAs))))
        else:
            charge_as = self.ParseInt(self.edtChargeAs, 0, -2147483648, 2147483647)

        return current_a, u1_v, u2_v, power_w, charge_as

    def UpdateIvtPreview(self):
        current_a, u1_v, u2_v, power_w, charge_as = self.ReadIvtSettings()
        if self.chkAutoPower.Checked:
            self.edtPower.Text = str(power_w)
        if self.chkAutoAs.Checked:
            self.edtChargeAs.Text = str(charge_as)

        error_state = "错误位置 1" if self.chkIvtError.Checked else "正常"
        frame_state = "I=%s  U1=%s  U2=%s  W=%s  As=%s" % (
            "开" if self.chkIvtI.Checked else "关",
            "开" if self.chkIvtU1.Checked else "关",
            "开" if self.chkIvtU2.Checked else "关",
            "开" if self.chkIvtW.Checked else "关",
            "开" if self.chkIvtAs.Checked else "关",
        )
        self.lblIvtPreview.Caption = (
            "I=%.3f A | U1=%.3f V | U2=%.3f V | P=%d W | As=%d As | 标志=%s\n%s"
            % (current_a, u1_v, u2_v, power_w, charge_as, error_state, frame_state)
        )
        self.lblPreview.Caption = (
            "I=%.1fA  U1=%.1fV  U2=%.1fV  P=%dW  As=%dAs\n帧：%s | %s"
            % (current_a, u1_v, u2_v, power_w, charge_as, frame_state, error_state)
        )

    def OnResetAsClick(self, sender):
        self.FChargeAs = 0.0
        self.edtChargeAs.Text = "0"
        self.log_hint("安秒积分已清零")
        self.UpdateStatistics()

    def SendAllFrames(self, cycle_ms):
        current_a = self.ParseFloat(self.edtCurrent, 0.0, -1000.0, 1000.0)
        if self.chkAutoAs.Checked:
            self.FChargeAs += current_a * float(cycle_ms) / 1000.0

        current_a, u1_v, u2_v, power_w, charge_as = self.ReadIvtSettings()
        self.SendIvtFrames(current_a, u1_v, u2_v, power_w, charge_as)

        if self.chkSendCellVolt.Checked:
            self.SendCellVoltageFrames()
        if self.chkSendCellTemp.Checked:
            self.SendCellTemperatureFrames()

        self.FCycleCount += 1
        self.UpdateStatistics()

    def SendIvtFrames(self, current_a, u1_v, u2_v, power_w, charge_as):
        current_ma = int(round(current_a * 1000.0))
        u1_mv = int(round(u1_v * 1000.0))
        u2_mv = int(round(u2_v * 1000.0))

        if self.chkIvtI.Checked:
            self.SendIvtFrame(0x521, 0, current_ma)
        if self.chkIvtU1.Checked:
            self.SendIvtFrame(0x522, 1, u1_mv)
        if self.chkIvtU2.Checked:
            self.SendIvtFrame(0x523, 2, u2_mv)
        if self.chkIvtW.Checked:
            self.SendIvtFrame(0x526, 5, power_w)
        if self.chkIvtAs.Checked:
            self.SendIvtFrame(0x527, 6, charge_as)

    def SendIvtFrame(self, can_id, ivt_id, raw_value):
        raw_value = max(-2147483648, min(2147483647, int(raw_value)))
        count = self.FIvtCounters.get(can_id, 0) & 0x0F
        self.FIvtCounters[can_id] = (count + 1) & 0x0F
        flags = 0xF0 if self.chkIvtError.Checked else 0x00
        payload = [ivt_id & 0xFF, (flags | count) & 0xFF]
        value_u32 = raw_value & 0xFFFFFFFF
        payload.extend([
            (value_u32 >> 24) & 0xFF,
            (value_u32 >> 16) & 0xFF,
            (value_u32 >> 8) & 0xFF,
            value_u32 & 0xFF,
        ])
        self.TransmitRaw(can_id, 6, payload, True)

    # ------------------------------------------------------------------
    # Cell voltage and temperature frames
    # ------------------------------------------------------------------

    def SendCellVoltageFrames(self):
        frame_count = (self.CELL_COUNT + 3) // 4
        for frame_idx in range(frame_count):
            data = []
            for lane in range(4):
                cell_idx = frame_idx * 4 + lane
                if cell_idx >= self.CELL_COUNT:
                    raw = 0xFFFF
                else:
                    mv = max(self.CELL_VOLT_MIN, min(self.CELL_VOLT_MAX, int(self.FCellVoltages[cell_idx])))
                    raw = mv
                data.append((raw >> 8) & 0xFF)
                data.append(raw & 0xFF)
            can_id = 0x180050F3 + frame_idx * 0x00010000
            self.TransmitRaw(can_id, 8, data, False)

    def SendCellTemperatureFrames(self):
        frame_count = (self.TEMP_COUNT + 7) // 8
        for frame_idx in range(frame_count):
            data = []
            for lane in range(8):
                temp_idx = frame_idx * 8 + lane
                if temp_idx >= self.TEMP_COUNT:
                    raw = 0xFF
                else:
                    temp_c = max(self.TEMP_MIN, min(self.TEMP_MAX, int(self.FCellTemps[temp_idx])))
                    raw = max(0, min(255, temp_c + 40))
                data.append(raw)
            can_id = 0x185050F3 + frame_idx * 0x00010000
            self.TransmitRaw(can_id, 8, data, False)

    def TransmitRaw(self, can_id, dlc, data, is_std):
        can = RawCAN(can_id, dlc)
        can.is_data = True
        can.is_std = is_std
        can.is_edl = False
        can.idx_chn = self.FChannelIndex
        can.data = data
        if 0 != com.transmit_can_async(can):
            self.FErrorCount += 1
        else:
            self.FFrameCount += 1

    # ------------------------------------------------------------------
    # Table edits and fill actions
    # ------------------------------------------------------------------

    def OnCellVoltEdit(self, sender, col, row, value):
        if col != 1 or row < 1 or row > self.CELL_COUNT:
            return
        old_value = self.FCellVoltages[row - 1]
        try:
            parsed = int(round(float(str(value).strip())))
        except Exception:
            self.grdCellVolt.SetCell(col, row, str(old_value))
            self.log_hint("单体电压输入无效，已恢复 Cell %d = %d mV" % (row, old_value))
            return
        new_value = max(self.CELL_VOLT_MIN, min(self.CELL_VOLT_MAX, parsed))
        self.FCellVoltages[row - 1] = new_value
        self.grdCellVolt.SetCell(col, row, str(new_value))
        self.UpdateCellVoltageSummary()
        if new_value != parsed:
            self.log_hint("Cell %d 电压超出范围，已限制为 %d mV" % (row, new_value))
        else:
            self.log_hint("Cell %d 单体电压 = %d mV" % (row, new_value))

    def OnCellTempEdit(self, sender, col, row, value):
        if col != 1 or row < 1 or row > self.TEMP_COUNT:
            return
        old_value = self.FCellTemps[row - 1]
        try:
            parsed = int(round(float(str(value).strip())))
        except Exception:
            self.grdCellTemp.SetCell(col, row, str(old_value))
            self.log_hint("温度输入无效，已恢复 Temp %d = %d °C" % (row, old_value))
            return
        new_value = max(self.TEMP_MIN, min(self.TEMP_MAX, parsed))
        self.FCellTemps[row - 1] = new_value
        self.grdCellTemp.SetCell(col, row, str(new_value))
        self.UpdateCellTempSummary()
        if new_value != parsed:
            self.log_hint("Temp %d 温度超出范围，已限制为 %d °C" % (row, new_value))
        else:
            self.log_hint("Temp %d 温度 = %d °C" % (row, new_value))

    def OnFillCellVoltages(self, sender=None):
        value = self.ParseInt(self.edtBaseCellVolt, 3700, self.CELL_VOLT_MIN, self.CELL_VOLT_MAX)
        self.edtBaseCellVolt.Text = str(value)
        self.FCellVoltages = [value for _ in range(self.CELL_COUNT)]
        self.RefreshCellVoltageGrid()
        self.log_hint("已将 105 节单体电压全部填充为 %d mV" % value)

    def OnFillCellTemps(self, sender=None):
        value = self.ParseInt(self.edtBaseCellTemp, 25, self.TEMP_MIN, self.TEMP_MAX)
        self.edtBaseCellTemp.Text = str(value)
        self.FCellTemps = [value for _ in range(self.TEMP_COUNT)]
        self.RefreshCellTempGrid()
        self.log_hint("已将 35 个温度点全部填充为 %d °C" % value)

    def OnResetCellVoltages(self, sender=None):
        self.edtBaseCellVolt.Text = "3700"
        self.FCellVoltages = [3700 for _ in range(self.CELL_COUNT)]
        self.RefreshCellVoltageGrid()
        self.log_hint("105 节单体电压已恢复为 3700 mV")

    def OnResetCellTemps(self, sender=None):
        self.edtBaseCellTemp.Text = "25"
        self.FCellTemps = [25 for _ in range(self.TEMP_COUNT)]
        self.RefreshCellTempGrid()
        self.log_hint("35 个温度点已恢复为 25 °C")

    def SetCellVoltage(self, index, value):
        self.FCellVoltages[index - 1] = max(self.CELL_VOLT_MIN, min(self.CELL_VOLT_MAX, value))
        self.grdCellVolt.SetCell(1, index, str(self.FCellVoltages[index - 1]))
        self.UpdateCellVoltageSummary()

    def SetCellTemp(self, index, value):
        self.FCellTemps[index - 1] = max(self.TEMP_MIN, min(self.TEMP_MAX, value))
        self.grdCellTemp.SetCell(1, index, str(self.FCellTemps[index - 1]))
        self.UpdateCellTempSummary()

    # ------------------------------------------------------------------
    # Quick presets and status display
    # ------------------------------------------------------------------

    def ResetToNormal(self):
        self.edtCycleMs.Text = "100"
        self.edtCurrent.Text = "0"
        self.edtU1.Text = "388.5"
        self.edtU2.Text = "388.5"
        self.edtPower.Text = "0"
        self.edtChargeAs.Text = "0"
        self.edtBaseCellVolt.Text = "3700"
        self.edtBaseCellTemp.Text = "25"
        self.FChargeAs = 0.0
        self.FCellVoltages = [3700 for _ in range(self.CELL_COUNT)]
        self.FCellTemps = [25 for _ in range(self.TEMP_COUNT)]

        self.SetCheckbox(self.chkSendCellVolt, True)
        self.SetCheckbox(self.chkSendCellTemp, True)
        self.SetCheckbox(self.chkIvtI, True)
        self.SetCheckbox(self.chkIvtU1, True)
        self.SetCheckbox(self.chkIvtU2, True)
        self.SetCheckbox(self.chkIvtW, True)
        self.SetCheckbox(self.chkIvtAs, True)
        self.SetCheckbox(self.chkAutoPower, True)
        self.SetCheckbox(self.chkAutoAs, True)
        self.SetCheckbox(self.chkIvtError, False)

        self.RefreshCellVoltageGrid()
        self.RefreshCellTempGrid()
        self.UpdateAutoModes()
        self.UpdateStatistics()
        self.pgTabs.ActivePageIndex = 0

    def ApplyNormal(self, sender=None):
        self.ResetToNormal()
        self.pgTabs.ActivePageIndex = 0
        self.log_hint("已应用正常工况：105 节 3700 mV，35 点 25 °C，电流 0 A")

    def ApplyOverVoltage(self, sender=None):
        self.ResetToNormal()
        self.SetCellVoltage(1, 4300)
        self.pgTabs.ActivePageIndex = 1
        self.log_hint("已应用 L3 单体过压：Cell 1 = 4300 mV")

    def ApplyUnderVoltage(self, sender=None):
        self.ResetToNormal()
        self.SetCellVoltage(1, 2700)
        self.pgTabs.ActivePageIndex = 1
        self.log_hint("已应用 L3 单体欠压：Cell 1 = 2700 mV")

    def ApplyOverTemp(self, sender=None):
        self.ResetToNormal()
        self.SetCellTemp(1, 60)
        self.pgTabs.ActivePageIndex = 2
        self.log_hint("已应用 L3 过温：Temp 1 = 60 °C")

    def ApplyOverCurrent(self, sender=None):
        self.ResetToNormal()
        self.edtCurrent.Text = "170"
        self.pgTabs.ActivePageIndex = 0
        self.UpdateStatistics()
        self.log_hint("已应用充电过流：PackCurrent = 170 A")

    def UpdateStatistics(self):
        self.lblStats.Caption = (
            "周期 %d ms | 周期计数 %d | 累计帧 %d | 失败帧 %d | 自动积分 %.3f As"
            % (
                self.FTimer.Interval,
                self.FCycleCount,
                self.FFrameCount,
                self.FErrorCount,
                self.FChargeAs,
            )
        )
        self.UpdateIvtPreview()


if __name__ == "__main__":
    try:
        BMS_CAN_Simulator()
        Application.Run()
    except SystemExit:
        pass
