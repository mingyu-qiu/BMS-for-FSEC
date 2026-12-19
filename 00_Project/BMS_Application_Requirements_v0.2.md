# FSEC BMS 应用层功能需求

## 文档状态：Draft

| 项目 | 内容 |
|---|---|
| 文档编号 | BMS-REQ-APP-001 |
| 版本 | V0.3 |
| 日期 | 2026-12-16 |
| 适用范围 | BMS 应用层、Simulink `BMS_Core`、与 `BMS_Comm` 的应用接口 |
| 目标硬件 | STM32H7 系列 |
| 当前阶段 | 初稿，待团队逐项评审 |

需求状态说明：

- **已确认**：已经由项目需求或团队决策确认。
- **现有实现**：当前 Simulink 模型已有类似逻辑，需要评审固化。
- **建议**：初版提出，待确认后成为正式需求。
- **待确认**：功能方向明确，但阈值、接口或策略尚未确定。

## 1. 目的与范围

本文档定义 FSEC BMS 应用层应实现的电池状态采集、SOC 估算、运行状态机、接触器控制、预充判断、保护、充电、风扇、通信和故障处理功能。

应用层位于 `BMS_Core`，只处理归一化后的物理信号。CAN 驱动、原始帧缓存和 DBC Pack/Unpack 由 BSW 与 `BMS_Comm` 负责；绝缘检测和绝缘保护由 Bender 模块独立完成。

## 2. 系统边界

```text
Cell voltage/temperature
IVT-S current, U1, U2, power, As
VCU request
Charger status
        │
        ▼
BMS_Comm / BMS_BSW
        │ normalized signals + validity
        ▼
BMS_Core Application
        │
        ├─ BMS state
        ├─ contactor and precharge commands
        ├─ fan command
        ├─ charge voltage/current request
        ├─ fault summary（AlmLevel / FatalFlt）
        └─ power derate factors
        │
        ▼
BMS_Comm / BMS_BSW
```

## 3. 已确认的输入约束

| 项目 | 约束 |
|---|---|
| 电池配置 | 35 个电压采集点，每点 3 串，共 105 路单体电压（`cst_CellVoltNum=105`） |
| 温度采集 | 35 个温度采集点（`cst_CellTempNum=35`） |
| 电流传感器 | Isabellenhuette IVT-S |
| IVT-S 电流 | 32 位有符号，充电为正、放电为负 |
| IVT-S U1 | 主继电器内侧电池电压，用于总压和预充内侧电压 |
| IVT-S U2 | 主继电器外侧负载电压，用于辅助预充差压判断 |
| IVT-S W/As | 功率和安秒积分由传感器计算，应用层使用或转发 |
| BMS 核心周期 | 初步 100 ms |
| 告警等级 | 0=无告警，1=1 级（最轻），2=2 级，3=3 级（最严重），不定义 4 级 |
| 瞬态过流 | 不在 100 ms 应用层核心中实现 |
| 绝缘保护 | 由 Bender 独立完成，BMS 应用层不重复判断 |

## 4. 非目标（V1）

| 非目标 | 原因 |
|---|---|
| 在应用层实现瞬态过流保护 | 100 ms 调度无法可靠捕获短时冲击，需硬件或独立快速保护 |
| 实现绝缘电阻检测和绝缘保护 | 由 Bender 模块承担 |
| 实现 CAN 原始帧驱动和 DBC 位域解析 | 由 BSP/BSW 和 BMS_Comm 负责 |
| 实现 UDS/XCP/Bootloader | 由底层通信和独立 Bootloader 负责 |
| 在本版本实现主动均衡 | 当前模型和硬件接口尚未定义 |
| 在本版本实现在线 SOH 辨识 | 当前模型只规划 SOC 和 SOH 输出，SOH 算法尚未确定 |

## 5. 外部接口

### 5.1 应用层输入

| 信号 | 单位 | 数据范围 | 来源 | 说明 |
|---|---|---|---|---|
| `CellVolt` | mV | 0~5000 | BMS_Comm | 105 路单体电压数组 |
| `CellTemp` | degC | -40~120 | BMS_Comm | 35 路温度数组 |
| `CellVoltValid` | bool | 0/1 | BMS_Comm | 单体电压测量数据有效 |
| `CellTempValid` | bool | 0/1 | BMS_Comm | 单体温度测量数据有效 |
| `PackCurrent` | A | -1000~1000 | IVT-S | 充电为正、放电为负 |
| `RlyInsideVolt` | V | 0~900 | IVT-S U1 | 主继电器内侧电压 |
| `RlyOutsideVolt` | V | 0~900 | IVT-S U2 | 主继电器外侧电压 |
| `PackPower` | W | 32 位有符号 | IVT-S W | 传感器计算功率，可在通信层按需换算为 kW |
| `PackChargeAs` | As | 32 位有符号 | IVT-S As | 安秒积分，换算 Ah 需除以 3600 |
| `IVTDataValid` | bool | 0/1 | BMS_Comm | IVT-S 测量数据有效 |
| `VCUReq` | enum | Standby/Charge/Run | VCU 报文 | 上层工作请求 |
| `ChargerAvailable` | bool | 0/1 | CCS_STATUS | 充电机在线状态 |
| `CANRxTimeout` | bool | 0/1 | BMS_Comm_Status | 关键报文超时 |
| `CANRxMsgCount` | count | 0~15 | BMS_Comm_Status | IVT-S 丢帧检测 |
| `InitSOC` | % | 0~100 | NVM/策略 | 上电或重初始化 SOC |

> `SensorDataValid` 不是外部输入。`BMS_Core` 顶层生成：`SensorDataValid = CellDataValid && IVTDataValid`，其中 `CellDataValid = CellVoltValid && CellTempValid`。

### 5.2 应用层输出

| 信号 | 单位 | 数据范围 | 说明 |
|---|---|---|---|
| `BMSState` | enum | Standby/Charge/Run/Error | BMS 主状态 |
| `HVState` | enum | Off/Init/On | 高压接触器状态 |
| `NegRlyCmd` | bool | 0/1 | 主负继电器控制 |
| `PrechgRlyCmd` | bool | 0/1 | 预充继电器控制 |
| `PosRlyCmd` | bool | 0/1 | 主正继电器控制 |
| `FanCmd` | bool | 0/1 | 冷却风扇控制 |
| `ChgReqVolt` | V | 0~600 | 充电请求电压，具体范围待确认 |
| `ChgReqCurr` | A | 0~100 | 充电请求电流，具体范围待确认 |
| `SOC` | % | 0~100 | 荷电状态 |
| `SOH` | % | 0~100 | 健康状态，算法待确认 |
| `FltSummary` | struct/bitfield | - | 故障状态汇总 |
| `AlmLevel` | uint8 | 0~3 | 全局最高告警等级 |
| `FatalFlt` | bool | 0/1 | 3 级严重故障汇总，触发 `Error` 和下高压 |
| `ChgPowerDerateFactor` | single | 0~1 | 充电/回馈功率降额系数 |
| `DischgPowerDerateFactor` | single | 0~1 | 放电/驱动功率降额系数 |
| `PrechgFlt` | bool | 0/1 | 预充失败 |
| `CellVoltHighFlt` | bool | 0/1 | 单体过压故障 |
| `CellVoltLowFlt` | bool | 0/1 | 单体欠压故障 |
| `CellTempHighFlt` | bool | 0/1 | 高温故障 |
| `CellTempLowFlt` | bool | 0/1 | 低温故障 |
| `ChgCurrHighFlt` | bool | 0/1 | 持续充电过流 |
| `DischgCurrHighFlt` | bool | 0/1 | 持续放电过流 |
| `VoltSensorFlt` | bool | 0/1 | 电压测量一致性故障 |
| `CANRxTimeout` | bool | 0/1 | CAN 通信超时故障 |

## 6. 功能需求

### 6.1 数据采集与有效性

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_001` | 已确认 | BMS 应用层应以 100 ms 固定周期执行核心控制算法。 | 模型步长检查、WCET 测量 |
| `REQ_BMS_APP_002` | 已确认 | BMS 应用层应接收并处理 105 路单体电压。 | MIL、HIL、通道注入 |
| `REQ_BMS_APP_003` | 已确认 | BMS 应用层应接收并处理 35 路温度。 | MIL、HIL、通道注入 |
| `REQ_BMS_APP_004` | 已确认 | 当 IVT-S 电流帧有效时，BMS 应用层应使用充电为正、放电为负的电流值。 | 台架正反向电流测试 |
| `REQ_BMS_APP_005` | 已确认 | BMS 应用层应分别接收 IVT-S U1 继电器内侧电压和 U2 继电器外侧电压。 | 电压源台架测试 |
| `REQ_BMS_APP_006` | 已确认 | 当 IVT-S 功率结果有效时，BMS 应用层应接收功率值用于监视或能量计算。 | CAN 报文注入 |
| `REQ_BMS_APP_007` | 已确认 | 当 IVT-S 安秒积分有效时，BMS 应用层应接收 `PackChargeAs`，并可按 `Ah = As / 3600` 换算。 | 数值注入与计算核对 |
| `REQ_BMS_APP_008` | 建议 | 若任一关键测量帧错误位有效或消息计数不连续，则 BMS 应用层应将该测量标记为无效并禁止依赖该测量的保护判定。 | 故障位和丢帧注入 |
| `REQ_BMS_APP_009` | 建议 | BMS 应用层应计算单体电压最大值、最小值、平均值、最大值索引和最小值索引。 | MIL 边界输入 |
| `REQ_BMS_APP_010` | 建议 | BMS 应用层应计算温度最大值、最小值和对应通道编号。 | MIL 边界输入 |

### 6.2 SOC 估算

当前模型使用安时积分，并根据 `InitSOC` 和 `RealCapacity` 初始化容量。SOH 和 OCV 修正尚未实现。

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_011` | 现有实现 | 当应用层初始化时，SOC 应以 `InitSOC` 对应的安时容量作为积分初值。 | 初始化测试 |
| `REQ_BMS_APP_012` | 现有实现 | BMS 应用层应根据 `PackCurrent` 对时间积分，充电增加 SOC，放电降低 SOC。 | MIL 电流积分测试 |
| `REQ_BMS_APP_013` | 建议 | BMS 应用层应将 SOC 限制在 0%~100%。 | 上下边界测试 |
| `REQ_BMS_APP_014` | 待确认 | 若电流或容量数据无效，则 BMS 应用层应保持 SOC 或进入降级状态，而不是继续积分错误数据。 | 故障注入 |
| `REQ_BMS_APP_015` | 待确认 | BMS 应用层应定义 SOC 的 OCV 修正、静置修正和 SOH 修正策略。 | 台架与工况测试 |

