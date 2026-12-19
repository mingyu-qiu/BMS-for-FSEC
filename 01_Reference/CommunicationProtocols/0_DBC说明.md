# FSEC BMS CAN 通信 DBC 说明

由 BMS、充电机和 IVT-S 电流传感器资料整理生成的 CAN 数据库文件。

| 项目 | 内容 |
|---|---|
| 源文件 1 | 《科列技术BMS系统信息服务通信协议V2.2》(.xls) — BMS↔HCU |
| 源文件 2 | 《BMS与充电机CAN通讯协议（铁城）》文件号 0010 版本 0A (.pdf) — BMS↔充电机 |
| 源文件 3 | Isabellenhuette IVT-S 数据手册 V1.03 与 `IVT-S_12082020.dbc` — BMS↔电流传感器 |
| DBC 文件 | 仅提供 ANSI：`FSEC_BMS_CAN_ANSI.dbc`（GBK，CANdb++ 等按本地代码页读取中文注释） |
| 总线 | CAN，**250 kbps**；BMS/HCU/CCS 使用 29 位扩展帧，IVT-S 使用 11 位标准帧 |
| 字节序 | Motorola（大端，多字节信号高字节在前） |
| 保留位 | BMS/CCS 未使用字节按原协议置 0xFF；IVT-S 命令报文未使用字节置 0x00 |
| 规模 | 143 个报文，816 个信号 |

## 节点与地址

| 节点 | 地址 SA | 说明 |
|---|---|---|
| BMS | 0xF3 (243) | 科列 BMS 协议源地址 |
| HCU | 0x40 (64) | 整车控制器，接收 BMS 报文 / 下发命令 |
| CCS | 0xE5 (229) | 充电机控制系统（铁城协议）；铁城协议中 BMS 侧源地址为 0xF4 (244) |
| BCA | 0x50 (80) | 广播地址（铁城协议报文 2 的 PS） |
| IVT_S | 无 | Isabellenhuette IVT-S 电流传感器，使用 11 位标准 CAN 帧 |

> 注意：科列协议中 BMS 为 0xF3，铁城协议中 BMS 为 0xF4，两个地址各自有效，DBC 中分别按报文归属节点（BMS / CCS）标注，未拆成两个独立节点。

## 报文清单（单帧）

| 报文 | ID | 长度 | 周期(ms) | 发送 | 接收 | 信号数 |
|---|---|---|---|---|---|---|
| BMS_HCU_INFO | 0x186040F3 | 8 | 10 | BMS | HCU | 7 |
| BMS_HCU_MAXV | 0x186140F3 | 8 | 250 | BMS | HCU | 4 |
| BMS_HCU_MAXT | 0x186240F3 | 8 | 500 | BMS | HCU | 6 |
| BMS_HCU_RELAY | 0x186340F3 | 8 | 500 | BMS | HCU | 11 |
| BMS_HCU_POWER | 0x186440F3 | 8 | 100 | BMS | HCU | 4 |
| BMS_HCU_ALARM | 0x186540F3 | 8 | 1000 | BMS | HCU | 25 |
| HCU_BMS_CMD | 0x1801F340 | 8 | 10 | HCU | BMS | 2 |
| BMS_CCS_CMD | 0x1806E5F4 | 8 | 1000 | BMS | CCS | 3 |
| CCS_STATUS | 0x18FF50E5 | 8 | 1000 | CCS | BMS,HCU | 7 |
| IVT_Msg_Result_I | 0x521 | 6 | 20 | IVT_S | BMS | 7 |
| IVT_Msg_Result_U1 | 0x522 | 6 | 60 | IVT_S | BMS | 7 |
| IVT_Msg_Result_U2 | 0x523 | 6 | 60 | IVT_S | BMS | 7 |
| IVT_Msg_Result_W | 0x526 | 6 | 100* | IVT_S | BMS | 7 |
| IVT_Msg_Result_As | 0x527 | 6 | 100* | IVT_S | BMS | 7 |

