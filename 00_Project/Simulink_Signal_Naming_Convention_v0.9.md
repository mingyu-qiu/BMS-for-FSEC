# FSEC BMS Simulink 信号命名规范（评审版 V0.9）

| 项目 | 内容 |
|---|---|
| 文档状态 | 评审版，已吸收第一轮评审意见 |
| 日期 | 2026-12-06 |
| 适用范围 | BMS Simulink 模型、数据字典、CAN 接口、Stateflow 和生成代码 |
| 命名语言 | 标识符使用英文，说明和注释使用中文 |

## 1. 目的

统一 Simulink 建模过程中的命名方式，使团队成员能够仅通过名称判断：

- 信号属于哪个 BMS 功能域；
- 信号是测量值、请求、命令、状态还是故障；
- 信号来自 DBC 边界还是内部算法；
- 参数是否允许在线标定；
- 生成代码后对应的变量和接口是否容易追踪。

本规范优先解决最容易产生歧义的信号命名问题，不一次性重构现有全部模型。新信号从本规范发布后开始执行，旧信号结合模块评审逐步整改。

## 2. 核心原则

| 原则 | 说明 |
|---|---|
| 语义明确 | 名称表达物理量或控制含义，不使用 `Data1`、`Signal2`、`Temp` 等无语义名称 |
| 单一标准名 | 同一物理量在内部算法中只允许一种标准写法 |
| DBC 边界不改名 | CAN Pack/Unpack 使用的 DBC 信号名必须与 DBC 完全一致 |
| 边界后归一化 | DBC 原始名称只在接口层使用，进入算法层后转换为内部标准名称 |
| 名称与单位分离 | 计量单位写入 Simulink 的 `Unit` 属性，不重复写进信号名 |
| 可生成代码 | 所有标识符必须满足 C 标识符规则 |
| 缩写统一 | 技术缩写使用固定大小写，不出现 `Soc`、`SOC`、`soc` 混用 |

## 3. 基础词法规则

### 3.1 字符与长度

- 只允许 `A-Z`、`a-z`、`0-9` 和下划线 `_`。
- 首字符必须是英文字母。
- 禁止中文、空格、连字符、点号、括号、斜杠和百分号。
- 单个标识符不超过 31 个字符。

错误示例：

```text
电池总电压
pack voltage
Cell-Voltage
Voltage(V)
```

建议示例：

```text
PackVoltage
CellVoltMax
ChgReqCurr
```

### 3.2 大小写

- 信号、端口、总线和子系统使用大驼峰命名。
- 名称中的技术缩写保持全大写。
- `Rx` 和 `Tx` 作为固定技术标记保留大小写，不写成 `RX`、`rx` 或 `RX_`。

示例：

```text
PackVoltage
CellVoltMax
PackSOC
BMSState
CANRx
CANTx
```

禁止：

```text
packVoltage
PackSoc
CanRx
CellVolt_Max
```

### 3.3 缩写白名单

以下缩写统一使用全大写：

```text
BMS VCU CCS BMU BSU CAN DBC SOC SOH ISOC VSOC OCV DOD
HV LV ADC PWM LUT PID DTC ECU IVT MSD FSEC
```

`Rx`、`Tx` 不属于全大写缩写，统一写成 `CANRx`、`CANTx`。

科列源协议中仍使用 `HCU`。本规范将 BMS 内部功能域统一称为 `VCU`；DBC 报文名和信号名中的 `HCU` 只作为外部协议兼容名称保留，不进入 BMS Core 命名。

### 3.4 受控功能缩写

为控制复合信号名称长度，以下功能词在信号、参数和接口名称中统一使用缩写：

| 完整单词 | 标准缩写 | 示例 |
|---|---|---|
| Voltage | `Volt` | `PackVoltage`、`CellVoltMax` |
| Current | `Curr` | `PackCurrent`、`ChgReqCurr` |
| Temperature | `Temp` | `CellTempMax`、`FanOnTemp` |
| Charge | `Chg` | `ChgReqCurr`、`ChgState` |
| Discharge | `Dischg` | `DischgCurrLim`、`DischgCurrHighFlt` |
| Precharge | `Prechg` | `PrechgRlyCmd`、`PrechgFlt` |
| Relay / Contactor | `Rly` | `PosRlyCmd`、`NegRlyState` |
| Request | `Req` | `ChgReqVolt` |
| Command | `Cmd` | `PosRlyCmd`、`FanCmd` |
| Fault | `Flt` | `CellVoltHighFlt`、`CANRxTimeout` |
| Alarm | `Alm` | `AlmLevel` |
| Limit | `Lim` | `ChgCurrLim` |
| Threshold | `Thd` | `CellOVThd` |
| Average | `Avg` | `CellTempAvg` |
| Balance | `Bal` | `BalEnable` |
| Positive | `Pos` | `PosRlyCmd` |
| Negative | `Neg` | `NegRlyCmd` |
| Maximum | `Max` | `CellVoltMax` |
| Minimum | `Min` | `CellVoltMin` |

