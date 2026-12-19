# BMS CAN 模拟器 for TSMaster + TC1013

本目录是 BMS 硬件验证用的 CAN 报文**模拟发送工具**：通过 TOSUN TC1013 和 TSMaster，向被测 BMS 控制板发送模拟 IVT-S 电气量、105 节单体电压和 35 个温度点。

正式上位机不在这里。正式上位机统一位于：

```text
04_Software\CAN_Host_Computer\TSMasterProject
```

## 文件

- `BMS_CAN_Simulator.py`：TSMaster Toolbox Python 自定义模拟发送面板。
- `TSMasterProject/`：模拟器专用 TSMaster 工程，配置 TC1013 CAN1、Classic CAN、500 kbit/s。
- `07_Tools\BMS CAN Simulator.lnk`：打开模拟器 TSMaster 工程的快捷方式。

## 快速打开

双击 `07_Tools` 目录中的 **BMS CAN Simulator.lnk**。

若面板未自动打开：在 TSMaster 中进入 **应用 → 工具箱设计开发环境**，选中 `BMS CAN Simulator`，点击运行。

## 硬件设置

1. TSMaster 硬件映射选择 TC1013，使用 CAN1。
2. Classic CAN，波特率 **500000 bit/s**，关闭 CAN FD。
3. 将 TC1013 的 CAN_H、CAN_L、GND 与被测 BMS CAN 总线对应连接。
4. 按实际总线拓扑配置 120 Ω 终端电阻。

## 使用步骤

1. 双击模拟器快捷方式，打开工程和面板。
2. 点击 **连接 TC1013**。
3. 点击 **开始周期发送**，默认周期 100 ms。
4. 点击 **关闭模拟器**，停止发送、断开连接并关闭面板。

## 发送报文

### IVT-S 电气量

| CAN ID | 名称 | 说明 |
|---|---|---|
| `0x521` | `IVT_Msg_Result_I` | 电流，DLC=6，32 位有符号大端，单位 mA |
| `0x522` | `IVT_Msg_Result_U1` | U1，继电器内侧电压，单位 mV |
| `0x523` | `IVT_Msg_Result_U2` | U2，继电器外侧电压，单位 mV |
| `0x526` | `IVT_Msg_Result_W` | 功率，单位 W |
| `0x527` | `IVT_Msg_Result_As` | 安秒积分，单位 As |

帧布局：Byte0 为通道 ID，Byte1 高 4 位为错误标志、低 4 位为计数，Byte2~5 为 32 位有符号大端数值。

### 单体电压

- `BMS_HCU_CELLV_01` ~ `BMS_HCU_CELLV_27`
- 扩展帧，8 字节，每帧 4 个 `uint16` 大端值，单位 mV
- 前 27 帧覆盖 105 节，最后一帧空余通道填 `0xFFFF`
- 首帧 ID `0x180050F3`，后续每帧 ID 加 `0x00010000`

### 温度

- `BMS_HCU_CELLT_01` ~ `BMS_HCU_CELLT_05`
- 扩展帧，8 字节，每帧 8 个 `uint8`
- 编码原始值 = 温度(°C) + 40
- 前 5 帧覆盖 35 点，最后一帧空余通道填 `0xFF`
- 首帧 ID `0x185050F3`，后续每帧 ID 加 `0x00010000`

## 面板功能

- **第 1 页 IVT-S 电气量**：独立设置和启停电流、U1、U2、功率、安秒积分；功率支持 `U1 × 电流`，安秒支持自动积分。
- **第 2 页 单体电压（105）**：全部填充或逐节编辑，范围 0~5000 mV。
- **第 3 页 温度采样（35）**：全部填充或逐点编辑，范围 -40~120 °C。
- **第 4 页 报文与提示**：显示帧格式、ID 规则和实测注意事项。
- 快速工况：正常、L3 过压、L3 欠压、L3 过温、充电过流。

## 注意

- 本工具只负责模拟发送，不承担正式上位机的报文接收、显示、XCP 标定与测量职责。
- 如果被测 BMS 固件也发送相同 CAN ID 的 `BMS_HCU_CELLV_*` / `BMS_HCU_CELLT_*`，应关闭对应发送开关，避免仲裁冲突。
- 若真实 BMS 从另一组 BSU 报文接收电压和温度，应使用该接收侧 DBC 替换模拟器中的映射。