`*` IVT-S 的功率和安秒积分默认关闭，100 ms 是项目建议值，必须在传感器中实际配置并 `STORE` 后才生效。

## 多帧报文

| 报文组 | ID 范围 | 帧数 | 每帧信号 | 周期 | 覆盖 |
|---|---|---|---|---|---|
| BMS_HCU_CELLV_01~80 | 0x180050F3 ~ 0x184F50F3（PF 0x00~0x4F） | 80 | 4 个单体电压(16bit) | 100 ms | 单体 1~320 |
| BMS_HCU_CELLT_01~49 | 0x185050F3 ~ 0x188050F3（PF 0x50~0x80） | 49 | 8 个温度点(8bit) | 100 ms | 温度点 1~392 |

帧号与 ID 一一对应：第 n 帧 ID = 0x180050F3 + (PF起始 + n-1)<<16。单帧内信号命名 `CellVoltXX_k` / `CellTempXX_k`，XX 为帧号，k 为帧内序号；每个信号的注释里给出全局单体/温度点编号。

## 单帧报文信号表

### BMS_HCU_INFO（0x186040F3，8 字节，10 ms，BMS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE1 bit0 | BatVoltage | 16 | 0.1 | 0 | V | 0 ~ 900 | 动力电池总电压，0.1V/bit，偏移 0；原始范围 0x0~0x2328 |
| BYTE2 bit7 ~ BYTE3 bit0 | BatCurrent | 16 | 0.1 | -1000 | A | -1000 ~ 1000 | 动力电池总电流，0.1A/bit；物理值=原始值*0.1-1000，原始 0x0~0x4E20；按项目经验约定充电为正、放电为负 |
| BYTE4 bit7 ~ BYTE4 bit0 | BatSoc | 8 | 1 | 0 | % | 0 ~ 100 | 动力电池SOC，1%/bit，0x0~0x64 |
| BYTE5 bit7 ~ BYTE5 bit0 | BatSoh | 8 | 1 | 0 | % | 0 ~ 100 | 动力电池SOH，1%/bit，0x0~0x64 |
| BYTE6 bit7 ~ BYTE6 bit4 | BatState | 4 | 1 | 0 | - | 1 ~ 7 | 1=Sleep(休眠) 2=Power Up(自检) 3=Standby(待机) 4=Pre-charge(预充) 5=Run(正常运行) 6=Shutdown(关机) 7=Error(故障)；动力电池状态，占 bit55~52(4bit)，取值 1~7 |
| BYTE6 bit3 ~ BYTE6 bit0 | BatAlmLv | 4 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；动力电池告警级别，占 bit51~48(4bit)，系统仅三级告警 |
| BYTE7 bit7 ~ BYTE7 bit0 | BatLife | 8 | 1 | 0 | - | 0 ~ 255 | 通信生命信息，循环递增 0-255 |

> 动力电池基本信息。源地址 BMS=0xF3，PDU2 格式(PF=0x60,PS=0x40)，Motorola 大端。

### BMS_HCU_MAXV（0x186140F3，8 字节，250 ms，BMS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE1 bit0 | MaxCellVolt | 16 | 1 | 0 | mV | 0 ~ 5000 | 最高单体电压，1mV/bit，0x0~0x1388 |
| BYTE2 bit7 ~ BYTE3 bit0 | MinCellVolt | 16 | 1 | 0 | mV | 0 ~ 5000 | 最低单体电压，1mV/bit，0x0~0x1388 |
| BYTE4 bit7 ~ BYTE4 bit0 | MaxCellVoltNo | 8 | 1 | 0 | - | 0 ~ 255 | 最高单体电压序号，0x0~0xFF |
| BYTE5 bit7 ~ BYTE5 bit0 | MinCellVoltNo | 8 | 1 | 0 | - | 0 ~ 255 | 最低单体电压序号，0x0~0xFF |

> 最高/最低单体电压及序号。byte6~byte7 保留(置 0xFF)。

