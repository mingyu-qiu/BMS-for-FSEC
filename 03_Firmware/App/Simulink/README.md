# BMS_Core Simulink Model

本目录存放 BMS 应用层核心模型。

## Models/BMS_Core.slx

`BMS_Core` 采用以下应用层信号链：

```text
CellVolt / CellTemp
PackCurrent / U1 / U2
VCUReq / 状态与有效性
        │
        ▼
   BSU_Measurement
        │
        ├─ SOCEst
        ├─ Protection ──→ FatalFlt / FltSummary
        ├─ ChgEnableCalc
        └─ FanControl
        │
        ▼
  StateMachine ──→ HVControl / ChgControl
        │                 │
        └────────┬────────┘
                 ▼
          OutputArbiter
                 │
                 ▼
      CAN 应用输出 / 继电器与风扇命令
```

主要子系统：

| 子系统 | 职责 |
|---|---|
| `BSU_Measurement` | 分为 `CellVoltStats`、`CellTempStats`，输出虚拟总线 `Bus_BSUMeasurement` |
| `IVT_Measurement` | 打包 IVT-S 测量信号与 `IVTDataValid`，输出虚拟总线 `Bus_IVTMeasurement` |
| `SOCEst` | 安时积分、OCV 修正和加权输出 |
| `FaultManagement` | 电压、温度、压差、Pack 电压/SOC 三级判定，输出 `AlmLevel` 与充/放电降额系数 |
| `Sf_Protection` | 保留预充、继电器、电压一致性和通信等严重故障判定 |
| `ChgEnableCalc` | 充电启动使能条件计算 |
| `Sf_ChgControl` | `Idle/Init/CC/CV/Complete` 充电控制 |
| `FanControl` | 风扇启停回差控制 |
| `Sf_BMSStateMachine` | `Init/Standby/Run/Charge/Error` 主状态机 |
| `HVControl` | 主负、预充、主正接触器时序及预充判断 |
| `Sf_OutputArbiter` | 故障和模式下最终输出仲裁 |

## 接口边界

`VCUReq` 在根入口保持 `uint8`，在进入 `Sf_BMSStateMachine` 前转换为 `BMSReqType`；`BMSState`、`HVState` 和 `ChgState` 在根出口转换回 `uint8`。

内部枚举：

```text
BMSReqType
  Standby=0, Run=1, Charge=2

BMSStateType
  Init=0, Standby=1, Run=2, Charge=3, Error=4

HVStateType
  Off=0, Init=1, On=2

ChgStateType
  Idle=0, Init=1, CC=2, CV=3, Complete=4
```

## 主要输入

| 名称 | 类型/维度 | 说明 |
|---|---|---|
| `CellVolt` | single[cst_CellVoltNum]，V | 单体电压；由 BMS_Comm 将 DBC 的 mV 换算为 V |
| `CellTemp` | single[cst_CellTempNum]，degC | 单体温度 |
| `PackCurrent` | single | 包电流，充电为正、放电为负 |
| `RlyInsideVolt` | single | IVT-S U1，继电器内侧电压 |
| `RlyOutsideVolt` | single | IVT-S U2，继电器外侧电压 |
| `PackPower` | single | IVT-S 功率 |
| `PackCharge` | single[A*s] | IVT-S 安秒积分 |
| `VCUReq` | uint8 | 0=Standby，1=Run，2=Charge |
| `VCUReqValid` | boolean | VCU 请求有效 |
| `ChargerAvailable` | boolean | 充电机可用 |
| `CANRxTimeout` | boolean | 关键 CAN 报文超时 |
| `IVTDataValid` | boolean | IVT-S 测量数据有效 |
| `NegRlyState` | boolean | 主负继电器状态反馈 |
| `PrechgRlyState` | boolean | 预充继电器状态反馈 |
| `PosRlyState` | boolean | 主正继电器状态反馈 |

`SensorDataValid` 由 `BMS_Core` 顶层内部生成：`CellDataValid && IVTDataValid`，不作为外部输入。

