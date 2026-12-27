"use strict";

const { spawnSync } = require("node:child_process");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");

const repository = "https://github.com/Computational-social-science/ngram-dynamics";
const archiveProgram = String.raw`
import base64, hashlib, io, json, sys, zipfile

marker = b'Ngram Dynamics guide reading pack v1'
if sys.argv[1] == 'inspect':
    with zipfile.ZipFile(sys.argv[2]) as archive:
        if archive.comment != marker:
            raise ValueError('Unrecognized guide ZIP ownership marker')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate member in guide ZIP')
        print(json.dumps({name: hashlib.sha256(archive.read(name)).hexdigest() for name in names}))
else:
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as archive:
        archive.comment = marker
        for name, data in sorted(json.load(sys.stdin).items()):
            entry = zipfile.ZipInfo(name, date_time=(2026, 12, 22, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, base64.b64decode(data), zipfile.ZIP_DEFLATED, compresslevel=9)
    sys.stdout.buffer.write(out.getbuffer())
`;

function archive(action, zipPath, input) {
  const python = process.env.NGRAM_GUIDE_PYTHON || "python";
  const result = spawnSync(python, ["-I", "-X", "utf8", "-c", archiveProgram, action, zipPath], {
    input, maxBuffer: 64 * 1024 * 1024,
  });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(result.stderr.toString("utf8").trim() || "Could not process guide ZIP");
  return result.stdout;
}

function sha256(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function portableNames(names) {
  const directories = new Map();
  const leaves = new Set();
  for (const name of names) {
    if (typeof name !== "string") throw new TypeError("Guide package names must be strings");
    const parts = name.split("/");
    for (const part of parts) {
      if (!part || part === "." || part === ".." || /[<>:"\\|?*\x00-\x1f]|[. ]$/.test(part)
          || /^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)/i.test(part)) {
        throw new Error("Invalid guide package path: " + name);
      }
    }
    for (let length = 1; length <= parts.length; length++) {
      const spelling = parts.slice(0, length).join("/");
      const folded = spelling.normalize("NFC").toLowerCase();
      const earlier = directories.get(folded);
      if ((earlier && earlier !== spelling) || leaves.has(folded) || (earlier && length === parts.length)) {
        throw new Error("Conflicting guide package path: " + name);
      }
      directories.set(folded, spelling);
      if (length === parts.length) leaves.add(folded);
    }
  }
  return new Set([...directories].filter(([name]) => !leaves.has(name)).map(([, spelling]) => spelling));
}

function prepare(root, files) {
  if (!(files instanceof Map)) throw new TypeError("files must be a Map of package paths to Buffers");
  const entries = new Map(files);
  if (!entries.has("LICENSE")) entries.set("LICENSE", fs.readFileSync(path.join(root, "LICENSE")));
  if (!entries.has("README.md")) {
    entries.set("README.md", Buffer.from(
      "# Ngram Dynamics\n\n[Open the offline reading index](index.html)\n\n"
      + "[Project repository](" + repository + ") and linked manuals require an internet connection.\n",
    ));
  }
  for (const [file, title] of [["usage-frequency", "Usage Frequency"], ["temporal-rank", "Temporal Rank Dynamics"]]) {
    const name = "docs/" + file + ".md";
    if (!entries.has(name)) {
      entries.set(name, Buffer.from("[" + title + " on GitHub](" + repository + "/blob/main/" + name + ")\n"));
    }
  }
  if (!entries.has("index.html") || !entries.has("docs/i18n/index.html")) {
    throw new Error("Guide package requires both index.html and docs/i18n/index.html");
  }
  portableNames(entries.keys());
  for (const [name, bytes] of entries) {
    if (!Buffer.isBuffer(bytes)) throw new TypeError("Guide package entry must be a Buffer: " + name);
  }
  return entries;
}

function lstat(file) {
  return fs.lstatSync(file, { throwIfNoEntry: false });
}

function readDirectory(root, directory, create) {
  const relative = path.relative(root, directory);
  let current = root;
  for (const part of relative.split(path.sep)) {
    current = path.join(current, part);
    const info = lstat(current);
    if (!info && create) {
      fs.mkdirSync(current);
    } else if (!info?.isDirectory() || info.isSymbolicLink()) {
      throw new Error("Guide output parent must be a real directory: " + current);
    }
  }
}

function verifyDirectory(outDir, expected) {
  const directories = portableNames(expected.keys());
  const remaining = new Set(expected.keys());

  function walk(relative) {
    for (const item of fs.readdirSync(path.join(outDir, relative))) {
      const name = path.posix.join(relative, item);
      const full = path.join(outDir, name);
      const info = lstat(full);
      if (info?.isDirectory() && !info.isSymbolicLink() && directories.has(name)) {
        walk(name);
      } else if (info?.isFile() && !info.isSymbolicLink() && expected.has(name)) {
        if (sha256(fs.readFileSync(full)) !== expected.get(name)) {
          throw new Error("Packaged file was edited: " + name);
        }
        remaining.delete(name);
      } else {
        throw new Error("Unexpected existing item in guide package: " + name);
      }
    }
  }

  walk("");
  if (remaining.size) throw new Error("Missing packaged file: " + remaining.values().next().value);
}

function verifyOutputs(outDir, zipPath, check) {
  const folder = lstat(outDir);
  const zip = lstat(zipPath);
  if (!folder && !zip && !check) return false;
  if (!folder?.isDirectory() || folder.isSymbolicLink() || !zip?.isFile() || zip.isSymbolicLink()) {
    throw new Error("Expected a guide package directory and ZIP with no filesystem links");
  }
  return true;
}

function install(entries, zipBytes, outDir, zipPath, previous) {
  const parent = fs.realpathSync(path.dirname(outDir));
  const staging = fs.mkdtempSync(path.join(parent, ".ngram-guides-"));
  const stagedDir = path.join(staging, "new");
  const stagedZip = path.join(staging, "new.zip");
  const completed = [];
  let recovered = true;

  function move(source, destination) {
    fs.renameSync(source, destination);
    completed.push([source, destination]);
  }

  try {
    fs.mkdirSync(stagedDir);
    for (const [name, bytes] of entries) {
      const file = path.join(stagedDir, name);
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, bytes, { flag: "wx" });
    }
    fs.writeFileSync(stagedZip, zipBytes, { flag: "wx" });
    if (previous) {
      move(outDir, path.join(staging, "old"));
      move(zipPath, path.join(staging, "old.zip"));
    }
    move(stagedDir, outDir);
    move(stagedZip, zipPath);
  } catch (error) {
    try {
      for (const [source, destination] of completed.reverse()) fs.renameSync(destination, source);
    } catch (rollbackError) {
      recovered = false;
      throw new AggregateError([error, rollbackError], "Could not restore the prior guide package. Recovery files: " + staging);
    }
    throw error;
  } finally {
    if (recovered && path.dirname(fs.realpathSync(staging)) === parent) {
      fs.rmSync(staging, { recursive: true });
    }
  }
}