### BMS_HCU_MAXT（0x186240F3，8 字节，500 ms，BMS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE0 bit0 | MaxTemp | 8 | 1 | -40 | degC | -40 ~ 120 | 最高温度，1degC/bit，偏移 -40，原始 0x0~0xA0(即 -40~120degC)，8bit |
| BYTE1 bit7 ~ BYTE1 bit0 | MinTemp | 8 | 1 | -40 | degC | -40 ~ 120 | 最低温度，1degC/bit，偏移 -40，原始 0x0~0xA0(即 -40~120degC)，8bit |
| BYTE2 bit7 ~ BYTE2 bit0 | MaxTempNo | 8 | 1 | 0 | - | 0 ~ 255 | 最高温度序号，0x0~0xFF |
| BYTE3 bit7 ~ BYTE3 bit0 | MinTempNo | 8 | 1 | 0 | - | 0 ~ 255 | 最低温度序号，0x0~0xFF（原表中文名误写为“最高温度序号”） |
| BYTE4 bit7 ~ BYTE4 bit0 | CoolingCtl | 8 | 1 | 0 | - | 0 ~ 1 | 0=停止冷却 1=启动冷却；冷却控制（整字节 byte4） |
| BYTE5 bit7 ~ BYTE5 bit0 | HeatingCtl | 8 | 1 | 0 | - | 0 ~ 1 | 0=停止加热 1=启动加热；加热控制（整字节 byte5） |

> 最高/最低温度、序号及冷却加热控制。byte6~byte7 保留(置 0xFF)。

### BMS_HCU_RELAY（0x186340F3，8 字节，500 ms，BMS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE0 bit6 | PosRlyStr | 2 | 1 | 0 | - | 0 ~ 2 | 0=Open(断开) 1=Close(闭合) 2=Error(故障)；总正继电器状态，bit7~6 |
| BYTE0 bit5 ~ BYTE0 bit4 | NegRlyStr | 2 | 1 | 0 | - | 0 ~ 2 | 0=Open(断开) 1=Close(闭合) 2=Error(故障)；总负继电器状态，bit5~4 |
| BYTE0 bit3 ~ BYTE0 bit2 | PreRlyStr | 2 | 1 | 0 | - | 0 ~ 2 | 0=Open(断开) 1=Close(闭合) 2=Error(故障)；预充继电器状态，bit3~2 |
| BYTE0 bit1 ~ BYTE0 bit0 | OnChrRlyStr | 2 | 1 | 0 | - | 0 ~ 2 | 0=Open(断开) 1=Close(闭合) 2=Error(故障)；车载充电(慢充)继电器状态，bit1~0 |
| BYTE1 bit7 ~ BYTE1 bit6 | OffChrRlyStr | 2 | 1 | 0 | - | 0 ~ 2 | 0=Open(断开) 1=Close(闭合) 2=Error(故障)；非车载充电(快充)继电器状态，bit15~14（V2.2 新增） |
| BYTE2 bit7 ~ BYTE2 bit4 | ChrState | 4 | 1 | 0 | - | 0 ~ 4 | 0=停止充电 1=进入充电 2=恒流充电 3=涓充充电 4=充电完成；充电状态，bit23~20(4bit)；原表列 0~4 共 5 个状态 |
| BYTE2 bit3 | ChrCommunication | 1 | 1 | 0 | - | 0 ~ 1 | 0=通信超时 1=在线；充电机是否在线，bit19 |
| BYTE2 bit2 | ChrOFFCC2 | 1 | 1 | 0 | - | 0 ~ 1 | 0=未连接 1=已连接；非车载充电机连接确认，bit18 |
| BYTE2 bit1 ~ BYTE2 bit0 | ChrONCC | 2 | 1 | 0 | - | 0 ~ 3 | 0=未连接 1=220ohm 2=680ohm 3=未知；车载充电机连接确认，bit17~16 |
| BYTE4 bit7 ~ BYTE5 bit0 | ChrReqVolt | 16 | 0.1 | 0 | V | 0 ~ 900 | 充电请求电压，0.1V/bit，0x0~0x2328 |
| BYTE6 bit7 ~ BYTE7 bit0 | ChrReqCurr | 16 | 0.1 | 0 | A | 0 ~ 60 | 充电请求电流，0.1A/bit，CAN 范围 0x0~0x258(即 0~60.0A)；原表 Physical Range 栏写 0~600，应为原始值，此处按物理值 60A 处理 |