缩写规则：

- 只能使用本表定义的缩写，不得临时创造新的缩写。
- 正式文档、信号 Description 和用户界面中仍写完整中文或英文术语。
- 同一含义不能在部分信号中使用缩写、在另一些信号中使用全称。
- `Rly` 只表示 Relay/Contactor；Control 不使用 `Rly` 缩写，需要时使用完整单词或 `Ctrl`。
- 故障统一使用 `Flt`。通过受控缩写表固定含义后，`Flt` 不会产生歧义，同时可以缩短复合故障名称。
- 过压、欠压、过温和过流不使用 `OV`、`UV`、`OT`、`UT`、`OC`，内部信号使用 `High`、`Low` 等可读条件词。

### 3.5 单位和数据类型

- 物理量单位写入信号属性 `Unit`，例如 `V`、`A`、`degC`、`kW`、`%`。
- 一般不在信号名中添加 `_V`、`_A`、`_degC`。
- 只有同一模型中必须同时存在两种单位时才允许使用单位后缀，例如 `CellVolt_mV` 与 `CellVolt_V`。
- 信号类型通过 `Simulink.Signal`、端口数据类型或数据字典定义，不写进信号名。

## 4. 信号命名结构

推荐结构：

```text
[is]<Domain><Object>[<Attribute>]
```

其中：

- `Domain` 表示功能域，例如 `Pack`、`Cell`、`Chg`、`Rly`。
- `Object` 表示对象或物理量，例如 `Voltage`、`Current`、`Temp`。
- `Attribute` 表示请求、命令、状态、故障等语义。
- `is` 只用于含义简单的布尔条件，例如 `isHVReady`。

示例：

```text
PackVoltage
CellVoltMax
ChgReqCurr
PosRlyCmd
PrechgRlyState
CellVoltHighFlt
isHVReady
```

## 5. 推荐功能域

| 功能域 | 用途 | 示例 |
|---|---|---|
| `Pack` | 电池包总体状态 | `PackVoltage`、`PackCurrent` |
| `Cell` | 单体电压和温度 | `CellVoltMax`、`CellTempMin` |
| `SOC` / `SOH` | 荷电状态和健康状态 | `PackSOC`、`PackSOH` |
| `Chg` | 充电过程和充电请求 | `ChgReqVolt`、`ChgState` |
| `Dischg` | 放电限制和放电状态 | `DischgCurrLim`、`DischgCurrHighFlt` |
| `Rly` | 主正、主负和预充继电器 | `PosRlyCmd` |
| `Bal` | 被动或主动均衡 | `BalEnable` |
| `Fan` | 风扇控制 | `FanCmd`、`FanState` |
| `BMS` | 系统级状态和整体接口 | `BMSState`、`BMSMode` |
| `CAN` | 通信状态和报文接口 | `CANRxTimeout`、`CANTxEnable` |

## 6. 固定属性后缀

| 后缀 | 含义 | 示例 |
|---|---|---|
| `Cmd` | 本模块输出的控制命令 | `PosRlyCmd` |
| `Req` | 来自其他控制器的请求 | `ChgReqCurr` |
| `State` | 当前状态或物理状态 | `FanState` |
| `Mode` | 工作模式 | `BMSMode` |
| `Status` | 聚合状态字或状态摘要 | `BMSStatus` |
| `Enable` | 使能条件 | `BalEnable` |
| `Valid` | 数据有效性 | `PackCurrentValid` |
| `Timeout` | 通信或采样超时 | `CANRxTimeout` |
| `Flt` | 故障或故障等级 | `CellVoltHighFlt` |
| `Level` | 故障或告警等级 | `AlmLevel` |
| `Lim` | 动态限制值 | `DischgCurrLim` |
| `Raw` | 尚未换算或滤波的原始值 | `PackCurrentRaw` |
| `Measured` | 已换算的传感器测量输出 | `PackPowerMeasured` |
| `Filtered` | 经过滤波的值 | `PackCurrentFiltered` |
| `Max` / `Min` | 最大值或最小值 | `CellTempMax` |
| `Avg` | 平均值 | `CellTempAvg` |
| `Count` | 数量 | `CellCount` |
| `Index` | 索引 | `CellIndex` |
| `Timestamp` | 时间戳 | `CANRxTimestamp` |

