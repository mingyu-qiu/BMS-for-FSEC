from __future__ import annotations

import ctypes
import math
import os
import queue
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from PyQt5.QtCore import QThread, pyqtSignal

from .dbc import Database, Message


CAN_EXTEND_FLAG = 0x80000000
CAN_ID_MASK = 0x1FFFFFFF
CELL_VOLT_FIRST_ID = 0x180050F3
CELL_TEMP_FIRST_ID = 0x185050F3
CAN_FRAME_STEP = 0x00010000
CELL_VOLT_FRAME_COUNT = 30
CELL_TEMP_FRAME_COUNT = 5

ZLG_DEVICE_TYPES = {
    "USBCAN-I": 3,
    "USBCAN-II": 4,
    "USBCAN-E-U": 20,
    "USBCAN-2E-U": 21,
    "USBCAN-4E-U": 31,
    "USBCAN-8E-U": 34,
    "CANalyst-II+": 10021,
}

ZLG_TIMINGS = {
    1000_000: (0x00, 0x14),
    500_000: (0x00, 0x1C),
    250_000: (0x01, 0x1C),
    125_000: (0x03, 0x1C),
    100_000: (0x04, 0x1C),
    50_000: (0x09, 0x1C),
}


@dataclass
class CanFrame:
    timestamp: float
    frame_id: int
    data: bytes
    extended: bool
    direction: str
    channel: int = 0


class CanBackendError(RuntimeError):
    pass


class _ZcanCanInit(ctypes.Structure):
    _fields_ = [
        ("acc_code", ctypes.c_uint),
        ("acc_mask", ctypes.c_uint),
        ("reserved", ctypes.c_uint),
        ("filter", ctypes.c_ubyte),
        ("timing0", ctypes.c_ubyte),
        ("timing1", ctypes.c_ubyte),
        ("mode", ctypes.c_ubyte),
    ]


class _ZcanCanObj(ctypes.Structure):
    _fields_ = [
        ("can_id", ctypes.c_uint),
        ("timestamp", ctypes.c_uint),
        ("time_flag", ctypes.c_ubyte),
        ("send_type", ctypes.c_ubyte),
        ("remote_flag", ctypes.c_ubyte),
        ("tx_mode", ctypes.c_ubyte),
        ("data_len", ctypes.c_ubyte),
        ("data", ctypes.c_ubyte * 8),
        ("reserved", ctypes.c_uint),
    ]


