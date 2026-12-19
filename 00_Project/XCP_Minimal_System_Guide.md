# FSEC BMS 最小 XCP 系统学习说明

> 适用对象：刚开始接触 BMS、嵌入式 C、CAN 和标定协议的初学者。  
> 目标：用 4 小时理解一个能在 PC 上运行的 XCP on CAN 最小从机，并知道如何继续接到 STM32 Keil 工程。

---

## 0. 先回答：Keil MDK 和 STM32CubeIDE/GCC 有什么区别

它们都能用来写 C 语言，但属于不同的“编译工具链”：

| 项目 | Keil MDK | STM32CubeIDE / GCC |
|---|---|---|
| 编程语言 | C | C |
| 工程文件 | `.uvprojx` | `.cproject` |
| 编译器 | ARMCC / ARMCLANG | arm-none-eabi-gcc |
| 链接地址文件 | `.sct` 分散加载文件 | `.ld` 链接脚本 |
| 调试/下载 | Keil 配套工具 | Eclipse/GDB/ST-Link |
| 生成符号地址 | 查看 `.map` / `fromelf` | 查看 `.map` / `nm` |

是否选 Keil 主要影响的是：工程怎么添加文件、链接脚本怎么写、`.map` 在哪里、编译器选项在哪里。对于同一个 C 源文件，只要代码可移植，核心逻辑不变。

### 本机检查结果

- 本机已安装 **Keil MDK**，位置：`D:\Keil_v5`
- 已检测到 ARMCC 5.06 和 ARMCLANG
- 现有 Keil 工程：
  - `E:\02-Simulink\FSECBMS\FSEC_BMS_2.0\MCU-Code\MasterCode\MasterCode\MDK-ARM\MasterCode.uvprojx`
  - 工程当前芯片：`STM32F407ZGTx`
  - 编译器：ARMCC V5.06 update 7
- 未检测到 STM32CubeIDE 安装目录
- `BMS-for-FSEC\03_Firmware` 里目前只有 STM32H7 HAL 目录，没有找到实际的 H7 `.uvprojx` 工程文件

### 我们的选择

本最小系统的 C 代码已经按 Keil ARMCC5 可编译方式编写，并已经用：

```text
armcc --c99 --cpu=Cortex-M7.fp.dp
```

对 `xcp_core.c`、`xcp_can_port.c`、`xcp_measurement.c` 做过编译检查，均通过。

如果实际 H7 工程在另一个目录，后续只需要把同一组 C 文件加入那个 Keil 工程即可。

---

## 1. XCP 是什么

XCP = Universal Measurement and Calibration Protocol。

可以先用一句话理解：

> 上位机（Master，TSMaster）通过 CAN，按照地址读取 ECU（Slave，BMS 主控）的内存，并周期打包发送出来。

### Master 和 Slave

- **Master**：TSMaster，主动发命令、发起连接、选择变量。
- **Slave**：BMS 主控，响应命令，并按 DAQ 周期发送数据。

### CTO、RES、ERR

本工程使用的 CAN ID：

| ID | 方向 | 用途 |
|---|---|---|
| `0x600` | Master → Slave | CTO，命令帧 |
| `0x601` | Slave → Master | RES 响应、ERR 错误、DAQ 数据 |

普通响应格式：

```text
[0xFF, 数据0, 数据1, ...]
```

错误响应格式：

```text
[0xFE, 错误码]
```

### XCP 和 CCP 的关系

CCP 是更早的 CAN 标定协议，XCP 是它的下一代通用版本。

你可以先记住：

- CCP：只面向 CAN，老协议，命令和 DAQ 模型更窄。
- XCP：支持 CAN、CAN FD、Ethernet、FlexRay 等，现代标定工具更常用。
- XCP on CAN 仍然就是普通 Classic CAN 帧，只是帧内格式由 XCP 协议规定。
- A2L 文件负责告诉上位机“变量叫什么、地址在哪里、数据类型是什么”。

---

## 2. 目录结构

