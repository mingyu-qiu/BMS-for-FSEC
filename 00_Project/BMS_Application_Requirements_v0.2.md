# FSEC BMS 应用层功能需求

## 文档状态：Draft

| 项目 | 内容 |
|---|---|
| 文档编号 | BMS-REQ-APP-001 |
| 版本 | V0.2 |
| 日期 | 2026-12-08 |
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
        └─ fault summary
        │
        ▼
BMS_Comm / BMS_BSW
```

## 3. 已确认的输入约束

| 项目 | 约束 |
|---|---|
| 电池配置 | 5 个电池组，每组 24 串，共 120 路单体电压 |
| 温度采集 | 40 个温度通道 |
| 电流传感器 | Isabellenhuette IVT-S |
| IVT-S 电流 | 32 位有符号，充电为正、放电为负 |
| IVT-S U1 | 主继电器内侧电池电压，用于总压和预充内侧电压 |
| IVT-S U2 | 主继电器外侧负载电压，用于辅助预充差压判断 |
| IVT-S W/As | 功率和安秒积分由传感器计算，应用层使用或转发 |
| BMS 核心周期 | 初步 100 ms |
| 告警等级 | 0=无告警，1=1 级，2=2 级，3=3 级，不定义 4 级 |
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
| `CellVolt` | mV | 0~5000 | BMS_Comm | 120 路单体电压数组 |
| `CellTemp` | degC | -40~120 | BMS_Comm | 40 路温度数组 |
| `PackCurrent` | A | -1000~1000 | IVT-S | 充电为正、放电为负 |
| `RlyInsideVolt` | V | 0~900 | IVT-S U1 | 主继电器内侧电压 |
| `RlyOutsideVolt` | V | 0~900 | IVT-S U2 | 主继电器外侧电压 |
| `PackPower` | W | 32 位有符号 | IVT-S W | 传感器计算功率，可在通信层按需换算为 kW |
| `PackChargeAs` | As | 32 位有符号 | IVT-S As | 安秒积分，换算 Ah 需除以 3600 |
| `VCUReq` | enum | Standby/Charge/Run | VCU 报文 | 上层工作请求 |
| `ChargerAvailable` | bool | 0/1 | CCS_STATUS | 充电机在线状态 |
| `SensorDataValid` | bool | 0/1 | BMS_Comm | 测量数据有效性 |
| `CANRxTimeout` | bool | 0/1 | BMS_Comm_Status | 关键报文超时 |
| `CANRxMsgCount` | count | 0~15 | BMS_Comm_Status | IVT-S 丢帧检测 |
| `InitSOC` | % | 0~100 | NVM/策略 | 上电或重初始化 SOC |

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
| `REQ_BMS_APP_002` | 已确认 | BMS 应用层应接收并处理 120 路单体电压。 | MIL、HIL、通道注入 |
| `REQ_BMS_APP_003` | 已确认 | BMS 应用层应接收并处理 40 路温度。 | MIL、HIL、通道注入 |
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
| `SensorDataValid` | 单体电压、温度、IVT-S 电流、U1 和 U2 均有效，错误位无效且消息计数连续 |
| `PrechgReady` | U1、U2 有效，比例判定和绝对压差判定满足 `cal_PrechgVoltRatio` 与 `cal_PrechgDiffMax` |
| `HVReady` | 接触器完成主负→预充→主正时序，预充已断开，`HVState=On` |
| `ChgStartEnable` | `SensorDataValid`、无阻止充电故障、`CellVoltMax < cal_ChgStartVoltMax` |
| `ChgDone` | `ChgReqCurr <= (cal_ChgCCCurr / cal_ChgTermFactor)` 且持续时间超过 `cal_ChgTermTime` |
| `FatalFlt` | 任一要求断开高压的故障成立，包括持续过流、过压、欠压、高低温、预充失败、CAN 超时和电压传感器不一致 |
| `ResetReq` | 满足待确认的故障复位条件，例如 VCU 明确 Reset 或重新上电 |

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
| `TR_BMS_MAIN_012` | `Error` | `ResetReq=false` | `Error` | 保持故障锁存，禁止高压重新闭合 |
| `TR_BMS_MAIN_013` | `Error` | `ResetReq=true`、全部锁存故障条件已消失、`SensorDataValid=true` | `Standby` | 清除可恢复故障，全部继电器保持断开，等待新的 VCU 请求 |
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

| ID | 状态 | 需求 | 验证方式 |
|---|---|---|---|
| `REQ_BMS_APP_032` | 现有实现 | 当持续充电或放电电流超过对应阈值并维持超过 `cal_FltDebounceTime` 时，BMS 应置位对应过流故障。 | 持续过流测试 |
| `REQ_BMS_APP_033` | 现有实现 | 当单体电压最大值超过 `cal_CellVoltHighThd` 并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellVoltHighFlt`。 | 过压测试 |
| `REQ_BMS_APP_034` | 现有实现 | 当单体电压最小值低于 `cal_CellVoltLowThd` 并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellVoltLowFlt`。 | 欠压测试 |
| `REQ_BMS_APP_035` | 现有实现 | 当最高温度超过 `cal_CellTempHighThd` 并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellTempHighFlt`。 | 高温测试 |
| `REQ_BMS_APP_036` | 现有实现 | 当最低温度低于 `cal_CellTempLowThd` 并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `CellTempLowFlt`。 | 低温测试 |
| `REQ_BMS_APP_037` | 现有实现 | 当单体电压总和与 IVT-S U1 内侧电压差超过 `cal_VoltSensorDiffMax` 并维持超过 `cal_FltDebounceTime` 时，BMS 应置位 `VoltSensorFlt`。 | 电压一致性故障注入 |
| `REQ_BMS_APP_038` | 现有实现 | 当关键 CAN 报文超过 `cal_CANRxTimeout` 未更新时，BMS 应置位 `CANRxTimeout`。 | CAN 超时测试 |
| `REQ_BMS_APP_039` | 建议 | 故障信号应形成统一的 `FltSummary`，并将故障等级限制在 0~3。 | 故障汇总测试 |
| `REQ_BMS_APP_040` | 已确认 | BMS 应用层不应实现瞬态过流保护，也不应依赖 100 ms 调度检测持续时间远小于 100 ms 的故障。 | 需求审查 |
| `REQ_BMS_APP_041` | 已确认 | BMS 应用层不应重复实现绝缘检测和绝缘保护；该功能由 Bender 完成。 | 需求审查 |
| `REQ_BMS_APP_042` | 待确认 | 所有关键保护阈值、判定时间和恢复迟滞应可通过标定参数配置。 | 参数修改测试 |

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
| `HighTempLim` | `cal_CellTempHighThd` | 高温保护阈值 | 待确认 |
| `LowTempLim` | `cal_CellTempLowThd` | 低温保护阈值 | 待确认 |
| `OverVoltLim` | `cal_CellVoltHighThd` | 单体过压阈值 | 待确认 |
| `UnderVoltLim` | `cal_CellVoltLowThd` | 单体欠压阈值 | 待确认 |
| `SensorVoltLim` | `cal_VoltSensorDiffMax` | 总压与 U1 一致性阈值 | 待确认 |
| `TimeoutCAN` | `cal_CANRxTimeout` | CAN 接收超时 | 待确认 |
| `CloseFanThrsld` | `cal_FanOffTemp` | 风扇关闭温度 | 待确认 |
| `OpenFanThrsld` | `cal_FanOnTemp` | 风扇开启温度 | 待确认 |
| `RealCapacity` | `cal_PackCapacity` | 电池包可用容量 | 待确认 |
| 新增 | `cal_ChgTermTime` | 充电截止条件持续时间 | 待确认 |
| 新增 | `cal_PrechgDiffMax` | 预充完成时 U1/U2 最大绝对压差 | 待确认 |
| 新增 | `cal_RlyFeedbackTimeout` | 继电器反馈不一致判定时间 | 待确认 |

