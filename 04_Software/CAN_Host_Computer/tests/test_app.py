import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from bms_can.app import DEFAULT_DBC, BmsCanWindow
from bms_can.can_io import make_frame
from bms_can.dbc import Database


class AppSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.window = BmsCanWindow(Database.load(DEFAULT_DBC))

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.app.processEvents()

    def test_main_sections_are_created(self):
        self.assertEqual(len(self.window.voltage_cells), 120)
        self.assertEqual(len(self.window.temperature_cells), 40)
        self.assertGreaterEqual(self.window.send_message_combo.count(), 143)
        self.assertIsNone(self.window.negative_lamp.closed)
        self.assertIsNone(self.window.positive_lamp.closed)
        self.assertIsNone(self.window.precharge_lamp.closed)
        self.assertIsNone(self.window.fan_lamp.closed)

    def test_contactor_lamp_state(self):
        for lamp in (
            self.window.negative_lamp,
            self.window.positive_lamp,
            self.window.precharge_lamp,
            self.window.fan_lamp,
        ):
            self.addCleanup(lamp.set_closed, None)
        self.window.positive_lamp.set_closed(1)
        self.window.fan_lamp.set_closed(0)
        self.assertTrue(self.window.positive_lamp.closed)
        self.assertFalse(self.window.fan_lamp.closed)

    def test_soc_progress_matches_signal(self):
        self.window.last_signal["BatSoc"] = 64
        self.window._refresh_overview()
        self.assertEqual(self.window.soc_progress.value(), 64)
        self.assertEqual(self.window.soc_value.text(), "64%")

    def test_bms_status_defaults(self):
        self.window.send_message_combo.setCurrentIndex(
            self.window.send_message_combo.findData(0x1801F340)
        )
        values = self.window._values_from_send_table()
        self.assertEqual(values["MainRlyCmd"], 1.0)
        self.assertEqual(values["ShutDownCmd"], 0.0)

    def test_ccs_command_can_be_encoded(self):
        message = self.window.db.messages[0x1806E5F4]
        frame = make_frame(message, {})
        self.assertEqual(len(frame.data), 8)

    def test_cell_values_follow_signal_number_not_dbc_line_order(self):
        message = self.window.db.messages[0x180050F3]
        values = {
            "CellVolt01_1": 3501,
            "CellVolt01_2": 3502,
            "CellVolt01_3": 3503,
            "CellVolt01_4": 3504,
        }
        self.window._update_signal_state(message, message.decode(message.encode(values)))
        self.assertEqual(self.window.cell_values[:4], [3501, 3502, 3503, 3504])


if __name__ == "__main__":
    unittest.main()
