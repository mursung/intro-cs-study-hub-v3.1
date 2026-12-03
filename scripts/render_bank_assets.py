"""Rebuild source crops when needed; optional deps: pypdfium2 and Pillow.

Usage: python scripts/render_bank_assets.py --pdf /path/to/IntroCSTestBank.pdf
Regular imports and the Flask application do not depend on these libraries.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description="按已审核坐标重建原题及参考答案图片")
    parser.add_argument("--pdf", type=Path, required=True)
    args = parser.parse_args()
    try:
        import pypdfium2 as pdfium
        from PIL import ImageOps
    except ImportError:
        parser.error("图片重建工具需要 pypdfium2 和 Pillow；普通网站运行不需要安装它们。")
    manifest = json.loads((ROOT / "data/full-bank/manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(args.pdf.read_bytes()).hexdigest() != manifest["sha256"]:
        parser.error("源 PDF 与已审核版本不一致；不能沿用裁切坐标。")
    regions = json.loads((ROOT / "data/full-bank/source-regions.json").read_text(encoding="utf-8"))
    policy = json.loads((ROOT / "data/full-bank/asset-policy.json").read_text(encoding="utf-8"))
    retained = set(policy["retained_assets"])
    output = ROOT / "static/bank"
    output.mkdir(parents=True, exist_ok=True)
    pdf = pdfium.PdfDocument(str(args.pdf))
    cache = {}

    def page_image(index):
        if index not in cache:
            if len(cache) >= 4:
                cache.pop(next(iter(cache))).close()
            page = pdf[index]
            bitmap = page.render(scale=2)
            cache[index] = bitmap.to_pil().copy().convert("RGB")
            bitmap.close()
            page.close()
        return cache[index]

    for question_id, kinds in regions.items():
        if not re.fullmatch(r"q-ch\d{2}-[A-Za-z0-9_-]+", question_id):
            parser.error("原题坐标中存在非法题号")
        for kind, segments in kinds.items():
            if kind not in {"prompt", "answer"}:
                parser.error("未知图片种类")
            for n, segment in enumerate(segments, 1):
                filename = f"bank/{question_id}-{kind}-{n}.png"
                if filename not in retained:
                    continue
                im = page_image(segment["page"] - 1).crop(tuple(int(x * 2) for x in segment["box"]))
                bbox = ImageOps.invert(im.convert("L")).point(lambda x: 255 if x > 20 else 0).getbbox()
                if not bbox:
                    continue
                cropped = im.crop((max(0, bbox[0] - 10), max(0, bbox[1] - 8),
                                   min(im.width, bbox[2] + 10), min(im.height, bbox[3] + 8)))
                cropped.save(ROOT / "static" / filename, optimize=True)
    for index, box, filename in (
        (9, (82, 110, 599, 727), "language-table-1.png"),
        (10, (82, 70, 599, 125), "language-table-2.png"),
    ):
        page_image(index).crop(tuple(int(x * 2) for x in box)).save(output / filename, optimize=True)
    for im in cache.values():
        im.close()
    pdf.close()
    print("原题与参考答案图片已重建。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