## 主要输出

| 名称 | 类型 | 说明 |
|---|---|---|
| `BMSState` | uint8 | 主状态 |
| `HVState` | uint8 | 高压状态 |
| `ChgState` | uint8 | 充电状态 |
| `NegRlyCmd` / `PrechgRlyCmd` / `PosRlyCmd` | boolean | 三路接触器最终命令 |
| `FanCmd` | boolean | 风扇开启命令 |
| `ChgReqVolt` / `ChgReqCurr` | single | 充电请求 |
| `ChgCompleteState` | boolean | 充电完成状态 |
| `PackPowerMeasured` / `PackChargeMeasured` | single | IVT-S 测量结果转发 |
| `PackSOC` / `ISOC` / `VSOC` / `SOCValid` | single/boolean | SOC 估算结果 |
| `FatalFlt` / `AlmLevel` | boolean/uint8 | 3 级严重故障与全局告警等级 |
| `ChgPowerDerateFactor` / `DischgPowerDerateFactor` | single | 充电/回馈、放电/驱动功率降额系数，范围 0~1 |
| 各分项 `*Flt` | boolean | 电压、温度、过流、通信及高压故障 |

## 安全和状态原则

- 故障复位仅允许下电重启，不建立软件复位路径。
- `Error` 状态锁存，不响应软件请求。
- Run 与 Charge 之间切换必须先断开高压，再重新执行建压流程。
- 预充期间主状态保持 `Standby`，`HVState=Init`。
- `FatalFlt` 或 `Error` 时，接触器和充电请求由 `OutputArbiter` 强制清零。
- 1 级仅提示，2 级只输出降额系数，3 级置位 `FatalFlt` 并下高压。
- 风扇不因 `FatalFlt` 被无条件关闭，仍按温度控制策略运行。

## 参数初始化

`BMS_Core.slx` 已关联：

```text
Reference/DataDictionary/BMS_DataDictionary.sldd
```

标定量、固定常量和枚举由数据字典提供。工程启动脚本不再向 Base Workspace 注入同名参数，模型的 `PreLoadFcn` 保持为空。

新增保护与充电参数目前均为占位值，包括：

```text
cst_CellVoltNum         = 105
cst_CellTempNum         = 35
cal_CellVoltHighL3Thd   = 4.2 V
cal_CellVoltHighL1Thd   = 4.10 V
cal_CellVoltHighL2Thd   = 4.15 V
cal_CellVoltLowL3Thd    = 2.8 V
cal_CellTempHighL3Thd   = 55 degC
cal_CellTempLowL3Thd    = -10 degC
cal_PackSOCHighL1Thd    = 95 %
cal_PackSOCHighL2Thd    = 98 %
cal_PackSOCLowL1Thd     = 20 %
cal_PackSOCLowL2Thd     = 10 %
cal_PackSOCLowL3Thd     = 5 %
cal_ChgPowerDerateFactor    = 0.70
cal_DischgPowerDerateFactor = 0.70
cal_FltDebounceTime     = 0.5 s
cal_ChgStartVoltMax     = 4.1 V
cal_ChgReqVolt          = 492 V
```

## 仿真

- 固定步长：0.1 s
- 核心执行周期：100 ms
- `isHVReady`、`ChgCompleteState`、`PrechgFlt` 和 `RlyFlt` 反馈均经过 Unit Delay，避免代数环
- `BSU_Measurement` 的极值编号为 1-based；若没有任何通道匹配极值（例如输入为 `NaN`），输出为 `0`

## 需求与验证

现有测试件和需求链接仍基于重构前的主状态机接口。完成架构冻结后，应同步更新：

- `Requirement/Document/BMS_Core_MainStateMachine_Requirements.md`
- `Requirement/Sets/BMS_Core_MainStateMachine_Requirements.slreqx`
- `TestHarness/Tests/BMS_Core_StateMachineTests.mldatx`

在测试件更新前，不将旧测试结果作为当前模型的验证结论。
