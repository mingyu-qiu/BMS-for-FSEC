# FSEC BMS Software Architecture

## Status: Draft

| 项目 | 内容 |
|---|---|
| 文档版本 | V0.2 |
| 日期 | 2026-12-07 |
| 适用项目 | FSEC BMS 2.0 |
| 目标硬件 | STM32H7 系列 |
| 通信总线 | CAN 2.0B，250 kbps，29 位扩展帧 |
| 相关规范 | `Simulink_Signal_Naming_Convention_v0.9.md` |

## 1. 概述

本文件定义 FSEC BMS 软件的分层架构和代码边界。系统由底层 C 软件、Simulink 通信模型 `BMS_Comm` 和 Simulink 应用模型 `BMS_Core` 组成。

底层软件负责 FDCAN 硬件、原始帧队列和基础通信；`BMS_Comm` 使用 DBC 完成报文打包解包和通信状态管理；`BMS_Core` 只处理归一化后的电池状态、保护、SOC、接触器、风扇和充电控制。

目标是保留 Simulink 在 DBC 解析、仿真和代码生成方面的优势，同时避免应用算法直接依赖 STM32 寄存器和 CAN 驱动。

## 1.1 参考架构

软件目录分层参考飞书文章《03_嵌入式项目代码架构与分层》：

https://twd6onxsxva.feishu.cn/docx/LW8NdiiAnoW9NWxXWhDclEbWnuh

该文章将嵌入式软件划分为：

- BSP：Board Support Package，负责 MCU 与板上外设器件的通信和交互。
- Core：MCU 驱动层，负责时钟、SPI、IIC 等片上外设初始化，包含 `main.c`。
- Drivers：MCU/CPU 厂商提供的 SDK 和底层驱动库。
- Middlewares：可跨项目复用的中间件和通用库。
- OS：FreeRTOS 等操作系统层。
- SYSTEM：全局宏、系统配置和全局参数。
- 业务层：结合项目需求实现 `xxx_task.c/.h`。

本项目在此基础上增加汽车 BMS 所需的 `BSW`、`Bootloader`、`tests` 和 `releases`。

### 1.2 分层映射

| 参考文章层 | BMS 项目目录 | 职责 |
|---|---|---|
| 业务层 / APP | `03_Firmware/App/Tasks` | BMS 任务流程和业务调度 |
| Simulink 应用 | `03_Firmware/App/Simulink` | `Models` 存放 `.slx` 模型，`Scripts`、`Data`、`TestHarness` 存放配套资源 |
| 生成代码 | `03_Firmware/App/generated` | Embedded Coder 生成的算法代码 |
| 集成胶水 | `03_Firmware/App/integration` | BSP、BSW 与生成代码之间的连接 |
| BSP | `03_Firmware/BSP` | 继电器、风扇、ADC、板载 SPI 器件等板级驱动 |
| Core | `03_Firmware/Core` | `main.c`、时钟、片上外设、中断和启动 |
| Drivers | `03_Firmware/Drivers` | STM32H7 HAL、CMSIS 等厂商 SDK |
| Middlewares | `03_Firmware/Middlewares/Common` | 数学、滤波、CRC 等通用库 |
| OS | `03_Firmware/Middlewares/FreeRTOS` | FreeRTOS 和任务基础能力 |
| SYSTEM | `03_Firmware/System` | 全局宏、版本和系统配置 |
| BMS 基础服务 | `03_Firmware/BSW` | CAN 队列、NVM、调度和诊断服务 |
| Bootloader | `03_Firmware/Bootloader` | 独立固件升级与启动程序 |

注意：目录 `03_Firmware/Core` 表示 MCU 初始化层；算法模型 `BMS_Core.slx` 表示 BMS 核心业务逻辑，二者不是同一概念。

### 1.3 跨层约束

- 调用只允许从上层向下层发起，不允许底层反向依赖业务层。
- App 不直接访问 MCU 寄存器。
- BSP 不包含 SOC、保护、继电器策略等业务逻辑。
- Core 只负责启动、时钟和片上外设初始化。
- Drivers 保持厂商 SDK 原貌，不加入项目业务。
- 中断和任务之间使用队列、最新值缓存或明确接口传递数据。
- 驱动层不执行可能阻塞的 App 回调。
- `App/integration` 是连接生成代码、BSP 和 BSW 的唯一胶水层。

