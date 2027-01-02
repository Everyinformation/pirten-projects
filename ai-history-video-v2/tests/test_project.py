from __future__ import annotations
import json
import subprocess
from pathlib import Path
import unittest
import numpy as np
from PIL import Image, ImageDraw

import visuals

ROOT = Path(__file__).resolve().parents[1]


def load_scenes():
    return json.loads((ROOT / "scenes.json").read_text(encoding="utf-8"))


class ProjectTests(unittest.TestCase):
    def test_scene_count_chapters_and_duration(self):
        scenes = load_scenes()
        self.assertEqual(len(scenes), 40)
        self.assertEqual({s["chapter"] for s in scenes}, set(range(1, 11)))
        self.assertEqual((scenes[0]["start"], scenes[-1]["end"]), (0.0, 915.0))
        self.assertGreaterEqual(sum(len(s["narration"]) for s in scenes), 4200)

    def test_timeline_continuous_and_unchanged_duration_field(self):
        scenes = load_scenes()
        for scene in scenes:
            self.assertAlmostEqual(scene["end"] - scene["start"], scene["duration"])
        for prev, curr in zip(scenes, scenes[1:]):
            self.assertEqual(prev["end"], curr["start"])
            self.assertLess(prev["start"], prev["end"])

    def test_citations_and_evidence_coverage(self):
        scenes = load_scenes()
        covered = [s for s in scenes if s.get("citations")]
        self.assertGreaterEqual(len(covered) / len(scenes), 0.9)
        allowed = {"paper_card", "chart", "diagram", "timeline", "nameplate"}
        self.assertTrue({s["evidence"] for s in scenes} <= allowed)
        for scene in covered:
            for citation in scene["citations"]:
                self.assertIn("author", citation)
                self.assertIsInstance(citation["year"], int)
                self.assertIn("venue", citation)
                self.assertIn("title", citation)

    def test_chart_data_has_source_and_numeric_values(self):
        charts = [s for s in load_scenes() if s.get("chart")]
        self.assertGreaterEqual(len(charts), 6)
        for scene in charts:
            chart = scene["chart"]
            self.assertTrue(chart.get("source"))
            self.assertGreaterEqual(len(chart.get("data", [])), 2)
            self.assertTrue(all(isinstance(row["value"], (int, float)) for row in chart["data"]))

    def test_subtitles_cover_timeline(self):
        index = json.loads((ROOT / "subtitle_index.json").read_text(encoding="utf-8"))
        scenes = load_scenes()
        self.assertLess(abs(index[0]["start"] - scenes[0]["start"]), 0.01)
        self.assertLess(abs(index[-1]["end"] - scenes[-1]["end"]), 0.01)
        for entry in index:
            self.assertLess(entry["start"], entry["end"])
            self.assertLessEqual(len(entry["text"].replace("\n", "")), 45)

    def test_master_visual_dimensions_and_title_zone(self):
        self.assertEqual((visuals.W, visuals.H), (1920, 1080))
        scenes = load_scenes()
        samples = {scene["visual"]: scene for scene in scenes}
        for scene in samples.values():
            image = np.asarray(visuals.draw_scene(visuals.background(42, scene["chapter"], 0.5), scene, 0.5).convert("RGB"))
            self.assertEqual(image.shape, (1080, 1920, 3))
            region = image[70:235, 70:1850]
            blue = ((region[:, :, 2] > region[:, :, 0] * 1.5) &
                    (region[:, :, 2] > region[:, :, 1] * 1.15) &
                    (region[:, :, 2] > 90)).mean()
            self.assertLess(float(blue), 0.12, scene["visual"])

    def test_draw_scene_progress_boundaries_all_scenes(self):
        """首帧、极小进度和末帧都必须安全绘制，尤其是零宽进度条。"""
        scenes = load_scenes()
        for progress in (0.0, 1 / 600, 2 / 600, 0.01, 1.0):
            for scene in scenes:
                image = visuals.draw_scene(
                    visuals.background(42 + int(scene["id"][1:]), scene["chapter"], progress),
                    scene,
                    progress,
                )
                self.assertEqual(image.size, (1920, 1080), (scene["id"], progress))

    def test_all_scene_first_frames_draw_without_crash(self):
        scenes = load_scenes()
        rendered = 0
        for scene in scenes:
            image = visuals.draw_scene(
                visuals.background(100 + int(scene["id"][1:]), scene["chapter"], 0.0),
                scene,
                0.0,
            )
            self.assertEqual(image.size, (1920, 1080), scene["id"])
            rendered += 1
        self.assertEqual(rendered, 40)

    def test_safe_geometry_handles_degenerate_boxes_and_lines(self):
        canvas = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas, "RGBA")
        visuals.safe_rounded_rectangle(draw, (0, 0, 0, 7), radius=3, fill=(255, 0, 0, 255))
        visuals.safe_rounded_rectangle(draw, (0, 0, 1, 1), radius=10, fill=(255, 0, 0, 255))
        visuals.safe_rounded_rectangle(draw, (12, 12, 4, 4), radius=10, fill=(255, 0, 0, 255))
        visuals.safe_rounded_rectangle(draw, (8, 8, 8, 8), radius=8, fill=(255, 0, 0, 255))
        visuals.safe_rectangle(draw, (20, 20, 10, 10), fill=(0, 255, 0, 255))
        visuals.safe_line(draw, (4, 4, 4, 4), fill=(0, 0, 255, 255), width=1)

    def test_safe_rounded_rectangle_exhaustive_half_pixel_grid(self):
        canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas, "RGBA")
        dimensions = [i / 2 for i in range(25)]
        for width in dimensions:
            for height in dimensions:
                for radius in (0, 1, 3, 10):
                    visuals.safe_rounded_rectangle(
                        draw,
                        (0, 0, width, height),
                        radius=radius,
                        fill=(255, 255, 255, 255),
                    )

    def test_preview_outputs_are_playable(self):
        paths = sorted((ROOT / "previews_v2").glob("*_1080p30.mp4"))
        self.assertGreaterEqual(len(paths), 3)
        for path in paths[:3]:
            info = json.loads(subprocess.check_output([
                "/usr/bin/ffprobe", "-v", "error", "-show_entries",
                "stream=width,height,r_frame_rate,codec_name", "-of", "json", str(path)
            ], text=True))
            stream = info["streams"][0]
            self.assertEqual((stream["width"], stream["height"], stream["r_frame_rate"]), (1920, 1080, "30/1"))
            self.assertIn(stream["codec_name"], {"h264", "hevc"})
        self.assertTrue((ROOT / "contact_sheet_v2.jpg").exists())

    def test_pipeline_files_and_references(self):
        for name in ("render_v2.py", "encode_4k60.sh", "colab_render.py", "colab_render.ipynb", "references.md"):
            self.assertTrue((ROOT / name).exists())
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("HDR10+", readme)
        self.assertIn("minterpolate", readme)
        self.assertIn("帧复制", readme)


if __name__ == "__main__":
    unittest.main()
