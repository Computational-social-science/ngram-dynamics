"""Create two standalone private reader forms from a verified review packet."""

import argparse
import base64
from hashlib import sha256 as hash_bytes
from html import escape
import json
from pathlib import Path
import re
from string import Template

from check_external import resources
from language_review import DECISIONS, OPINION, SCHEMA, TEMPLATE, sha256, template


ASSETS = Path(__file__).resolve().parent
PROVIDERS = dict(resources())
ROLES = {"reader-a": "Reader A", "reader-b": "Reader B"}
KINDS = {"word": "Exact word", "multiword": "Surface range", "split": "Split clue", "embedded": "Embedded clue"}
FORMULA_START = re.compile(r"^[\s\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u2069]*[=+\-@＝＋－＠−]")


def read_packet(packet, receipt):
    expected = json.loads(receipt.read_bytes())
    raw = (packet / "contexts.json").read_bytes()
    fingerprint = sha256(raw)
    if expected["context_file"] != "contexts.json" or expected["package_sha256"] != fingerprint:
        raise ValueError("Packet digest does not match the preparation receipt")
    index = json.loads(raw)
    if index.get("schema") != SCHEMA or len(index["cases"]) != expected["cases"]:
        raise ValueError("Unknown packet schema or incorrect case inventory")
    return index["cases"], fingerprint


def attribute(value):
    return escape(value).replace("\r", "&#13;").replace("\n", "&#10;").replace("\t", "&#9;")


def literal(value):
    return f'<i><bdi dir="auto">{escape(value)}</bdi></i>'


def language_markup(language):
    return "zh-Hans" if language == "zh" else escape(language)


def _matched_token(token, occurrence):
    form = token["form"]
    if token["word_id"] not in occurrence["word_ids"]:
        return escape(form)
    if occurrence["kind"] != "embedded":
        return f"<mark>{escape(form)}</mark>"
    # Merge overlapping visual highlights while retaining exact offsets below.
    letters = set()
    target = occurrence["form"]
    for offset in range(len(form)):
        if form.startswith(target, offset):
            letters.update(range(offset, offset + len(target)))
    if not letters:
        raise ValueError("Embedded evidence does not match its registered word")
    result = []
    start = 0
    for offset in range(1, len(form) + 1):
        if offset < len(form) and (offset in letters) == (start in letters):
            continue
        part = escape(form[start:offset])
        result.append(f"<mark>{part}</mark>" if start in letters else part)
        start = offset
    return "".join(result)


def context_card(context, language):
    direction = "rtl" if language == "he" else "ltr"
    evidence_id = attribute(context["evidence_id"])
    tokens = " ".join(
        f'<span class="word"><bdi dir="auto">{_matched_token(token, context)}</bdi></span>'
        for token in context["context"]
    )
    positions = ", ".join(map(str, context["word_ids"]))
    tags = ", ".join(map(escape, context["upos"]))
    kind = context["kind"]
    boundary = ""
    if kind == "split":
        boundary = " · joined in source" if context["joined_surface"] else " · adjacent forms, join unverified"
    if "match_offsets" in context:
        offsets = ", ".join(f"[{start}, {end})" for start, end in context["match_offsets"])
        boundary += f" · surface {literal(context['surface'])} · code points {escape(offsets)}"
    return f"""
      <div class="attestation">
        <label><input type="checkbox" name="evidence" value="{evidence_id}"
          data-form="{attribute(context['form'])}" data-kind="{attribute(kind)}">
          <span>Use {literal(context['form'])} · {KINDS[kind]} · <code dir="ltr">{evidence_id}</code></span>
        </label>
        <p class="word-line" lang="{language_markup(language)}" dir="{direction}">{tokens}</p>
        <p class="locator">Sentence <code><bdi dir="auto">{escape(context['sent_id'])}</bdi></code>
          · words <code>{escape(positions)}</code> · UPOS {tags}{boundary}</p>
      </div>"""


def source_panel(group, language, *, supplemental=False):
    source = group["source"]
    filename = source["file"]
    treebank = source["treebank"]
    label = "Supplemental" if supplemental else "Original"
    split = source.get("split", "test")
    release = source.get("release", source.get("expected_release", "UD v2.16"))
    provider = source.get("publisher", "Universal Dependencies")
    witness = source.get("url", PROVIDERS.get(filename, ""))
    reference = source.get("release_repository_url", f"https://github.com/UniversalDependencies/UD_{treebank}/tree/r2.16")
    relationship = source.get("relationship", "")
    contexts = group["contexts"]
    cards = "".join(context_card(context, language) for context in contexts)
    if not cards:
        cards = '<p class="source-meta">No matching context from this file. <span lang="zh-Hans">此文件无匹配语境。</span></p>'
    return f"""
    <details class="source">
      <summary>{label} · {escape(treebank)} · {escape(split)} · {len(contexts)} contexts</summary>
      <p class="source-meta">{escape(provider)} · {escape(release)} · <code>{escape(filename)}</code>
        <span class="provider">{escape(relationship)}</span>
        <span class="provider">Source <code>{escape(witness or "file unavailable")}</code></span>
        <span class="provider">License and attribution <code>{escape(reference)}</code></span>
      </p>{cards}
    </details>"""


