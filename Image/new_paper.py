"""Preview or create one Image project and register it in the paper catalog."""
import argparse
import json
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "catalog.json"
FOLDERS = ("code", "analysis", "data", "results", "images", "web")


def main():
    parser = argparse.ArgumentParser(description="预览论文目录。添加 --create 才会写入。")
    parser.add_argument("slug", help="稳定的英文短名，如 example-2026")
    parser.add_argument("--name", required=True, help="显示名称")
    parser.add_argument("--title", required=True, help="论文标题")
    parser.add_argument("--paper", required=True, help="论文的 HTTPS 链接")
    parser.add_argument("--tag", action="append", default=[], help="标签，可重复指定")
    parser.add_argument("--summary", default="正在整理复现范围与评测协议。")
    parser.add_argument("--create", action="store_true", help="创建目录并登记元信息")
    if len(sys.argv) == 1:
        parser.print_help()
        return
    args = parser.parse_args()

    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.slug) or re.fullmatch(
        r"con|prn|aux|nul|com[1-9]|lpt[1-9]|template|assets|site", args.slug
    ):
        parser.error("请用小写英文字母、数字和单个连字符分隔的非保留目录名。")
    for field in (args.name, args.title, args.summary, *args.tag):
        if not field.strip() or not field.isprintable():
            parser.error("名称、标题、简介与标签必须是非空的单行文字。")
    url = urlsplit(args.paper)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or any(c.isspace() or c in '<>"' for c in args.paper)):
        parser.error("请使用公开的 HTTPS 论文链接。")

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    folder = ROOT / args.slug
    if (folder.exists() or folder.is_symlink()
            or any(item["slug"] == args.slug for item in catalog["papers"])):
        parser.error("目录或登记项已存在，未作更改。")
    entry = dict(slug=args.slug, name=args.name, title=args.title, paper=args.paper,
                 summary=args.summary, status="准备中", tags=list(dict.fromkeys(args.tag)), links=[])
    if not args.create:
        print(json.dumps(entry, ensure_ascii=False, indent=2))
        print(f"预览 Image/{args.slug}/，加入 --create 后写入。")
        return

    template = (ROOT / "template" / "README.md").read_text(encoding="utf-8")
    template = template.replace("{{slug}}", args.slug).replace("{{paper}}", f"<{args.paper}>")
    template = template.replace("{{title}}", args.title).replace("{{name}}", args.name)
    catalog["papers"].append(entry)
    folder.mkdir()
    (folder / "README.md").write_text(template, encoding="utf-8")
    for part in FOLDERS:
        (folder / part).mkdir()
        (folder / part / ".gitkeep").touch()
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=ROOT, delete=False) as tmp:
        json.dump(catalog, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    Path(tmp.name).replace(CATALOG)
    print(f"已创建 Image/{args.slug}/ 并登记。请填写 README.md。")


if __name__ == "__main__":
    main()
