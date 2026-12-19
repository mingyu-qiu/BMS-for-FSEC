# BMS_Core 主状态机需求规范

| 项目 | 内容 |
|---|---|
| 文档状态 | Draft |
| 版本 | V0.1 |
| 日期 | 2026-12-09 |
| 适用模型 | `Models/BMS_Core.slx` |
| 被测组件 | `BMS_Core/Sf_BMSStateMachine` |
| 上游需求 | `00_Project/BMS_Application_Requirements_v0.2.md` |
| 执行周期 | 100 ms |

## 1. 范围

本文定义 BMS 主状态机的状态、状态迁移、安全输出和充电控制需求。高压接触器的详细预充时序由独立的高压管理器实现，主状态机仅通过 `HVCloseReq`、`HVOpenReq` 和 `HVReady` 与其交互。

状态编码：

| 值 | 状态 |
|---:|---|
| 0 | `Init` |
| 1 | `Standby` |
| 2 | `Run` |
| 3 | `Charge` |
| 4 | `Error` |

## 2. 接口需求

| ID | 状态 | 需求 |
|---|---|---|
| `REQ_BMS_APP_061` | Draft | BMS 主状态机应使用 `VCUReq` 选择 `Standby` (`0`)、`Run` (`1`) 或 `Charge` (`2`) 运行。 |
| `REQ_BMS_APP_062` | Draft | BMS 主状态机应使用 `VCUReqValid` 和 `SensorDataValid` 拒绝缺少有效通信和有效传感器数据支持的请求。 |
| `REQ_BMS_APP_063` | Draft | BMS 主状态机应将 `HVReady` 作为高压系统已具备 Run 或 Charge 运行条件的唯一指示。 |
| `REQ_BMS_APP_064` | Draft | BMS 主状态机应通过 `BMSState` 上报当前状态，并应保证同一时刻仅有一个主状态处于激活状态。 |

## 3. 初始化与 Standby

| ID | 状态 | 需求 | Rationale |
|---|---|---|---|
| `REQ_BMS_APP_016` | Draft | 当 BMS 应用初始化时，BMS 应在一个 100 ms 控制周期后进入 `Standby`，并应通过 `HVCloseReq=false` 和 `HVOpenReq=true` 请求断开高压。 | 在接收车辆运行请求前提供确定的安全状态。 |
| `REQ_BMS_APP_021` | Draft | 当 `VCUReqValid=false` 时，BMS 应保持或返回 `Standby`，且不应进入 `Run` 或 `Charge`。 | 防止依赖过期或无效控制请求运行。 |
| `REQ_BMS_APP_065` | Draft | 处于 `Standby` 时，BMS 应保持 `ChgReqCurr=0` 和 `ChgDone=false`。 | 防止在 Charge 状态外产生意外充电输出。 |
| `REQ_BMS_APP_066` | Draft | 处于 `Standby` 时，仅当 `VCUReqValid=true`、`FatalFlt=false` 且允许 Run 或 Charge 运行时，BMS 才应请求建立高压。 | 防止对无效或禁止的请求建立高压。 |

## 4. Run 状态

| ID | 状态 | 需求 | Rationale |
|---|---|---|---|
| `REQ_BMS_APP_017` | Draft | 当 VCU 请求 Run，且 `VCUReqValid=true`、`FatalFlt=false`、`HVReady=true` 且高压重开锁未激活时，BMS 应迁移到 `Run`。 | 仅在高压管理器确认就绪后允许放电运行。 |
| `REQ_BMS_APP_067` | Draft | 处于 `Run` 时，BMS 应保持 `HVCloseReq=false`、`HVOpenReq=false`、`ChgReqCurr=0` 和 `ChgDone=false`。 | 保持已建立的高压通路，同时不发出充电命令。 |
| `REQ_BMS_APP_068` | Draft | 当处于 `Run` 时收到 Standby 请求、Charge 请求或 `VCUReqValid=false`，BMS 应迁移到 `Standby` 并请求断开高压。 | 确保通过 Standby 转移点受控退出运行模式。 |

## 5. Charge 状态

| ID | 状态 | 需求 | Rationale |
|---|---|---|---|
| `REQ_BMS_APP_018` | Draft | 当 VCU 请求 Charge，且 `VCUReqValid=true`、`FatalFlt=false`、`ChgStartEnable=true`、`HVReady=true` 且高压重开锁未激活时，BMS 应迁移到 `Charge`。 | 仅在全部运行前提条件满足时开始充电。 |
| `REQ_BMS_APP_043` | Draft | 当 BMS 进入 `Charge` 时，应将 `ChgReqCurr` 初始化为 `0 A`，并在进入 CC 或 CV 充电前保持一个 100 ms 控制周期的充电初始化状态。 | 避免充电入口处电流突变，并保证确定的充电启动阶段。 |
| `REQ_BMS_APP_044` | Draft | 当最高单体电压 `CellVoltMax` 低于 `cal_ChgCVVoltThd` (`4.1 V`) 时，BMS 应进入恒流充电，并请求 `cal_ChgCCCurr` (`10 A`)。 | 定义 CC 充电阶段。 |
| `REQ_BMS_APP_045` | Draft | 当 `CellVoltMax` 达到或超过 `cal_ChgCVVoltThd` (`4.1 V`) 时，BMS 应进入恒压充电，并按照高于 `cal_ChgCVVoltThd` 的电压误差乘以 `cal_ChgCVGain` (`10 A/V`) 来降低 `ChgReqCurr`。 | 在接近充电截止时限制单体电压。 |
| `REQ_BMS_APP_046` | Draft | 充电期间，BMS 应将 `ChgReqCurr` 限制在 `0 A` 至 `cal_ChgCurrMax` (`20 A`) 的范围内。 | 防止产生无效充电电流请求。 |
| `REQ_BMS_APP_069` | Draft | 处于 `Charge` 时，BMS 应保持 `HVCloseReq=false` 和 `HVOpenReq=false`。 | 维持已建立的高压通路。 |
| `REQ_BMS_APP_047` | Draft | 当 VCU 请求 Standby、请求 Run、出现 `VCUReqValid=false` 或 `ChgDone=true` 时，BMS 应退出 `Charge`，将 `ChgReqCurr=0`，并迁移到 `Standby`。 | 提供统一的充电安全退出路径。 |
| `REQ_BMS_APP_070` | Draft | 当 `cal_ChgTermFactor` 大于零，且 `ChgReqCurr` 保持小于或等于 `cal_ChgCCCurr / cal_ChgTermFactor` 至少 `cal_ChgTermTime` (`5 s`) 时，BMS 应进入 `Charge_Complete` 并设置 `ChgDone=true`。 | 定义确定的充电截止条件。 |