def pending_reason(case, evidence):
    forms = (case["first"], case["second"])
    any_examples = {item["form"] for item in evidence}
    exact_examples = {item["form"] for item in evidence if item["kind"] == "word"}
    if not set(forms) <= any_examples:
        missing = ", ".join(literal(form) for form in forms if form not in any_examples)
        return f"No indexed evidence for {missing}. Leave pending. <span lang='zh-Hans'>至少一个词形无可引用证据，请保留待定。</span>"
    if not set(forms) <= exact_examples:
        missing = ", ".join(literal(form) for form in forms if form not in exact_examples)
        return f"No exact word context for {missing}. Comparison and restriction remain pending. <span lang='zh-Hans'>缺少精确词语证据，比较或限制结论应保留待定。</span>"
    return "Both forms have exact word examples. Review their use before entering a judgment. <span lang='zh-Hans'>两词形均有精确匹配，请先查看实际用法。</span>"


def fields_markup():
    labels = {
        "pending": "Pending · 待定",
        "comparable": "Comparable · 可比",
        "restricted": "Restricted · 限制范围",
        "exclude": "Exclude · 排除",
    }
    options = "".join(f'<option value="{key}">{labels[key]}</option>' for key in DECISIONS)
    return f"""
      <fieldset class="fields">
        <legend>Your opinion <span lang="zh-Hans">您的意见</span></legend>
        <div class="columns">
          <label class="control">Assigned reader ID <span lang="zh-Hans">审阅者代号</span>
            <input type="text" name="reader_id" maxlength="40" spellcheck="false">
            <small>Use your assigned pseudonym.</small>
          </label>
          <label class="control">Judgment <span lang="zh-Hans">判断</span>
            <select name="decision">{options}</select>
          </label>
          <label class="control">Scope <span lang="zh-Hans">适用范围</span>
            <textarea name="scope" rows="2"></textarea>
          </label>
          <label class="control">Rationale <span lang="zh-Hans">理由</span>
            <textarea name="rationale" rows="2"></textarea>
          </label>
        </div>
        <label class="independence"><input type="checkbox" name="independent">
          <span>I completed this review independently. <span lang="zh-Hans">我独立完成了这项复核。</span></span>
        </label>
        <p class="error" role="alert" tabindex="-1"></p>
      </fieldset>"""


def case_section(case, number, role, fingerprint):
    row = template(case, role, fingerprint)
    if any(FORMULA_START.match(value) or "\x00" in value for value in row.values()):
        raise ValueError("Worksheet identity contains a spreadsheet formula prefix")
    hidden = "".join(f'<input type="hidden" name="{key}" value="{attribute(value)}">' for key, value in row.items())
    groups = [case, *case.get("supplements", [])]
    evidence = [context for source in groups for context in source["contexts"]]
    panels = "".join(source_panel(source, case["language"], supplemental=index > 0)
                     for index, source in enumerate(groups))
    first, second = literal(case["first"]), literal(case["second"])
    return f"""
    <section class="case" id="case-{number}" aria-labelledby="head-{number}">
      <p class="case-id"><bdi dir="auto">{escape(case['case_id'])}</bdi></p>
      <h2 id="head-{number}" lang="{language_markup(case['language'])}">{first} / {second}</h2>
      <p class="question">{escape(case['review_question'])}</p>
      <p class="pending"><strong>Pending · 待定</strong> — {pending_reason(case, evidence)}</p>
      {hidden}{panels}{fields_markup()}
    </section>"""


def csp_hash(content):
    return base64.b64encode(hash_bytes(content.encode("utf-8")).digest()).decode("ascii")


def render(cases, role, fingerprint):
    styles = (ASSETS / "reader-form.css").read_text(encoding="utf-8")
    script = (ASSETS / "reader-form.js").read_text(encoding="utf-8")
    page = Template((ASSETS / "reader-form.html").read_text(encoding="utf-8"))
    indexed = list(enumerate(cases, 1))
    navigation = "".join(f'<li><a href="#case-{number}">{literal(case["first"])} / {literal(case["second"])}</a></li>'
                         for number, case in indexed)
    sections = "".join(case_section(case, number, role, fingerprint) for number, case in indexed)
    return page.substitute(role=role, role_label=ROLES[role], packet_short=fingerprint[:12], navigation=navigation,
                           cases=sections, styles=styles, script=script, style_hash=csp_hash(styles),
                           script_hash=csp_hash(script), columns=" ".join(TEMPLATE + OPINION))


def generate(packet, output, receipt):
    if output.resolve().is_relative_to(ASSETS.parent):
        raise ValueError("Choose a private output directory outside the publication worktree")
    cases, fingerprint = read_packet(packet, receipt)
    forms = {role: render(cases, role, fingerprint) for role in ROLES}
    output.mkdir()
    for role, page in forms.items():
        path = output / f"{role}.html"
        path.write_text(page, encoding="utf-8", newline="\n")
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("output", type=Path, help="New private directory outside the publication worktree")
    parser.add_argument("--receipt", required=True, type=Path, help="Original preparation receipt JSON")
    args = parser.parse_args()
    try:
        count = generate(args.packet, args.output, args.receipt)
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(f"Wrote two private forms covering {count} cases to {args.output}")


if __name__ == "__main__":
    main()
