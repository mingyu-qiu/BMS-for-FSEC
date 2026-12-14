import unittest
from pathlib import Path

from bms_can.dbc import Database


DBC_PATH = (
    Path(__file__).resolve().parents[3]
    / "01_Reference"
    / "CommunicationProtocols"
    / "FSEC_BMS_CAN_ANSI.dbc"
)


class DbcCodecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = Database.load(DBC_PATH)

    def test_expected_message_inventory(self):
        self.assertEqual(len(self.db.messages), 143)
        self.assertEqual(
            sum(len(message.signals) for message in self.db.messages.values()), 816
        )
        self.assertEqual(len(self.db.messages[0x186040F3].signals), 7)
        self.assertEqual(len(self.db.messages[0x180050F3].signals), 4)
        self.assertEqual(self.db.messages[0x180050F3].name, "BMS_HCU_CELLV_01")

    def test_motorola_cell_voltage(self):
        message = self.db.messages[0x180050F3]
        values = message.decode(bytes([0x12, 0x34, 0x56, 0x78, 0, 0, 0, 0]))
        self.assertEqual(values["CellVolt01_1"], 0x1234)
        self.assertEqual(values["CellVolt01_2"], 0x5678)

    def test_temperature_offset(self):
        message = self.db.messages[0x185050F3]
        values = message.decode(bytes([65, 0, 0, 0, 0, 0, 0, 0]))
        self.assertEqual(values["CellTemp01_1"], 25)

    def test_bms_status_round_trip(self):
        message = self.db.messages[0x186040F3]
        source = {
            "BatVoltage": 221.7,
            "BatCurrent": -12.3,
            "BatSoc": 83,
            "BatSoh": 97,
            "BatState": 5,
            "BatAlmLv": 0,
            "BatLife": 123,
        }
        decoded = message.decode(message.encode(source))
        for name, value in source.items():
            self.assertAlmostEqual(decoded[name], value)

    def test_signed_charger_current_round_trip(self):
        message = self.db.messages[0x18FF50E5]
        decoded = message.decode(message.encode({"Iout": -58.2}))
        self.assertAlmostEqual(decoded["Iout"], -58.2)

    def test_ivt_results_are_integrated(self):
        current = self.db.messages[0x521]
        voltage_u1 = self.db.messages[0x522]
        voltage_u2 = self.db.messages[0x523]
        power = self.db.messages[0x526]
        charge = self.db.messages[0x527]
        self.assertEqual(current.decode(bytes([0x00, 0x05, 0, 0, 0x13, 0x88]))["IVT_Result_I"], 5000)
        self.assertEqual(voltage_u1.decode(bytes([0x01, 0x05, 0, 0, 0x88, 0xB8]))["IVT_Result_U1"], 35000)
        self.assertEqual(voltage_u2.decode(bytes([0x02, 0x05, 0, 0, 0x7A, 0x12]))["IVT_Result_U2"], 31250)
        self.assertIn("IVT_Result_W", power.signals)
        self.assertIn("IVT_Result_As", charge.signals)

    def test_all_signal_samples_round_trip(self):
        samples = {"CellVolt": 3700, "CellTemp": 25, "Current": 12.5}
        for message in self.db.messages.values():
            values = {}
            for name, signal in message.signals.items():
                key = next((key for key in samples if key in name), "CellVolt")
                values[name] = min(max(samples[key], signal.min_value), signal.max_value)
            decoded = message.decode(message.encode(values))
            self.assertEqual(set(decoded), set(message.signals))

    def test_all_can_ids_are_valid(self):
        self.assertTrue(all(message.valid_can_id for message in self.db.messages.values()))


if __name__ == "__main__":
    unittest.main()