### 6.3 工作状态机

主状态机与高压建压过程分离。主状态用于表示 BMS 当前业务模式，高压状态用于表示接触器建压过程。预充不作为独立主状态，而是包含在 `HVState` 的 `Init` 过程中。

主状态机的详细 EARS 需求、Stateflow 实现映射和覆盖率验收准则见 `03_Firmware/App/Simulink/Requirement/Document/BMS_Core_MainStateMachine_Requirements.md`。

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_016` | 现有实现 | 上电或复位后，BMS 应用层应进入 `Standby`，所有继电器命令默认为断开，充电电流请求为 0。 | 初始化状态测试 |
| `REQ_BMS_APP_017` | 现有实现 | 当 VCU 请求 Run、无阻止高压的故障且预充已完成时，BMS 主状态应进入 Run。 | 状态迁移测试 |
| `REQ_BMS_APP_018` | 现有实现 | 当 VCU 请求 Charge、无阻止充电的故障、单体最高电压满足充电启动条件且预充已完成时，BMS 主状态应进入 Charge。 | 状态迁移测试 |
| `REQ_BMS_APP_019` | 现有实现 | 若任一阻止高压运行的故障有效，则 BMS 应进入 Error 状态并请求断开接触器。 | 故障注入与 HIL |
| `REQ_BMS_APP_020` | 待确认 | BMS 应定义 Error 状态的锁存、故障消失后的恢复和人工复位条件。 | 故障恢复测试 |
| `REQ_BMS_APP_021` | 建议 | 当 VCU 请求无效或缺失时，BMS 应进入或保持 Standby，不得进入 Run 或 Charge。 | 请求丢失测试 |
| `REQ_BMS_APP_022` | 建议 | BMS 应保证 Standby、Charge 和 Run 状态不会同时激活。 | 状态覆盖测试 |

#### 6.3.1 主状态定义

| 主状态 | 含义 | 允许的高压状态 | 进入后默认输出 |
|---|---|---|---|
| `Init` | 上电瞬态，仅在输入和接触器命令初始化完成前存在 | Off | 全部继电器断开，充电请求 0 |
| `Standby` | BMS 在线但未进入高压运行 | Off 或 Init | 全部继电器断开，充电请求 0；可启动建压流程 |
| `Run` | 车辆允许放电运行 | On | 主负、主正闭合，预充断开 |
| `Charge` | BMS 允许充电，包含 Init/CC/CV/Complete 子状态 | On | 主负、主正闭合，预充断开 |
| `Error` | 故障状态，禁止高压运行和充电 | Off | 全部继电器断开，充电请求 0 |

约束：

- `Init` 是短时初始化状态，初始化完成后必须进入 `Standby`。
- `Precharge` 不单独作为主状态；建压期间主状态保持 `Standby`，`HVState=Init`。
- `Run` 和 `Charge` 都要求 `HVState=On`。
- `Error` 与任何其他主状态互斥。
- `Charge` 子状态为 `Charge_Init`、`Charge_CC`、`Charge_CV`、`Charge_Complete`。

#### 6.3.2 判定条件定义

| 条件 | 定义 |
|---|---|
| `VCUReqValid` | VCU 请求为 Standby、Run、Charge 或 Reset 中的合法枚举值，且对应报文未超时 |
| `SensorDataValid` | 由 `BMS_Core` 顶层生成：`CellDataValid && IVTDataValid`，即单体电压、温度与 IVT-S 测量均有效 |
| `PrechgReady` | U1、U2 有效，比例判定和绝对压差判定满足 `cal_PrechgVoltRatio` 与 `cal_PrechgDiffMax` |
| `HVReady` | 接触器完成主负→预充→主正时序，预充已断开，`HVState=On` |
| `ChgStartEnable` | `SensorDataValid`、无阻止充电故障、`CellVoltMax < cal_ChgStartVoltMax` |
| `ChgDone` | `ChgReqCurr <= (cal_ChgCCCurr / cal_ChgTermFactor)` 且持续时间超过 `cal_ChgTermTime` |
| `FatalFlt` | 任一要求断开高压的故障成立，包括持续过流、过压、欠压、高低温、预充失败、CAN 超时和电压传感器不一致 |
| `ResetReq` | 当前版本不提供软件复位；`Error` 只能通过控制器下电并重新上电自检清除，`ResetReq` 不产生清除效果 |

#### 6.3.3 状态转移优先级

每个 100 ms 周期按以下顺序仲裁，先满足的高优先级条件生效：

1. `FatalFlt`：立即进入 `Error`。
2. 非法或缺失 `VCUReqValid`：进入 `Standby`。
3. `ChgDone`：退出 `Charge` 并进入 `Standby`。
4. 请求 Run/Charge 且高压尚未建立：保持 `Standby`，启动或继续高压建压。
5. 请求 Run/Charge 且 `HVReady`：进入对应 `Run` 或 `Charge`。
6. 请求 Standby：进入 `Standby` 并执行高压断开流程。
7. 无有效转移条件：保持当前状态。

#### 6.3.4 主状态转移表

| 转移 ID | 当前状态 | 转移条件 | 目标状态 | 动作 |
|---|---|---|---|---|
| `TR_BMS_MAIN_001` | `Init` | 初始化完成 | `Standby` | 全部继电器命令置 0，`HVState=Off`，充电请求置 0 |
| `TR_BMS_MAIN_002` | `Standby` | `VCUReqValid`、`Request=Run`、无 `FatalFlt`、高压未建立 | `Standby` | `HVState=Init`，启动接触器建压流程；主状态保持 Standby |
| `TR_BMS_MAIN_003` | `Standby` | `Request=Run`、`FatalFlt=false`、`HVReady=true` | `Run` | 保持主负/主正闭合、预充断开，发布 Run 状态 |
| `TR_BMS_MAIN_004` | `Standby` | `Request=Charge`、`FatalFlt=false`、`ChgStartEnable=true`、高压未建立 | `Standby` | `HVState=Init`，启动接触器建压流程；主状态保持 Standby |
| `TR_BMS_MAIN_005` | `Standby` | `Request=Charge`、`FatalFlt=false`、`ChgStartEnable=true`、`HVReady=true` | `Charge` | 进入 `Charge_Init`，充电请求置 0 |
| `TR_BMS_MAIN_006` | `Standby` | `Request=Charge` 且 `ChgStartEnable=false` | `Standby` | 禁止建压或禁止进入 Charge，上报充电禁止原因 |
| `TR_BMS_MAIN_007` | `Run` | `Request=Standby` 或 `VCUReqValid=false` | `Standby` | 断开主正、预充和主负；`HVState=Off` |
| `TR_BMS_MAIN_008` | `Run` | `Request=Charge` | `Standby` | 不允许 Run 直接切 Charge，先断开高压并重新建压 |
| `TR_BMS_MAIN_009` | `Charge` | `Request=Standby`、`VCUReqValid=false` 或 `ChgDone=true` | `Standby` | 充电请求置 0，断开主正、预充和主负；`HVState=Off` |
| `TR_BMS_MAIN_010` | `Charge` | `Request=Run` | `Standby` | 不允许 Charge 直接切 Run，先断开高压并重新建压 |
| `TR_BMS_MAIN_011` | `Standby/Run/Charge` | `FatalFlt=true` | `Error` | 立即将全部继电器命令置 0、充电请求置 0，记录故障 |
| `TR_BMS_MAIN_012` | `Error` | 未完成下电重启或软件 `ResetReq` | `Error` | 保持故障锁存，禁止高压重新闭合 |
| `TR_BMS_MAIN_013` | `Error` | 控制器下电并重新上电自检完成，全部必需测量有效 | `Standby` | 清除锁存状态，全部继电器保持断开，等待新的 VCU 请求 |
| `TR_BMS_MAIN_014` | 任意非 Error 状态 | 高压反馈与命令不一致并超过 `cal_RlyFeedbackTimeout` | `Error` | 置位继电器故障，断开全部高压继电器命令 |

重新建压锁存规则：

- 从 `Run` 或 `Charge` 退出到 `Standby` 时，应置位 `isHVReopenRequired`。
- 当 `isHVReopenRequired=true` 时，`Standby` 只能请求断开高压，不得重新进入 `Run` 或 `Charge`。
- 只有观察到 `HVReady=false` 后才能清除 `isHVReopenRequired`，随后允许按正常建压流程重新闭合高压。
- 该规则用于防止 Run/Charge 模式切换时因接触器反馈尚未断开而复用旧高压状态。

#### 6.3.5 充电子状态转移

| 转移 ID | 当前子状态 | 转移条件 | 目标子状态 | 动作 |
|---|---|---|---|---|
| `TR_BMS_CHG_001` | 进入 `Charge` | 主负、主正闭合且预充断开 | `Charge_Init` | `ChgReqCurr=0`，初始化 CC/CV 控制状态 |
| `TR_BMS_CHG_002` | `Charge_Init` | `Request=Charge`、`CellVoltMax < cal_ChgCVVoltThd` | `Charge_CC` | `ChgReqCurr=min(cal_ChgCCCurr, cal_ChgCurrMax)` |
| `TR_BMS_CHG_003` | `Charge_Init` | `CellVoltMax >= cal_ChgCVVoltThd` | `Charge_CV` | 以允许的最小充电电流进入 CV 控制 |
| `TR_BMS_CHG_004` | `Charge_CC` | `CellVoltMax >= cal_ChgCVVoltThd` | `Charge_CV` | 按电压误差降低充电电流 |
| `TR_BMS_CHG_005` | `Charge_CV` | 每个 100 ms 周期 | `Charge_CV` | `ChgReqCurr = clamp(ChgReqCurr - cal_ChgCVGain × (CellVoltMax - cal_ChgCVVoltThd), 0, cal_ChgCurrMax)` |
| `TR_BMS_CHG_006` | `Charge_CC/CV` | `ChgDone=true` | `Charge_Complete` | 充电请求置 0，上报充电完成 |
| `TR_BMS_CHG_007` | `Charge_Complete` | 主状态进入 Standby 后 | `Charge_Init` | 清除本次充电过程状态，等待下次请求 |
| `TR_BMS_CHG_008` | 任意充电子状态 | `FatalFlt=true` | 保持当前子状态但停止输出 | 充电请求置 0；主状态立即进入 Error |

#### 6.3.6 高压建压与主状态联动

建压期间主状态保持 `Standby`，`HVState` 按以下顺序变化：

```text
Off
  │ Request=Run/Charge && no FatalFlt
  ▼