```text
03_Firmware/
├─ BSW/
│  └─ xcp/
│     ├─ Inc/
│     │  ├─ xcp.h
│     │  ├─ xcp_config.h
│     │  └─ xcp_measurement.h
│     ├─ Src/
│     │  ├─ xcp_core.c
│     │  ├─ xcp_can_port.c
│     │  └─ xcp_measurement.c
│     └─ a2l/
│        └─ FSEC_BMS_XCP.a2l
└─ tests/
   └─ xcp/
      ├─ xcp_host_sim.c
      ├─ xcp_test_master.py
      └─ Makefile

04_Software/
├─ BMS 上位机.lnk
└─ CAN_Host_Computer/
   └─ TSMasterProject/

07_Tools/
├─ BMS CAN Simulator.lnk
└─ BMS_CAN_Simulator/       # 仅用于 CAN 报文模拟发送
```

---

## 3. 最小系统实现了什么

当前最小系统支持“测量 + 受限的 RAM 标定写入”，但故意不做以下高风险功能：

- 不做 Flash 编程
- 不做 Seed/Key 解锁
- 不做 Block Mode
- 不做 CAN FD
- 不做 STOP/STIM 激励

已实现：

- `CONNECT`
- `DISCONNECT`
- `GET_STATUS`
- `GET_COMM_MODE_INFO`
- `GET_ID`
- `SET_MTA`
- `UPLOAD`
- `SHORT_UPLOAD`
- `DOWNLOAD`
- `BUILD_CHECKSUM`
- 动态 DAQ 分配命令
- `SET_DAQ_PTR`
- `WRITE_DAQ`
- `SET_DAQ_LIST_MODE`
- `GET_DAQ_LIST_MODE`
- `START_STOP_DAQ_LIST`
- `START_STOP_SYNCH`
- `GET_DAQ_PROCESSOR_INFO`
- `GET_DAQ_RESOLUTION_INFO`
- `GET_DAQ_LIST_INFO`
- `GET_DAQ_EVENT_INFO`
- `GET_DAQ_CLOCK`

---

## 4. 如何先运行电脑端测试

在 PowerShell 执行：

```powershell
cd E:\02-Simulink\FSECBMS\BMS-for-FSEC\03_Firmware\tests\xcp
mingw32-make
mingw32-make test
```

预期输出：

```text
PASS CONNECT
PASS GET_COMM_MODE_INFO
PASS GET_ID
PASS SHORT_UPLOAD PackVoltage_mV
PASS calibration DOWNLOAD
PASS GET_DAQ_PROCESSOR_INFO / GET_DAQ_RESOLUTION_INFO
PASS DAQ periodic DTO
PASS START_STOP_SYNCH / GET_STATUS
PASS DISCONNECT
ALL_XCP_TESTS_PASSED
```

`xcp_host_sim.exe` 是电脑端从机模拟器，`xcp_test_master.py` 是电脑端主机。
两者通过标准输入/输出传递 CAN 帧，所以不用 STM32 也能先把协议跑通。

---

## 5. 4 小时阅读路线

### 第 1 小时：协议概念和数据结构

先读：

1. `xcp_config.h`
2. `xcp_measurement.h`
3. `xcp.h`

要能回答：

- 命令 CAN ID 是多少？响应 CAN ID 是多少？
- XCP 一帧最多几个字节？
- A2L 中的地址为什么是 `0x20001000 + 偏移`？
- `XCP_MEAS_SIZE_BYTES` 为什么是 24？

当前演示变量：

| 变量 | 类型 | 长度 | 地址 | 含义 |
|---|---|---:|---|---|
| `PackVoltage_mV` | `ULONG` | 4 | `0x20001000` | 总电压 mV |
| `PackCurrent_mA` | `SLONG` | 4 | `0x20001004` | 电流 mA |
| `PackSOC_Permille` | `UWORD` | 2 | `0x20001008` | SOC 千分比 |
| `CellVoltMax_mV` | `UWORD` | 2 | `0x2000100A` | 最高单体电压 |
| `CellVoltMin_mV` | `UWORD` | 2 | `0x2000100C` | 最低单体电压 |
| `DerateFactor_Permille` | `UWORD` | 2 | `0x2000100E` | 降功率系数 |
| `FaultDebounceTicks` | `UWORD` | 2 | `0x20001010` | 故障计时 |
| `BmsState` | `UBYTE` | 1 | `0x20001012` | 状态机状态 |
| `FaultLevel` | `UBYTE` | 1 | `0x20001013` | 最大故障等级 |
| `Heartbeat` | `ULONG` | 4 | `0x20001014` | 演示心跳 |

