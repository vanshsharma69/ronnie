from importlib.metadata import distributions
from pathlib import Path
import shutil
import re

rows = [
    "# Build environment inventory",
    "",
    "Includes developer tools. See THIRD_PARTY_NOTICES.md and licenses/.",
    "",
    "| Package | Version | Declared license |",
    "|---|---|---|",
]
for dist in sorted(distributions(), key=lambda d: d.name.lower()):
    m = dist.metadata
    lic = (
        m.get("License-Expression")
        or m.get("License")
        or ", ".join(
            x.split(" :: ")[-1] for x in m.get_all("Classifier", []) if x.startswith("License ::")
        )
    )
    lic = (lic or "Check upstream").strip().splitlines()[0].replace("|", "/")
    rows.append(f"| {dist.name} | {dist.version} | {lic[:100]} |")
    for f in dist.files or []:
        if any(
            x in Path(f).name.lower() for x in ("license", "notice", "copying")
        ) and f.suffix not in (".py", ".pyc", ".pyd"):
            src = dist.locate_file(f)
            if src.is_file():
                path = Path("licenses") / dist.name / re.sub(r"[^a-zA-Z0-9_.-]", "_", str(f))
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, path)
Path("docs/DEPENDENCIES.md").write_text("\n".join(rows) + "\n", encoding="utf8")