约定：

- 同一信号不能同时使用 `Req` 和 `Cmd`。
- 外部请求用 `Req`，BMS 内部决定执行后输出用 `Cmd`。
- 故障统一使用受控缩写 `Flt`，不使用 `Fault`、`Fl` 或 `F`。
- 状态统一使用 `State`，模式统一使用 `Mode`。

## 7. DBC 边界与内部信号的转换

DBC 信号名可能来自供应商协议，不满足内部命名规则。处理原则如下：

```text
DBC 原始信号名
    ↓ CAN Unpack
BMS_Input 接口层，保持 DBC 原名
    ↓ 单位换算、滤波、有效性检查
BMS_Core 内部标准名称
```

HCU 与 VCU 的接口转换原则：

```text
DBC 外部名称：BMS_HCU_*、HCU_BMS_CMD
内部标准名称：BMSVCU*、VCUCommand
```

例如：

| DBC/外部协议 | 内部标准名称 |
|---|---|
| `HCU_BMS_CMD` | `VCUCommand` |
| `ALM_VCU_OFFLINE` | `VCUOfflineFlt` |
| `CANRx_BMSHCUInfo` | `CANRx_BMSVCUInfo` |

示例：

| DBC 信号 | 内部标准信号 | 说明 |
|---|---|---|
| `BatVoltage` | `PackVoltage` | 电池包总电压 |
| `BatCurrent` | `PackCurrent` | 电池包总电流 |
| `BatSoc` | `PackSOC` | 电池包 SOC |
| `MaxCellVolt` | `CellVoltMax` | 最高单体电压 |
| `MinCellVolt` | `CellVoltMin` | 最低单体电压 |
| `MaxTemp` | `CellTempMax` | 最高温度 |
| `MinTemp` | `CellTempMin` | 最低温度 |
| `ChrReqVolt` | `ChgReqVolt` | 充电请求电压 |
| `ChrReqCurr` | `ChgReqCurr` | 充电请求电流 |
| `PosRlyStr` | `PosRlyState` | 主正接触器状态 |
| `NegRlyStr` | `NegRlyState` | 主负接触器状态 |
| `PreRlyStr` | `PrechgRlyState` | 预充接触器状态 |

强制规则：

1. CAN Unpack 输出和 CAN Pack 输入不得修改 DBC 信号名。
2. DBC 原始名称只允许出现在 `BMS_Input`、`BMS_Output` 或 CAN 接口相关的局部范围。
3. 进入算法层后统一使用内部标准名称。
4. 同一信号不得在算法层同时出现 `BatSoc` 和 `PackSOC` 两种名称。

## 8. 常用标准术语

| 标准写法 | 用途 | 不再使用 |
|---|---|---|
| `PackVoltage` | 电池包总电压 | `BatVoltage`，DBC 边界除外 |
| `PackCurrent` | 电池包总电流 | `Current`、`I` |
| `PackSOC` | 电池包 SOC | `Soc`、`SocValue` |
| `PackSOH` | 电池包 SOH | `SoH` |
| `CellVolt` | 单体电压向量或单点电压 | `CellVoltage`、`Voltage1` |
| `CellVoltMax` | 最高单体电压 | `MaxCellVolt`，DBC 边界除外 |
| `CellVoltMin` | 最低单体电压 | `MinCellVolt`，DBC 边界除外 |
| `CellTemp` | 单体温度向量或单点温度 | `Temperature`、`Temp1` |
| `CellTempMax` | 最高单体温度 | `MaxTemp`，DBC 边界除外 |
| `CellTempMin` | 最低单体温度 | `MinTemp`，DBC 边界除外 |
| `ChgReqVolt` | 充电请求电压 | `ChrReqVolt`，DBC 边界除外 |
| `ChgReqCurr` | 充电请求电流 | `ChargeReqCurr`、`ChrCurrentReq` |
| `FanCmd` | 风扇控制命令 | `CoolingCtl` 在内部层继续使用 |
| `FanState` | 风扇实际状态 | `FanStatus` 与 `FanState` 混用 |
| `AlmLevel` | 告警等级 | `AlarmLevel` |
| `CellVoltHighFlt` | 单体过压故障 | `CellOVFlt`、`CellOverVoltageFault` |
| `CellVoltLowFlt` | 单体欠压故障 | `CellUVFlt`、`CellUnderVoltageFault` |