### 第 2 小时：读内存命令

读 `xcp_core.c` 中：

- `Xcp_HandleConnect`
- `Xcp_HandleSetMta`
- `Xcp_HandleUpload`
- `Xcp_HandleShortUpload`
- `Xcp_HandleGetId`

要理解的报文流程：

```text
Master: 0x600 [FF 00]                    CONNECT
Slave : 0x601 [FF 04 80 08 08 00 01 01]  响应

Master: 0x600 [F4 04 00 00 00 10 00 20]  SHORT_UPLOAD 4字节，地址0x20001000
Slave : 0x601 [FF 94 ED 05 00 00 00 00]  返回388500mV=0x0005ED94
```

注意：

- 本工程选择 Intel 字节序，所以 `0x20001000` 发送到 CAN 上是 `00 10 00 20`。
- `SHORT_UPLOAD` 只需要一次命令就能直接返回内容。
- `SET_MTA` + `UPLOAD` 用于连续读取较长数据，例如设备 ID 字符串。

### 第 3 小时：DAQ 周期采集

读 `xcp_core.c` 中：

- `Xcp_HandleFreeDaq`
- `Xcp_HandleAllocDaq`
- `Xcp_HandleAllocOdt`
- `Xcp_HandleAllocOdtEntry`
- `Xcp_HandleSetDaqPtr`
- `Xcp_HandleWriteDaq`
- `Xcp_HandleSetDaqListMode`
- `Xcp_HandleStartStopSynch`
- `Xcp_SendDaqEvent`
- `Xcp_MainFunction`

DAQ 的层次：

```text
DAQ List
 └─ ODT 0 → 一条 CAN DTO 帧，PID=0
 └─ ODT 1 → 一条 CAN DTO 帧，PID=1
 └─ ODT 2 → 一条 CAN DTO 帧，PID=2
 └─ ODT 3 → 一条 CAN DTO 帧，PID=3
```

每个 ODT 最多 7 字节有效数据，因为第 1 个字节要放 ODT PID。

电脑测试中的打包方式：

- ODT0：总电压 4 字节 + SOC 2 字节
- ODT1：电流 4 字节 + 最高电压 2 字节
- ODT2：最低电压 2 字节 + 降额 2 字节 + 故障计时 2 字节
- ODT3：状态 1 字节 + 故障等级 1 字节 + 心跳 4 字节

每 100 ms 触发一次事件，从机连续发出这 4 条 DTO 帧。

### 第 4 小时：CAN 适配和 TSMaster

读 `xcp_can_port.c`：

- `Xcp_CanPort_Init`：保存底层 CAN 发送函数
- `Xcp_CanPort_SendResponse`：发 0x601 响应
- `Xcp_CanPort_SendDto`：发 0x601 DAQ 数据
- `Xcp_OnCanRxFrame`：只接收 0x600 命令帧

再读 `xcp_host_sim.c` 和 `xcp_test_master.py`，理解：

- 电脑端模拟器是怎么代替 STM32 的 CAN 收发器的；
- 测试脚本是怎样按顺序发命令并检查回复的；
- 为什么 PC 测试全部通过，就说明 XCP 核心逻辑基本正确。

---

## 6. 接入 STM32 Keil

### 6.1 添加文件

在 Keil 工程中加入：

```text
03_Firmware\BSW\xcp\Src\xcp_core.c
03_Firmware\BSW\xcp\Src\xcp_can_port.c
03_Firmware\BSW\xcp\Src\xcp_measurement.c
```

在 Keil 的 Include Paths 中加入：

```text
03_Firmware\BSW\xcp\Inc
```

Keil 的 C/C++ 设置中启用 **C99 Mode**。

### 6.2 接 CAN 发送

在 STM32 的 CAN 集成文件中写一个发送回调，例如：

