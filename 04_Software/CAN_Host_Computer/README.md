# BMS CAN 上位机

FSEC BMS 的桌面 CAN 监视、信号发送和调试工具，归类于公开仓库的 `04_Software/BMS_CAN_Upper`。

程序默认加载仓库共享的 `01_Reference/CommunicationProtocols/FSEC_BMS_CAN_ANSI.dbc`，也可以将其他 DBC 路径作为启动参数传入。

## 启动

双击 `run_bms_can.bat`，或在本目录执行：

```powershell
.\run_bms_can.bat
```

启动脚本检测到 ZCANPRO 时，会使用其自带的 32 位 Python 和本地的 32 位 PyQt5，以匹配 ZLG 的 32 位 `zlgcan.dll`；否则回退到系统 Python。

## 功能

- DBC 驱动的 Intel/Motorola、有符号/无符号信号解码和编码
- 电压页显示 120 个单体电压框，温度页显示 40 个温度框，每框独立实时刷新
- 主界面显示 SOC、电流、内外侧电压、故障摘要，以及独立接触器/风扇指示灯
- 原始 CAN / DBC 信号单次发送和周期发送
- 最多显示 1000 帧实时报文，并可导出 UTF-8 CSV
- 无硬件时可选择“模拟模式”验证界面和协议

## ZLG 连接

程序自动查找：

1. `BMS_CAN_Upper/vendor/zlgcan.dll`
2. `D:\ZCANPRO\zlgcan.dll`
3. 常见 ZLG 安装目录

也可通过环境变量 `BMS_ZLGCAN_DLL` 指定 DLL。

支持 ZLG 经典 CAN 设备：USBCAN-I、USBCAN-II、USBCAN-E-U、USBCAN-2E-U、USBCAN-4E-U、USBCAN-8E-U、CANalyst-II+。当前 DBC 为经典 CAN，不支持 CAN FD。

ZLG 硬件模式必须使用与 `zlgcan.dll` 相同位数的 Python。本地开发环境可以将 32 位 PyQt5 放在 `vendor/pyqt32`，该目录不会提交到公开仓库。`run_bms_can.bat` 会自动选择兼容环境。若移动了 ZCANPRO，请修改启动脚本中的 Python 路径。

## DBC

默认 DBC 包含 138 条报文和 781 个信号，电压页显示前 120 路单体电压，温度页显示前 40 路温度。

