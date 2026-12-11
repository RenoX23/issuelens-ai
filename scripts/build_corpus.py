"""Build a reviewable React documentation corpus from a pinned archive."""

import hashlib
import json
import re
import tarfile
from pathlib import Path

REVISION = "3d9862bce9612a3aefb110d6e1f623e907e8bce2"
ARCHIVE_SHA256 = "dbfc174817103e03a923dfd9a2fe126faeda8b4d33d153d052a94081791931e0"
PREFIX = f"react.dev-{REVISION}/src/content/"


def build(archive: Path, output: Path) -> None:
    """Extract prose paragraphs with exact repository paths and line numbers."""
    archive_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    if archive_hash != ARCHIVE_SHA256:
        raise ValueError("Documentation archive hash mismatch")
    passages = []
    with tarfile.open(archive, "r:gz") as bundle:
        members = sorted(bundle.getmembers(), key=lambda member: member.name)
        for member in members:
            if not member.isfile() or not member.name.startswith(PREFIX):
                continue
            relative = member.name[len(PREFIX) :]
            if not relative.endswith(".md") or not relative.startswith(
                ("learn/", "reference/")
            ):
                continue
            source = bundle.extractfile(member)
            if source is None:
                continue
            lines = source.read().decode("utf-8").splitlines()
            path = "src/content/" + relative
            fenced = False
            for number, line in enumerate(lines, start=1):
                stripped = line.strip()
                if stripped.startswith("```"):
                    fenced = not fenced
                    continue
                if (
                    fenced
                    or len(stripped) < 45
                    or stripped.startswith(
                        ("<", "import ", "export ", "---", "#", "|", "{", "}")
                    )
                ):
                    continue
                text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", stripped)
                if len(text) < 45:
                    continue
                passages.append(
                    {
                        "id": f"{path}:{number}",
                        "path": path,
                        "line": number,
                        "excerpt": text[:1200],
                        "source": f"https://github.com/reactjs/react.dev/blob/{REVISION}/{path}#L{number}",
                    }
                )
    if not passages:
        raise ValueError("No documentation passages were found.")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {
                "revision": REVISION,
                "archive_sha256": archive_hash,
                "passages": passages,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    build(Path("data/raw/react-docs.tar.gz"), Path("data/react-corpus.json"))
