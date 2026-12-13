"""Build EPUBs from Markdown sources and an explicit edition manifest."""
import argparse, json, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path

filter_path = Path(__file__).resolve().with_name("reduce_links.lua")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source-repo", type=Path, help="Git repository for optional anchor rows")
parser.add_argument("--manifest", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
if not shutil.which("pandoc"):
    parser.error("Pandoc is not on PATH")
root = args.manifest.resolve().parent
m = json.loads(args.manifest.read_text(encoding="utf-8"))
if not m["rows"] or len({x["row"] for x in m["rows"]}) != len(m["rows"]):
    parser.error("Manifest must contain one or more unique rows")
args.out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix="after-hours-") as req:
    for x in m["rows"]:
        if type(x["seq"]) is not int or type(x["row"]) is not int:
            raise ValueError("Expected integer row and sequence numbers")
        key = f'{x["seq"]:02}-r{x["row"]}'
        loc = root / ("anchors" if x["anchor"] else "editions") / (key + ".md")
        text = loc.read_text(encoding="utf-8")
        if x["anchor"]:
            if args.source_repo is None:
                parser.error("Anchor rows require --source-repo")
            pin = x["sourceBlob"]
            if not re.fullmatch("[0-9a-f]{40}", pin):
                raise ValueError("Not a pinned source blob")
            raw = subprocess.check_output(["git", "-C", str(args.source_repo), "cat-file", "blob", pin]).decode("utf-8")
            # Keep the body; remove a front matter block only, to avoid
            # replacing the new draft's metadata. Leave everything else.
            raw = re.sub(r"\A---\r?\n.*?\r?\n---(?:\r?\n|$)", "", raw, count=1, flags=re.S)
            jacket = text.split("## Treatment", 1)[0]
            text = jacket + "\n# Book text\n\n" + raw + f'\n\n[The longer version]({x["t2"]})\n'
        src = Path(req) / (key + ".md")
        src.write_text(text, encoding="utf-8")
        out = args.out / (key + ".epub")
        subprocess.run(["pandoc", str(src), "--toc", "--standalone", "--from=markdown+raw_html", "--to=epub3",
                        "--metadata", f'title:{x["title"]}', "--metadata", "lang:en",
                        "--metadata", "description:Locally rendered reading edition",
                        "--lua-filter", str(filter_path), "--epub-cover-image", str(root / x["cover"]), "-o", str(out)], check=True)
        with zipfile.ZipFile(out) as z:
            assert z.testzip() is None and z.read("mimetype") == b"application/epub+zip"
            assert any(n.endswith("nav.xhtml") for n in z.namelist())
            assert any(n.endswith(".svg") for n in z.namelist())
        print(f"PASS {key} ({out.stat().st_size} bytes)")