> 继电器状态、充电状态及充电请求。byte3 整字节保留。注：OffChrRlyStr 标在 bit15，其后 bit13~8 按原表空白保留；ChrState 占 bit23~20(4bit)。

### BMS_HCU_POWER（0x186440F3，8 字节，100 ms，BMS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE1 bit0 | MaxChrCurtLimit | 16 | 1 | 0 | A | 0 ~ 1000 | 当前最大允许充电电流，1A/bit，0x0~0x3E8 |
| BYTE2 bit7 ~ BYTE3 bit0 | MaxDisCurtLimit | 16 | 1 | 0 | A | 0 ~ 1000 | 当前最大允许放电电流，1A/bit，0x0~0x3E8 |
| BYTE4 bit7 ~ BYTE5 bit0 | MaxChrPowerLimit | 16 | 0.1 | 0 | kW | 0 ~ 300 | 当前最大允许充电功率，0.1kW/bit，0x0~0xBB8 |
| BYTE6 bit7 ~ BYTE7 bit0 | MaxDisPowerLimit | 16 | 0.1 | 0 | kW | 0 ~ 300 | 当前最大允许放电功率，0.1kW/bit，0x0~0xBB8 |

> 当前最大允许充放电电流与功率。信号名 Curt 为原表拼写(Current)，保持原样以免与下游模型不匹配。

### BMS_HCU_ALARM（0x186540F3，8 字节，1000 ms，BMS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE0 bit6 | ALM_CELL_OV | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；单体过压，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE0 bit5 ~ BYTE0 bit4 | ALM_CELL_UV | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；单体欠压，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE0 bit3 ~ BYTE0 bit2 | ALM_CELL_OT | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；电池高温，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE0 bit1 ~ BYTE0 bit0 | ALM_CELL_UT | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；电池低温，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE1 bit7 | ALM_CELL_LBK | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；单体电压断线，bit15（1位状态告警，不代表告警等级） |
| BYTE1 bit6 | ALM_CELL_TBK | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；单体温度断线，bit14（1位状态告警，不代表告警等级） |
| BYTE1 bit5 ~ BYTE1 bit4 | ALM_BATT_DV | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；单体压差过大，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE1 bit3 ~ BYTE1 bit2 | ALM_BATT_DT | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；电池温差过大，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE1 bit1 ~ BYTE1 bit0 | ALM_BATT_OV | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；整组过压，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE2 bit7 ~ BYTE2 bit6 | ALM_BATT_UV | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；整组欠压，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE2 bit5 ~ BYTE2 bit4 | ALM_BATT_OC | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；电池组SOC过高，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE2 bit3 ~ BYTE2 bit2 | ALM_BATT_UC | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；电池组SOC过低，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE2 bit1 ~ BYTE2 bit0 | ALM_CHRG_OCS | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；稳态充电过流，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE3 bit7 ~ BYTE3 bit6 | ALM_DSCH_OCS | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；稳态放电过流，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE3 bit5 ~ BYTE3 bit4 | ALM_CHRG_OCT | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；瞬态充电过流，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE3 bit3 ~ BYTE3 bit2 | ALM_DSCH_OCT | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；瞬态放电过流，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE3 bit1 ~ BYTE3 bit0 | ALM_BSU_OFFLINE | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；BSU离线，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE4 bit7 | ALM_BSU_FAULT | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；BSU均衡故障，bit39（1位状态告警，不代表告警等级） |
| BYTE4 bit6 ~ BYTE4 bit5 | ALM_LEAK_OC | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；漏电流超限，bit38~37（原表只标起始位，按下一信号起于 bit36 取 2 位） |
| BYTE4 bit4 | ALM_PRECHRG_FAIL | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；预充失败，bit36（原表描述仅 0/1；1位状态告警，不代表告警等级） |
| BYTE4 bit3 | ALM_AUX_FAIL | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；继电器故障，bit35（1位状态告警，不代表告警等级） |
| BYTE4 bit2 | ALM_BMU_FAIL | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；BMU故障，bit34（1位状态告警，不代表告警等级） |
| BYTE4 bit1 ~ BYTE4 bit0 | ALM_VCU_OFFLINE | 2 | 1 | 0 | - | 0 ~ 3 | 0=无告警 1=1级告警(最轻) 2=2级告警 3=3级告警(最严重)；HCU通信超时，0:无告警 1:1级告警(最轻) 2:2级告警 3:3级告警(最严重) |
| BYTE5 bit7 | ALM_HVREL_FAIL | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；电池高压异常，bit47（1位状态告警，不代表告警等级） |
| BYTE5 bit6 | ALM_HALL_BREAK | 1 | 1 | 0 | - | 0 ~ 1 | 0=无告警 1=告警；霍尔断线，bit46（1位状态告警，不代表告警等级） |