Init
  ├─ NegRlyCmd=1
  ├─ wait cal_RlyTransitionTime
  ├─ PrechgRlyCmd=1
  ├─ wait PrechgReady or cal_PrechgTimeout
  ├─ PosRlyCmd=1
  ├─ wait cal_RlyTransitionTime
  └─ PrechgRlyCmd=0
  ▼
On
```

- `HVState=On` 后，主状态才允许从 `Standby` 进入 `Run` 或 `Charge`。
- `PrechgFlt=true` 时 `HVState` 必须回到 `Off`，主状态进入 `Error`。
- 建压过程中 `Request` 无效或变为 Standby 时，接触器管理器应停止建压并断开已闭合继电器。
- 不能仅依靠命令状态判断建压成功，必须使用 U1/U2 和继电器反馈确认。

### 6.4 接触器与预充控制

当前模型预充顺序为主负继电器闭合、预充继电器闭合、外侧/内侧电压达到比例、主正闭合、预充断开。

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_023` | 现有实现 | 当 BMS 允许建立高压时，应先闭合主负继电器。 | 接触器时序测试 |
| `REQ_BMS_APP_024` | 现有实现 | 当主负继电器闭合并经过 `cal_RlyTransitionTime` 后，BMS 应闭合预充继电器。 | HIL 时序测试 |
| `REQ_BMS_APP_025` | 现有实现 | 当 `RlyOutsideVolt / RlyInsideVolt` 达到 `cal_PrechgVoltRatio` 后，BMS 应闭合主正继电器。 | 电压斜坡测试 |
| `REQ_BMS_APP_026` | 现有实现 | 当主正继电器闭合并经过 `cal_RlyTransitionTime` 后，BMS 应断开预充继电器并将高压状态置为 On。 | 接触器时序测试 |
| `REQ_BMS_APP_027` | 现有实现 | 若预充在 `cal_PrechgTimeout` 内未完成，则 BMS 应置位 `PrechgFlt` 并断开所有高压继电器。 | 预充超时测试 |
| `REQ_BMS_APP_028` | 现有实现 | 当 BMS 请求 Standby 或检测到阻止高压运行的故障时，应断开主正、预充和主负继电器。 | 故障断开测试 |
| `REQ_BMS_APP_029` | 建议 | BMS 不应同时输出相互冲突的继电器闭合和断开命令。 | 所有状态组合测试 |
| `REQ_BMS_APP_030` | 待确认 | 预充判断是否应同时要求电压比例和绝对压差满足阈值。 | 预充失败/成功边界测试 |
| `REQ_BMS_APP_031` | 建议 | U1 或 U2 无效时，BMS 不得根据该电压判定预充成功。 | 传感器故障注入 |

### 6.5 保护与故障

本节是 BMS 应用层故障管理的唯一需求入口，包含故障数据流、三级告警定义、阈值、降额动作、数据有效性、锁存恢复、DBC 映射和模型实现说明。

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_032` | 现有实现 | 当持续充电或放电电流超过对应阈值并维持超过 `cal_FltDebounceTime` 时，BMS 应置位对应过流故障。 | 持续过流测试 |
| `REQ_BMS_APP_033` | 现有实现 | 当单体电压最大值超过相应分级阈值并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellVoltHighFlt` 并输出对应 `AlmLevel`。 | 过压边界测试 |
| `REQ_BMS_APP_034` | 现有实现 | 当单体电压最小值低于相应分级阈值并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellVoltLowFlt` 并输出对应 `AlmLevel`。 | 欠压边界测试 |
| `REQ_BMS_APP_035` | 现有实现 | 当最高温度超过相应分级阈值并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellTempHighFlt` 并输出对应 `AlmLevel`。 | 高温边界测试 |
| `REQ_BMS_APP_036` | 现有实现 | 当最低温度低于相应分级阈值并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellTempLowFlt` 并输出对应 `AlmLevel`。 | 低温边界测试 |
| `REQ_BMS_APP_037` | 现有实现 | 当单体电压总和与 IVT-S U1 内侧电压差超过 `cal_VoltSensorDiffMax` 并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `VoltSensorFlt`。 | 电压一致性故障注入 |
| `REQ_BMS_APP_038` | 现有实现 | 当关键 CAN 报文超过 `cal_CANRxTimeout` 未更新时，BMS 应置位 `CANRxTimeout`。 | CAN 超时测试 |
| `REQ_BMS_APP_039` | 现有实现 | BMS 应输出统一的 `AlmLevel`（0~3）、`FatalFlt` 和 `Bus_FaultManagement`，全局等级取各分项等级的最大值。 | 故障汇总测试 |
| `REQ_BMS_APP_040` | 已确认 | BMS 应用层不应实现瞬态过流保护，也不应依赖 100 ms 调度检测持续时间远小于 100 ms 的故障。 | 需求审查 |
| `REQ_BMS_APP_041` | 已确认 | BMS 应用层不应重复实现绝缘检测和绝缘保护；该功能由 Bender 完成。 | 需求审查 |
| `REQ_BMS_APP_042` | 待确认 | 所有关键保护阈值、判定时间、降额系数和恢复迟滞应可通过标定参数配置。 | 参数修改测试 |
| `REQ_BMS_APP_061` | 已确认 | 故障等级采用 0=无告警、1=最轻提示、2=严重降功率、3=最严重下高压；不要求每个故障都设计 2 级，通信离线、传感器断线等与可用功率无关的故障不得强行设计 2 级。 | 需求审查、故障注入 |
| `REQ_BMS_APP_062` | 现有实现 | 需要分级判定的故障应按嵌套的 L1/L2/L3 阈值、数据有效门控、`DebounceOnDelay` 和 `SR_Latch` 计算等级。 | MIL 边界与时序测试 |
| `REQ_BMS_APP_063` | 现有实现 | 1 级仅输出故障标志和等级，不改变继电器、充电命令和降额系数；2 级应输出可标定的充/放电功率降额系数，不直接进入 `Error`。 | 分级动作测试 |
| `REQ_BMS_APP_064` | 现有实现 | 3 级应置位 `FatalFlt`、将降额系数清零，并使主状态机进入 `Error`、断开高压和清零充电请求。 | 严重故障注入与 HIL |
| `REQ_BMS_APP_065` | 现有实现 | 1/2 级故障应在数据有效且测量值越过回差、并持续 `cal_FltRecoverTime` 后自动复位；3 级故障锁存至控制器下电并重新上电自检后清除。 | 回差恢复与重启恢复测试 |
| `REQ_BMS_APP_066` | 建议 | `BMS_Comm_Tx` 应将 `AlmLevel`、分项等级和 DBC 告警位对应映射，并将降额系数合成为 `BMS_HCU_POWER` 限值。 | DBC 报文与台架测试 |

#### 6.5.1 总体数据流与职责边界

```text
单体电压 / 温度报文
        │
        ▼
 BMS_Comm_Rx / BMS_Comm_Status
 解包、超时、DLC、通道有效性和数据范围检查
        │
        └─ CellDataValid = CellVoltValid && CellTempValid
                        │
                        ├─ 与 IVTDataValid 在顶层相与生成 SensorDataValid
                 │
                 ▼
       FaultManagement
 防抖确认 → BSUOfflineFlt（3 级）→ FatalFlt
                 │
                 ▼
       Sf_BMSStateMachine
             Error
                 │
                 ▼
       Sf_OutputArbiter
 断开高压、充电请求清零

IVT-S I / U1 / U2 / W / As 报文
        │
        ▼
 BMS_Comm_Rx / BMS_Comm_Status
 错误位、超时、MsgCount、DLC 和数值检查
        │
        └─ IVTDataValid
              │
              ├─ false：SOCEst 立即保持 SOC，SOCValid=false
              │
              └─ FaultManagement
                   连续无效 cal_FltDebounceTime
                         │
                         ▼
                   HallOpenFlt（3 级）
                         │
                         ▼
                      FatalFlt
