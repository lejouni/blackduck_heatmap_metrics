import json
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from blackduck_metrics.analyzer import analyze_data, generate_chart_data, generate_html_report


class ProjectFilterParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.clear_button = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "button" and attrs.get("id") == "clearProjectFilter":
            self.clear_button = attrs


@unittest.skipUnless(shutil.which("node"), "Node.js is required to test the project filter")
class ProjectFilterTests(unittest.TestCase):
    def test_all_projects_control_clears_only_project_and_applies_filter(self):
        analysis = analyze_data({})
        analysis["available_projects"] = ["Example project"]
        analysis["available_years"] = [2026]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.html"
            generate_html_report(analysis, generate_chart_data({}), path)
            parser = ProjectFilterParser()
            parser.feed(path.read_text(encoding="utf-8"))
        self.assertIsNotNone(parser.clear_button)
        self.assertNotIn("hidden", parser.clear_button)
        script = """
const elements = {
    projectFilterInput: {value: 'Example project'},
    yearFilter: {value: '2026'},
    statusFilter: {value: 'failed'},
    fileFilter: {value: 'example.csv'}
};
const document = {getElementById: id => elements[id]};
let calls = 0;
function applyProjectFilter() { calls++; }
""" + parser.clear_button["onclick"] + """
console.log(JSON.stringify({elements, calls}));
"""
        result = subprocess.run(
            ["node", "-e", script], capture_output=True, text=True, check=True
        )
        state = json.loads(result.stdout)
        self.assertEqual(state["elements"]["projectFilterInput"]["value"], "")
        self.assertEqual(state["elements"]["yearFilter"]["value"], "2026")
        self.assertEqual(state["elements"]["statusFilter"]["value"], "failed")
        self.assertEqual(state["elements"]["fileFilter"]["value"], "example.csv")
        self.assertEqual(state["calls"], 1)


if __name__ == "__main__":
    unittest.main()