### 8.1 故障信号命名

故障信号采用：

```text
<Domain><Object><Condition>Flt
```

条件词优先使用完整、直观的 `High`、`Low`、`Open`、`Offline`、`Timeout`，不使用 `OV/UV/OT/UT/OC`。

| 故障场景 | 标准信号名 |
|---|---|
| 单体过压 | `CellVoltHighFlt` |
| 单体欠压 | `CellVoltLowFlt` |
| 单体温度过高 | `CellTempHighFlt` |
| 单体温度过低 | `CellTempLowFlt` |
| 电池包过压 | `PackVoltHighFlt` |
| 电池包欠压 | `PackVoltLowFlt` |
| 持续充电过流 | `ChgCurrHighFlt` |
| 持续放电过流 | `DischgCurrHighFlt` |
| 预充失败 | `PrechgFlt` |
| 单体电压断线 | `CellVoltOpenFlt` |
| 单体温度断线 | `CellTempOpenFlt` |
| 单体压差过大 | `CellVoltDeltaHighFlt` |
| 单体温差过大 | `CellTempDeltaHighFlt` |
| BSU 离线 | `BSUOfflineFlt` |
| BSU 均衡故障 | `BSUBalanceFlt` |
| 继电器故障 | `RlyFlt` |
| BMU 故障 | `BMUFlt` |
| VCU 通信超时 | `VCUOfflineFlt` |
| CAN 接收超时故障 | `CANRxTimeoutFlt` |
| 高压异常 | `HVAbnormalFlt` |
| 霍尔断线 | `HallOpenFlt` |

约束：

- `High`、`Low` 表示物理量高于或低于阈值，不表示数字逻辑高、低电平。
- `Flt` 信号表示布尔故障状态；故障等级使用 `<Name>AlmLevel`。
- DBC 边界继续使用 `ALM_CELL_OV`、`ALM_CELL_UV` 等原名，在输入层转换为上述内部名称。
- 聚合故障使用 `BMSFltSummary`，不使用含义模糊的 `FaultFlag`。

### 8.2 调度周期与功能边界

BMS 主控初步采用 100 ms 周期调度。该周期不能可靠识别持续时间远小于 100 ms 的瞬态过流，因此内部模型不定义瞬态故障变量，也不宣称具备瞬态保护能力。

内部只定义持续过流故障：

```text
ChgCurrHighFlt
DischgCurrHighFlt
```

对应标定参数：

```text
cal_ChgCurrHighL3Thd
cal_ChgCurrHighTime
cal_DischgCurrHighL3Thd
cal_DischgCurrHighTime
```

接口边界约定：

- DBC 中的 `ALM_CHRG_OCS`、`ALM_DSCH_OCS` 可作为持续过流数据来源。
- DBC 中的 `ALM_CHRG_OCT`、`ALM_DSCH_OCT` 保留在协议中，但内部模型不使用，也不创建对应的瞬态故障信号。
- 若未来确实需要瞬态过流保护，应增加硬件比较器、快速中断或独立保护器件，不能依靠 100 ms 主调度实现。
- 绝缘检测和绝缘保护由 Bender 模块独立完成，不属于 BMS 软件开发范围。
- DBC 中的 `ALM_LEAK_OC` 保留在外部协议中，但不映射到 BMS Core，不创建内部绝缘或漏电故障变量。
- BMS 内部不重复判断绝缘故障，也不生成与 Bender 保护功能重叠的控制逻辑。

## 9. 布尔信号

### 9.1 简单条件

含义简单的布尔量使用 `is` 前缀：

```text
isHVReady
isChgAllowed
isPackVoltageValid
```

### 9.2 命令、状态和故障

具有明确接口含义的布尔量优先使用固定后缀：

```text
PosRlyCmd
PrechgRlyState
FanCmd
PackCurrentValid
CANRxTimeoutFlt
CellVoltHighFlt
```

禁止含义重复：

```text
isRlyClosedState
ChgReqCmd
FltFlagActive
```

推荐改为：

```text
PosRlyState
ChgReqCurr
CellVoltHighFlt
```

## 10. 枚举与状态机

### 10.1 枚举信号

```text
BMSMode
ChgState
HVState
FanState
```

每个枚举信号必须绑定明确的枚举类型或值表，禁止使用没有说明的整数状态。

### 10.2 Stateflow