```

| 层级 | 职责 |
|---|---|
| BSP / BSW / FDCAN | 接收 CAN 原始帧，不解释 BMS 业务故障 |
| `BMS_Comm_Rx` | DBC 解包、单位换算、错误位检查、物理范围检查 |
| `BMS_Comm_Status` | 报文年龄、超时、计数、Bus-Off、接收溢出 |
| `BMS_Core/FaultManagement` | 数据有效性防抖、三级故障确认、锁存、等级汇总和降额系数 |
| `BMS_Core/Sf_Protection` | 保留预充、继电器、电压一致性、CAN 超时等原有严重故障 |
| `BMS_Core/SOCEst` | `IVTDataValid=false` 时冻结 SOC |
| `BMS_Core/Sf_BMSStateMachine` | 根据 `FatalFlt` 进入 `Error` |
| `BMS_Core/Sf_OutputArbiter` | 故障时断开高压、充电请求清零 |
| `BMS_Comm_Tx` | 将内部故障和降额系数映射到 DBC 报文 |

#### 6.5.2 故障等级定义

DBC 中 `BatAlmLv` 和 `BMS_HCU_ALARM` 采用数值越大越严重的约定：

| 等级 | 名称 | 系统动作 | 是否锁存 | 复位条件 |
|---:|---|---|---|---|
| 0 | 正常 | 正常运行 | 否 | — |
| 1 | 1 级告警（最轻） | 仅提示和记录；不改变降额系数、继电器和充电命令，不进入 `Error` | 是，带自动复位路径 | 数据有效且越过回差连续 `cal_FltRecoverTime` 后清除 |
| 2 | 2 级告警（严重） | 输出可标定功率降额系数；不直接断开高压、不进入 `Error` | 是，带自动复位路径 | 数据有效且越过回差连续 `cal_FltRecoverTime` 后清除 |
| 3 | 3 级告警（最严重/致命） | `FatalFlt=true`、充/放电降额系数强制为 0；进入 `Error` 并下高压 | 是，永久锁存 | 下电并重新上电自检 |

故障分级按风险按需设计：

- 只有直接决定整车可用充放电功率的电压、温度和 SOC 类故障配置 2 级降功率；
- 通信离线、传感器断线、预充和继电器类故障不配置 2 级；
- 1 级锁存只用于保留提示状态，并允许越过回差后自动恢复；
- 2 级仅产生降额动作，降额方向与故障物理含义对应，并允许越过回差后自动恢复；
- 3 级优先级最高，会覆盖 1/2 级并触发下高压。

#### 6.5.3 分级判定机制

每个需要分级的故障同时计算 L1、L2、L3 三路条件，每路经过数据有效门控和防抖后锁存：

```text
L1 比较 → CellDataValid/IVTDataValid/SOCValid 门控 → DebounceOnDelay → SR_Latch ─┐
L2 比较 → CellDataValid/IVTDataValid/SOCValid 门控 → DebounceOnDelay → SR_Latch ─┼→ 等级编码 / *AlmLevel
L3 比较 → CellDataValid/IVTDataValid 门控 → DebounceOnDelay → SR_Latch ───────────┘
                                                                      ↓
                                                         *Flt = (*AlmLevel != 0)
```

- 当前三级比较均使用 `cal_FltDebounceTime = 0.5 s`；
- L1/L2 锁存器各自具有恢复比较和恢复防抖，条件满足时自动 Reset；L3 锁存器 Reset 固定为 `false`，只能下电重启清除；
- L3 锁存后，L1/L2 的自动复位被禁止，避免严重故障期间等级被降级；
- 阈值必须保持嵌套关系：高限故障满足 `L1 < L2 < L3`，低限故障满足 `L1 > L2 > L3`；
- `SOC 过高`仅设计 L1/L2，不设置 L3；
- 每个故障保留布尔故障信号，同时输出 `uint8` 告警等级 `0~3`；
- 约定 `*Flt = (*AlmLevel != 0)`；
- 对于 DBC 的 2 位告警字段，直接映射 `*AlmLevel`；1 位状态型告警只表示有/无告警，不代表告警等级，全局严重度保留在 `AlmLevel` 中。

全局输出：

```text
AlmLevel                 uint8   0~3，所有故障等级的最大值
FatalFlt                 boolean 任一故障达到 3 级时为 true
ChgPowerDerateFactor     single  0~1，充电/回馈功率降额系数
DischgPowerDerateFactor  single  0~1，放电/驱动功率降额系数
```

#### 6.5.4 三级告警阈值

##### 6.5.4.1 需要 2 级降功率的故障

下列阈值已写入 `BMS_DataDictionary.sldd`，类型均为 `single`，全部可在线标定。数值为初版参考值，最终依据电芯规格书和台架测试确认。

| 故障 | 1 级阈值（仅提示） | 2 级阈值（降功率） | 3 级阈值（下高压） | 2 级降额方向 |
|---|---|---|---|---|
| 单体过压 | `cal_CellVoltHighL1Thd = 4.10 V`，`>4.10 V` | `cal_CellVoltHighL2Thd = 4.15 V`，`>4.15 V` | `cal_CellVoltHighL3Thd = 4.20 V`，`>4.20 V` | 充电、放电 |
| 单体欠压 | `cal_CellVoltLowL1Thd = 2.95 V`，`<2.95 V` | `cal_CellVoltLowL2Thd = 2.90 V`，`<2.90 V` | `cal_CellVoltLowL3Thd = 2.80 V`，`<2.80 V` | 充电、放电 |
| 单体高温 | `cal_CellTempHighL1Thd = 45 °C`，`>45 °C` | `cal_CellTempHighL2Thd = 50 °C`，`>50 °C` | `cal_CellTempHighL3Thd = 55 °C`，`>55 °C` | 充电、放电 |
| 单体低温 | `cal_CellTempLowL1Thd = 0 °C`，`<0 °C` | `cal_CellTempLowL2Thd = -5 °C`，`<-5 °C` | `cal_CellTempLowL3Thd = -10 °C`，`<-10 °C` | 充电、放电 |
| 单体压差 | `cal_CellVoltDeltaL1Max = 0.20 V`，`>0.20 V` | `cal_CellVoltDeltaL2Max = 0.35 V`，`>0.35 V` | `cal_CellVoltDeltaL3Max = 0.50 V`，`>0.50 V` | 充电、放电 |
| 单体温差 | `cal_CellTempDeltaL1Max = 8 °C`，`>8 °C` | `cal_CellTempDeltaL2Max = 12 °C`，`>12 °C` | `cal_CellTempDeltaL3Max = 15 °C`，`>15 °C` | 充电、放电 |
| Pack 过压 | `cal_PackVoltHighL1Thd = 435 V`，`>435 V` | `cal_PackVoltHighL2Thd = 438 V`，`>438 V` | `cal_PackVoltHighL3Thd = 441 V`，`>441 V` | 充电、放电 |
| Pack 欠压 | `cal_PackVoltLowL1Thd = 310 V`，`<310 V` | `cal_PackVoltLowL2Thd = 300 V`，`<300 V` | `cal_PackVoltLowL3Thd = 294 V`，`<294 V` | 充电、放电 |
| SOC 过高 | `cal_PackSOCHighL1Thd = 95 %`，`>95 %` | `cal_PackSOCHighL2Thd = 98 %`，`>98 %` | 不设置 3 级 | 仅充电、回馈 |
| SOC 过低 | `cal_PackSOCLowL1Thd = 20 %`，`<20 %` | `cal_PackSOCLowL2Thd = 10 %`，`<10 %` | `cal_PackSOCLowL3Thd = 5 %`，`<5 %` | 仅放电、驱动 |

说明：

- 所有阈值比较均使用严格不等号，等于阈值时不触发；
- 单体/Pack 电压、温度、压差和温差故障在 2 级时同时限制充电和放电功率；
- SOC 过高只降低充电/回馈功率，不误降驱动功率；SOC 过低只降低放电/驱动功率；
- SOC 过高不设置 3 级，因为满电本身不应直接下高压，严重过充由单体过压和 Pack 过压 3 级保护负责；
- 三级判定统一使用 `cal_FltDebounceTime = 0.5 s`。

##### 6.5.4.2 不设计 2 级的故障

下列故障没有连续可调功率的工程含义，或必须直接保护下高压，因此只设计 3 级（或仅作为外部/提示信息）：

| 故障 | 等级与阈值 | 原因 |
|---|---|---|
| 持续充电过流 `ChgCurrHighFlt` | 仅 3 级，`PackCurrent > cal_ChgCurrHighL3Thd`，默认 25 A | 保护性过流，不做功率降额过渡 |
| 持续放电过流 `DischgCurrHighFlt` | 仅 3 级，`PackCurrent < -cal_DischgCurrHighL3Thd`，默认 160 A | 保护性过流，不做功率降额过渡 |
| BSU 离线 `BSUOfflineFlt` | 仅 3 级，`CellDataValid = false` 经防抖 | 数据源失联，无法安全估算可用功率 |
| IVT/霍尔断线 `HallOpenFlt` | 仅 3 级，`IVTDataValid = false` 经防抖 | 电流/电压测量不可信，无法安全限功率 |
| VCU/CAN 通信离线 | 3 级（失去整车控制必须下高压）或 1 级（仅提示） | 通信故障本身不等于电池可用功率下降，不设计 2 级 |
| 单体电压/温度断线 | 3 级 | 无法可靠获取单体状态，不作为 2 级降额 |
| 预充失败、继电器反馈/粘连、BMU 故障 | 3 级，由对应模块处理 | 属于高压控制或硬件严重故障 |
| BSU 均衡故障 | DBC 为 1 位状态告警，内部严重度待确认 | 1 位字段无法表达三级，且当前不用于功率降额 |
| Bender 绝缘告警 | 外部 0~3 级 | 由 Bender 独立判断，BMS Core 不重复计算 |
| 瞬态过流 | 不实现 | 100 ms 应用层无法可靠处理，由硬件保护负责 |

##### 6.5.4.3 参数约束

- 高限故障必须满足 `L1 < L2 < L3`；
- 低限故障必须满足 `L1 > L2 > L3`；
- 修改阈值后必须保持嵌套关系，否则单故障等级最大值判定结果将失去物理意义；
- 阈值参数全部位于 `BMS_DataDictionary.sldd`，不得在模型或代码中硬编码。

##### 6.5.4.4 恢复回差与恢复时间

1/2 级故障采用独立回差和恢复确认时间：

- 高限故障恢复条件：`测量值 < 对应等级阈值 - 回差`；
- 低限故障恢复条件：`测量值 > 对应等级阈值 + 回差`；
- 恢复条件必须由对应数据有效性信号门控，并连续满足 `cal_FltRecoverTime = 2.0 s`；
- 当前默认回差：

| 测量量 | 回差参数 | 默认值 |
|---|---|---:|
| 单体过压 | `cal_CellVoltHighHyst` | `0.02 V` |
| 单体欠压 | `cal_CellVoltLowHyst` | `0.02 V` |
| 单体高温 | `cal_CellTempHighHyst` | `2 °C` |
| 单体低温 | `cal_CellTempLowHyst` | `2 °C` |
| 单体压差 | `cal_CellVoltDeltaHyst` | `0.02 V` |
| 单体温差 | `cal_CellTempDeltaHyst` | `2 °C` |
| Pack 过压 | `cal_PackVoltHighHyst` | `2 V` |
| Pack 欠压 | `cal_PackVoltLowHyst` | `2 V` |
| SOC 过高 | `cal_PackSOCHighHyst` | `2 %` |
| SOC 过低 | `cal_PackSOCLowHyst` | `2 %` |

#### 6.5.5 各等级动作

##### 6.5.5.1 1 级故障（最轻）

```text
输出对应 *Flt = true、*AlmLevel = 1
ChgPowerDerateFactor、DischgPowerDerateFactor 保持当前值（无 2 级时为 1）
不改变继电器命令
不改变充电请求
不进入 Error
```

##### 6.5.5.2 2 级故障（严重）

2 级不直接下高压，只通过可标定系数请求 VCU 限制可用功率：

```text
ChgPowerDerateFactor    ∈ [0, 1]
DischgPowerDerateFactor ∈ [0, 1]

