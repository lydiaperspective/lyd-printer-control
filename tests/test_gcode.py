import unittest
from printer_control.gcode import inspect_gcode
from printer_control.profiles import R1_PLUS

class GcodeTests(unittest.TestCase):
    def test_in_bounds(self):
        r = inspect_gcode("G28\nG21\nG90\nG1 X100 Y100 Z10 F1200\n", R1_PLUS)
        self.assertTrue(r["ok"], r["issues"])

    def test_out_of_bounds(self):
        r = inspect_gcode("G28\nG21\nG90\nG1 X300 Y10 Z1\n", R1_PLUS)
        self.assertFalse(r["ok"])
        self.assertTrue(any(i["code"] == "out_of_bounds" for i in r["issues"]))

    def test_relative_moves(self):
        r = inspect_gcode("G28\nG21\nG90\nG1 X200 Y25 Z10\nG91\nG1 X10\n", R1_PLUS)
        self.assertFalse(r["ok"])

    def test_inches(self):
        r = inspect_gcode("G28\nG20\nG90\nG1 X1 Y1 Z1\n", R1_PLUS)
        self.assertTrue(r["ok"], r["issues"])

    def test_arc_rejected(self):
        r = inspect_gcode("G21\nG2 X10 Y10 I5 J0\n", R1_PLUS)
        self.assertFalse(r["ok"])

    def test_g92_xyz_rejected(self):
        r = inspect_gcode("G28\nG92 X0 Y0\nG1 X20 Y20\n", R1_PLUS)
        self.assertFalse(r["ok"])
        self.assertTrue(any(i["code"] == "coordinate_reset" for i in r["issues"]))

    def test_homing_sets_known_position(self):
        r = inspect_gcode("G28\nG91\nG1 X20 Y25 Z10\n", R1_PLUS)
        self.assertTrue(r["ok"], r["issues"])

    def test_selective_homing_does_not_mark_other_axes_homed(self):
        r = inspect_gcode("G28 X\nG1 X20 Y25\n", R1_PLUS)
        self.assertFalse(r["ok"])
        self.assertTrue(any(i["code"] == "not_homed" for i in r["issues"]))

    def test_tool_zero_is_recognized(self):
        r = inspect_gcode("G28\nT0\nG1 X20 Y25 Z1\n", R1_PLUS)
        self.assertTrue(r["ok"], r["issues"])

    def test_hotend_limit(self):
        r = inspect_gcode("M104 S300\n", R1_PLUS)
        self.assertFalse(r["ok"])

    def test_hotend_r_limit(self):
        r = inspect_gcode("M109 R300\n", R1_PLUS)
        self.assertFalse(r["ok"])

    def test_motion_requires_homing(self):
        r = inspect_gcode("G1 X20 Y25 Z1\n", R1_PLUS)
        self.assertFalse(r["ok"])
        self.assertTrue(any(i["code"] == "not_homed" for i in r["issues"]))

if __name__ == "__main__":
    unittest.main()
