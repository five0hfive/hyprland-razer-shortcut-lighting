"""Regression tests for ordering and rendering without a physical keyboard."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import shortcut_lighting as lighting


class OrderingTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=self.temp,
                                     HYPRLAND_INSTANCE_SIGNATURE="fake-compositor"))
        self.render = self.enterContext(patch.object(lighting, "render"))
        self.state = Path(self.temp) / "hypr-razer-shortcuts-fake-compositor.json"

    def event(self, mask, epoch, sequence):
        return lighting.update_state({}, "sequence-event", mask=mask,
                                     epoch=epoch, sequence=sequence)

    def test_inverted_press_release_in_same_generation(self):
        self.event(0, 100, 2)
        self.event(64, 100, 1)
        self.assertEqual(self.render.call_args_list, [unittest.mock.call({}, 0)])

    def test_old_reload_callbacks_do_not_restore_over_new_press(self):
        self.event(64, 100, 1)
        self.event(65, 200, 2)
        self.event(0, 100, 99)
        self.event(0, 200, 1)
        self.assertEqual([call.args[1] for call in self.render.call_args_list], [64, 65])

    def test_failed_release_still_rejects_late_press(self):
        self.render.side_effect = OSError("device unavailable")
        with self.assertRaises(OSError):
            self.event(0, 100, 2)
        self.render.side_effect = None
        self.event(64, 100, 1)
        self.assertEqual(self.render.call_count, 1)
        self.assertEqual(json.loads(self.state.read_text()), {"epoch": 100, "sequence": 2})
        self.event(64, 100, 3)
        self.assertEqual(self.render.call_args.args[1], 64)

    def test_legacy_events_are_only_accepted_before_first_new_epoch(self):
        generation = lighting.update_state({}, "begin")
        lighting.update_state({}, "ordered-event", mask=64,
                              generation=generation, sequence=1)
        self.event(0, 100, 1)
        self.assertIsNone(lighting.update_state({}, "begin"))
        lighting.update_state({}, "ordered-event", mask=65,
                              generation=generation, sequence=2)
        lighting.update_state({}, "event", mask=65, timestamp=1)
        self.assertEqual([call.args[1] for call in self.render.call_args_list], [64, 0])

    def test_manual_reset_restores_without_lowering_watermark(self):
        self.event(65, 200, 5)
        lighting.update_state({}, "reset")
        self.event(64, 200, 4)
        self.assertEqual([call.args[1] for call in self.render.call_args_list], [65, 0])

    def test_malformed_state_recovers(self):
        self.state.write_text('{"epoch": "bad", "sequence": "bad"}')
        self.event(64, 200, 1)
        self.render.assert_called_once_with({}, 64)


class RenderingTests(unittest.TestCase):
    def test_failed_bind_lookup_attempts_restore(self):
        adv = Mock()
        with patch.object(lighting, "get_keyboard", return_value=adv), \
                patch.object(lighting, "active_keys", side_effect=ValueError("invalid JSON")):
            with self.assertRaisesRegex(ValueError, "invalid JSON"):
                lighting.render({}, 64)
        adv.restore.assert_called_once()
        adv.draw.assert_not_called()

    def test_real_layout_filters_out_nonmatching_bindings(self):
        layout = lighting.read_config(lighting.HERE / "layout.json")
        binds = [{"key": "Q", "modmask": 64}, {"key": "C", "modmask": 65},
                 {"key": "W", "modmask": 64, "submap": "resize"},
                 {"key": "E", "modmask": 64, "mouse": True},
                 {"key": "fake", "modmask": 64}, None]
        with patch.object(lighting.subprocess, "check_output",
                          return_value=json.dumps(binds)):
            keys, missing = lighting.active_keys(layout, 64)
        self.assertEqual(set(keys), {tuple(layout["keys"]["q"])})
        self.assertEqual(missing, {"fake"})

    def test_invalid_layout_sections_are_reported_as_value_errors(self):
        raw = json.loads((lighting.HERE / "layout.json").read_text())
        for replacement in ({"keys": []}, {"colors": []},
                            {"super": {"q": "missing"}}, {"super_shift": []}):
            with self.subTest(replacement=replacement), tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "layout.json"
                p.write_text(json.dumps({**raw, **replacement}))
                with self.assertRaises(ValueError):
                    lighting.read_config(p)


if __name__ == "__main__":
    unittest.main()