1.0 = 不降额
0.5 = 允许功率降为基准的 50%
```

降额系数：

```text
cal_ChgPowerDerateFactor    = 0.70  # 可标定，初版默认值
cal_DischgPowerDerateFactor = 0.70  # 可标定，初版默认值
```

动作规则：

```text
若 FatalFlt = true：
    ChgPowerDerateFactor = 0
    DischgPowerDerateFactor = 0
否则：
    若任一电压/温度/压差 2 级有效，或 SOC 过低 2 级有效：
        DischgPowerDerateFactor = cal_DischgPowerDerateFactor
    若任一电压/温度/压差 2 级有效，或 SOC 过高 2 级有效：
        ChgPowerDerateFactor = cal_ChgPowerDerateFactor
    未被条件命中的方向保持 1
```

`BMS_HCU_POWER` 尚未在当前 `BMS_Core` 中打包；后续 `BMS_Comm_Tx` 应将降额系数乘到基准最大功率或电流限值后，分别写入 `MaxChrPowerLimit`、`MaxDisPowerLimit` 等 DBC 信号。

##### 6.5.5.3 3 级故障（最严重）

```text
*AlmLevel = 3
FatalFlt = true
ChgPowerDerateFactor = 0
DischgPowerDerateFactor = 0
主状态机进入 Error
OutputArbiter 强制断开 NegRlyCmd、PrechgRlyCmd、PosRlyCmd，ChgReqCurr = 0
故障锁存直到下电重启
```

适用故障包括：

- 单体/Pack 过压、欠压；
- 单体高低温；
- 单体压差、温差；
- 持续充放电过流；
- SOC 过低；
- BSU 离线；
- Hall/IVT 断线；
- 后续的预充失败、继电器故障、BMU 故障等。

#### 6.5.6 数据有效性与丢帧原则

##### 6.5.6.1 最新值缓存

每个接收 CAN ID 保存一份“最近一次有效帧”数据：

```text
data[]             最近一次有效帧载荷
timestamp          最近一次有效帧时间戳
frameValid         最近一次帧是否通过 DLC/错误位检查
generation         接收更新计数
```

更新规则：

- 收到的帧通过 DLC、错误位和数值检查后，原子覆盖旧数据，并更新时间戳；
- 无效帧不得覆盖最后一次有效数据，只更新该报文的无效状态；
- `BMS_Core` 每个 100 ms 周期读取一次一致快照；
- 不允许任务读取到“一半旧帧、一半新帧”的数据。

##### 6.5.6.2 BSU 数据有效性

`CellVoltValid` 和 `CellTempValid` 在 `BSU_Measurement` 中合并为 `CellDataValid`，对应 DBC 的 `ALM_BSU_OFFLINE`：

```text
CellDataValid =
    CellVoltValid
    && CellTempValid
```

`CellVoltValid`、`CellTempValid` 由 `BMS_Comm` 按以下条件判断：

```text
    所有配置的 BSU 电压报文均已收到
    && 所有配置的 BSU 温度报文均已收到
    && 每个所需 CAN ID 的帧年龄不超过超时阈值
    && 报文 DLC 正确
    && 所有有效采集通道的数据为有限值
    && 所有有效采集通道处于绝对物理范围
    && CAN 接收未溢出
```

有效采集通道由数据字典的 `cst_CellVoltNum`、`cst_CellTempNum` 配置。当前配置为每点 3 串、共 105 路单体电压和 35 个温度采集点；DBC 报文中未使用的槽位不参与判断。

建议的报文超时阈值：

```text
cal_BSUMsgTimeout = 0.3 s   # 100 ms 周期报文建议 3 倍周期
```

`CellDataValid=false` 后的处理：

```text
if ~CellDataValid 连续持续 cal_FltDebounceTime:
    BSUOfflineFlt = true
    BSUOfflineAlmLevel = 3
    FatalFlt = true
end
```

- `cal_FltDebounceTime` 当前为 0.5 s，由 `DebounceOnDelay` 实现；
- 确认前数据恢复时，防抖立即清零，不进入故障；
- `BSUOfflineFlt` 一旦确认，应与 `Error` 状态一起锁存，软件复位无效，只能下电重启；
- DBC 映射：`BMS_HCU_ALARM.ALM_BSU_OFFLINE = 3`，表示 3 级告警（最严重）。

注意：

- 当前 DBC 的单体电压和温度报文没有逐帧错误位或报文计数器，因此只能依赖帧年龄、DLC、CAN 溢出及数值范围判断；
- `ALM_CELL_LBK`、`ALM_CELL_TBK` 用于单体电压/温度断线，不与 `ALM_BSU_OFFLINE` 混用。

##### 6.5.6.3 IVT-S 数据有效性

IVT-S 结果报文：

| CAN ID | DBC 报文 | DLC | 建议周期 |
|---|---|---:|---:|
| `0x521` | `IVT_Msg_Result_I` | 6 | 20 ms |
| `0x522` | `IVT_Msg_Result_U1` | 6 | 60 ms |
| `0x523` | `IVT_Msg_Result_U2` | 6 | 60 ms |
| `0x526` | `IVT_Msg_Result_W` | 6 | 100 ms |
| `0x527` | `IVT_Msg_Result_As` | 6 | 100 ms |

每个结果报文包含：

```text
System_Error
Measurement_Error
Channel_Error
OCS
MsgCount
```

`IVTDataValid` 的判断条件：

```text
IVTDataValid =
    五条所需 IVT-S 结果报文均已收到
    && 报文年龄不超过各自超时阈值
    && DLC == 6
    && 对应报文的 System_Error、Measurement_Error、
       Channel_Error、OCS 均为 0
    && MsgCount 在通信任务中按接收周期检查连续
    && 测量数值为有限值且处于物理范围
```

建议超时阈值按约 3 个发送周期设置：

```text
cal_IVTCurrentRxTimeout = 0.06 s
cal_IVTVoltRxTimeout    = 0.18 s
cal_IVTTimingRxTimeout  = 0.30 s
```

`IVTDataValid=false` 时的动作：

```text
立即：
    SOCEst 暂停安时积分和 OCV 修正
    保持上一次有效 PackSOC
    SOCValid = false

连续无效 cal_FltDebounceTime：
    HallOpenFlt = true
    FatalFlt = true
```

- 确认前 `IVTDataValid` 恢复时，防抖清零，SOC 从保持值继续估算；
- 防抖确认后作为 3 级严重故障进入 `Error`，断开高压、充电请求清零；
- V1 暂把持续 IVT 无效映射为霍尔断线故障：`HallOpenFlt → BMS_HCU_ALARM.ALM_HALL_BREAK = 1`。DBC 1 位字段只表示有/无告警，内部等级为 3；
- DBC 当前没有单独的“IVT 通信超时”或“IVT 系统错误”告警字段；若后续需要在总线上区分，应扩展 DBC 或拆分内部故障。

#### 6.5.7 故障确认时序

##### 6.5.7.1 BSU 离线

```text
最后一个有效 BSU 帧
        │
        ▼
报文超时（建议 300 ms）
        │
        ▼
CellDataValid = false
        │
        ▼
连续无效 cal_FltDebounceTime（当前 0.5 s）
        │
        ▼
BSUOfflineFlt = true → BSUOfflineAlmLevel = 3 → FatalFlt = true → Error → 断开高压
```

总响应时间约为：

```text
报文超时时间 + cal_FltDebounceTime
```

##### 6.5.7.2 IVT 无效

```text
IVTDataValid = false
        │
        ├─ 立即：SOCEst 停止积分，保持 SOC，SOCValid=false
        │
        └─ 连续无效 cal_FltDebounceTime
                 │
                 ▼
           HallOpenFlt = true → FatalFlt = true → Error → 断开高压
```

##### 6.5.7.3 上电和恢复

- 上电初始化阶段，数据尚未收齐时 `CellDataValid`、`IVTDataValid` 和 `SensorDataValid` 初始为 `false`；
- 建议在 `Init` 阶段不启动故障计数，进入 `Standby` 后开始计数；或者定义独立的启动宽限期；
- 数据在防抖确认前恢复时，不产生故障；
- 防抖确认并进入 `Error` 后，只有下电重启才能清除。

#### 6.5.8 锁存与恢复

- 1/2/3 级经防抖确认后均通过 `SR_Latch` 锁存；
- 1/2 级锁存后，如果数据有效且测量值越过回差并连续满足 `cal_FltRecoverTime = 2.0 s`，对应锁存器自动 Reset；
- L1 和 L2 各自使用独立的恢复阈值与恢复防抖，因此测量值回落时可从高等级逐级降级；
- 3 级故障进入 `Error` 并永久锁存，Reset 端固定为 `false`；L3 锁存时同时禁止 L1/L2 自动复位；
- `Error` 不响应软件 `ResetReq`；
- 只有控制器下电并重新上电自检后，才允许清除 3 级锁存状态。

#### 6.5.9 聚合规则与模型实现

##### 6.5.9.1 全局等级聚合

```text
PowerVoltTempAlmLevel =
    max(CellVoltHighAlmLevel, CellVoltLowAlmLevel,
        CellTempHighAlmLevel, CellTempLowAlmLevel,
        CellVoltDeltaHighAlmLevel, CellTempDeltaHighAlmLevel,
        PackVoltHighAlmLevel, PackVoltLowAlmLevel)

