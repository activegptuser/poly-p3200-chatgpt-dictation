import unittest
from unittest.mock import call, patch

import toggle
from toggle import CallButton


class CallButtonTests(unittest.TestCase):
    def test_mute_pulses_only_toggle_once_per_press(self):
        button = CallButton()
        reports = [b"\xf0\x01", b"\xf0\x03", b"\xf0\x03", b"\xf0\x01",
                   b"\xf0\x03", b"\xf0\x01", b"\xf0\x00"]
        self.assertEqual([button.accept(report) for report in reports],
                         [(True, False), (None, True), (None, False), (None, False),
                          (None, True), (None, False), (False, False)])

    def test_flash_without_hook_change_does_not_toggle(self):
        button = CallButton()
        reports = [b"\xf0\x04", b"\xf0\x00"] * 2
        self.assertEqual([button.accept(report)[0] for report in reports], [None] * 4)

    def test_hook_on_starts_and_hook_off_finishes_once(self):
        button = CallButton()
        reports = [b"\xf0\x01", b"\xf0\x01", b"\xf0\x08", b"\xf0\x00", b"\xf0\x00"]
        self.assertEqual([button.accept(report)[0] for report in reports], [True, None, None, False, None])

    def test_hook_off_is_a_finish_request_even_when_led_initially_on(self):
        button = CallButton()
        reports = [b"\xf0\x00", b"\xf0\x01"]
        self.assertEqual([button.accept(report)[0] for report in reports], [False, True])

    def test_flash_while_led_is_on_does_not_finish_or_restart(self):
        button = CallButton()
        reports = [b"\xf0\x01", b"\xf0\x05", b"\xf0\x01", b"\xf0\x00"]
        self.assertEqual([button.accept(report)[0] for report in reports], [True, None, None, False])

    def test_initial_flash_only_establishes_the_existing_state(self):
        button = CallButton()
        reports = [b"\xf0\x05", b"\xf0\x01", b"\xf0\x00", b"\xf0\x01"]
        self.assertEqual([button.accept(report)[0] for report in reports], [None, None, False, True])


class ShortcutTests(unittest.TestCase):
    def test_mute_pulses_pause_and_resume_the_original_window(self):
        session = toggle.DictationSession()
        button = CallButton()
        reports = [b"\xf0\x01", b"\xf0\x03", b"\xf0\x01", b"\xf0\x03",
                   b"\xf0\x01", b"\xf0\x00"]
        with patch.object(toggle, "send_dictation_shortcut", return_value=(123, "sent")) as send, \
             patch.object(toggle, "log"):
            for report in reports:
                session.follow_report(*button.accept(report))
        self.assertEqual(send.call_args_list, [call(None), call(123), call(123), call(123)])

    def test_call_off_while_paused_cancels_resume(self):
        session = toggle.DictationSession()
        with patch.object(toggle, "send_dictation_shortcut", return_value=(123, "sent")) as send, \
             patch.object(toggle, "log"):
            session.follow_report(True, False)
            session.follow_report(None, True)
            session.follow_report(False, False)
            session.follow_report(None, True)
        self.assertEqual(send.call_args_list, [call(None), call(123)])

    def test_unmute_without_paused_dictation_does_not_start(self):
        session = toggle.DictationSession()
        with patch.object(toggle, "send_dictation_shortcut") as send, patch.object(toggle, "log"):
            session.follow_report(None, True)
            session.follow_report(True, False)
            session.follow_report(None, True)
        send.assert_not_called()

    def test_other_active_app_receives_no_input(self):
        with patch.object(toggle.user, "GetForegroundWindow", return_value=123), \
             patch.object(toggle, "is_chatgpt_window", return_value=False), \
             patch.object(toggle.user, "SendInput") as send:
            toggle.send_dictation_shortcut()
        send.assert_not_called()

    def test_one_press_sends_one_complete_chord(self):
        with patch.object(toggle.user, "GetForegroundWindow", return_value=123), \
             patch.object(toggle, "is_chatgpt_window", return_value=True), \
             patch.object(toggle.user, "GetAsyncKeyState", return_value=0), \
             patch.object(toggle.user, "SendInput", return_value=6) as send:
            toggle.send_dictation_shortcut()
        send.assert_called_once()
        count, events, size = send.call_args.args
        self.assertEqual(count, 6)
        self.assertEqual(size, toggle.c.sizeof(toggle.Input))
        self.assertEqual(
            [(event.data.keyboard.virtual_key, event.data.keyboard.flags) for event in events],
            [(toggle.CTRL, 0), (toggle.SHIFT, 0), (toggle.D, 0),
             (toggle.D, toggle.KEY_UP), (toggle.SHIFT, toggle.KEY_UP), (toggle.CTRL, toggle.KEY_UP)],
        )

    def test_finish_cannot_start_dictation_and_targets_original_window(self):
        session = toggle.DictationSession()
        with patch.object(toggle, "send_dictation_shortcut", return_value=(123, "sent")) as send, \
             patch.object(toggle, "log"):
            session.follow_hook(False)
            session.follow_hook(True)
            session.follow_hook(False)
            session.follow_hook(False)
        self.assertEqual(send.call_args_list, [call(None), call(123)])

    def test_failed_start_does_not_arm_a_finish_shortcut(self):
        session = toggle.DictationSession()
        with patch.object(toggle, "send_dictation_shortcut", return_value=(None, "blocked")) as send, \
             patch.object(toggle, "log"):
            session.follow_hook(True)
            session.follow_hook(False)
        send.assert_called_once_with(None)


if __name__ == "__main__":
    unittest.main()