def _find_zlg_dll() -> Path:
    candidates = []
    configured = os.environ.get("BMS_ZLGCAN_DLL")
    if configured:
        candidates.append(Path(configured))
    candidates.extend(
        [
            Path(__file__).resolve().parents[1] / "vendor" / "zlgcan.dll",
            Path(r"D:\ZCANPRO\zlgcan.dll"),
            Path(r"C:\Program Files\ZLG\zlgcan.dll"),
            Path(r"C:\Program Files (x86)\ZLG\zlgcan.dll"),
        ]
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise CanBackendError(
        "未找到 zlgcan.dll。请安装 ZCANPRO，或通过 BMS_ZLGCAN_DLL 指定 DLL 路径。"
    )


class ZlgCanBackend:
    def __init__(self, model: str, channel: int, bitrate: int):
        if model not in ZLG_DEVICE_TYPES:
            raise CanBackendError(f"不支持的 ZLG 设备型号：{model}")
        if bitrate not in ZLG_TIMINGS:
            raise CanBackendError(f"不支持的经典 CAN 波特率：{bitrate}")

        self.model = model
        self.channel = channel
        self.bitrate = bitrate
        self.handle: Optional[int] = None
        self.dll_path = _find_zlg_dll()

        dll_dir = str(self.dll_path.parent)
        if hasattr(os, "add_dll_directory"):
            os.add_dll_directory(dll_dir)
            kernel_dir = self.dll_path.parent / "kerneldlls"
            if kernel_dir.is_dir():
                os.add_dll_directory(str(kernel_dir))
        try:
            self.lib = ctypes.WinDLL(str(self.dll_path))
        except OSError as exc:
            if getattr(exc, "winerror", None) == 193:
                raise CanBackendError(
                    "zlgcan.dll 与当前 Python 位数不匹配。请运行 run_bms_can.bat，"
                    "它会优先使用 ZCANPRO 自带 Python 和项目内的 32 位 PyQt5。"
                ) from exc
            raise CanBackendError(f"加载 {self.dll_path} 失败：{exc}") from exc
        self._bind_functions()

    def _bind_functions(self) -> None:
        self.lib.ZCAN_OpenDevice.argtypes = [
            ctypes.c_uint,
            ctypes.c_uint,
            ctypes.c_uint,
        ]
        self.lib.ZCAN_OpenDevice.restype = ctypes.c_void_p
        self.lib.ZCAN_CloseDevice.argtypes = [ctypes.c_void_p]
        self.lib.ZCAN_CloseDevice.restype = ctypes.c_uint
        self.lib.ZCAN_InitCAN.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.POINTER(_ZcanCanInit),
        ]
        self.lib.ZCAN_InitCAN.restype = ctypes.c_uint
        self.lib.ZCAN_StartCAN.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        self.lib.ZCAN_StartCAN.restype = ctypes.c_uint
        self.lib.ZCAN_GetReceiveNum.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        self.lib.ZCAN_GetReceiveNum.restype = ctypes.c_uint
        self.lib.ZCAN_Receive.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.POINTER(_ZcanCanObj),
            ctypes.c_uint,
            ctypes.c_int,
        ]
        self.lib.ZCAN_Receive.restype = ctypes.c_uint
        self.lib.ZCAN_Transmit.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.POINTER(_ZcanCanObj),
            ctypes.c_uint,
        ]
        self.lib.ZCAN_Transmit.restype = ctypes.c_uint

    def open(self) -> None:
        device_type = ZLG_DEVICE_TYPES[self.model]
        handle = self.lib.ZCAN_OpenDevice(device_type, 0, 0)
        if not handle:
            raise CanBackendError(
                f"未找到 {self.model}（设备索引 0），请检查 USB 连接和驱动。"
            )
        self.handle = handle
        timing0, timing1 = ZLG_TIMINGS[self.bitrate]
        config = _ZcanCanInit(
            acc_code=0,
            acc_mask=0xFFFFFFFF,
            reserved=0,
            filter=0,
            timing0=timing0,
            timing1=timing1,
            mode=0,
        )
        channel_handle = self.lib.ZCAN_InitCAN(
            self.handle, self.channel, ctypes.byref(config)
        )
        if not channel_handle:
            self.close()
            raise CanBackendError(f"初始化 CAN{self.channel} 失败。")
        if not self.lib.ZCAN_StartCAN(self.handle, self.channel):
            self.close()
            raise CanBackendError(f"启动 CAN{self.channel} 失败。")

    def close(self) -> None:
        if self.handle:
            self.lib.ZCAN_CloseDevice(self.handle)
            self.handle = None

    def receive(self) -> List[CanFrame]:
        if not self.handle:
            return []
        count = min(int(self.lib.ZCAN_GetReceiveNum(self.handle, self.channel)), 100)
        if count <= 0:
            return []
        objects = (_ZcanCanObj * count)()
        received = int(
            self.lib.ZCAN_Receive(
                self.handle, self.channel, objects, count, 10
            )
        )
        frames = []
        for index in range(min(received, count)):
            item = objects[index]
            if item.remote_flag:
                continue
            length = min(int(item.data_len), 8)
            can_id = int(item.can_id)
            frames.append(
                CanFrame(
                    timestamp=time.time(),
                    frame_id=can_id & CAN_ID_MASK,
                    data=bytes(item.data[:length]),
                    extended=bool(can_id & CAN_EXTEND_FLAG),
                    direction="RX",
                    channel=self.channel,
                )
            )
        return frames

    def transmit(self, frame: CanFrame) -> bool:
        if not self.handle:
            return False
        item = _ZcanCanObj()
        item.can_id = frame.frame_id | (CAN_EXTEND_FLAG if frame.extended else 0)
        item.send_type = 0
        item.remote_flag = 0
        item.tx_mode = 0
        item.data_len = min(len(frame.data), 8)
        for index, value in enumerate(frame.data[:8]):
            item.data[index] = value
        sent = int(self.lib.ZCAN_Transmit(self.handle, self.channel, ctypes.byref(item), 1))
        return sent == 1


