import json
import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("node"), "Node.js is required to test chart JavaScript")
class TimeSeriesUnitTests(unittest.TestCase):
    def test_scan_sizes_remain_in_mb_above_gigabyte_boundary(self):
        templates = Path(__file__).resolve().parents[1] / "blackduck_metrics" / "templates"
        for name in ("template.html", "template_simple.html"):
            with self.subTest(template=name):
                source = (templates / name).read_text(encoding="utf-8")
                start = source.index("        function prepareTimeSeriesTraces(")
                end = source.index("\n        function ", start + 10)
                script = source[start:end] + """
console.log(JSON.stringify(prepareTimeSeriesTraces([
    {name: 'Number of Scans Over Time', x: [1, 2], y: [3, 4]},
    {name: 'Total Scan Size Over Time', x: [1, 2], y: [524288, 2147483648]}
])));
"""
                result = subprocess.run(
                    ["node", "-e", script], capture_output=True, text=True, check=True
                )
                chart = json.loads(result.stdout)
                self.assertEqual(chart["sizeUnit"], "MB")
                self.assertEqual(chart["traces"][0]["y"], [3, 4])
                self.assertEqual(chart["traces"][1]["y"], [0.5, 2048])
                self.assertIn("MB", chart["traces"][1]["hovertemplate"])


if __name__ == "__main__":
    unittest.main()
