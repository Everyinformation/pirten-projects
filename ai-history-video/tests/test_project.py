from __future__ import annotations
import json
import subprocess
from pathlib import Path

import unittest
import numpy as np
from visuals import background, draw_scene

ROOT = Path(__file__).resolve().parents[1]


def load_scenes():
    return json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))


class ProjectTests(unittest.TestCase):
    def test_scene_count_and_chapters(self):
        scenes = load_scenes()
        self.assertGreaterEqual(len(scenes), 36)
        self.assertEqual({s["chapter"] for s in scenes}, set(range(1, 11)))
        self.assertGreaterEqual(sum(len(s["narration"]) for s in scenes), 4200)


    def test_timeline_continuous(self):
        scenes = load_scenes()
        self.assertEqual(scenes[0]["start"], 0)
        for prev, curr in zip(scenes, scenes[1:]):
            self.assertEqual(prev["end"], curr["start"])
            self.assertLess(prev["start"], prev["end"])
        self.assertTrue(810 <= scenes[-1]["end"] <= 990)


    def test_subtitles_cover_timeline(self):
        index = json.loads((ROOT / "subtitle_index.json").read_text(encoding="utf-8"))
        scenes = load_scenes()
        self.assertGreaterEqual(len(index), len(scenes))
        self.assertLess(abs(index[0]["start"] - scenes[0]["start"]), 0.01)
        self.assertLess(abs(index[-1]["end"] - scenes[-1]["end"]), 0.01)
        for entry in index:
            self.assertLess(entry["start"], entry["end"])
            self.assertLessEqual(len(entry["text"].replace("\n", "")), 45)


    def test_srt_matches_index(self):
        srt = (ROOT / "subtitles.srt").read_text(encoding="utf-8")
        self.assertEqual(srt.count(" --> "), len(json.loads((ROOT / "subtitle_index.json").read_text(encoding="utf-8"))))
        self.assertIn("00:00:00,000", srt)


    def test_preview_render_small_sample(self):
        preview = ROOT / "preview.mp4"
        self.assertTrue(preview.exists() and preview.stat().st_size > 100_000)
        info = subprocess.check_output([
            "/usr/bin/ffprobe", "-v", "error", "-show_entries",
            "stream=width,height,r_frame_rate", "-of", "json", str(preview)
        ], text=True)
        data = json.loads(info)["streams"][0]
        self.assertEqual((data["width"], data["height"], data["r_frame_rate"]), (1280, 720, "12/1"))


    def test_full_outputs(self):
        for name in ("final-silent.mp4", "final.mp4", "bgm.wav", "cover.png", "bilibili-desc.md"):
            path = ROOT / name
            self.assertTrue(path.exists() and path.stat().st_size > 0)

    def test_visual_types_keep_title_zone_clear(self):
        scenes = load_scenes()
        samples = {scene["visual"]: scene for scene in scenes}
        for scene in samples.values():
            image = np.asarray(draw_scene(background(42, scene["chapter"], 0.5), scene, 0.5).convert("RGB"))
            region = image[40:190, 40:1220]
            blue = ((region[:, :, 2] > region[:, :, 0] * 1.5) &
                    (region[:, :, 2] > region[:, :, 1] * 1.15) &
                    (region[:, :, 2] > 90)).mean()
            self.assertLess(float(blue), 0.08, scene["visual"])
