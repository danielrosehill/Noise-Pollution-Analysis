"""Compile a Typst document to PDF on Modal (never on the local machine).

MODAL_PROFILE=<profile> uvx modal run scripts/typst_modal.py --src <dir>/report.typ --out <dir>/report.pdf

Every .typ, .json, .png, .jpg, .svg, .csv file in the source file's folder is uploaded, so the
template can reference report.json and the chart images by relative name. Typst's bundled fonts
(Libertinus Serif etc.) are used. The image is a slim Debian with the `typst` PyPI package; first
run builds it (about 20 s), later runs are cached. Cost is a fraction of a cent per compile.
"""
import pathlib

import modal

app = modal.App("noise-report-typst", image=modal.Image.debian_slim().pip_install("typst"))
EXTS = {".typ", ".json", ".png", ".jpg", ".jpeg", ".svg", ".csv"}


@app.function(timeout=300)
def compile_typ(files: dict, main: str) -> bytes:
    import os
    import tempfile

    import typst

    d = tempfile.mkdtemp()
    for name, data in files.items():
        with open(os.path.join(d, name), "wb") as fh:
            fh.write(data)
    return typst.compile(os.path.join(d, main))


@app.local_entrypoint()
def main(src: str, out: str):
    p = pathlib.Path(src)
    files = {f.name: f.read_bytes() for f in p.parent.iterdir() if f.suffix.lower() in EXTS}
    pdf = compile_typ.remote(files, p.name)
    pathlib.Path(out).write_bytes(pdf)
    print("wrote", out, len(pdf), "bytes")
