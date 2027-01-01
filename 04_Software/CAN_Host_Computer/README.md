# FSEC BMS TSMaster 上位机

正式上位机基于 **TSMaster x64 + TSMaster Toolbox**。CAN 模拟发送器位于 `07_Tools/BMS_CAN_Simulator`，不属于正式上位机。

## 打开方式

双击 `04_Software\BMS 上位机.lnk`，通过 TSMaster64 打开工程。不要直接用系统 Python 运行面板脚本。

## 版本与 Python 兼容性

- 当前验证环境：**TSMaster 2026.2.3.1843 x64**，以 `.TSProj` 中的 `TSMasterVersion` 为准。
- 工程为 x64 格式，应使用 `TSMaster64.exe`。
- 较低 TSMaster 版本可能无法打开或只兼容部分配置；较高版本通常可自动升级工程，但保存后可能无法再用旧版本打开。
- 升级 TSMaster 前先备份整个 `TSMasterProject`；升级后检查面板自动加载、DBC、TC1013 通道、XCP 页面和通道配置是否正常。
- 如需使用较低版本，建议在低版本中新建工程，重新加载 DBC 和 A2L，再复制 `Toolbox\BMS Host` 面板脚本。
- 面板只依赖 TSMaster 自带 Python 环境、`TSMaster` API 和标准库 `os`、`time`、`zlib`，没有第三方 Python 依赖；兼容 Python 3.8+，不受系统 Python 版本影响。
- TSMaster Toolbox API 会随 TSMaster 大版本变化，升级后需要重新验证面板。

## 工程配置

- 面板：`Toolbox\BMS Host\BMS_Host.py`
- 硬件：TC1013，CAN1
- 协议：Classic CAN，500 kbit/s
- DBC：`FSEC_BMS_CAN_ANSI.dbc`
- XCP：CAN，Master `0x600`，Slave `0x601`
- A2L：`03_Firmware\BSW\xcp\a2l\FSEC_BMS_XCP.a2l`
- UDS：Classic CAN 11-bit，物理请求 `0x7E0`，物理响应 `0x7E8`，功能请求 `0x7DF`

## 页面

- 综合信息
- 单体电压
- 温度采集
- 故障与告警
- XCP 标定与测量
- UDS 诊断
- Bootloader 升级

## UDS 诊断

- 支持 ISO-TP 单帧、多帧发送/接收和 FlowControl。
- 支持 `TesterPresent 0x3E`、`DiagnosticSessionControl 0x10`、`ReadDataByIdentifier 0x22`、`SecurityAccess 0x27`、`ReadDTCInformation 0x19` 和 `ClearDiagnosticInformation 0x14`。
- 清除 DTC 前必须勾选高压断开/未充电/车辆静止条件，并先通过 SecurityAccess。
- SecurityAccess 的 Key 默认按占位算法 `Seed XOR 0x5A5AA5A5` 生成，可按实际 Bootloader 算法覆盖。

## Bootloader 升级

- 读取 `.bin` 镜像并显示长度和 CRC32。
- 可配置写入地址、数据块大小、安全等级、Key Mask 和 UDS 超时。
- 升级流程：`0x10 03` → `0x10 02` → `0x27` → `0x34` → `0x36` → `0x37` → `0x11 01`。
- Bootloader 是 `03_Firmware/Bootloader` 下的独立固件组件，不是 UDS 的子功能；UDS 只是升级使用的协议接口。
- 当前仓库的 Bootloader/UDS Server 尚未实现时，页面可以生成并展示请求，但只有 ECU 支持对应服务后才能完成实际擦写与校验。
- 升级前必须勾选高压断开/未充电/车辆静止；升级中断后不要直接复位或断电。

## 通道配置

默认电压通道 `105`、温度通道 `35`。可在“电池数据概况”标题栏点击“修改”设置，允许范围分别为 `1~320`、`1~392`。

该配置仅用于上位机显示，不会写入 BMS；配置保存在 TSMaster 的 `UI.ini` 中。修改时会二次确认，不会自动判断“通道配置异常”，避免与真实丢帧混淆。

## 注意

上位机显示和 XCP 标定已验证，但实际联调仍需将 `03_Firmware\BSW\xcp` 接入真实 STM32H7 工程，并通过 TC1013 与主控板通信验证。