## 2. 设计目标、非目标与约束

### 2.1 设计目标

| ID | 目标 |
|---|---|
| G1 | 将 CAN 硬件、DBC 通信和应用控制分离，降低模块耦合 |
| G2 | 继续使用 DBC 作为 CAN 信号打包解包的单一来源 |
| G3 | 将 Pack/Unpack 从应用算法中集中到独立通信模型 |
| G4 | 允许通信模型和核心算法模型独立仿真、测试和生成代码 |
| G5 | 核心算法不依赖 CAN ID、DLC、字节序和 DBC 原始信号名 |
| G6 | 支持后续 H7 平台、XCP 标定和 UDS 诊断扩展 |

### 2.2 非目标

| ID | 非目标 | 原因 |
|---|---|---|
| NG1 | 在当前版本重新实现 UDS、XCP 或 Bootloader | 这些协议应由底层或独立通信模块负责 |
| NG2 | 依靠 100 ms 主控制任务实现瞬态过流保护 | 不能可靠捕获短于一个调度周期的瞬态故障 |
| NG3 | 由 BMS 开发绝缘检测算法 | 绝缘检测和绝缘保护由 Bender 模块独立完成 |
| NG4 | 将全部 DBC 解包改写成手写 C | 会增加大小端、符号、缩放和 DBC 同步错误的风险 |

### 2.3 约束

| ID | 约束 |
|---|---|
| C1 | BMS 核心控制周期初步为 100 ms |
| C2 | CAN 使用经典 CAN，250 kbps |
| C3 | 当前 DBC 报文周期最低为 10 ms，通信任务必须独立于 100 ms 控制任务 |
| C4 | 模型通过 Embedded Coder 生成 C 代码 |
| C5 | 代码路径使用固定步长和明确数据类型，不使用动态内存分配 |
| C6 | DBC 中 Motorola 大端、有符号数、factor 和 offset 由 CAN Unpack 统一处理 |
| C7 | 绝缘保护由 Bender 独立承担，`ALM_LEAK_OC` 不进入 BMS Core |

## 3. 软件分层

### 3.1 功能分解

```text
FDCAN Hardware
    │
    │ RX interrupt / DMA
    ▼
BMS BSW
  ├─ FDCAN driver
  ├─ hardware filters
  ├─ raw frame queues
  ├─ latest frame by CAN ID
  ├─ timestamps and counters
  ├─ bus-off recovery
  └─ UDS / XCP / Bootloader transport
    │
    │ Bus_CANRxFrame
    ▼
BMS_Comm.slx
  ├─ BMS_Comm_Rx
  │   ├─ CAN Unpack
  │   ├─ physical scaling
  │   └─ validity mapping
  ├─ BMS_Comm_Tx
  │   └─ CAN Pack
  └─ BMS_Comm_Status
      ├─ timeout
      ├─ frame age
      ├─ overflow
      └─ online status
    │
    │ Bus_BMSInput
    ▼
BMS_Core.slx
  ├─ SOC estimation
  ├─ protection
  ├─ contactor control
  ├─ fan control
  ├─ charging control
  └─ BMS state machine
    │
    │ Bus_BMSOutput
    ▼
BMS_Comm_Tx
    │
    │ Bus_CANTxFrame
    ▼
BMS BSW
    │
    ▼
FDCAN Hardware
```

### 3.2 顶层模型

```text
BMS_System.slx
├─ BMS_Comm.slx      Model Reference
└─ BMS_Core.slx      Model Reference
```

`BMS_System.slx` 负责模型集成、接口连接和系统级仿真。正式代码生成使用模型引用，使通信和核心算法生成独立的 C 文件。

## 4. 组件目录

