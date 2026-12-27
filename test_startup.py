import unittest
from unittest.mock import Mock, patch

import startup


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.worker = Mock()
        self.worker.poll.return_value = None
        self.watcher = startup.Watcher()

    def test_closed_app_does_not_check_or_start_usb_worker(self):
        with patch.object(startup, "find_call_interfaces") as find, \
             patch.object(startup, "launch_worker") as launch:
            self.watcher.tick(False, 1)
        find.assert_not_called()
        launch.assert_not_called()

    def test_app_reopen_starts_one_worker_and_close_stops_it(self):
        with patch.object(startup, "find_call_interfaces", return_value=["calisto"]), \
             patch.object(startup, "launch_worker", return_value=self.worker) as launch, \
             patch.object(startup, "manual_worker_running", return_value=False):
            self.watcher.tick(True, 1)
            self.watcher.tick(True, 2)
            launch.assert_called_once()
            self.watcher.tick(False, 3)
            self.worker.terminate.assert_called_once()
            self.watcher.tick(True, 4)
            self.assertEqual(launch.call_count, 2)

    def test_usb_reconnect_restarts_exited_worker(self):
        with patch.object(startup, "find_call_interfaces", side_effect=[[], ["calisto"], ["calisto"]]), \
             patch.object(startup, "launch_worker", return_value=self.worker) as launch, \
             patch.object(startup, "manual_worker_running", return_value=False):
            self.watcher.tick(True, 0)
            self.watcher.tick(True, 1)
            launch.assert_not_called()
            self.watcher.tick(True, 5)
            self.worker.poll.return_value = 1
            self.watcher.tick(True, 6)
            self.assertEqual(launch.call_count, 1)
            self.watcher.tick(True, 11)
            self.assertEqual(launch.call_count, 2)

    def test_running_manual_helper_is_left_alone(self):
        with patch.object(startup, "manual_worker_running", return_value=True), \
             patch.object(startup, "find_call_interfaces") as find, \
             patch.object(startup, "launch_worker") as launch:
            self.watcher.tick(True, 1)
        find.assert_not_called()
        launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
