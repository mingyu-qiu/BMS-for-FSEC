from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Optional


CAN_EXTENDED_MAX = 0x1FFFFFFF


def _motorola_bit_positions(start_bit: int, length: int) -> Iterable[int]:
    position = start_bit
    for _ in range(length):
        yield position
        position = position + 15 if position % 8 == 0 else position - 1


@dataclass
class Signal:
    name: str
    start_bit: int
    bit_length: int
    little_endian: bool
    signed: bool
    scale: float
    offset: float
    min_value: float
    max_value: float
    unit: str

    def decode(self, data: bytes) -> float:
        data = _fit_data(data, max(8, (self.start_bit + self.bit_length + 7) // 8))
        if self.little_endian:
            positions = range(self.start_bit, self.start_bit + self.bit_length)
            bits = [(data[position // 8] >> (position % 8)) & 1 for position in positions]
            raw = sum(bit << index for index, bit in enumerate(bits))
        else:
            raw = 0
            for position in _motorola_bit_positions(self.start_bit, self.bit_length):
                raw = (raw << 1) | ((data[position // 8] >> (position % 8)) & 1)

        if self.signed and raw & (1 << (self.bit_length - 1)):
            raw -= 1 << self.bit_length
        return raw * self.scale + self.offset

    def encode(self, value: float, data: bytearray) -> None:
        raw = int(round((float(value) - self.offset) / self.scale))
        minimum = -(1 << (self.bit_length - 1)) if self.signed else 0
        maximum = (1 << (self.bit_length - 1)) - 1 if self.signed else (1 << self.bit_length) - 1
        if not minimum <= raw <= maximum:
            raise ValueError(
                f"{self.name}: raw value {raw} exceeds {self.bit_length}-bit range"
            )
        if raw < 0:
            raw += 1 << self.bit_length

        if self.little_endian:
            positions = range(self.start_bit, self.start_bit + self.bit_length)
            for index, position in enumerate(positions):
                byte_index, bit_index = divmod(position, 8)
                mask = 1 << bit_index
                if (raw >> index) & 1:
                    data[byte_index] |= mask
                else:
                    data[byte_index] &= ~mask
        else:
            positions = list(_motorola_bit_positions(self.start_bit, self.bit_length))
            for index, position in enumerate(positions):
                byte_index, bit_index = divmod(position, 8)
                mask = 1 << bit_index
                if (raw >> (self.bit_length - 1 - index)) & 1:
                    data[byte_index] |= mask
                else:
                    data[byte_index] &= ~mask

    @property
    def display_range(self) -> str:
        if self.min_value == 0 and self.max_value == 0:
            return "DBC 未限制"
        return f"{self.min_value:g} ~ {self.max_value:g} {self.unit}".strip()


@dataclass
class Message:
    frame_id: int
    name: str
    length: int
    signals: Dict[str, Signal] = field(default_factory=dict)

    @property
    def extended(self) -> bool:
        return self.frame_id > 0x7FF

    @property
    def valid_can_id(self) -> bool:
        return 0 < self.frame_id <= CAN_EXTENDED_MAX

    @property
    def id_text(self) -> str:
        width = 8 if self.extended else 3
        return f"0x{self.frame_id:0{width}X}"

    def decode(self, data: bytes) -> Dict[str, float]:
        data = _fit_data(data, self.length)
        return {name: signal.decode(data) for name, signal in self.signals.items()}

    def encode(self, values: Dict[str, float]) -> bytes:
        data = bytearray(self.length)
        for name, signal in self.signals.items():
            signal.encode(values.get(name, 0.0), data)
        return bytes(data)


@dataclass
class Database:
    messages: Dict[int, Message]
    path: Path

    @classmethod
    def load(cls, path: Path) -> "Database":
        text = path.read_bytes().decode("gb18030", errors="replace")
        messages: Dict[int, Message] = {}
        current: Optional[Message] = None
        message_pattern = re.compile(
            r"^\s*BO_\s+(\d+)\s+([A-Za-z_]\w*)\s*:\s*(\d+)\s+"
        )
        signal_pattern = re.compile(
            r"^\s*SG_\s+([A-Za-z_]\w*)\s*:\s*(\d+)\|(\d+)@([01])([+-])"
            r"\s*\(\s*([^,]+)\s*,\s*([^)]+)\)\s*"
            r"\[\s*([^|]+)\s*\|\s*([^\]]+)\]\s*\"([^\"]*)\""
        )

        for line in text.splitlines():
            message_match = message_pattern.match(line)
            if message_match:
                frame_id = int(message_match.group(1))
                current = Message(
                    frame_id=frame_id,
                    name=message_match.group(2),
                    length=int(message_match.group(3)),
                )
                messages[frame_id] = current
                continue

            if current is None:
                continue
            signal_match = signal_pattern.match(line)
            if not signal_match:
                continue
            name = signal_match.group(1)
            current.signals[name] = Signal(
                name=name,
                start_bit=int(signal_match.group(2)),
                bit_length=int(signal_match.group(3)),
                little_endian=signal_match.group(4) == "1",
                signed=signal_match.group(5) == "-",
                scale=float(signal_match.group(6)),
                offset=float(signal_match.group(7)),
                min_value=float(signal_match.group(8)),
                max_value=float(signal_match.group(9)),
                unit=signal_match.group(10),
            )

        if not messages:
            raise ValueError(f"No CAN messages found in {path}")
        return cls(messages=messages, path=path)

    def message_by_id(self, frame_id: int) -> Optional[Message]:
        return self.messages.get(frame_id)


def _fit_data(data: bytes, length: int) -> bytes:
    data = bytes(data)
    return (data + bytes(length))[:length]