AlmLevel =
    max(PowerVoltTempAlmLevel, ChgCurrHighAlmLevel,
        DischgCurrHighAlmLevel, BSUOfflineAlmLevel,
        HallOpenAlmLevel, PackSOCHighAlmLevel, PackSOCLowAlmLevel)

FatalFlt = (AlmLevel == 3)
```

`BMS_HCU_INFO.BatAlmLv = AlmLevel`。`FaultManagement` 内部 `FatalFlt` 由 `AlmLevel == 3` 得到。顶层为保证原有预充、继电器、电压一致性等严重故障仍能下高压，将 `FaultManagement.FatalFlt` 与原 `Sf_Protection.FatalFlt` 做逻辑 OR，作为最终状态机和输出仲裁的 `FatalFlt`。

顶层最终 `AlmLevel` 取 `FaultManagement.AlmLevel` 与原严重故障对应 3 级的最大值。

##### 6.5.9.2 单故障检测结构

```text
L1 阈值比较 → 数据有效门控 → DebounceOnDelay → SR_Latch ─┐
L2 阈值比较 → 数据有效门控 → DebounceOnDelay → SR_Latch ─┼→ 等级编码 / *AlmLevel
L3 阈值比较 → 数据有效门控 → DebounceOnDelay → SR_Latch ─┘
                                        ↓
                           *Flt = (*AlmLevel != 0)
```

- 单体过压/欠压、单体高温/低温、压差、温差、Pack 过压/欠压共 8 个检测子系统包含 L1/L2/L3 三路；
- `PackSOCHighDetect` 只包含 L1/L2 两路；
- `PackSOCLowDetect` 包含 L1/L2/L3 三路；
- 充电过流、放电过流、BSU 离线只保留原单阈值 3 级分支；
- 霍尔断线只有 0/1 状态，在汇总时按 3 级处理；
- 所有比较均复用 `DebounceOnDelay`，所有锁存均复用 `SR_Latch`；
- 三级阈值统一使用带 `L3` 标识的参数名：单体/Pack 电压和温度为 `cal_*L3Thd`，压差/温差为 `cal_*L3Max`，充电/放电过流为 `cal_ChgCurrHighL3Thd`、`cal_DischgCurrHighL3Thd`；
- 各检测子系统将 L1/L2/L3 锁存结果分别编码为 `uint8` 的 1/2/3，再通过 `MinMax(max)` 取最大值；故障等级不采用相加方式；
- 多级故障的布尔故障标志由对应 `AlmLevel` 是否非零得到，不再对 L1/L2/L3 锁存结果单独做 OR；
- 新增 L1/L2 阈值和两个降额系数全部写入 `BMS_DataDictionary.sldd`。

##### 6.5.9.3 子功能封装与总线输出

- `FaultManagement/AlmLevelMaxCalc`：接收 14 路分项等级，完成两级最大值选择和 `FatalFlt` 判断；
- `FaultManagement/PowerDerateFactorCalc`：输入电压/温度类最大等级、SOC 高/低等级和 `FatalFlt`，输出 `ChgPowerDerateFactor`、`DischgPowerDerateFactor`；
- `BMS_Core` 顶层输出 `ChgPowerDerateFactor` 和 `DischgPowerDerateFactor`；
- `Bus_FaultManagement` 新增字段：

```text
PackSOCHighFlt
PackSOCHighAlmLevel
PackSOCLowFlt
PackSOCLowAlmLevel
ChgPowerDerateFactor
DischgPowerDerateFactor
```

#### 6.5.10 DBC 故障映射

##### 6.5.10.1 BMS 系统信息报文

| 报文 | CAN ID | 字段 | 位域 | 说明 |
|---|---:|---|---|---|
| `BMS_HCU_INFO` | `0x186040F3` | `BatAlmLv` | `51\|4` | 系统最高告警等级，`0/1/2/3` |

##### 6.5.10.2 `BMS_HCU_ALARM` 告警报文

- CAN ID：`0x186540F3`
- DLC：8
- 发送方式：按 DBC 注释为 `event`，支持 1 s 周期上报和 10 ms 变化上报；
- 等级字段统一为 `0/1/2/3`，其中 `1` 最轻、`3` 最严重，不定义 4 级；1 位状态型告警只表示有/无告警，不等同告警等级；
- 下表“位域”沿用 DBC 的 `起始位|长度` 记法。

| DBC 信号 | 位域 | 内部来源/触发条件 | 等级策略 | 当前实现状态 | 动作与说明 |
|---|---|---|---:|---|---|
| `ALM_CELL_OV` | `7\|2` | `CellVoltHighAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_CELL_UV` | `5\|2` | `CellVoltLowAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_CELL_OT` | `3\|2` | `CellTempHighAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_CELL_UT` | `1\|2` | `CellTempLowAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_CELL_LBK` | `15\|1` | `CellVoltOpenFlt` | 3（1-bit 输出 1） | 未实现 | 单体电压断线；当前报文无逐通道断线位，暂输出 0 |
| `ALM_CELL_TBK` | `14\|1` | `CellTempOpenFlt` | 3（1-bit 输出 1） | 未实现 | 单体温度断线；当前报文无逐通道断线位，暂输出 0 |
| `ALM_BATT_DV` | `13\|2` | `CellVoltDeltaHighAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_BATT_DT` | `11\|2` | `CellTempDeltaHighAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_BATT_OV` | `9\|2` | `PackVoltHighAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_BATT_UV` | `23\|2` | `PackVoltLowAlmLevel` | 1/2/3 | 已实现 | 1 级提示；2 级降充放电功率；3 级下高压 |
| `ALM_BATT_OC` | `21\|2` | `PackSOCHighAlmLevel` | 1/2 | 已实现 | 注意：OC 表示 SOC 过高；1 级提示，2 级仅降低充电/回馈功率 |
| `ALM_BATT_UC` | `19\|2` | `PackSOCLowAlmLevel` | 1/2/3 | 已实现 | 注意：UC 表示 SOC 过低；2 级仅降低放电/驱动功率，3 级下高压 |
| `ALM_CHRG_OCS` | `17\|2` | `ChgCurrHighAlmLevel` | 仅 3 | 已实现 | 稳态充电过流；不设 2 级，3 级下高压 |
| `ALM_DSCH_OCS` | `31\|2` | `DischgCurrHighAlmLevel` | 仅 3 | 已实现 | 稳态放电过流；不设 2 级，3 级下高压 |
| `ALM_CHRG_OCT` | `29\|2` | 瞬态充电过流 | - | 不在 BMS Core 实现 | 当前 100 ms 应用层不检测，输出 0 |
| `ALM_DSCH_OCT` | `27\|2` | 瞬态放电过流 | - | 不在 BMS Core 实现 | 当前 100 ms 应用层不检测，输出 0 |
| `ALM_BSU_OFFLINE` | `25\|2` | `BSUOfflineAlmLevel`（`CellDataValid=false` 经防抖） | 仅 3 | 已实现（FaultManagement） | BSU 离线；不设 2 级，3 级下高压 |
| `ALM_BSU_FAULT` | `39\|1` | `BSUBalanceFlt` | 待内部定级（1-bit 输出 1） | 未实现 | BSU 均衡故障；当前输出 0 |
| `ALM_LEAK_OC` | `38\|2` | Bender 绝缘/漏电告警 | 按外部等级 | 不在 BMS Core 实现 | 由 Bender 独立处理；BMS Core 不重复判断，未集成前输出 0 |
| `ALM_PRECHRG_FAIL` | `36\|1` | `PrechgFlt` | 3（1-bit 输出 1） | 已实现 | 预充失败；进入 Error、断开高压 |
| `ALM_AUX_FAIL` | `35\|1` | `RlyFlt` | 3（1-bit 输出 1） | 已实现 | 按 DBC 注释为继电器故障；当前模型用 `RlyFlt` 映射 |
| `ALM_BMU_FAIL` | `34\|1` | `BMUFlt` | 3（1-bit 输出 1） | 未实现 | BMU 故障；当前输出 0 |
| `ALM_VCU_OFFLINE` | `33\|2` | `VCUOfflineFlt` | 3 或 1，不设 2 级 | 未实现 | 若失去控制必须下高压则为 3 级，仅记录则为 1 级 |
| `ALM_HVREL_FAIL` | `47\|1` | `HVAbnormalFlt` | 3（1-bit 输出 1） | 未实现 | 按 DBC 注释为电池高压异常；当前输出 0 |
| `ALM_HALL_BREAK` | `46\|1` | `HallOpenFlt`（`IVTDataValid=false` 经防抖） | 仅 3（1-bit 输出 1） | 已实现（FaultManagement） | 霍尔断线不设 2 级，3 级下高压 |

说明：

- `ALM_CELL_LBK`、`ALM_CELL_TBK`、`ALM_BSU_FAULT`、`ALM_PRECHRG_FAIL`、`ALM_AUX_FAIL`、`ALM_BMU_FAIL`、`ALM_HVREL_FAIL`、`ALM_HALL_BREAK` 是 1 bit 状态型告警，DBC 只定义 `0/1`，在 `BatAlmLv` 聚合时按对应内部等级处理；
- `ALM_CHRG_OCT`、`ALM_DSCH_OCT` 保留在 DBC 中，但 BMS 应用层不生成瞬态过流故障；
- `ALM_LEAK_OC` 保留在 DBC 中，但绝缘检测和绝缘保护由 Bender 承担，不进入 BMS Core 故障逻辑；
- `ALM_AUX_FAIL` 与 `ALM_HVREL_FAIL` 的 DBC 注释分别为“继电器故障”和“电池高压异常”，两者不能合并为同一个内部故障。

##### 6.5.10.3 `CCS_STATUS` 外部故障

`CCS_STATUS`（CAN ID `0x3B2`）属于充电机发送给 BMS/VCU 的外部状态，不是 `BMS_HCU_ALARM` 中的 BMS 故障字段。当前只作为充电禁止/降级输入：

| DBC 信号 | 位域 | 说明 | BMS 侧动作 |
|---|---|---|---|
| `ChargerHWFault` | `32\|1` | 充电机硬件故障 | 禁止充电或停止充电请求 |
| `ChargerOverTemp` | `33\|1` | 充电机过温 | 禁止充电或停止充电请求 |
| `ChargerInputVoltErr` | `34\|1` | 充电机输入电压异常 | 禁止充电或停止充电请求 |
| `ChargerStartState` | `35\|1` | 充电机启动状态 | 不作 BMS 故障 |
| `ChargerCommTimeout` | `36\|1` | 充电机通信超时 | 置充电机不可用，停止充电 |

这些信号不应重新命名为 BMS 内部故障，除非后续协议增加对应的 BMS 告警字段。

#### 6.5.11 不在 FaultManagement 中判断的故障

以下故障依赖控制时序或外部状态，仍放在后级模块：

| 故障 | 建议等级 | 责任模块 |
|---|---:|---|
| 预充失败 `PrechgFlt` | 3 级 | 接触器建压状态机 |
| 继电器反馈/粘连 `RlyFlt` | 3 级 | 继电器控制与反馈检查 |
| BMU 故障 `BMUFlt` | 3 级 | BMU 监控/通信层 |
| VCU/CAN 通信离线 | 3 级（失去控制必须下高压）或 1 级（仅提示），不设 2 级 | 通信状态监控 |
| 单体电压/温度断线 | 3 级 | BMS_Comm / 逐通道诊断 |
| BSU 均衡故障 | 待内部定级（DBC 为 1 位状态告警） | 均衡控制 |
| Bender 绝缘告警 | 外部 0~3 级 | Bender 模块 |
| 瞬态过流 | 不实现 | 硬件快速保护 |

`ALM_LEAK_OC` 不在 BMS Core 重新判定，由 Bender 检测结果直接按外部等级映射到 DBC。

#### 6.5.12 当前模型状态与待迁移事项

1. `FaultManagement` 已实现三级阈值、SOC 高低告警、`AlmLevel` 最大值汇总及充/放电降额系数，并通过 `Bus_FaultManagement` 输出。
2. 原 `Sf_Protection` 仍保留，用于预充、继电器、电压一致性和 CAN 超时等原有故障；顶层将两路 `FatalFlt` 做 OR，确保新旧严重故障都能使主状态机进入 `Error` 并下高压。
3. 顶层最终 `AlmLevel` 取 `FaultManagement.AlmLevel` 与原严重故障对应 3 级的最大值。
4. 顶层已生成 `SensorDataValid = CellDataValid && IVTDataValid`；`SOCEst` 使用 `SensorDataValid`，当其为 `false` 时保持 SOC、置位 `SOCValid=false` 并清零静置计数。
5. `VoltSensorFlt`（单体电压总和与 U1 一致性故障）当前没有直接对应的 `BMS_HCU_ALARM` 字段，需要确定映射或扩展 DBC。
6. `BSUOfflineFlt`、`HallOpenFlt` 已在 `FaultManagement` 中按 3 级实现；`BMS_Comm_Tx` 的 DBC 打包映射尚未完成。
7. `BMS_Comm_Tx` 尚未实现三级 `BMS_HCU_ALARM` 和 `BatAlmLv` 的完整打包映射，也未将降额系数合成为 `BMS_HCU_POWER` 限值。

#### 6.5.13 故障管理待确认事项

1. 当前 L1/L2/L3 初始阈值及 `cal_FltDebounceTime = 0.5 s` 是否满足实车保护要求，需通过台架标定确认；
2. 两个降额系数初版均为 0.70，是否需要按故障类型设置不同系数；
3. SOC 过高只设计 L1/L2、不设计 L3 是否符合整车策略；
4. 当前 1/2 级采用 `2.0 s` 恢复时间和上述默认回差，是否需要按故障类型分别调整；
5. 降额阈值是否需要在不同等级间设置不同确认时间；
6. 上电初始化阶段是否需要单独的启动宽限期，以及宽限期长度；
7. IVT 的 `System_Error`、`Measurement_Error`、`Channel_Error`、`OCS` 是否全部统一映射为 `HallOpenFlt/ALM_HALL_BREAK`，还是拆分出通用的 `IVTTimeoutFlt`；
8. `ALM_HVREL_FAIL` 与 `ALM_AUX_FAIL` 的最终内部信号对应关系；
9. `VCUOfflineFlt` 定为 3 级还是 1 级；按当前原则不设计 2 级；
10. `BMS_Comm_Tx` 中采用“基准功率 × 降额系数”的具体基准值及 DBC 限值打包方式。

### 6.6 充电控制

当前模型在 Charge 状态中包含 Init、CC_Mode 和 CV_Mode。

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_043` | 现有实现 | 进入 Charge 状态后，BMS 应先将充电电流请求置为 0。 | 充电初始化测试 |
| `REQ_BMS_APP_044` | 现有实现 | 当最高单体电压低于 `cal_ChgCVVoltThd` 时，BMS 应进入恒流充电并使请求电流不超过 `min(cal_ChgCCCurr, cal_ChgCurrMax)`。 | 充电 CC 测试 |
| `REQ_BMS_APP_045` | 现有实现 | 当最高单体电压高于 `cal_ChgCVVoltThd` 时，BMS 应进入恒压阶段并按电压误差调整请求电流。 | 充电 CV 测试 |
| `REQ_BMS_APP_046` | 建议 | BMS 应将充电电流请求限制在 0 和 `cal_ChgCurrMax` 之间。 | 饱和边界测试 |
| `REQ_BMS_APP_047` | 建议 | 当 VCU 不再请求 Charge、高压断开或出现阻止充电的故障时，BMS 应将充电电流请求置 0。 | 退出充电测试 |
| `REQ_BMS_APP_048` | 待确认 | BMS 应根据 IVT-S 功率、安秒积分和 SOC 评估充电能量和充电结束条件。 | 充电能量测试 |

