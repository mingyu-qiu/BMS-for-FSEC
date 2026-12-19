# BMS_Core FaultManagement 需求规范

| 项目 | 内容 |
|---|---|
| 文档状态 | Draft |
| 版本 | V0.1 |
| 日期 | 2026-12-18 |
| 适用模型 | `Models/BMS_Core.slx` |
| 被测组件 | `BMS_Core/FaultManagement` |
| 上游需求 | `00_Project/BMS_Application_Requirements_v0.2.md` 第 6.5 节 |
| 执行周期 | 100 ms |

## 1. 范围

本文定义 `FaultManagement` 子系统的输入解析、三级故障判定、防抖、回差恢复、锁存、等级汇总、降额系数和总线输出需求。预充失败、继电器、VCU/CAN 通信和 Bender 绝缘保护由对应模块负责，不在本子系统内重复判定。

## 2. 需求清单

| ID | 状态 | 需求 | Rationale |
|---|---|---|---|
| `REQ_BMS_FM_001` | Draft | `FaultManagement` 应解析 `Bus_BSUMeasurement` 得到 `CellVoltMax`、`CellVoltMin`、`CellTempMax`、`CellTempMin`、`CellDataValid`，解析 `Bus_IVTMeasurement` 得到 `PackCurrent`、`RlyInsideVolt`、`IVTDataValid`，解析 `Bus_SOCEst` 得到 `PackSOC`、`SOCValid`。 | 明确内部故障判断的数据来源。 |
| `REQ_BMS_FM_002` | Draft | 当 `CellDataValid=true` 时，`CellVoltMax` 应分别按 `cal_CellVoltHighL1Thd`、`cal_CellVoltHighL2Thd`、`cal_CellVoltHighL3Thd` 进行严格大于比较；`CellVoltMin` 应分别按 `cal_CellVoltLowL1Thd`、`cal_CellVoltLowL2Thd`、`cal_CellVoltLowL3Thd` 进行严格小于比较，并输出对应故障标志和告警等级。 | 实现单体过压和欠压保护。 |
| `REQ_BMS_FM_003` | Draft | 当 `CellDataValid=true` 时，`CellTempMax` 应分别按 `cal_CellTempHighL1Thd`、`cal_CellTempHighL2Thd`、`cal_CellTempHighL3Thd` 进行严格大于比较；`CellTempMin` 应分别按 `cal_CellTempLowL1Thd`、`cal_CellTempLowL2Thd`、`cal_CellTempLowL3Thd` 进行严格小于比较，并输出对应故障标志和告警等级。 | 实现单体过温和欠温保护。 |
| `REQ_BMS_FM_004` | Draft | 当 `CellDataValid=true` 时，`FaultManagement` 应按 `CellVoltMax - CellVoltMin` 和 `CellTempMax - CellTempMin` 计算单体压差和温差，并按对应 L1/L2/L3 标定阈值输出压差、温差故障标志与告警等级。 | 实现单体不一致保护。 |
| `REQ_BMS_FM_005` | Draft | 当 `IVTDataValid=true` 时，`RlyInsideVolt` 应按 `cal_PackVoltHighL1/L2/L3Thd` 和 `cal_PackVoltLowL1/L2/L3Thd` 输出 Pack 过压/欠压标志与告警等级。 | 实现整包电压保护。 |
| `REQ_BMS_FM_006` | Draft | 当 `SOCValid=true` 时，`PackSOC` 应按 `cal_PackSOCHighL1/L2Thd` 输出 SOC 过高 L1/L2 告警，按 `cal_PackSOCLowL1/L2/L3Thd` 输出 SOC 过低 L1/L2/L3 告警。SOC 过高不定义 L3。 | 实现 SOC 分级保护。 |
| `REQ_BMS_FM_007` | Draft | 当 `IVTDataValid=true` 时，`PackCurrent > cal_ChgCurrHighL3Thd` 应判定为充电过流 3 级故障；`PackCurrent < -cal_DischgCurrHighL3Thd` 应判定为放电过流 3 级故障。过流故障不设计 L1/L2，也不设计瞬态过流变量。 | 在 100 ms 调度下保护持续过流。 |
| `REQ_BMS_FM_008` | Draft | `CellDataValid=false` 经防抖后应输出 `BSUOfflineFlt` 和 3 级 `BSUOfflineAlmLevel`；`IVTDataValid=false` 经防抖后应输出 `HallOpenFlt`，并在全局等级中按 3 级处理。 | 检测 BSU 和 IVT/霍尔数据失效。 |
| `REQ_BMS_FM_009` | Draft | 所有故障阈值比较应经数据有效性门控和 `DebounceOnDelay` 确认，确认时间由 `cal_FltDebounceTime` 控制；L1/L2 故障应锁存，并在数据有效、测量值越过回差且持续时间达到 `cal_FltRecoverTime` 后自动复位。L3 故障应永久锁存至控制器下电重启。 | 防止抖动误报并提供确定的故障保持行为。 |
| `REQ_BMS_FM_010` | Draft | 每个多级故障应把已确认的 L1/L2/L3 状态独立编码为 `uint8` 的 `1/2/3`，并通过 `MinMax(max)` 取最大值作为该故障等级；不得用等级相加计算。故障布尔标志应由对应告警等级是否非零得到，即 `*Flt = (*AlmLevel != 0)`。`PackSOCHighAlmLevel` 只允许 0/1/2，其余三级故障允许 0/1/2/3。 | 保证分级结果与实际最严重等级一致。 |
| `REQ_BMS_FM_011` | Draft | `AlmLevelMaxCalc` 应计算电压/温度类最大等级 `PowerVoltTempAlmLevel`，再对全部故障等级取最大值得到 `AlmLevel`；仅当 `AlmLevel==3` 时输出 `FatalFlt=true`。 | 提供统一全局故障等级和致命故障出口。 |
| `REQ_BMS_FM_012` | Draft | 当 `FatalFlt=true` 时，`ChgPowerDerateFactor` 和 `DischgPowerDerateFactor` 均应输出 0；否则当电压/温度类存在 L2 或 SOC 过高存在 L2 时，充电降额系数应为 `cal_ChgPowerDerateFactor`，当电压/温度类存在 L2 或 SOC 过低存在 L2 时，放电降额系数应为 `cal_DischgPowerDerateFactor`；无 L2 条件时对应系数应为 1。 | 将故障等级转换为可用充放电功率限制。 |
| `REQ_BMS_FM_013` | Draft | `FaultManagement` 应通过 `Bus_FaultManagement` 输出 14 类故障标志/等级、`FatalFlt`、`AlmLevel`、`ChgPowerDerateFactor` 和 `DischgPowerDerateFactor`，字段名称和顺序应与 `BusCreator_FaultManagement` 定义一致。 | 为顶层控制、限功率和通信映射提供稳定接口。 |
| `REQ_BMS_FM_014` | Draft | 当所有有效性信号为真且所有测量量处于正常范围时，所有故障标志应为 false，所有告警等级应为 0，`FatalFlt=false`，且 `ChgPowerDerateFactor=1`、`DischgPowerDerateFactor=1`。 | 定义无故障默认行为，防止误告警或无理降额。 |

