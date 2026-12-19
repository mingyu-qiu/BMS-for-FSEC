#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Minimal XCP master test for the FSEC BMS teaching slave."""

import os
import struct
import subprocess
import sys
import traceback


class XcpSimulator(object):
    def __init__(self):
        exe = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "xcp_host_sim.exe")
        self.process = subprocess.Popen(
            [exe],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
        )
        ready = self.process.stdout.readline().strip()
        if ready != "READY":
            raise RuntimeError("simulator startup failed: %s" % ready)

    def _read_frames(self):
        frames = []
        while True:
            line = self.process.stdout.readline()
            if line == "":
                raise RuntimeError("simulator closed unexpectedly")
            line = line.strip()
            if line == "DONE":
                return frames
            if line.startswith("TX "):
                parts = line.split()
                can_id = int(parts[1], 16)
                dlc = int(parts[2])
                data = bytes(bytearray(int(x, 16) for x in parts[3:3 + dlc]))
                frames.append((can_id, data))
            elif line.startswith("ERROR"):
                raise RuntimeError(line)

    def rx(self, can_id, data):
        payload = " ".join("%02X" % b for b in bytearray(data))
        command = "RX %03X %d %s\n" % (can_id, len(data), payload)
        self.process.stdin.write(command)
        self.process.stdin.flush()
        return self._read_frames()

    def tick(self, timestamp_ms):
        self.process.stdin.write("TICK %d\n" % timestamp_ms)
        self.process.stdin.flush()
        return self._read_frames()

    def close(self):
        if self.process.poll() is None:
            try:
                self.process.stdin.write("QUIT\n")
                self.process.stdin.flush()
                self.process.wait(timeout=2)
            except Exception:
                self.process.kill()


def expect_single(frames, can_id=0x601):
    assert len(frames) == 1, "expected 1 frame, got %r" % (frames,)
    frame_id, data = frames[0]
    assert frame_id == can_id, "expected CAN ID 0x%03X, got 0x%03X" % (can_id, frame_id)
    return data


def expect_ok(frames, length_min=1):
    data = expect_single(frames)
    assert data[0] == 0xFF, "expected positive RES, got %02X" % data[0]
    assert len(data) >= length_min
    return data


