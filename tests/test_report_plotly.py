import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from plotly.offline import get_plotlyjs

from blackduck_metrics.analyzer import analyze_data, generate_chart_data, generate_html_report


class ScriptCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.current_script = None

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.current_script = [dict(attrs), ""]

    def handle_data(self, data):
        if self.current_script is not None:
            self.current_script[1] += data

    def handle_endtag(self, tag):
        if tag == "script" and self.current_script is not None:
            self.scripts.append(self.current_script)
            self.current_script = None


class ReportPlotlyTests(unittest.TestCase):
    def test_reports_embed_plotly_before_chart_scripts(self):
        analysis = analyze_data({})
        chart_data = generate_chart_data({})
        chart_data["time_series"] = [
            {"name": "Total Scans Over Time", "x": ["2026-01-01"], "y": [2]}
        ]
        with tempfile.TemporaryDirectory() as directory:
            for simple_only in (False, True):
                with self.subTest(simple_only=simple_only):
                    path = Path(directory) / "report.html"
                    generate_html_report(analysis, chart_data, path, simple_only=simple_only)
                    parser = ScriptCollector()
                    parser.feed(path.read_text(encoding="utf-8"))
                    self.assertFalse(any("src" in attrs for attrs, _ in parser.scripts))
                    self.assertEqual(parser.scripts[0][1].strip(), get_plotlyjs())
                    self.assertTrue(any("Plotly.newPlot" in body for _, body in parser.scripts[1:]))


if __name__ == "__main__":
    unittest.main()
