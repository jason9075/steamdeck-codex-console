from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


root = Path(__file__).resolve().parent
output = root / "out" / "codex-controls.zip"
output.parent.mkdir(exist_ok=True)
with ZipFile(output, "w", ZIP_DEFLATED) as archive:
    for name in ("plugin.json", "package.json", "main.py", "dist/index.js", "dist/index.js.map"):
        archive.write(root / name, f"codex-controls/{name}")
    for name in ("LICENSE", "README.md"):
        archive.write(root.parent.parent / name, f"codex-controls/{name}")
print(output)