| 组件 | 实现方式 | 主要职责 | 输入 | 输出 | 周期 |
|---|---|---|---|---|---|
| BMS BSW CAN | 手写 C | FDCAN、原始帧缓存、发送队列 | 硬件中断、发送请求 | `Bus_CANRxFrame` | 事件 / 硬件 |
| `BMS_Comm_Rx` | Model Reference / Subsystem | DBC 解包、物理量换算、信号映射 | `Bus_CANRxFrame` | `Bus_BMSInput` | 通信任务 |
| `BMS_Comm_Status` | Subsystem | 超时、帧年龄、计数、在线状态 | 接收计数、时间戳 | 通信状态 | 通信任务 |
| `BMS_Comm_Tx` | Model Reference / Subsystem | DBC 打包、发送帧生成 | `Bus_BMSOutput` | `Bus_CANTxFrame` | 通信任务 |
| `BMS_Core` | Model Reference | SOC、保护、接触器、风扇、充电和状态机 | `Bus_BMSInput` | `Bus_BMSOutput` | 100 ms |
| `BMS_System` | 顶层模型 | 连接 Comm 和 Core，系统级仿真 | 两模型接口 | 系统输出 | 多速率 |

## 5. 接口设计

### 5.1 底层原始帧接口

底层只处理原始 CAN 帧，不包含 BMS 业务语义。

```c
typedef struct
{
    uint32_t id;
    uint16_t timestamp;
    uint8_t  dlc;
    bool     extended;
    uint8_t  data[8];
} CAN_Frame;
```

建议接口：

```c
bool BMS_CAN_ReadLatest(uint32_t id, CAN_Frame *frame);
bool BMS_CAN_QueueTx(const CAN_Frame *frame);
uint32_t BMS_CAN_GetRxOverflowCount(void);
uint16_t BMS_CAN_GetRxAge(uint32_t id);
```

底层应按 CAN ID 保存最新帧，避免 100 ms 控制任务读取到过期或阻塞的队列头。

### 5.2 BMS_Comm 到 BMS_Core 的接口

`Bus_BMSInput` 使用归一化后的物理信号：

```text
Bus_BMSInput
├─ PackVoltage
├─ PackCurrent
├─ PackSOC
├─ PackSOH
├─ CellVolt[CellCount]
├─ CellTemp[TempChannelCount]
├─ VCUCommand
├─ ChargerState
├─ CANRxValid
├─ CANRxTimeout
└─ CANRxOverflow
```

`BMS_Core` 不应访问 DBC 原始信号名、CAN ID 或字节布局。

### 5.3 BMS_Core 到 BMS_Comm 的接口

`Bus_BMSOutput` 包含控制命令和待发送状态：

```text
Bus_BMSOutput
├─ PosRlyCmd
├─ NegRlyCmd
├─ PrechgRlyCmd
├─ FanCmd
├─ ChgReqVolt
├─ ChgReqCurr
├─ BMSState
├─ PackVoltage
├─ PackCurrent
├─ PackSOC
├─ CellVoltMax
├─ CellTempMax
├─ ChgCurrHighFlt
├─ DischgCurrHighFlt
└─ BMSFltSummary
```

### 5.4 通信状态接口

`BMS_Comm_Status` 至少提供：

```text
CANRxTimeout
CANRxOverflow
CANRxAge
CANRxCount
CANTxCount
VCUOnline
ChargerOnline
BusOff
```

通信状态由 `BMS_Comm` 输出给 `BMS_Core`，用于降级和故障处理。

## 6. BMS_Comm 设计

### 6.1 BMS_Comm_Rx

主要报文：

```text
CANRx_BMSVCUInfo
CANRx_BMSVCUMaxV
CANRx_BMSVCUMaxT
CANRx_BMSVCURelay
CANRx_BMSVCUPower
CANRx_BMSVCUAlarm
CANRx_CCSStatus
CANRx_CellVolt
CANRx_CellTemp
```

输入接口保留 DBC 报文名和信号名。经过 CAN Unpack 和单位换算后，在 `BMS_Comm` 输出端转换为内部标准名称。

规则：

- CAN Unpack 使用 DBC specified signals 模式；
- DBC 信号名不得修改；
- 单体电压和温度在这里转换为数组；
- 原始帧无效或 DLC 不匹配时，不更新应用有效值；
- 每类信号附带 `Valid` 或超时状态。

### 6.2 BMS_Comm_Tx

主要报文：