- Chart：`Sf_BMSStateMachine`
- 状态：使用表示状态的名词，如 `Standby`、`Prechg`、`Run`、`Flt`
- 子状态：`Run_Charging`
- 事件：`Ev_CANTimeout`
- 图形函数：`Fcn_CalculateSOC`
- 真值表：`TT_FltLevel`

状态命名不使用动作形式。使用 `Charging`，不使用 `DoCharging`。

## 11. 数组、索引和通道

单体电压和温度在算法层使用数组信号，编号由数组维度、索引和映射表表达，不写进基础信号名：

```text
CellVolt[120]
CellTemp[40]
```

索引和编号定义：

| 名称 | 范围 | 用途 |
|---|---|---|
| `CellNo` | 1~N | 面向用户、日志和测试报告的电芯物理编号 |
| `CellIndex` | 0~N-1 | Simulink 向量选择使用的实现索引 |
| `GroupNo` | 1~G | 电池组物理编号 |
| `GroupIndex` | 0~G-1 | 电池组向量实现索引 |
| `CellCount` | 常量 | 单体总数 |
| `TempChannelCount` | 常量 | 温度通道总数 |

原则：

- DBC 边界继续保留逐通道信号名，例如 `CellVolt01_1`、`CellTemp01_1`。
- 输入层建立“DBC 信号名 → 数组索引 → 电芯编号”的映射。
- 算法层通过 `CellIndex` 选择数组元素，并同时输出对应的 `CellNo`。
- `CellNo` 从 1 开始，`CellIndex` 从 0 开始；二者不能混用。
- 选中单个通道调试时，使用 `CellVoltSelected` 和 `CellNoSelected`，不使用 `CellVolt1`。
- 极值信号使用 `CellVoltMax`、`CellVoltMaxNo`、`CellVoltMaxIndex`。
- 数组维度写入 `Dimensions` 属性，不把 `120` 写进基础信号名。

## 12. 参数、常量与标定变量

| 前缀 | 含义 | 示例 |
|---|---|---|
| `cal_` | 可标定参数 | `cal_CellVoltHighL3Thd` |
| `cst_` | 固定常量 | `cst_CellCount` |
| `map_` | 查表数据 | `map_SOCOCV` |
| `t_` | 采样周期 | `t_Sample10ms` |
| `bus_` | 总线对象变量 | `bus_BMSInput` |
| `enum_` | 枚举类型 | `enum_BMSMode` |
| `st_` | 结构体类型 | `st_CellStatus` |

参数示例：

```text
cal_CellVoltHighL3Thd
cal_CellVoltLowL3Thd
cal_ChgCurrMax
cal_FanOnTemp
cal_FanOffTemp
map_SOCOCV
cst_CellCount
t_Sample10ms
```

要求：

- 标定参数必须进入数据字典，不散落在 base workspace。
- 每个参数必须有中文 Description、单位、默认值、最小值和最大值。
- 标定参数和固定常量不能使用相同前缀。

## 13. 端口、总线和子系统

### 13.1 顶层端口

端口名称与端口传递的信号或总线语义一致：

```text
CAN_Rx
CAN_Tx
CAN_RxStatus
BMSState
PackVoltage
```

### 13.2 总线

```text
Bus_BMSInput
Bus_BMSCore
Bus_BMSOutput
Bus_CANRx
Bus_CANTx
```

### 13.3 子系统

```text
BMS_Input
BMS_Core
BMS_Output
BMS_Input_CANRx
BMS_Core_SOCEst
BMS_Core_Protection
BMS_Core_RlyControl
BMS_Output_CANTx
```

## 14. 模块命名

模块不使用默认名称。推荐格式：

```text
<Type>_<SemanticName>
```

示例：

| 模块类型 | 示例 |
|---|---|
| Gain | `Gain_CellVoltScale` |
| Sum | `Sum_PackPower` |
| Saturation | `Sat_ChgReqCurr` |
| Switch | `Sw_HVEnable` |
| Compare | `Cmp_CellVoltMax` |
| Logical | `Log_TempFltOr` |
| Lookup | `LUT_SOCOCV` |
| MATLAB Function | `Fcn_SOCCoulomb` |
| Unit Delay | `Delay_PreviousState` |
| CAN Unpack | `CANRx_BMSVCUInfo` |
| CAN Pack | `CANTx_BMSCCSCmd` |
| Rate Transition | `RateTransition_10msTo100ms` |
| Stateflow Chart | `Sf_BMSStateMachine` |

## 15. 禁止命名

