"""Run each HK suite in its own Kodi stub environment and record every test."""
import argparse
import ast
import csv
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "plugin.video.hlemistkino"
LEGACY = set("intro intro_osd intro_visibility_0495 profile_ui profile_ui_482 reverse_audit stability_0493".split())


def package(out):
    source = ROOT / "source" / PLUGIN
    version = ET.parse(source / "addon.xml").getroot().attrib["version"]
    target = out / (PLUGIN + "-" + version + ".zip")
    paths = sorted(p for p in source.rglob("*") if p.is_file() and "__pycache__" not in p.parts
                   and p.suffix not in (".pyc", ".pyo"))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in paths:
            if path.suffix == ".py":
                ast.parse(path.read_bytes(), str(path))
            if path.suffix == ".xml":
                ET.parse(path)
            info = zipfile.ZipInfo(path.relative_to(source.parent).as_posix())
            info.external_attr = 0o100644 << 16
            z.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(target) as z:
        if z.testzip() or any(z.read(p.relative_to(source.parent).as_posix()) != p.read_bytes() for p in paths):
            raise ValueError("ZIP mismatch")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (out / "SHA256.txt").write_text(digest + "  " + target.name + "\n")
    return target


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "audit-output")
    parser.add_argument("--legacy", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    label = "historical" if args.legacy else "current"
    version = ET.parse(ROOT / "source" / PLUGIN / "addon.xml").getroot().get("version")
    release_specific = {"test_release_0626.py": "0.6.2.6", "test_release_06211.py": "0.6.2.11"}
    suites = sorted(p for p in (ROOT / "tests").glob("test_*.py")
                    if (p.stem[5:] in LEGACY) == args.legacy
                    and release_specific.get(p.name, version) == version)
    passed = failed = 0
    with tempfile.TemporaryDirectory() as tmp, (args.out / (label + ".csv")).open(
            "w", encoding="utf-8-sig", newline="") as file:
        csvout = csv.writer(file)
        csvout.writerow(["ID", "Postup", "Očekáváno", "Skutečnost", "Stav"])
        with zipfile.ZipFile(package(args.out)) as z:
            z.extractall(tmp)
        for suite in suites:
            command = [sys.executable, "-B", str(suite), str(Path(tmp) / PLUGIN), "-v"]
            run = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, timeout=120)
            (args.out / (suite.stem + ".log")).write_text(run.stdout, encoding="utf-8")
            cases = re.findall(r"^(test\w+) \(([^)]+)\)(?:\n)?[^\n]*?\.\.\. (ok|FAIL|ERROR|skipped.*)$", run.stdout, re.M)
            count = re.search(r"Ran (\d+) tests?", run.stdout)
            if not cases or not count or len(cases) != int(count[1]) or (run.returncode and all(c[2]=="ok" for c in cases)):
                print(suite.name, "Incomplete report", len(cases), count and count[1],run.stdout[-350:])
                failed += 1
            descriptions = {node.name:ast.get_docstring(node) for node in ast.walk(ast.parse(suite.read_bytes()))
                            if isinstance(node,ast.FunctionDef) and node.name.startswith("test_")}
            for name, cls, result in cases:
                test_id = suite.stem + "." + cls.replace("__main__.", "").split(".")[0] + "." + name
                csvout.writerow([test_id, "python -B tests/" + suite.name + " <plugin> -v (" + name + ")",
                                 descriptions.get(name) or "Ověřit " + name[5:].replace("_"," "), result,
                                 "PASS" if result == "ok" else "NEPROVEDENO" if result.startswith("skipped") else "FAIL"])
                passed += result == "ok"
                failed += result != "ok"
            print(suite.name, len(cases), run.returncode)
    print(label, "PASS", passed, "non-pass / reporting errors", failed)
    if failed or not passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