```c
static void BmsXcp_CanTransmit(uint32_t can_id,
                               const uint8_t *data,
                               uint8_t dlc)
{
    /* 不要直接在中断中阻塞等待发送完成。
       应调用项目现有的 CAN 发送队列接口。 */
    BMS_CAN_QueueStandardFrame(can_id, data, dlc);
}
```

初始化顺序：

```c
BMS_CAN_Init();
Xcp_Init();
Xcp_CanPort_Init(BmsXcp_CanTransmit);
```

### 6.3 接 CAN 接收

在 CAN 接收处理函数中：

```c
if ((frame.extended == 0U) && (frame.id == 0x600U))
{
    Xcp_OnCanRxFrame(frame.id, frame.data, frame.dlc);
}
```

建议 CAN 过滤器至少允许：

- 标准帧 ID `0x600`

发送 `0x601` 不要求过滤器，但需要项目底层具备标准帧发送能力。

### 6.4 周期任务

在 1 ms 或 10 ms 周期任务中调用：

```c
Xcp_MainFunction(timestamp_ms);
```

`timestamp_ms` 使用 FreeRTOS tick 或 `HAL_GetTick()` 换算成毫秒即可。

### 6.5 把真实内部量写入快照

在 BMS 100 ms 控制任务结束后更新快照：

```c
Xcp_MeasurementSnapshot *xcp = Xcp_Measurement_GetSnapshot();
xcp->packVoltage_mV = (uint32_t)PackVoltage_mV;
xcp->packCurrent_mA = (int32_t)PackCurrent_mA;
xcp->packSocPermille = (uint16_t)PackSOC_Permille;
xcp->bmsState = (uint8_t)BMSState;
xcp->faultLevel = (uint8_t)MaxFaultLevel;
```

当前最小版本使用“虚拟地址到快照/标定结构体”的映射，所以不需要先解决链接器绝对地址问题。当前标定 RAM 区位于 `0x20001040`，长度为 12 字节；后续接入真实 STM32H7 工程时，应根据 Keil `.map` 生成正式变量地址和 A2L。

---

## 7. TSMaster 工程

快捷方式：

```text
E:\02-Simulink\FSECBMS\BMS-for-FSEC\04_Software\BMS 上位机.lnk
```

已配置：

- 驱动：XCP
- Transport Layer：CAN
- Logic Channel：1
- 波特率：500 kbit/s
- Master ID：`0x600`
- Slave ID：`0x601`
- A2L：`03_Firmware\BSW\xcp\a2l\FSEC_BMS_XCP.a2l`（由 `Calibration.TSC` 按相对路径加载）
- 标定 RAM：`0x20001040`，长度 12 字节

上位机操作步骤：

1. 双击 `04_Software` 下的 `BMS 上位机.lnk`。
2. 确认校准窗口中 `驱动=XCP`、`传输层=CAN`、`逻辑通道=1`。
3. 接好 TC1013 和 BMS 控制板，确认 CAN 总线为 Classic CAN、500 kbit/s。
4. 点击 `连接ECU`。
5. 在数据库中选择测量变量。
6. 启动测量，在数值显示/图形窗口中观察数据。

> 注意：当前还没有把这段最小 XCP 从机下载到真实 STM32H7 板，且没有完成真实 TC1013 端子上的 XCP 联调。目前完成的是：PC 协议闭环测试、Keil ARMCC5 编译检查、TSMaster 工程/XCP 参数/A2L 配置。

---

## 8. 后续怎么扩展

按优先级：

1. 把 `Xcp_MeasurementSnapshot` 字段替换为真实的 BMS 内部变量。
2. 按实际 BMS 变量数量扩展 ODT 数量。
3. 根据 Keil `.map` 生成正式变量的 A2L 地址。
4. 完善在线标定写入：
   - 接入真实链接地址和标定页机制
   - 根据 TSMaster 联调结果补充 `SHORT_DOWNLOAD`
   - 写入保护和范围校验
5. 增加 `GET_SEED` / `UNLOCK` 安全访问。
6. 增加 UDS 诊断接口。

不要一开始就实现完整 XCP；先保证“能连上、能读变量、能周期显示”这条最小链路稳定。