> 告警报文，发送类型 event(1s 周期/10ms 变化上报)。每个告警量按原表位宽分配：等级型 2 位（0~3），状态型 1 位（0/1）。系统只有三级告警，统一 0=无告警、1=1级告警(最轻)、2=2级告警、3=3级告警(最严重)，原表描述里的“4 级”不采用；1 位状态型告警只表示有/无告警，不等同告警等级。byte6~byte7 保留，byte5 的 bit45~40 保留。

### HCU_BMS_CMD（0x1801F340，8 字节，10 ms，HCU）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE0 bit0 | MainRlyCmd | 8 | 1 | 0 | - | 0 ~ 1 | 0=断开高压 1=输出高压；输出高压命令（整字节 byte0） |
| BYTE1 bit7 ~ BYTE1 bit0 | ShutDownCmd | 8 | 1 | 0 | - | 0 ~ 1 | 0=不关机 1=关机；关机命令（整字节 byte1） |

> HCU 下发给 BMS 的控制命令（原表标注预留）。PDU1 格式，目的地址 BMS=0xF3，源 HCU=0x40。byte2~byte7 保留(置 0xFF)。

### BMS_CCS_CMD（0x1806E5F4，8 字节，1000 ms，BMS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE1 bit0 | Vset | 16 | 0.1 | 0 | V | 0 ~ 6553.5 | 最高允许充电端电压，0.1V/bit，偏移 0；例：原始 3201 → 320.1V |
| BYTE2 bit7 ~ BYTE3 bit0 | Iset | 16 | 0.1 | 0 | A | 0 ~ 6553.5 | 最高允许充电电流，0.1A/bit，偏移 0；例：原始 582 → 58.2A |
| BYTE4 bit7 ~ BYTE4 bit0 | ChargeControl | 8 | 1 | 0 | - | 0 ~ 1 | 0=充电机开启充电 1=电池保护,充电机停止输出；充电控制（整字节 BYTE5） |

> BMS->充电机(CCS) 控制报文。优先级 6，PF=0x06，目的地址 0xE5，源 BMS=0xF4。BMS 固定 1s 发送；充电机 5s 收不到则进入通信错误状态并关闭输出。byte6~byte8 保留。

### CCS_STATUS（0x18FF50E5，8 字节，1000 ms，CCS）