```text
data
info
value
temp
temporary
test1
new_signal
x
y
Gain1
From10
Subsystem2
BusCreator3
电池电压
PackVoltage_V
```

禁止原因：

- 无法表达真实含义；
- 增删模块后编号容易冲突；
- 中文和特殊字符影响代码生成；
- 信号名中重复单位会与 `Unit` 属性冲突。

## 16. 信号属性最低要求

每个正式信号至少定义：

| 属性 | 要求 |
|---|---|
| `Name` | 符合本规范 |
| `DataType` | 明确数据类型，不使用默认推断 |
| `Unit` | 物理量必须填写 |
| `Dimensions` | 标量或明确的向量维度 |
| `SampleTime` | 明确采样周期 |
| `Min` / `Max` | 物理量信号建议填写 |
| `Description` | 中文功能说明 |

## 17. 推荐示例

### 17.1 电池包测量

```text
PackVoltage
PackCurrent
PackSOC
PackSOH
PackPower
```

### 17.2 单体统计

```text
CellVolt
CellVoltMax
CellVoltMin
CellVoltAverage
CellVoltMaxIndex
CellTemp
CellTempMax
CellTempMin
```

### 17.3 接触器控制

```text
NegRlyCmd
PosRlyCmd
PrechgRlyCmd
NegRlyState
PosRlyState
PrechgRlyState
```

### 17.4 充电请求

```text
ChgReqVolt
ChgReqCurr
ChgEnable
ChgState
ChgTimeout
```

### 17.5 故障

```text
CellVoltHighFlt
CellVoltLowFlt
CellTempHighFlt
CellTempLowFlt
PackVoltHighFlt
PackVoltLowFlt
ChgCurrHighFlt
DischgCurrHighFlt
PrechgFlt
CANRxTimeout
```

## 18. 初版评审重点

请团队重点确认以下选择：

1. 已确认：内部统一使用 `PackVoltage`、`PackCurrent`、`PackSOC`，DBC 信号名仅保留在接口层。
2. 已确认：继电器/接触器信号使用受控缩写 `Rly`，如 `PosRlyCmd`、`PrechgRlyState`。
3. 已确认：故障信号采用“对象 + 条件 + `Flt`”，如 `CellVoltHighFlt`；不再使用 `OV/UV/OT/UT/OC`。
4. 已确认：外部请求使用 `Req`，BMS 内部输出命令使用 `Cmd`。
5. 已确认：物理量单位写入 `Unit` 属性，不从信号名重复表达。
6. 待确认：数组层使用 `CellVolt`、`CellTemp`；物理电芯编号使用 `CellNo`，实现索引使用 `CellIndex`。
7. 已确认：删除 `Thermal` 功能域，BMS 只保留 `FanCmd`、`FanState` 等风扇控制信号。
8. 已确认：100 ms 调度只处理持续过流，不定义瞬态过流内部变量；绝缘检测和漏电保护由 Bender 负责，`ALM_LEAK_OC` 不进入 BMS Core。

## 19. 变更记录

| 版本 | 日期 | 内容 |
|---|---|---|
| V0.1 | 2026-12-06 | 初版，定义基础词法、功能域、属性后缀、DBC 边界、常用术语、参数和模块命名 |
| V0.2 | 2026-12-06 | 增加受控缩写表；接触器使用 `Cont`、故障使用 `Flt`；删除 `Thermal` 域；补充数组编号和索引规则 |
| V0.3 | 2026-12-06 | 将接触器缩写由 `Cont` 改为更直观的 `Rly`，并明确 `Rly = Relay/Contactor`、`Ctrl = Control` |
| V0.4 | 2026-12-06 | `Discharge` 改为 `Dischg`；故障命名改为对象、条件与 `Flt` 组合，不再使用 `OV/UV/OT/UT/OC` |
| V0.5 | 2026-12-06 | 补充稳态、瞬态和漏电流术语；明确漏电流与绝缘电阻故障的区别及相关标定参数 |
| V0.6 | 2026-12-06 | 删除瞬态过流内部变量和漏电流内部变量；明确 100 ms 调度边界及 Bender 绝缘保护职责 |
| V0.7 | 2026-12-06 | 将可标定参数前缀由 `p_` 统一改为更直观的 `cal_` |
| V0.8 | 2026-12-06 | 将固定常量前缀改为 `cst_`，查表数据前缀改为 `map_` |
| V0.9 | 2026-12-06 | BMS 内部功能域由 `HCU` 改为 `VCU`，DBC 外部名称保持不变并在接口层转换 |
