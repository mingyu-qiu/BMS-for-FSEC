# Firmware

存放 STM32H7 BMS 嵌入式固件、Bootloader、板级驱动和生成代码。

```text
03_Firmware/
├─ App/
│  ├─ Tasks/              BMS 业务任务和任务级流程
│  ├─ Simulink/
│  │  ├─ Data/            BMS_DataDictionary.sldd
│  │  ├─ TestHarness/     通信模型和核心模型测试
│  │  └─ Scripts/         模型检查和路径维护脚本
│  ├─ generated/          Simulink 生成的 BMS_Comm、BMS_Core
│  └─ integration/        生成代码调用和集成胶水代码
├─ Core/                  MCU 初始化与启动
│  ├─ clock/              时钟和电源配置
│  ├─ peripherals/        FDCAN、ADC、SPI 等片上外设初始化
│  ├─ interrupts/         中断入口和中断分发
│  ├─ startup/            启动文件
│  └─ linker/             链接脚本和 Flash 分区
├─ Drivers/
│  ├─ STM32H7_HAL/        STM32 HAL
│  └─ CMSIS/              CMSIS 和内核接口
├─ Middlewares/
│  ├─ FreeRTOS/           RTOS 层
│  └─ Common/             数学、滤波、CRC 等通用库
├─ System/                全局宏、系统配置和版本定义
├─ BSW/                   基础软件
│  ├─ can/                CAN 帧队列和基础通信服务
│  ├─ nvm/                参数、故障和版本存储
│  ├─ scheduler/          任务调度
│  └─ diagnostics/        UDS、XCP、Bootloader 接口
├─ BSP/                   当前 BMS 板卡相关驱动
│  ├─ board/              板级初始化
│  ├─ gpio/               继电器、风扇和数字输入输出
│  ├─ adc/                模拟量采集
│  ├─ spi/                SPI 外设
│  ├─ can/                FDCAN 驱动
│  └─ watchdog/           看门狗
├─ Bootloader/            独立 Bootloader 工程
├─ tests/                 驱动、通信和 HIL 测试
└─ releases/              正式 .hex、.bin 和发布说明
```

放置原则：

- 参考立芯嵌入式文章的分层：`BSP`、`Core`、`Drivers`、`Middlewares`、`OS`、`SYSTEM`、业务层。
- `Core` 负责 MCU 内部外设初始化和启动，包含 `main.c`。
- `Drivers` 存放 STM32 HAL、CMSIS 等厂商 SDK。
- `Middlewares/FreeRTOS` 对应该架构中的 OS 层；通用库放在 `Middlewares/Common`。
- `System` 存放影响全局的宏、版本和系统配置头文件。
- 与当前 PCB、引脚和板载器件相关的代码放在 `BSP`。
- CAN 队列、NVM、调度和诊断等基础服务放在 `BSW`。
- Simulink 模型、数据字典、测试模型和模型脚本放在 `App/Simulink`。
- Simulink 生成代码放在 `App/generated`，不手工修改。
- 将生成代码与 BSP/BSW 连接起来的代码放在 `App/integration`。
- BMS 业务任务放在 `App/Tasks`。
- Bootloader 与应用程序分开维护。
- `.hex`、`.bin` 必须带硬件版本和固件版本，并与 Git 标签对应。

分层调用规则：

- App 只能调用 BSW、BSP 暴露的接口，不能直接访问寄存器。
- BSP 不包含 SOC、保护、继电器策略等业务逻辑。
- Core 只完成启动、时钟和片上外设初始化。
- Drivers 为厂商 SDK，不做项目业务适配。
- 禁止跨层直接调用，中断与任务之间通过队列、最新值缓存或明确接口传递数据。

发布文件必须与源码提交或 Git 标签对应，并在文件名中注明硬件版本和固件版本。