| 位置 | 信号 | 长度 | 分辨率 | 偏移 | 单位 | 范围 | 值表 / 说明 |
|---|---|---|---|---|---|---|---|
| BYTE0 bit7 ~ BYTE1 bit0 | Vout | 16 | 0.1 | 0 | V | 0 ~ 6553.5 | 充电机输出电压，0.1V/bit；例：原始 3201 → 320.1V |
| BYTE2 bit7 ~ BYTE3 bit0 | Iout | 16 | 0.1 | 0 | A | -3276.8 ~ 3276.7 | 充电机输出电流，0.1A/bit；最高 bit 为符号位(0 充电/1 放电)，按 16 位补码有符号解析；与现有 BMSdbcByQmy.dbc 的 Chr_CurrentOutput 定义一致 |
| BYTE4 bit0 | ChargerHWFault | 1 | 1 | 0 | - | 0 ~ 1 | 0=正常 1=硬件故障；硬件故障，STATUS bit0 |
| BYTE4 bit1 | ChargerOverTemp | 1 | 1 | 0 | - | 0 ~ 1 | 0=正常 1=充电机温度过高保护；充电机温度，STATUS bit1 |
| BYTE4 bit2 | ChargerInputVoltErr | 1 | 1 | 0 | - | 0 ~ 1 | 0=输入电压正常 1=输入电压错误,充电机停止工作；输入电压，STATUS bit2 |
| BYTE4 bit3 | ChargerStartState | 1 | 1 | 0 | - | 0 ~ 1 | 0=检测到电池电压,进入启动状态 1=处于关闭状态(防电池反接)；启动状态，STATUS bit3 |
| BYTE4 bit4 | ChargerCommTimeout | 1 | 1 | 0 | - | 0 ~ 1 | 0=通信正常 1=通信接收超时；通信状态，STATUS bit4 |

> 充电机广播状态。优先级 6，PF=0xFF，PS=0x50(广播地址)，源 0xE5。STATUS 字节(BYTE5)按位拆为 5 个单 bit 信号，bit5~bit7 未定义。byte6~byte8 保留。

### IVT-S 结果报文

合并的五个 IVT-S 结果报文均为 11 位标准帧、DLC 6、Motorola 大端：

| 报文 | ID | 结果信号 | 单位 | 结果 ID | 建议周期 |
|---|---|---:|---|---:|---:|
| `IVT_Msg_Result_I` | `0x521` | `IVT_Result_I` | mA | 0 | 20 ms |
| `IVT_Msg_Result_U1` | `0x522` | `IVT_Result_U1` | mV | 1 | 60 ms |
| `IVT_Msg_Result_U2` | `0x523` | `IVT_Result_U2` | mV | 2 | 60 ms |
| `IVT_Msg_Result_W` | `0x526` | `IVT_Result_W` | W | 5 | 100 ms |
| `IVT_Msg_Result_As` | `0x527` | `IVT_Result_As` | As | 6 | 100 ms |

统一帧布局：

| 字节 | 内容 |
|---|---|
| BYTE0 | 结果 MuxID，0=电流，1=U1，2=U2，5=功率，6=安秒积分 |
| BYTE1 高半字节 | System Error / Measurement Error / Channel Error / OCS |
| BYTE1 低半字节 | 4 位循环消息计数 |
| BYTE2~BYTE5 | 32 位有符号 Motorola 结果值 |

使用要求：

- IVT-S 默认波特率为 500 kbps，接入本项目的 250 kbps 总线前必须重新配置。
- DBC 使用默认 CAN ID `0x521/0x522/0x523/0x526/0x527`；若传感器修改了 CAN ID，必须同步修改 DBC。
- 功率和安秒积分默认关闭，需要配置为循环发送并保存到传感器非易失存储。
- U1 用于采集继电器内侧电压，U2 用于采集继电器外侧电压；BMS 可在预充继电器闭合后比较两路电压差，辅助判断预充是否完成。
- U2 只在 U1、U2 都通过错误位和消息计数检查后参与预充判断，传感器功率 W 仍按 U1 和电流计算，不因增加 U2 而改变。
- `IVT_Msg_Result_As` 的单位是安秒 `As`，换算为 Ah 时除以 3600。
- 每帧都包含系统、测量、通道和过流状态以及消息计数，BMS_Comm 应检查错误位并用消息计数检测丢帧。
- 配置命令 `0x411` 和响应 `0x511` 暂未合入运行 DBC，避免大量复用配置信号进入 BMS 运行模型；需要使用供应商 `IVT-S_12082020.dbc` 或单独的配置工具完成初始化配置。
- U3 电压 `0x524`、分流器内部温度 `0x525` 和电能 `0x528` 暂未合入，当前 BMS 运行模型不使用。若后续需要传感器自检、热状态监控或 Wh 直接遥测，再补充这些结果帧。