```text
CANTx_BMSVCUInfo
CANTx_BMSVCUMaxV
CANTx_BMSVCUMaxT
CANTx_BMSVCURelay
CANTx_BMSVCUPower
CANTx_BMSVCUAlarm
CANTx_BMSCcsCmd
```

规则：

- 输入为 `BMS_Core` 的归一化物理信号；
- 使用 CAN Pack 按 DBC 打包；
- 输出为原始帧；
- 发送周期由通信调度或底层周期发送表控制；
- `BMS_Core` 不直接调用 CAN 驱动。

### 6.3 BMS_Comm_Status

通信状态模型负责：

- 每个关键 CAN ID 的接收超时；
- 帧年龄；
- 接收计数；
- 溢出计数；
- VCU 在线状态；
- 充电机在线状态；
- Bus-Off 状态；
- 通信降级标志。

## 7. BMS_Core 设计

`BMS_Core` 包含以下候选子系统：

```text
BMS_Core_SOCEst
BMS_Core_Protection
BMS_Core_RlyControl
BMS_Core_FanControl
BMS_Core_ChgControl
BMS_Core_StateMachine
```

主要规则：

- 只使用物理信号和标定参数；
- 不引用 DBC；
- 不访问 STM32 寄存器；
- 不直接执行 CAN 收发；
- 不重复判断 Bender 绝缘保护；
- 瞬态保护不在 100 ms 核心模型中实现；
- 持续过流和持续温度故障在核心模型中判断；
- 所有状态输出使用枚举和明确值表。

## 8. 调度与多速率

### 8.1 推荐调度

| 任务 | 初步周期 | 说明 |
|---|---:|---|
| FDCAN 接收 | 中断 / DMA | 接收原始帧并写入按 ID 缓存 |
| `BMS_Comm` | 由通信调度运行 | 必须满足最短 DBC 报文周期，不使用 100 ms 代替 10 ms 发送周期 |
| `BMS_Comm_Tx` | 按报文周期 | 10 / 100 / 250 / 500 / 1000 ms |
| `BMS_Core` | 100 ms | SOC、保护、继电器、风扇和状态机 |
| BSW 诊断 | 独立任务 | UDS、XCP、Bootloader |

### 8.2 速率原则

- 100 ms 是核心算法周期，不是全部软件周期。
- DBC 中最低发送周期为 10 ms，相关发送任务不能降到 100 ms。
- CAN 接收通过底层中断或事件完成任务，不依赖 100 ms 轮询。
- `BMS_Comm` 读取每个 ID 的最新帧，核心模型读取最新有效物理值。
- 跨速率信号使用 Rate Transition 或底层最新值缓存。
- 通信任务和核心任务共享的数据必须采用一致的原子更新策略。

## 9. 故障与降级

| 故障类型 | 负责模块 | 行为 |
|---|---|---|
| CAN 报文超时 | `BMS_Comm_Status` | 标记 `CANRxTimeout`；按后果归为 1 级提示或 3 级下高压，不设计 2 级降功率 |
| CAN 接收溢出 | BSW + `BMS_Comm_Status` | 记录计数，标记数据可能不连续 |
| Bus-Off | BSW | 记录故障并执行恢复流程 |
| VCU 离线 | `BMS_Comm_Status` | 禁止依赖 VCU 的命令功能 |
| 充电机离线 | `BMS_Comm_Status` | 退出充电请求状态 |
| 持续过流 | `BMS_Core_Protection` | 按 100 ms 调度判断持续过流 |
| 瞬态过流 | 不在 BMS Core 实现 | 必要时由硬件保护实现 |
| 绝缘故障 | Bender | BMS 不重复开发绝缘检测，不映射 `ALM_LEAK_OC` 到核心 |
| 电压、温度和 SOC 故障 | `BMS_Core/FaultManagement` | 分级处理：1 级提示，2 级输出可标定充/放电功率降额系数，3 级置位 `FatalFlt` 并下高压 |

故障分级按风险按需设计，不要求每个故障都同时具备 1/2/3 级。只有直接决定整车可用充放电功率的电压、温度和 SOC 类故障配置 2 级降功率；通信离线、传感器断线、预充和继电器类故障不配置 2 级。

### 9.1 诊断、XCP 与 TSMaster 上位机职责边界

