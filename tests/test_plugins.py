import unittest
from unittest.mock import patch
from algorithms.api import Estimate
from studio.plugins import adapt, register


class PluginTests(unittest.TestCase):
    def test_adapter(self):
        def probe(m):
            self.assertNotIn("dphi_rad", m)
            self.assertEqual(list(m["rssi_dbm"]), [-88])
            return Estimate("candidate", 68., 21.)
        row = ("sample", 0, 68., 21., 150., -88., 1.)
        self.assertEqual(adapt(probe)([row]), ("candidate", (0., 0.), None))

    def test_lazy_selection(self):
        with patch("studio.plugins.studio_names", return_value=["demo"]):
            methods = {}
            register(methods)
        with patch("studio.plugins.api.load", return_value=lambda m: Estimate("warmup")):
            self.assertEqual(methods["demo"]([]), ("warmup", None, None))