## 关键约定与待确认事项

1. **OffChrRlyStr**：源表 `E23:E24`、`F23:F24`、`G23:G24` 等字段为合并单元格，明确覆盖 bit15~14，因此 DBC 取 **`15|2`**；bit13~8 没有信号名，视为保留。实车抓取 `0x186340F3` 的 byte1 时应重点确认该状态是否位于高 2 位。
2. **告警等级**：系统只有 **三级告警**，DBC 统一 0=无告警、1=1级告警(最轻)、2=2级告警、3=3级告警(最严重)。原表描述里出现的“4 级告警”不采用；2 位等级信号正好覆盖 0~3，`BMS_HCU_INFO.BatAlmLv` 虽为 4 位也只用 0~3；1 位状态型告警只表示有/无告警，不等同告警等级。
3. **电流方向**：科列 `BatCurrent` 按项目经验约定 **充电为正、放电为负**；铁城 `Iout` 的最高 bit 0 为充电、1 为放电，采用 16 位补码有符号解析。该定义与现有 `BMSdbcByQmy.dbc` 中 `Chr_CurrentOutput` 的 `23|16@0- (0.1,0)` 一致，并已经过实车电流显示验证。
4. **ChrReqCurr**：原表 CAN 范围 0x0~0x258、Physical Range 写 0~600。0x258×0.1=60.0 A，故 DBC 物理上限取 60.0 A，Physical Range 的 600 应指原始值。
5. **MaxTemp / MinTemp** 为 **8 位**信号（原始 0x0~0xA0，减偏移 40 后 -40~120℃），非 16 位。
6. **MinTempNo** 原表中文名误写为“最高温度序号”，DBC 注释已按“最低温度序号”说明，信号名保留原英文。
7. **HCU_BMS_CMD** 为原表标注“预留”的报文，`MainRlyCmd` / `ShutDownCmd` 各占一个整字节（取值 0/1）。出发点是这类命令字节按 0x00/0x01 编码；若 HCU 实际只发 bit7，则需要改成 1 位信号。
8. **铁城 Vset/Iset** 原协议只给 0.1V/0.1A 分辨率、未给上限，DBC 按 16 位满量程 0~6553.5。实际使用建议按电池包上限（如 0~600 V / 0~100 A）收紧，以免仿真时给出非法请求值。
9. **单体/温度全局序号**：注释按“帧序号×每帧个数+帧内序号”从 1 开始编号，BMS 实际上报是否从 1 号单体开始，需按实车确认。
10. **PF 用作帧序号**：科列协议用 PF 递增区分多帧（CELLV 的 PF=0x00~0x4F 低于 0xF0），严格 J1939 中该区间应为 PDU1。DBC 按厂商定义原样保留，不影响收发，但用 J1939 分析工具（如 CANoe J1939 或 PGN 解析）时会被识别成 PDU1 报文。
11. **三组设备共用 250 kbps 总线**：本 DBC 合并了 BMS↔VCU、BMS↔充电机和 IVT-S 传感器报文，各报文 ID 需要整体检查冲突。若实车使用多条 CAN 通道，建议在 CANoe/Simulink 中按通道分别引用这些报文。

## 生成与维护

当前公开仓库只保留合并后的 ANSI DBC，原始综合生成脚本未随仓库提供。修改 DBC 后应使用 CANdb++、CANoe 或 DBC 解析器检查语法、报文数量和信号布局，并同步更新本说明。
