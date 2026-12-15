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
        self.project_input = None
        self.project_list = None
        self.options = []
        self.duplicate_picker = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id") == "projectFilterInput":
            self.project_input = attrs
        elif attrs.get("id") == "projectList":
            self.project_list = attrs
        elif attrs.get("role") == "option":
            self.options.append(attrs.get("data-value"))
        if tag == "datalist" or attrs.get("id") == "projectFilterSelect":
            self.duplicate_picker = True


@unittest.skipUnless(shutil.which("node"), "Node.js is required to test the project filter")
class ProjectFilterTests(unittest.TestCase):
    def test_searchable_project_picker_keeps_all_projects_available(self):
        analysis = analyze_data({})
        analysis["available_projects"] = ['Example "Alpha"', "Example Beta"]
        analysis["available_years"] = [2026]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.html"
            generate_html_report(analysis, generate_chart_data({}), path)
            parser = ProjectFilterParser()
            parser.feed(path.read_text(encoding="utf-8"))
        self.assertEqual(parser.project_input["role"], "combobox")
        self.assertEqual(parser.project_list["role"], "listbox")
        self.assertFalse(parser.duplicate_picker)
        self.assertEqual(parser.options, ["", 'Example "Alpha"', "Example Beta"])
        template = (Path(__file__).resolve().parents[1] / "blackduck_metrics" /
                    "templates" / "template.html").read_text(encoding="utf-8")
        start = template.index("        function showProjectList()")
        end = template.index("        _updateProjectListForFile =", start)
        script = """
function element(value, id) {
    return {
        value: '', dataset: {value}, id, hidden: false, attributes: {},
        setAttribute(name, val) { this.attributes[name] = val; },
        getAttribute(name) { return this.attributes[name] || null; },
        removeAttribute(name) { delete this.attributes[name]; },
        scrollIntoView() {}
    };
}
const options = [element('', 'option0'), element('Example "Alpha"', 'option1'),
                 element('Example Beta', 'option2')];
const elements = {
    projectFilterInput: element('', 'input'),
    projectList: {hidden: true, querySelectorAll: () => options},
    yearFilter: {value: '2026'},
    statusFilter: {value: 'failed'},
    fileFilter: {value: 'example.csv'},
    option0: options[0], option1: options[1], option2: options[2]
};
const document = {getElementById: id => elements[id]};
let calls = 0;
function applyProjectFilter() { calls++; }
""" + template[start:end] + """
showProjectList();
elements.projectFilterInput.value = 'beta';
handleProjectInput();
const visible = options.filter(option => !option.hidden).map(option => option.dataset.value);
chooseProjectOption(options[2]);
const selected = elements.projectFilterInput.value;
showProjectList();
handleProjectKeydown({key: 'ArrowDown', preventDefault() {}});
handleProjectKeydown({key: 'Enter', preventDefault() {}});
console.log(JSON.stringify({visible, selected, elements, calls}));
"""
        result = subprocess.run(
            ["node", "-e", script], capture_output=True, text=True, check=True
        )
        state = json.loads(result.stdout)
        self.assertEqual(state["visible"], ["", "Example Beta"])
        self.assertEqual(state["selected"], "Example Beta")
        self.assertEqual(state["elements"]["projectFilterInput"]["value"], "")
        self.assertEqual(state["elements"]["yearFilter"]["value"], "2026")
        self.assertEqual(state["elements"]["statusFilter"]["value"], "failed")
        self.assertEqual(state["elements"]["fileFilter"]["value"], "example.csv")
        self.assertEqual(state["calls"], 2)


if __name__ == "__main__":
    unittest.main()
