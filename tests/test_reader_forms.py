"""Check the private form output and its coordinator CSV contract."""

import base64
import hashlib
from html.parser import HTMLParser
import importlib
import json
from pathlib import Path
import shutil
import subprocess

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class FormInspector(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.sections = []
        self.active = None
        self.capture = None
        self.inline = {"script": "", "style": ""}
        self.csp = None
        self.links = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.links.extend(attrs[key] for key in ("src", "href", "action") if key in attrs)
        if tag == "section":
            self.active = {"hidden": {}, "evidence": []}
            self.sections.append(self.active)
        if tag == "input" and attrs["type"] == "hidden":
            self.active["hidden"][attrs["name"]] = attrs["value"]
        if tag == "input" and attrs.get("name") == "evidence":
            self.active["evidence"].append(
                dict(id=attrs["value"], form=attrs["data-form"], kind=attrs["data-kind"])
            )
        if tag in self.inline:
            self.capture = tag
        if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
            self.csp = attrs["content"]

    def handle_endtag(self, tag):
        if tag == self.capture:
            self.capture = None
        if tag == "section":
            self.active = None

    def handle_data(self, data):
        if self.capture is not None:
            self.inline[self.capture] += data


@pytest.fixture
def fixture_packet(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    review = importlib.import_module("language_review")
    forms = importlib.import_module("reader_forms")
    ud = tmp_path / "ud"
    ud.mkdir()
    (ud / "fr.conllu").write_text(
        '# sent_id = private<&synthetic>\n'
        '1\tclé\t_\tNOUN\t_\t_\t0\troot\t_\t_\n'
        '2\tclef\t_\tNOUN\t_\t_\t1\tdep\t_\t_\n'
        '3\t<a>synthetic&token</a>\t_\tNOUN\t_\t_\t1\tdep\t_\t_\n\n',
        encoding="utf-8",
    )
    (ud / "he.conllu").write_text(
        '# sent_id = synthetic-rtl\n'
        '1\tטלוויזיה\t_\tNOUN\t_\t_\t0\troot\t_\t_\n\n',
        encoding="utf-8",
    )
    packet = tmp_path / "packet"
    receipt = tmp_path / "receipt.json"
    receipt.write_text(json.dumps(review.prepare(ud, packet, 1)), encoding="utf-8")
    return review, forms, packet, receipt


def test_forms_bind_role_and_escape_private_context(fixture_packet, tmp_path):
    _, forms, packet, receipt = fixture_packet
    # The generator must not read blank or previously edited role sheets.
    (packet / "reader-b.csv").write_bytes(b"test canary for another reader's notes")
    saved = {role: (packet / f"{role}.csv").read_bytes() for role in forms.ROLES}
    target = tmp_path / "forms"
    assert forms.generate(packet, target, receipt) == 9
    for role, other in (("reader-a", "reader-b"), ("reader-b", "reader-a")):
        page = (target / f"{role}.html").read_text(encoding="utf-8")
        parsed = FormInspector(page)
        assert len(parsed.sections) == 9
        assert {section["hidden"]["role"] for section in parsed.sections} == {role}
        assert other not in page and "test canary" not in page
        assert "<a>synthetic&token</a>" not in page
        assert "&lt;a&gt;synthetic&amp;token&lt;/a&gt;" in page
        assert "private&lt;&amp;synthetic&gt;" in page and "<mark>clé</mark>" in page
        assert 'lang="he" dir="rtl"' in page and "<mark>טלוויזיה</mark>" in page
        assert "No indexed evidence" in page and "No matching context from this file" in page
        assert all(link.startswith("#") for link in parsed.links)
        assert "default-src 'none'" in parsed.csp and "form-action 'none'" in parsed.csp
        for tag, contents in parsed.inline.items():
            expected = base64.b64encode(hashlib.sha256(contents.encode("utf-8")).digest()).decode("ascii")
            assert f"{tag}-src 'sha256-{expected}'" in parsed.csp
        assert (packet / f"{role}.csv").read_bytes() == saved[role]


def test_wrong_receipt_blocks_generation(fixture_packet, tmp_path):
    _, forms, packet, receipt = fixture_packet
    data = json.loads(receipt.read_bytes())
    data["package_sha256"] = "0" * 64
    receipt.write_text(json.dumps(data), encoding="utf-8")
    target = tmp_path / "forms"
    with pytest.raises(ValueError, match="Packet digest"):
        forms.generate(packet, target, receipt)
    assert not target.exists()


JS_PROBE = r"""
const fs = require("node:fs");
const vm = require("node:vm");
const input = JSON.parse(fs.readFileSync(0, "utf8"));
const context = vm.createContext({input});
vm.runInContext(input.script, context);
const result = vm.runInContext(`
  function panel(section, controls, selected) {
    return {
      querySelectorAll: () => selected.map((item) =>
        ({value: item.id, dataset: {form: item.form, kind: item.kind}})),
      querySelector: (selector) => {
        const key = selector.split('"')[1];
        const value = section.hidden[key] ?? controls[key] ?? "";
        return {value, checked: value === "yes"};
      },
    };
  }
  function assemble(controls = {}, allEvidence = true) {
    return input.sections.map((section) =>
      section.hidden.case_id === "fr/fr"
        ? readPanel(panel(section, controls, allEvidence ? section.evidence : []), input.columns)
        : readPanel(panel(section, {decision: "pending"}, []), input.columns));
  }
  function failure(controls, evidence) {
    try { assemble(controls, evidence); } catch (error) { return error.message; }
    return null;
  }
  ({
    blank: csvDocument(input.columns, assemble({decision: "pending"}, false)),
    valid: csvDocument(input.columns, assemble(input.opinion)),
    noEvidence: failure(input.opinion, false),
    formula: failure({...input.opinion, rationale: " ＝unsafe"}, true),
  });
`, context);
process.stdout.write(JSON.stringify(result));
"""


def test_javascript_export_is_accepted_and_rejects_wrong_controls(fixture_packet, tmp_path):
    review, forms, packet, receipt = fixture_packet
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the standalone exporter check")
    target = tmp_path / "forms"
    forms.generate(packet, target, receipt)
    page = FormInspector((target / "reader-a.html").read_text(encoding="utf-8"))
    columns = review.TEMPLATE + review.OPINION
    rationale = 'Same use, with "quoted text".\nReview independently.'
    payload = dict(script=page.inline["script"], sections=page.sections, columns=columns,
                   opinion=dict(reader_id="p123", independent="yes", decision="restricted",
                                rationale=rationale, scope="Synthetic scope"))
    result = subprocess.run([node, "-e", JS_PROBE], input=json.dumps(payload), encoding="utf-8",
                            capture_output=True, check=True)
    exports = json.loads(result.stdout)
    assert "both forms" in exports["noEvidence"] and "Rephrase" in exports["formula"]
    fingerprint = json.loads(receipt.read_bytes())["package_sha256"]
    cases = review.source_cases()
    templates = {case["case_id"]: review.template(case, "reader-a", fingerprint) for case in cases}
    for export in ("blank", "valid"):
        data = exports[export]
        assert data.startswith("\ufeff") and data.endswith("\r\n")
        csv_file = tmp_path / f"{export}.csv"
        csv_file.write_bytes(data.encode("utf-8"))
        rows = review.read_sheet(csv_file, review.TEMPLATE, templates)
        for case in json.loads((packet / "contexts.json").read_bytes())["cases"]:
            review.validate_opinion(rows[case["case_id"]], case)
        if export == "valid":
            assert rows["fr/fr"]["rationale"] == rationale
            assert rows["fr/fr"]["decision"] == "restricted"
        else:
            assert all(row["decision"] == "pending" and not row["reader_id"] and not row["evidence_ids"]
                       for row in rows.values())
