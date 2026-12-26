"""Execute formal algorithm notebooks with a fresh kernel per method."""
import argparse
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter

ROOT = Path(__file__).resolve().parents[1]


def render(path, output, update=False):
    book = nbformat.read(path, as_version=4)
    nbformat.validate(book)
    NotebookClient(book, timeout=180, kernel_name="python3",
                   record_timing=False).execute(cwd=str(path.parent))
    nbformat.validate(book)
    html, _ = HTMLExporter(embed_images=True).from_notebook_node(book)
    output.mkdir(parents=True, exist_ok=True)
    (output / (path.stem + ".html")).write_text(html, encoding="utf-8")
    if update:
        nbformat.write(book, path)
    print(f"Verified {path.name}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("methods", nargs="*", help="Notebook stems, e.g. ls wls")
    cli.add_argument("--update", action="store_true", help="Refresh committed notebook outputs")
    args = cli.parse_args()
    folder = ROOT / "notebooks"
    methods = args.methods or sorted(p.stem for p in folder.glob("*.ipynb") if p.stem != "example")
    for method in methods:
        if not method.isidentifier():
            cli.error("Use a method name without the file extension")
        render(folder / f"{method}.ipynb", ROOT / "runs" / "reports", args.update)