## 6. 故障与复位

| ID | 状态 | 需求 | Rationale |
|---|---|---|---|
| `REQ_BMS_APP_019` | Draft | 若在 `Standby`、`Run` 或 `Charge` 中 `FatalFlt=true`，BMS 应迁移到 `Error`，设置 `HVCloseReq=false`、`HVOpenReq=true` 和 `ChgReqCurr=0`。 | 在阻止运行的故障发生后使高压系统进入安全状态。 |
| `REQ_BMS_APP_020` | Draft | 处于 `Error` 时，BMS 应锁存故障状态；不得通过软件 `ResetReq` 清除 Error，只有控制器下电并重新上电自检后才能重新初始化。 | 防止故障在现场被软件复位后未经自检继续运行。 |
| `REQ_BMS_APP_071` | Draft | 控制器重新上电后，BMS 应完成初始化并进入 `Standby`，同时保持所有高压命令处于安全断开状态；运行期间的 `ResetReq` 不得触发 Error 到 Standby 的迁移。 | 保证故障只能通过下电重启和自检恢复。 |
| `REQ_BMS_APP_072` | Draft | 处于 `Error` 时，BMS 不应请求闭合高压，也不应输出非零充电电流。 | 防止在阻止运行的故障锁存期间继续运行。 |

## 7. 模式切换与高压互锁

| ID | 状态 | 需求 | Rationale |
|---|---|---|---|
| `REQ_BMS_APP_022` | Draft | BMS 不应同时上报 `Run` 和 `Charge`。 | 保证运行模式互斥。 |
| `REQ_BMS_APP_073` | Draft | 当 BMS 退出 `Run` 或 `Charge` 后，应要求高压管理器上报 `HVReady=false`，之后才允许再次迁移到 Run 或 Charge。 | 防止模式切换时复用已经过期的高压就绪指示。 |
| `REQ_BMS_APP_074` | Draft | BMS 不得在同一个控制周期内同时置位 `HVCloseReq=true` 和 `HVOpenReq=true`。 | 防止输出相互矛盾的高压命令。 |

## 8. 模型实现映射

| 需求 | 实现元素 |
|---|---|
| `REQ_BMS_APP_016` | `Sf_BMSStateMachine/Init`，`Init -> Standby` 转移 |
| `REQ_BMS_APP_017` | `Standby -> Run` 转移，`Run` 状态动作 |
| `REQ_BMS_APP_018` | `Standby -> Charge` 转移，`Charge` 状态动作 |
| `REQ_BMS_APP_019` | `Standby/Run/Charge -> Error` 转移，`Error` 状态动作 |
| `REQ_BMS_APP_020`、`071`、`072` | `Error` 状态锁存动作，上电初始化路径 |
| `REQ_BMS_APP_021` | `Standby` during 动作，`Run/Charge -> Standby` 转移 |
| `REQ_BMS_APP_022` | Stateflow 主状态互斥分解 |
| `REQ_BMS_APP_043` | `Charge_Init` 状态动作，`isChgInitDone` 启动完成标志 |
| `REQ_BMS_APP_044` | `Charge_CC` 状态动作 |
| `REQ_BMS_APP_045`、`046` | `Charge_CV` during 动作 |
| `REQ_BMS_APP_047` | `Charge -> Standby` 转移 |
| `REQ_BMS_APP_070` | `Charge_CV -> Charge_Complete` 转移，`Charge_Complete` 状态动作 |
| `REQ_BMS_APP_073` | `isHVReopenRequired`，`Standby` during 动作，`Run/Charge -> Standby` 转移动作 |
| `REQ_BMS_APP_074` | `Standby`、`Run`、`Charge` 和 `Error` 的入口及 during 动作 |

## 9. 验证准则

- 所有需求必须建立从 Stateflow 实现元素到需求的 `Implement` 链接。
- 测试必须覆盖 `Run`、`Charge`、`Error`、无效请求和高压重开锁存路径。
- 覆盖率目标为 Execution、Decision、Condition 和 MC/DC 全部达到 100%；不可达目标必须记录原因和豁免依据。
- 每个测试用例必须同时记录 `BMSState`、`HVCloseReq`、`HVOpenReq`、`ChgReqCurr` 和 `ChgDone`。