### 6.7 风扇控制

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_049` | 现有实现 | 当最高温度超过 `cal_FanOnTemp` 时，BMS 应开启风扇。 | 升温测试 |
| `REQ_BMS_APP_050` | 现有实现 | 当最高温度低于 `cal_FanOffTemp` 时，BMS 应关闭风扇。 | 降温测试 |
| `REQ_BMS_APP_051` | 建议 | 风扇开启和关闭阈值之间应保留迟滞，防止风扇频繁启停。 | 阈值边界测试 |
| `REQ_BMS_APP_052` | 待确认 | 当温度测量无效时，风扇应采用安全默认策略，具体保持、开启或关闭状态待确认。 | 传感器故障测试 |

### 6.8 通信与应用接口

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_053` | 建议 | BMS 应用层应输出 BMS 状态、高压状态、SOC、总压、电流、功率、最高/最低电压和温度。 | DBC 报文检查 |
| `REQ_BMS_APP_054` | 建议 | BMS 应用层应输出主正、主负和预充继电器状态以及风扇状态。 | CAN 报文检查 |
| `REQ_BMS_APP_055` | 建议 | BMS 应用层应输出已确认的三级告警和故障汇总。 | CAN 报文检查 |
| `REQ_BMS_APP_056` | 待确认 | BMS 应用层是否应将 IVT-S `W` 和 `As` 直接映射到 DBC 之外的诊断报文。 | 需求评审 |
| `REQ_BMS_APP_057` | 建议 | BMS 应用层不得直接访问 CAN ID、DLC、DBC 原始信号名或 STM32 寄存器。 | 代码审查 |

