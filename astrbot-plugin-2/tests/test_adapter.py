import tempfile
import unittest

from main import GroupPulsePlugin


class AdapterTests(unittest.TestCase):
    def test_rate_limit_config_is_applied(self):
        with tempfile.TemporaryDirectory() as directory:
            plugin = GroupPulsePlugin(directory, rate_limit=1)
            try:
                first = plugin.handle_message("g1", "u1", "/poll help")
                second = plugin.handle_message("g1", "u1", "/poll help")
                self.assertIn("Poll commands", first)
                self.assertIn("rate limit", second)
            finally:
                plugin.close()

    def test_invalid_rate_limit_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                GroupPulsePlugin(directory, rate_limit=0)