class CanWorker(QThread):
    frame_received = pyqtSignal(object)
    connection_changed = pyqtSignal(bool, str)
    error_occurred = pyqtSignal(str)

    def __init__(
        self,
        db: Database,
        simulation: bool,
        model: str,
        channel: int,
        bitrate: int,
    ):
        super().__init__()
        self.db = db
        self.simulation = simulation
        self.model = model
        self.channel = channel
        self.bitrate = bitrate
        self._running = True
        self._tx_queue: queue.Queue[CanFrame] = queue.Queue()

    def stop(self) -> None:
        self._running = False

    def queue_transmit(self, frame: CanFrame) -> None:
        self._tx_queue.put(frame)

    def run(self) -> None:
        if self.simulation:
            self.connection_changed.emit(True, "模拟数据运行中")
            self._run_simulation()
            self.connection_changed.emit(False, "模拟已停止")
            return

        backend: Optional[ZlgCanBackend] = None
        try:
            backend = ZlgCanBackend(self.model, self.channel, self.bitrate)
            backend.open()
            self.connection_changed.emit(
                True, f"{self.model} CAN{self.channel} {self.bitrate // 1000} kbit/s"
            )
            self._run_hardware(backend)
        except Exception as exc:
            self.error_occurred.emit(str(exc))
        finally:
            if backend is not None:
                backend.close()
            self.connection_changed.emit(False, "未连接")

    def _run_hardware(self, backend: ZlgCanBackend) -> None:
        while self._running:
            for frame in backend.receive():
                self.frame_received.emit(frame)
            self._flush_transmit(backend)
            time.sleep(0.005)

    def _run_simulation(self) -> None:
        start = time.monotonic()
        last_cells = -1.0
        last_temps = -1.0
        last_summary = -1.0
        last_status = -1.0
        while self._running:
            now = time.monotonic() - start
            if now - last_cells >= 0.20:
                last_cells = now
                self._emit_simulated_cells(now)
            if now - last_temps >= 1.0:
                last_temps = now
                self._emit_simulated_temperatures(now)
            if now - last_summary >= 0.10:
                last_summary = now
                self._emit_simulated_measurements(now)
            if now - last_status >= 0.50:
                last_status = now
                self._emit_simulated_status(now)
            self._flush_simulation_tx()
            time.sleep(0.02)

    def _emit_simulated_cells(self, now: float) -> None:
        for frame_index in range(CELL_VOLT_FRAME_COUNT):
            message_id = CELL_VOLT_FIRST_ID + frame_index * CAN_FRAME_STEP
            message = self.db.messages[message_id]
            values = {}
            for order, name in enumerate(message.signals):
                cell_index = frame_index * 4 + order
                pack_index = cell_index // 12
                value = (
                    3650
                    + pack_index * 1.2
                    + (cell_index % 12) * 0.8
                    + 7.0 * math.sin(now * 0.8 + cell_index * 0.37)
                )
                values[name] = value
            self._emit_message(message, values, now)

    def _emit_simulated_temperatures(self, now: float) -> None:
        for frame_index in range(CELL_TEMP_FRAME_COUNT):
            message_id = CELL_TEMP_FIRST_ID + frame_index * CAN_FRAME_STEP
            message = self.db.messages[message_id]
            values = {}
            for order, name in enumerate(message.signals):
                value = (
                    20
                    + frame_index * 1.2
                    + order * 0.45
                    + 1.8 * math.sin(now * 0.16 + order * 0.5)
                )
                values[name] = value
            self._emit_message(message, values, now)

    def _emit_simulated_measurements(self, now: float) -> None:
        current = 24.0 * math.sin(now * 0.22)
        soc = max(0, min(100, int(78 - now / 60)))
        self._emit_message(
            self.db.messages[0x186040F3],
            {
                "BatVoltage": 221.5 + 0.4 * math.sin(now * 0.7),
                "BatCurrent": current,
                "BatSoc": soc,
                "BatSoh": 100,
                "BatState": 5,
                "BatAlmLv": 0,
                "BatLife": int(now * 10) & 0xFF,
            },
            now,
        )

    def _emit_simulated_status(self, now: float) -> None:
        values = {
            "PosRlyStr": 1,
            "NegRlyStr": 1,
            "PreRlyStr": 0,
        }
        self._emit_message(self.db.messages[0x186340F3], values, now)
        self._emit_message(
            self.db.messages[0x186240F3],
            {
                "MaxTemp": 28,
                "MinTemp": 21,
                "MaxTempNo": 1,
                "MinTempNo": 40,
                "CoolingCtl": int((int(now) // 5) % 2),
                "HeatingCtl": 0,
            },
            now,
        )
        self._emit_message(
            self.db.messages[0x186540F3],
            {
                "ALM_CELL_OV": 0,
                "ALM_CELL_UV": 0,
                "ALM_CELL_OT": 0,
                "ALM_CELL_UT": 0,
                "ALM_PRECHRG_FAIL": 0,
                "ALM_VCU_OFFLINE": 0,
            },
            now,
        )
        self._emit_message(
            self.db.messages[0x1801F340],
            {"MainRlyCmd": 1, "ShutDownCmd": 0},
            now,
        )

    def _emit_message(
        self, message: Message, values: Dict[str, float], timestamp: float
    ) -> None:
        self.frame_received.emit(
            CanFrame(
                timestamp=time.time(),
                frame_id=message.frame_id,
                data=message.encode(values),
                extended=message.extended,
                direction="RX",
                channel=self.channel,
            )
        )

    def _flush_transmit(self, backend: ZlgCanBackend) -> None:
        while True:
            try:
                frame = self._tx_queue.get_nowait()
            except queue.Empty:
                break
            if backend.transmit(frame):
                self.frame_received.emit(frame)
            else:
                self.error_occurred.emit(
                    f"发送失败：CAN ID {frame.frame_id:X}"
                )

    def _flush_simulation_tx(self) -> None:
        while True:
            try:
                frame = self._tx_queue.get_nowait()
            except queue.Empty:
                break
            self.frame_received.emit(frame)


def make_frame(
    message: Message, values: Dict[str, float], channel: int = 0
) -> CanFrame:
    if not message.valid_can_id:
        raise ValueError(
            f"{message.name} 的 ID 0x{message.frame_id:X} 超过 CAN 29 位上限"
        )
    data = message.encode(values)
    return CanFrame(
        timestamp=time.time(),
        frame_id=message.frame_id,
        data=data,
        extended=message.extended,
        direction="TX",
        channel=channel,
    )


def parse_raw_frame(text: str, channel: int = 0) -> CanFrame:
    parts = text.replace(",", " ").split()
    if not parts:
        raise ValueError("报文数据为空")
    try:
        values = [int(part, 16) for part in parts]
    except ValueError as exc:
        raise ValueError("数据应为空格分隔的十六进制字节") from exc
    if any(value < 0 or value > 0xFF for value in values):
        raise ValueError("每个字节必须在 00~FF 之间")
    if len(values) > 8:
        raise ValueError("经典 CAN 数据最多 8 字节")
    return CanFrame(
        timestamp=time.time(),
        frame_id=0,
        data=bytes(values),
        extended=False,
        direction="TX",
        channel=channel,
    )