当前项目涉及三类数据访问接口，它们解决不同问题，不能互相替代：

| 接口 | 主要定位 | 典型使用者 | 解决的问题 |
|---|---|---|---|
| TSMaster 自定义上位机 | 项目专用实时监视与日志 | 开发、调试和赛道工程师 | 通过 DBC 实时显示电压、温度、SOC、故障等级、继电器和充电状态 |
| UDS（ISO 14229） | 标准诊断与售后服务接口 | 诊断仪、产线、售后和 Bootloader | 读取 DID、读取/清除 DTC、权限控制、执行例程、复位和固件升级 |
| XCP | 实时测量与在线标定接口 | 标定和测试工程师 | 通过 A2L 观察内部变量、DAQ 周期采集、读写标定 RAM |

核心原则：

- `BMS_Core/FaultManagement` 是故障检测和分级的唯一来源；
- UDS 不重新实现电压、温度、过流和继电器故障判断；
- XCP 只提供观察和标定通道，不承担 DTC、Session 或诊断服务语义；
- TSMaster 上位机继续承担现场实时显示和原始 CAN 日志记录，不需要为相同的实时故障状态重复开发 UDS 界面。

#### 9.1.1 故障与诊断数据链

```text
BMS_Core/FaultManagement
    ├─ 实时故障标志 / 告警等级
    ├─ 继电器控制、功率降额、状态机
    ├─ BMS_HCU_ALARM 等实时 CAN 报文
    └─ DTC Manager
           ├─ DTC 状态（活动、确认、历史）
           ├─ 冻结帧和扩展数据
           └─ 非易失存储
                  ↓
               UDS Server
                  ├─ 0x19 ReadDTCInformation
                  ├─ 0x14 ClearDiagnosticInformation
                  ├─ 0x22 ReadDataByIdentifier
                  └─ 0x31 RoutineControl 等
```

- 未建立 DTC 持久化需求时，当前 TSMaster 上位机加 CAN 日志即可满足实时调试；
- UDS 的增量价值主要是 ECU 侧历史故障、冻结帧、标准工具访问、安全受控操作和固件升级；
- `FaultManagement` 的故障标志不得直接暴露为可由上位机或 XCP 任意写回的变量。

#### 9.1.2 UDS 最小服务范围

UDS 初期只实现 BMS 真正需要的子集，不一次性引入全部 ISO 14229 服务：

| 服务 | 用途 | 实施要求 |
|---|---|---|
| `0x3E` TesterPresent | 维持非默认会话 | 无副作用，可作为首批服务 |
| `0x10` DiagnosticSessionControl | Default/Extended/Programming 会话 | Programming 会话必须联锁高压断开且未充电 |
| `0x22` ReadDataByIdentifier | 读取版本、序列号、SOC、故障摘要等 | DID 到内部变量的映射由诊断层维护 |
| `0x27` SecurityAccess | 保护清 DTC、写配置、例程和编程会话 | 使用固定算法与受控种子，失败计数限速 |
| `0x19` ReadDTCInformation | 读取活动/历史 DTC 和冻结帧 | 数据来自 DTC Manager，不在 UDS 内重新判断 |
| `0x14` ClearDiagnosticInformation | 清除历史 DTC | 需安全访问，且高压断开、未充电；不得清除 3 级物理锁存 |
| `0x31` RoutineControl | 自检、开路检测、均衡测试、接触器测试 | Check 阶段校验车辆安全状态，禁止高压带载执行 |
| `0x11` ECUReset | 复位控制器 | 高压上电、充电和 3 级锁存状态下拒绝执行 |
| `0x34/0x36/0x37` | UDS Bootloader 下载 | 应用稳定后再实现，必须联锁高压断开并校验镜像 |

安全约束：

- `0x23` ReadMemoryByAddress 和 `0x3D` WriteMemoryByAddress 默认禁用；如仅用于开发，应在开发模式并配合安全访问开放；
- 3 级故障锁存只能下电重启清除，UDS `0x14` 或任何诊断服务均不得绕过；
- UDS 服务必须运行在独立低优先级任务/队列中，不能阻塞 100 ms `BMS_Core`、FDCAN 接收或安全关断路径。

#### 9.1.3 XCP 权限边界