### 6.9 参数与标定

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_058` | 建议 | 所有保护阈值、判定时间、充电参数和风扇阈值应存放在 `BMS_DataDictionary.sldd`。 | 数据字典检查 |
| `REQ_BMS_APP_059` | 建议 | 可标定参数应使用 `cal_` 前缀，固定常量使用 `cst_`，查表数据使用 `map_`。 | 命名检查 |
| `REQ_BMS_APP_060` | 待确认 | 实时标定写入应经过范围检查、安全状态限制和显式保存；掉电重启后应加载最近一次有效参数。 | XCP/台架测试 |

## 7. 参数初表

当前模型参数名称需要在后续模型整改中迁移为统一命名。所有数值均待标定，不得在需求评审时以占位值作为最终设计值。

| 当前模型名称 | 建议名称 | 用途 | 当前值 |
|---|---|---|---|
| `ChrVoltThrsld` | `cal_ChgStartVoltMax` | 允许开始充电的单体最高电压 | 待确认 |
| `I_CC` | `cal_ChgCCCurr` | 恒流充电电流 | 待确认 |
| `VoltThrsldCV` | `cal_ChgCVVoltThd` | 恒压充电电压阈值 | 待确认 |
| `ChrCurrentLim` | `cal_ChgCurrMax` | 最大充电电流 | 待确认 |
| `CV_Gain` | `cal_ChgCVGain` | CV 电流调节增益 | 待确认 |
| `CurrentFactor` | `cal_ChgTermFactor` | 充电截止电流比例系数 | 待确认 |
| `VoltRation` | `cal_PrechgVoltRatio` | 预充电压比例阈值 | 待确认 |
| `ContactorTime` | `cal_RlyTransitionTime` | 接触器动作等待时间 | 待确认 |
| `TimeoutPrechr` | `cal_PrechgTimeout` | 预充超时 | 待确认 |
| `DischrCurrentLim` | `cal_DischgCurrMax` | 最大放电电流 | 待确认 |
| `TimeoutError` | `cal_FltDebounceTime` | 故障判定持续时间 | 待确认 |
| `HighTempLim` | `cal_CellTempHighL3Thd` | 高温保护阈值 | 待确认 |
| `LowTempLim` | `cal_CellTempLowL3Thd` | 低温保护阈值 | 待确认 |
| `OverVoltLim` | `cal_CellVoltHighL3Thd` | 单体过压阈值 | 待确认 |
| `UnderVoltLim` | `cal_CellVoltLowL3Thd` | 单体欠压阈值 | 待确认 |
| `SensorVoltLim` | `cal_VoltSensorDiffMax` | 总压与 U1 一致性阈值 | 待确认 |
| `TimeoutCAN` | `cal_CANRxTimeout` | CAN 接收超时 | 待确认 |
| `CloseFanThrsld` | `cal_FanOffTemp` | 风扇关闭温度 | 待确认 |
| `OpenFanThrsld` | `cal_FanOnTemp` | 风扇开启温度 | 待确认 |
| `RealCapacity` | `cal_PackCapacity` | 电池包可用容量 | 待确认 |
| 新增 | `cal_ChgTermTime` | 充电截止条件持续时间 | 待确认 |
| 新增 | `cal_PrechgDiffMax` | 预充完成时 U1/U2 最大绝对压差 | 待确认 |
| 新增 | `cal_RlyFeedbackTimeout` | 继电器反馈不一致判定时间 | 待确认 |

三级告警阈值和降额系数已写入 `BMS_DataDictionary.sldd`，完整清单见 6.5.4 与 6.5.5；正式需求评审前应根据电芯规格书和台架数据确认并固化标定值。

## 8. 典型验收场景

| ID | 场景 | 输入条件 | 预期行为 |
|---|---|---|---|
| `SCN_BMS_APP_001` | 正常上电 | 测量有效，VCU 请求 Standby | 进入 Standby，所有继电器断开，充电请求为 0 |
| `SCN_BMS_APP_002` | 正常进入 Run | 测量有效，请求 Run | 按主负→预充→主正顺序建立高压，然后进入 Run |
| `SCN_BMS_APP_003` | 预充成功 | U2/U1 达到预充比例 | 主正闭合，预充断开，HV=On |
| `SCN_BMS_APP_004` | 预充超时 | 外侧电压长期不上升 | 置位 `PrechgFlt`，断开全部高压继电器 |
| `SCN_BMS_APP_005` | 单体过压 | 任一 CellVolt 超过阈值并保持判定时间 | 置位过压故障并进入 Error |
| `SCN_BMS_APP_006` | 电压传感器不一致 | SumCellVolt 与 U1 差值超限 | 置位 `VoltSensorFlt` |
| `SCN_BMS_APP_007` | CAN 超时 | 关键报文长时间未更新 | 置位 `CANRxTimeout` 并进入安全状态 |
| `SCN_BMS_APP_008` | 恒流转恒压 | 最高单体电压超过 CV 阈值 | 从 CC_Mode 进入 CV_Mode，电流按误差调整 |
| `SCN_BMS_APP_009` | 风扇迟滞 | 温度在开关阈值之间变化 | 使用开/关双阈值避免频繁启停 |
| `SCN_BMS_APP_010` | 测量无效 | IVT-S 错误位或消息计数异常 | 禁止依赖无效数据执行预充和保护判断 |
| `SCN_BMS_APP_011` | Run 直接请求 Charge | 当前主状态 Run，VCU 请求切换为 Charge | 不直接切换，先进入 Standby 断开高压，再重新建压进入 Charge |
| `SCN_BMS_APP_012` | Charge 直接请求 Run | 当前主状态 Charge，VCU 请求切换为 Run | 不直接切换，先进入 Standby 断开高压，再重新建压进入 Run |
| `SCN_BMS_APP_013` | 3 级故障锁存与复位 | 3 级故障出现后条件消失，软件 ResetReq 有效 | 保持 Error 和继电器断开；不响应软件复位，只有下电重启自检后才回到 Standby |
| `SCN_BMS_APP_014` | 充电正常结束 | CV 阶段电流低于截止值并保持 | 进入 Charge_Complete，充电请求置 0，退出到 Standby |
| `SCN_BMS_APP_015` | 1 级告警仅提示 | 单体电压超过 L1 阈值但未达到 L2，持续 0.5 s | `AlmLevel=1`、仅置位故障提示；降额系数为 1，不改变继电器和充电请求 |
| `SCN_BMS_APP_016` | 电压/温度 2 级降功率 | 单体电压处于 L2 区间并确认 | `AlmLevel=2`；充、放电降额系数均为 0.70；不进入 Error、不下高压 |
| `SCN_BMS_APP_017` | SOC 过高 2 级 | SOC 超过 `cal_PackSOCHighL2Thd` 并确认 | 仅 `ChgPowerDerateFactor=0.70`；`DischgPowerDerateFactor=1` |
| `SCN_BMS_APP_018` | SOC 过低 2 级 | SOC 低于 `cal_PackSOCLowL2Thd` 但未达到 L3 | 仅 `DischgPowerDerateFactor=0.70`；`ChgPowerDerateFactor=1` |
| `SCN_BMS_APP_019` | 3 级严重故障 | 单体电压超过 L3 阈值并确认 | `AlmLevel=3`、`FatalFlt=true`、两个降额系数为 0；进入 Error 并断开高压 |
| `SCN_BMS_APP_020` | BSU 离线 | `CellDataValid=false` 连续 0.5 s | `BSUOfflineAlmLevel=3`、`FatalFlt=true`；进入 Error 并下高压 |
| `SCN_BMS_APP_021` | IVT-S 无效 | `IVTDataValid=false` | SOC 立即保持且 `SOCValid=false`；连续 0.5 s 后 `HallOpenFlt=true`、`FatalFlt=true` 并下高压 |
| `SCN_BMS_APP_022` | 通信故障分级 | VCU/CAN 离线 | 不产生 2 级降额；按后果输出 1 级提示或 3 级下高压 |
| `SCN_BMS_APP_023` | 1/2 级回差恢复 | 温度先超过 L1/L2 阈值并确认，随后降到 `阈值 - 回差` 以下持续 2 s，且数据有效 | 对应 L1/L2 锁存自动清除，降额系数恢复；L3 未触发时系统不进入 Error |

## 9. 待确认问题

### 9.1 当前模型基线问题

| 问题 | 影响 | 处理建议 |
|---|---|---|
| `BMS_Core` 中 `Sf_ChgEnableCalc.ChargerAvailable` 输入未连接 | 充电启动使能未使用充电机在线状态 | 确认接口并接入 `ChargerAvailable` |
| CAN Pack/Unpack 出现 `MsgList` 设置无效警告 | 当前模型与 DBC 的报文绑定可能失效 | 按最新 `FSEC_BMS_CAN_ANSI.dbc` 修复报文绑定并执行 MIL 回归 |

| # | 问题 | 当前建议 | 决策 |
|---|---|---|---|
| 1 | 电池化学体系和单体上下限是多少？ | 按 105 串实际电芯规格确定 | 待确认 |
| 2 | 35 路温度的具体位置和权重如何分配？ | 先按最大值保护，后续增加分区统计 | 待确认 |
| 3 | SOC 初始化来源是什么？ | NVM 上次 SOC，开机条件允许时 OCV 修正 | 待确认 |
| 4 | SOH 是否进入 V1？ | 当前列为非目标 | 待确认 |
| 5 | 主动/被动均衡是否进入 V1？ | 当前列为非目标 | 待确认 |
| 6 | 预充判定只使用电压比例，还是同时使用绝对压差？ | 建议同时检查比例和绝对压差 | 待确认 |
| 7 | 故障锁存和复位方式是什么？ | 已确认 1/2 级越过回差连续 2 s 自动恢复，3 级永久锁存且只能下电重启清除 | 已确认 |
| 8 | 温度测量无效时风扇默认状态是什么？ | 建议保持当前状态并上报故障，需热安全评估 | 待确认 |
| 9 | 充电结束条件是什么？ | 结合 SOC、单体和充电电流判据 | 待确认 |
| 10 | 电流传感器安装方向是否已确认？ | 充电为正、放电为负 | 待实测确认 |
| 11 | 是否需要记录 DTC 和故障快照？ | 建议 V1 至少记录当前故障和最近故障 | 待确认 |
| 12 | 100 ms 周期是否满足高压上电和故障关断要求？ | 需结合接触器和整车安全时序确认 | 待确认 |

## 10. 成功标准

- `BMS_Core` 可在 100 ms 固定周期下稳定执行，不发生超时。
- 105 路电压、35 路温度和 IVT-S 电流/U1/U2/W/As 均可获得并带有效性状态。
- 所有高压接触器状态转换满足顺序、互锁和故障断开要求。
- 预充成功、失败和传感器无效场景可正确区分。
- 持续过流、过压、欠压、过温、低温和 CAN 超时场景可正确检测。
- 故障按 0~3 三级定义：1 级仅提示，2 级输出可标定充/放电降额系数，3 级置位 `FatalFlt` 并下高压；通信/断线故障不强行设计 2 级。
- CC/CV 充电模式可正确切换，请求值不越界。
- 风扇按双阈值控制，无频繁抖动。
- 所有关键需求可在 MIL/HIL 或台架测试中验证。

## Appendix A：相关文档

- [BMS Software Architecture V0.2](./BMS_Software_Architecture_v0.2.md)
- [Simulink 信号命名规范 V0.9](./Simulink_Signal_Naming_Convention_v0.9.md)
- [DBC 说明](../01_Reference/CommunicationProtocols/0_DBC说明.md)
- [FSEC BMS CAN DBC](../01_Reference/CommunicationProtocols/FSEC_BMS_CAN_ANSI.dbc)
- [FSEC 自制 BMS：MathWorks BMS 主状态机的翻译及理解](https://zhuanlan.zhihu.com/p/629876470)

## 变更记录

| 版本 | 日期 | 内容 |
|---|---|---|
| V0.1 | 2026-12-08 | 初稿，基于现有 Simulink 状态机、SOC 模型、DBC 和已确认项目约束编写 |
| V0.2 | 2026-12-08 | 细化主状态定义、状态转移优先级、14 条主状态转移、8 条充电子状态转移和建压联动条件 |
| V0.3 | 2026-12-16 | 合并故障分级设计与故障管理内容到第 6.5 节，补充三级阈值、降额系数、数据有效性、DBC 映射、模型状态及验收场景 |
