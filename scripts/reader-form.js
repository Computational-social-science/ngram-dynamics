"use strict";

const selectedEvidence = (casePanel) =>
  [...casePanel.querySelectorAll('input[name="evidence"]:checked')].map((input) => ({
    id: input.value,
    form: input.dataset.form,
    kind: input.dataset.kind,
  }));

function opinionProblem(row, forms, evidence) {
  if (row.reader_id && !/^[A-Za-z0-9][A-Za-z0-9_-]{2,39}$/u.test(row.reader_id)) {
    return "Use your assigned ID, 3–40 ASCII letters, digits, underscores or hyphens, starting with a letter or digit. 请检查审阅者代号格式。";
  }
  if (row.decision === "pending") return "";
  if (!row.reader_id || row.independent !== "yes" || !row.scope || !row.rationale) {
    return "Enter your ID, scope and rationale, and confirm independent review. 请填写代号、范围和理由，并确认独立复核。";
  }
  const eligible = new Set(evidence.filter((item) => row.decision === "exclude" || item.kind === "word")
    .map((item) => item.form));
  if (!forms.every((form) => eligible.has(form))) {
    return "Select qualifying evidence for both forms, or leave the case pending. 请勾选两个词形的合格证据，否则保留待定。";
  }
  return "";
}

function csvCell(value) {
  const unpadded = value.replace(/^[\s\u0000-\u001f\u007f-\u009f\u200b-\u200f\u202a-\u202e\u2060-\u2069]*/u, "");
  if (/^[=+\-@＝＋－＠−]/u.test(unpadded) || /\u0000/u.test(value)) {
    throw new Error("Rephrase entries that begin with =, +, − or @ before exporting. 请改写以公式符号开头的文字。");
  }
  return '"' + value.replaceAll('"', '""') + '"';
}

function csvDocument(columns, rows) {
  const lines = [columns.map(csvCell).join(",")];
  for (const row of rows) lines.push(columns.map((column) => csvCell(row[column])).join(","));
  return "\uFEFF" + lines.join("\r\n") + "\r\n";
}

function readPanel(panel, columns) {
  const field = (name) => panel.querySelector('[name="' + name + '"]');
  const evidence = selectedEvidence(panel);
  const row = Object.fromEntries(columns.map((name) => {
    if (name === "evidence_ids") return [name, evidence.map((item) => item.id).join(" ")];
    if (name === "independent") return [name, field(name).checked ? "yes" : ""];
    return [name, field(name).value.trim()];
  }));
  // The immutable case columns must round-trip unchanged, including raw spellings.
  for (const name of columns.slice(0, columns.indexOf("reader_id"))) row[name] = field(name).value;
  const problem = opinionProblem(row, [row.first, row.second], evidence);
  if (problem) throw new Error(problem);
  for (const value of Object.values(row)) csvCell(value);
  return row;
}

function exportReview(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const status = document.getElementById("download-status");
  const columns = form.dataset.columns.split(" ");
  const rows = [];
  let firstError = null;
  for (const panel of form.querySelectorAll(".case")) {
    const error = panel.querySelector(".error");
    error.textContent = "";
    try {
      rows.push(readPanel(panel, columns));
    } catch (problem) {
      error.textContent = problem.message;
      if (!firstError) firstError = error;
    }
  }
  if (firstError) {
    status.textContent = "Review the highlighted cases before downloading. 请先检查提示的案例。";
    firstError.focus();
    return;
  }
  const role = form.querySelector("button[data-role]").dataset.role;
  const file = new Blob([csvDocument(columns, rows)], {type: "text/csv;charset=utf-8"});
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = role + "-return.csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  status.textContent = "CSV prepared. Keep the downloaded file private and send it to your coordinator when ready. 请私下保存下载的文件，准备好后再交给协调员。";
  status.focus();
}

if (typeof document !== "undefined") {
  document.getElementById("opinions").addEventListener("submit", exportReview);
}