XCP 作为开发和标定通道，默认规则如下：

- 允许读取：电压、温度、SOC、电流、状态机状态、故障标志、继电器状态和内部测量量；
- 允许标定：RAM 标定页中的 `cal_*` 参数；
- 默认只读：`cst_*`、故障锁存状态、DTC 状态、状态机内部状态、接触器/风扇输出命令、硬件寄存器；
- XCP 在线修改标定参数后，不自动写入 EEPROM/Flash；持久化必须通过受控的“保存标定”例程完成；
- XCP 写入不得触发继电器动作或直接修改安全输出；
- 正式运行或交付模式下，XCP 应可编译裁剪、禁用，或限制为只读测量。

#### 9.1.4 CAN ID 与任务边界

若 XCP 和 UDS 承载在 500 kbps 整车 CAN 上，推荐使用互不冲突的 11 位标准 CAN ID：

| 功能 | CAN ID |
|---|---|
| XCP CRO（Master → Slave） | `0x600` |
| XCP DTO（Slave → Master） | `0x601` |
| UDS Physical Request | `0x7E0` |
| UDS Physical Response | `0x7E8` |
| UDS Functional Request | `0x7DF` |

上述 ID 与 IVT-S 的 `0x521~0x527` 及科列 29 位扩展帧无直接冲突，最终仍需结合完整 DBC 和总线负载检查。

XCP Server 与 UDS Server 可以共享 FDCAN 底层收发队列，但协议处理、超时状态和缓冲区必须独立，不能相互阻塞。

#### 9.1.5 分阶段接入路线

1. **阶段 A（当前）**：保留 TSMaster 上位机、DBC 实时监视、CAN 记录和现有 `FaultManagement`；
2. **阶段 B（按需）**：增加 DTC Manager，将已有故障映射为 DTC，并接入 `0x22/0x27/0x19/0x14/0x31` 最小 UDS 子集；
3. **阶段 C**：加入 `0x34/0x36/0x37` UDS Bootloader、镜像校验与安全联锁；
4. **XCP 独立推进**：用于台架在线观察和 `cal_*` 标定，不纳入 DTC 清除或高压安全决策路径。

#### 9.1.6 ARDEP 参考资料与复用边界

Mercedes-Benz ARDEP 是面向汽车电子开发的 Zephyr RTOS 平台，目标硬件使用 STM32G474VE，包含 CAN/CAN-FD、LIN、UDS、ISO-TP、MCUboot/Firmware Loader、CAN 日志和测试用例：

- 仓库：<https://github.com/mercedes-benz/ardep>
- 文档：<https://mercedes-benz.github.io/ardep/>
- 许可证：Apache-2.0

可复用和仅参考的部分：

| 内容 | 结论 |
|---|---|
| `frickly-systems/iso14229` | 底层 MIT、静态内存、支持 Server/Client 和 ARM；可评估作为 BSW UDS 核心，并补充自有 ISO-TP/FDCAN 传输适配层 |
| ARDEP `lib/uds` | 事件驱动、Check/Action、DID/DTC/Routine 注册方式可借鉴；源码依赖 Zephyr kernel/logging/slist/CAN/Flash，不能直接拷入 Keil 工程 |
| UDS 测试与客户端脚本 | `samples/uds/client.py`、`tests/lib/uds` 可作为测试向量和 HIL 验收参考 |
| Bootloader/Firmware Loader | 可参考 UDS 下载、会话切换、镜像校验流程；MCUboot/Zephyr Flash 管理不能直接复用 |
| ARDEP 开发板硬件 | 可参考 STM32G474 双 CAN、收发器、共模扼流圈和终端电阻设计；引脚映射必须按本项目板卡重新确认 |

引用上游代码时须固定提交版本、保留许可证和 SPDX 声明；`iso14229` 目前为 0.y.z API，必须通过自有适配层隔离版本变化。

#### 9.1.7 Bootloader、UDS 与上位机的层级关系

Bootloader 是独立固件组件，不是 UDS 的子功能。其软件归属为 `03_Firmware/Bootloader`，拥有独立链接地址、启动入口和 Flash 擦写/校验能力。