/**
 * Build or verify one offline package using the repository-relative paths supplied by the site builder.
 * outDir defaults to build/ngram-dynamics-guides. Its sibling ZIP uses the same path plus ".zip".
 * check compares both artifacts with the proposed input and makes no filesystem writes.
 */
module.exports = function packageGuides(root, files, options = {}) {
  if (!path.isAbsolute(root)) throw new TypeError("Guide package root must be an absolute path");
  const originalRoot = path.resolve(root);
  const outDir = path.resolve(originalRoot, options.outDir ?? "build/ngram-dynamics-guides");
  const relative = path.relative(path.join(originalRoot, "build"), outDir);
  if (!relative || relative === ".." || relative.startsWith(".." + path.sep) || path.isAbsolute(relative)) {
    throw new Error("Guide package output must be contained in the repository build directory");
  }
  portableNames([relative.split(path.sep).join("/")]);
  const realRoot = fs.realpathSync(originalRoot);
  if (path.relative(realRoot, originalRoot)) throw new Error("Guide package root must resolve without filesystem links");
  const zipPath = outDir + ".zip";
  const entries = prepare(realRoot, files);
  const encoded = JSON.stringify(Object.fromEntries([...entries].map(([name, bytes]) => [name, bytes.toString("base64")])));
  const zipBytes = archive("create", zipPath, encoded);
  const check = options.check === true;
  readDirectory(realRoot, path.dirname(outDir), !check);

  if (check) {
    verifyOutputs(outDir, zipPath, true);
    verifyDirectory(outDir, new Map([...entries].map(([name, bytes]) => [name, sha256(bytes)])));
    if (!fs.readFileSync(zipPath).equals(zipBytes)) throw new Error("Guide ZIP differs from the proposed package");
  } else {
    const lock = outDir + ".lock";
    const handle = fs.openSync(lock, "wx");
    try {
      const previous = verifyOutputs(outDir, zipPath, false);
      if (previous) {
        const hashes = new Map(Object.entries(JSON.parse(archive("inspect", zipPath))));
        verifyDirectory(outDir, hashes);
      }
      install(entries, zipBytes, outDir, zipPath, previous);
    } finally {
      fs.closeSync(handle);
      fs.unlinkSync(lock);
    }
  }
  return { outDir, zipPath, fileCount: entries.size, sha256: sha256(zipBytes) };
};