def main():
    sim = XcpSimulator()
    try:
        # 1. CONNECT
        resp = expect_ok(sim.rx(0x600, [0xFF, 0x00]), 8)
        assert resp[1] == 0x04, "DAQ resource bit missing"
        assert resp[2] == 0x80, "optional command mode bit missing"
        assert resp[3] == 8
        assert struct.unpack("<H", resp[4:6])[0] == 8
        assert resp[6] == 1 and resp[7] == 1
        print("PASS CONNECT")

        # 2. GET_COMM_MODE_INFO
        resp = expect_ok(sim.rx(0x600, [0xFB]), 8)
        assert resp == bytes(bytearray([0xFF, 0, 0, 0, 0, 0, 0, 1]))
        print("PASS GET_COMM_MODE_INFO")

        # 3. GET_ID + UPLOAD identifier bytes
        resp = expect_ok(sim.rx(0x600, [0xFA, 0x00]), 8)
        ident_len = struct.unpack("<I", resp[4:8])[0]
        assert ident_len == len("FSEC_BMS_XCP_V1")
        ident = bytearray()
        remaining = ident_len
        while remaining > 0:
            chunk = min(7, remaining)
            resp = expect_ok(sim.rx(0x600, [0xF5, chunk]), chunk + 1)
            ident.extend(resp[1:1 + chunk])
            remaining -= chunk
        assert ident == bytearray(b"FSEC_BMS_XCP_V1")
        print("PASS GET_ID")

        # 4. One-shot memory read through SHORT_UPLOAD
        payload = [0xF4, 0x04, 0x00, 0x00, 0x00, 0x10, 0x00, 0x20]
        resp = expect_ok(sim.rx(0x600, payload), 5)
        assert struct.unpack("<I", resp[1:5])[0] == 388500
        print("PASS SHORT_UPLOAD PackVoltage_mV")

        # 4b. Calibration write: SET_MTA -> DOWNLOAD -> read back
        expect_ok(sim.rx(0x600, [0xF6, 0x00, 0x00, 0x00, 0x40, 0x10, 0x00, 0x20]))
        expect_ok(sim.rx(0x600, [0xF0, 0x02, 0x30, 0x11]))
        resp = expect_ok(sim.rx(0x600, [0xF4, 0x02, 0x00, 0x00, 0x40, 0x10, 0x00, 0x20]), 3)
        assert struct.unpack("<H", resp[1:3])[0] == 4400
        print("PASS calibration DOWNLOAD")

        # 5. Read DAQ capabilities
        resp = expect_ok(sim.rx(0x600, [0xDA]), 8)
        assert resp[1] == 0x01
        assert struct.unpack("<H", resp[2:4])[0] == 1
        assert struct.unpack("<H", resp[4:6])[0] == 1
        resp = expect_ok(sim.rx(0x600, [0xD9]), 8)
        assert resp[1:5] == bytes(bytearray([1, 7, 1, 7]))
        print("PASS GET_DAQ_PROCESSOR_INFO / GET_DAQ_RESOLUTION_INFO")

        # 6. Allocate one dynamic DAQ list with four ODTs
        expect_ok(sim.rx(0x600, [0xD6]))
        expect_ok(sim.rx(0x600, [0xD5, 0x00, 0x01, 0x00]))
        expect_ok(sim.rx(0x600, [0xD4, 0x00, 0x00, 0x00, 0x04]))
        for odt, count in enumerate([2, 2, 3, 3]):
            expect_ok(sim.rx(0x600, [0xD3, 0x00, 0x00, 0x00, odt, count]))

        entries = [
            [(0x20001000, 4), (0x20001008, 2)],
            [(0x20001004, 4), (0x2000100A, 2)],
            [(0x2000100C, 2), (0x2000100E, 2), (0x20001010, 2)],
            [(0x20001012, 1), (0x20001013, 1), (0x20001014, 4)],
        ]
        for odt, odt_entries in enumerate(entries):
            for entry, (address, size) in enumerate(odt_entries):
                expect_ok(sim.rx(0x600, [0xE2, 0x00, 0x00, 0x00, odt, entry]))
                cmd = [0xE1, 0x00, size, 0x00] + list(bytearray(struct.pack("<I", address)))
                expect_ok(sim.rx(0x600, cmd))

        # 7. Select DAQ, start selected, and observe four DTOs every 100 ms
        expect_ok(sim.rx(0x600, [0xE0, 0x00, 0x00, 0x00, 0x00, 0x00, 0x01, 0x00]))
        expect_ok(sim.rx(0x600, [0xDE, 0x02, 0x00, 0x00]), 8)
        expect_ok(sim.rx(0x600, [0xDD, 0x01]))

        assert sim.tick(0) == []
        frames = sim.tick(100)
        assert len(frames) == 4, "expected four DAQ DTOs, got %d" % len(frames)
        for index, (frame_id, data) in enumerate(frames):
            assert frame_id == 0x601
            assert data[0] == index, "ODT PID mismatch"

        # ODT0: PackVoltage=388600 mV, PackSOC=500 permille
        assert struct.unpack("<I", frames[0][1][1:5])[0] == 388600
        assert struct.unpack("<H", frames[0][1][5:7])[0] == 500
        # ODT1: PackCurrent=1000 mA, CellVoltMax=3700 mV
        assert struct.unpack("<i", frames[1][1][1:5])[0] == 1000
        assert struct.unpack("<H", frames[1][1][5:7])[0] == 3700
        # ODT2: CellVoltMin=3700, Derate=1000, FaultDebounce=0
        assert struct.unpack("<H", frames[2][1][1:3])[0] == 3700
        assert struct.unpack("<H", frames[2][1][3:5])[0] == 1000
        assert struct.unpack("<H", frames[2][1][5:7])[0] == 0
        # ODT3: BmsState=3, FaultLevel=0, Heartbeat=3 (initial 1 + TICK 0 + TICK 100)
        assert frames[3][1][1] == 3
        assert frames[3][1][2] == 0
        assert struct.unpack("<I", frames[3][1][3:7])[0] == 3
        print("PASS DAQ periodic DTO")

        # 8. Stop DAQ and verify no further frames
        expect_ok(sim.rx(0x600, [0xDD, 0x00]))
        assert sim.tick(200) == []
        resp = expect_ok(sim.rx(0x600, [0xFD]), 6)
        assert resp[1] == 0
        print("PASS START_STOP_SYNCH / GET_STATUS")

        # 9. DISCONNECT
        expect_ok(sim.rx(0x600, [0xFE]))
        resp = expect_single(sim.rx(0x600, [0xFD]))
        assert resp[0] == 0xFE and resp[1] == 0x24
        print("PASS DISCONNECT")

        print("ALL_XCP_TESTS_PASSED")
    finally:
        sim.close()


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        sys.stderr.write("TEST FAILED: %s\n" % exc)
        traceback.print_exc()
        sys.exit(1)