```text
TSMaster 上位机
    └─ UDS Bootloader 客户端（0x10/0x27/0x34/0x36/0x37/0x11）
             ↓ CAN + ISO-TP
应用程序中的 UDS Server
    └─ 安全条件满足时响应 Programming Session 并跳转
             ↓
独立 Bootloader
    ├─ 最小 UDS Server（会话、安全访问、下载传输、复位）
    ├─ Flash 擦除、写入、镜像校验
    └─ 跳转应用 / 失败处理
```

- UDS 是升级流程使用的标准服务接口，不负责实际擦写 Flash；
- 应用程序 UDS 负责正常诊断、会话与安全条件，Bootloader UDS 负责应用镜像下载；
- TSMaster 的 Bootloader 页面属于 UDS 客户端，不能代替 ECU 内的 Bootloader；
- 高压上电、充电、车辆未静止时必须拒绝进入编程会话。

## 10. 标定与参数管理

标定量、固定常量和查表数据统一放入 `BMS_DataDictionary.sldd`。

| 前缀 | 含义 | 示例 |
|---|---|---|
| `cal_` | 可标定参数 | `cal_CellVoltHighL3Thd` |
| `cst_` | 固定常量 | `cst_CellCount` |
| `map_` | 查表数据 | `map_SOCOCV` |
| `t_` | 采样周期 | `t_Sample10ms` |

要求：

- 标定参数和固定常量不能混用；
- 参数包含中文 Description、单位、范围、默认值和存储类型；
- XCP（必要时再评估 CCP）标定由底层或独立标定模块负责；
- XCP 只允许修改标定 RAM 中的 `cal_*`，不得写入故障锁存、DTC 状态、状态机状态和继电器输出；
- 标定参数持久化必须通过受控保存例程完成，不能随每次 XCP 写入自动落盘；
- `BMS_Core` 不包含 XCP Server 或通信解析逻辑。

## 11. 代码生成

### 11.1 模型引用

```text
BMS_Comm.slx  → BMS_Comm.c / BMS_Comm.h
BMS_Core.slx  → BMS_Core.c / BMS_Core.h
```

### 11.2 代码生成要求

- 使用 ERT 目标和固定步长；
- 使用模型引用生成独立代码；
- 代码路径使用 `single`、固定宽度整数和布尔类型；
- 不使用动态内存分配；
- 不使用不明确的 `double`；
- 输入输出 Bus 使用数据字典定义；
- 接口生成后需要冻结并记录版本；
- 生成代码不直接调用 HAL，由底层集成代码完成硬件交互。

### 11.3 集成调用

```c
BMS_Comm_RxStep();
BMS_Core_Step();
BMS_Comm_TxStep();
BMS_CAN_DispatchTx();
```

具体函数名和调用顺序由模型引用生成的接口确定。

## 12. 命名

模型命名遵循：

```text
Simulink_Signal_Naming_Convention_v0.9.md
```

重点规则：

- `BMS_Comm` 和 `BMS_Core` 使用分层前缀；
- DBC 边界保留原始信号名；
- 内部统一使用 `VCU`，DBC 中的 `HCU` 仅在接口层兼容；
- 继电器使用 `Rly`；
- 故障使用 `Flt`；
- 标定量使用 `cal_`；
- 常量使用 `cst_`；
- 查表数据使用 `map_`。

## 13. 迁移计划

### Phase 0：接口冻结

- 冻结 `Bus_CANRxFrame`、`Bus_CANTxFrame`；
- 冻结 `Bus_BMSInput`、`Bus_BMSOutput`；
- 确认 DBC 版本和 VCU/HCU 兼容关系；
- 确认 BMS_Comm 和 BMS_Core 的调度周期。

### Phase 1：建立通信模型

- 创建 `BMS_Comm.slx`；
- 将现有 CAN Unpack 移至 `BMS_Comm_Rx`；
- 将现有 CAN Pack 移至 `BMS_Comm_Tx`；
- 创建 `BMS_Comm_Status`；
- 保留 DBC 信号边界名。

### Phase 2：建立核心模型

- 创建 `Models/BMS_Core.slx`；
- 将 SOC、保护、接触器、风扇、充电和状态机移入核心模型；
- Core 接口改为物理信号 Bus；
- 清除 Core 内的 DBC 引用和 CAN 硬件依赖。