当前模型加载时提示缺少 `SlddByQmy.sldd`，参数值无法通过模型工作区解析。正式需求评审前需要恢复数据字典并填入有依据的参数值。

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
| `SCN_BMS_APP_013` | 故障锁存与复位 | 故障出现后消失，复位请求未满足 | 保持 Error 和继电器断开；满足复位条件后才回到 Standby |
| `SCN_BMS_APP_014` | 充电正常结束 | CV 阶段电流低于截止值并保持 | 进入 Charge_Complete，充电请求置 0，退出到 Standby |

## 9. 待确认问题

### 9.1 当前模型基线问题

| 问题 | 影响 | 处理建议 |
|---|---|---|
| `MasterModel.slx` 引用的 `SlddByQmy.sldd` 缺失 | 无法可靠解析模型参数和完成部分仿真/编译 | 恢复数据字典或迁移到新的 `BMS_DataDictionary.sldd` |
| CAN Pack/Unpack 出现 `MsgList` 设置无效警告 | 当前模型与 DBC 的报文绑定可能失效 | 按最新 `FSEC_BMS_CAN_ANSI.dbc` 修复报文绑定并执行 MIL 回归 |

| # | 问题 | 当前建议 | 决策 |
|---|---|---|---|
| 1 | 电池化学体系和单体上下限是多少？ | 按 120 串实际电芯规格确定 | 待确认 |
| 2 | 40 路温度的具体位置和权重如何分配？ | 先按最大值保护，后续增加分区统计 | 待确认 |
| 3 | SOC 初始化来源是什么？ | NVM 上次 SOC，开机条件允许时 OCV 修正 | 待确认 |
| 4 | SOH 是否进入 V1？ | 当前列为非目标 | 待确认 |
| 5 | 主动/被动均衡是否进入 V1？ | 当前列为非目标 | 待确认 |
| 6 | 预充判定只使用电压比例，还是同时使用绝对压差？ | 建议同时检查比例和绝对压差 | 待确认 |
| 7 | 故障锁存和复位方式是什么？ | 建议锁存关键故障，需明确人工或 VCU 复位条件 | 待确认 |
| 8 | 温度测量无效时风扇默认状态是什么？ | 建议保持当前状态并上报故障，需热安全评估 | 待确认 |
| 9 | 充电结束条件是什么？ | 结合 SOC、单体和充电电流判据 | 待确认 |
| 10 | 电流传感器安装方向是否已确认？ | 充电为正、放电为负 | 待实测确认 |
| 11 | 是否需要记录 DTC 和故障快照？ | 建议 V1 至少记录当前故障和最近故障 | 待确认 |
| 12 | 100 ms 周期是否满足高压上电和故障关断要求？ | 需结合接触器和整车安全时序确认 | 待确认 |

## 10. 成功标准

- `BMS_Core` 可在 100 ms 固定周期下稳定执行，不发生超时。
- 120 路电压、40 路温度和 IVT-S 电流/U1/U2/W/As 均可获得并带有效性状态。
- 所有高压接触器状态转换满足顺序、互锁和故障断开要求。
- 预充成功、失败和传感器无效场景可正确区分。
- 持续过流、过压、欠压、过温、低温和 CAN 超时场景可正确检测。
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