## 3. 模型实现映射

| 需求 | 实现元素 |
|---|---|
| `REQ_BMS_FM_001` | `BusSelector_FaultBSU`、`BusSelector_FaultIVT`、`BusSelector_SOCEst` |
| `REQ_BMS_FM_002` | `CellVoltHighDetect`、`CellVoltLowDetect` |
| `REQ_BMS_FM_003` | `CellTempHighDetect`、`CellTempLowDetect` |
| `REQ_BMS_FM_004` | `CellVoltDeltaDetect`、`CellTempDeltaDetect` |
| `REQ_BMS_FM_005` | `PackVoltHighDetect`、`PackVoltLowDetect` |
| `REQ_BMS_FM_006` | `PackSOCHighDetect`、`PackSOCLowDetect` |
| `REQ_BMS_FM_007` | `ChgCurrHighDetect`、`DischgCurrHighDetect` |
| `REQ_BMS_FM_008` | `BSUOfflineDetect`、`HallOpenDetect`、`Conv_HallOpenLevel`、`Gain_HallOpenLevel3` |
| `REQ_BMS_FM_009` | 各检测子系统的比较、数据有效门控、`DebounceOnDelay`、恢复比较/防抖与 `SR_Latch` |
| `REQ_BMS_FM_010` | 各检测子系统的 L1/L2/L3 编码、Gain 和 `Max_*AlmLevel` |
| `REQ_BMS_FM_011` | `AlmLevelMaxCalc` |
| `REQ_BMS_FM_012` | `PowerDerateFactorCalc` |
| `REQ_BMS_FM_013` | `BusCreator_FaultManagement` |
| `REQ_BMS_FM_014` | 各检测子系统的正常默认路径、`AlmLevelMaxCalc`、`PowerDerateFactorCalc` |

## 4. 验证准则

- 每条需求应在 Requirements Toolbox 中建立到模型实现元素的 `Implement` 链接。
- 每条需求应有至少一条 Test Manager 用例建立 `Verify` 链接。
- 测试覆盖正常路径、L1/L2/L3 阈值边界、数据无效、防抖计时、回差恢复、L3 锁存、等级最大值、降额系数和输出总线。
- 覆盖率目标为 Decision、Condition、MC/DC 尽可能达到 100%；不可达或不可观测目标必须记录在覆盖率报告中。