### Phase 3：底层适配

- 实现 FDCAN 原始帧接口；
- 实现按 ID 最新帧缓存；
- 实现原始帧发送队列；
- 集成时间戳、计数和 Bus-Off 状态。

### Phase 4：集成验证

- 使用记录的 CAN 日志验证 Comm；
- 使用物理信号激励验证 Core；
- 验证 Comm + Core 联合仿真；
- 在 H7 目标板上执行 PIL/HIL 测试；
- 对比迁移前的报文解析和控制输出。

## 14. 验收标准

| ID | 验收项 | 通过标准 |
|---|---|---|
| A1 | DBC 解包 | 所有应用报文与迁移前输出一致 |
| A2 | DBC 打包 | 原始帧与参考报文逐字节一致 |
| A3 | 核心解耦 | `BMS_Core` 内不存在 CAN ID、DBC 名和硬件寄存器 |
| A4 | 通信调度 | 10 ms 报文满足发送周期 |
| A5 | 控制调度 | `BMS_Core` 以 100 ms 稳定运行 |
| A6 | 超时处理 | 关键报文停止后正确产生 `CANRxTimeout` |
| A7 | 溢出处理 | 接收溢出被计数并触发降级 |
| A8 | 代码生成 | Comm 和 Core 生成独立 C 文件并通过编译 |
| A9 | 功能边界 | BMS Core 不实现绝缘检测和瞬态过流保护 |
| A10 | 回归测试 | 电压、温度、SOC、继电器、风扇和充电输出与旧版本一致 |

## 15. 已知限制与待确认事项

| 项目 | 说明 |
|---|---|
| H7 型号 | 尚需确定具体型号、FDCAN 数量、Flash 双 Bank 和双核配置 |
| RTOS | 是否使用 FreeRTOS 及任务优先级尚未确定 |
| 通信调度 | `BMS_Comm` 的最终调用周期需要结合 DBC 最短 10 ms 报文确认 |
| VCU/HCU | 内部统一使用 VCU，外部 DBC 暂时保留 HCU 名称 |
| 标定与诊断协议 | XCP 最小从机已建立；正式标定范围、UDS 最小服务集和 Bootloader 接入范围尚未冻结 |
| 瞬态保护 | 当前只依赖硬件或其他独立保护，不在 100 ms Core 中实现 |
| 绝缘保护 | Bender 独立完成，不进入 BMS 软件功能范围 |
| DBC 二进制文件 | 后续需要确认 Git/LFS 和生成产物管理策略 |

## Appendix A：相关文档

- [Simulink 信号命名规范 V0.9](./Simulink_Signal_Naming_Convention_v0.9.md)
- [DBC 说明](../01_Reference/CommunicationProtocols/0_DBC说明.md)
- [立芯嵌入式：03_嵌入式项目代码架构与分层](https://twd6onxsxva.feishu.cn/docx/LW8NdiiAnoW9NWxXWhDclEbWnuh)

## Appendix B：现有实现验证

CAN Pack/Unpack 已由现有 `MasterModel_ert_rtw/MasterModel.c` 和 `MasterModel.h` 验证可用于 Embedded Coder 代码生成。当前生成代码中存在 `CANUnpack*`、`CAN Pack*` 和 `CellVolts[]` 组装逻辑，说明 Pack/Unpack 可以进入应用生成代码。

本次迁移的重点不是改变 Pack/Unpack 的基本功能，而是将其集中到 `BMS_Comm`，并为 `BMS_Core` 建立稳定的物理信号接口。

## 变更记录

| 版本 | 日期 | 内容 |
|---|---|---|
| V0.1 | 2026-12-06 | 建立 BSW、BMS_Comm、BMS_Core 三层软件架构初版 |
| V0.2 | 2026-12-07 | 参考立芯嵌入式的 BSP、Core、Drivers、Middlewares、OS、SYSTEM 和业务层架构，更新目录映射与跨层约束 |
| V0.3 | 2026-12-28 | 增补诊断、XCP 与 TSMaster 上位机职责边界、安全约束、分阶段接入路线和 ARDEP 参考说明 |
