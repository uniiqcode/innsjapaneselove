"""写真の縮小版（一覧のページ用）を site/photos/thumbs/ に作る。

写真を足した時に手で1回動かす（Pillow が要る。ページを作る build.py は Pillow なしで動く）。
縮小版も Exif を付けずに保存する。
"""
import glob
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZE = (240, 180)  # 画面では 120×90 で出す（スマホの細かい画面でもぼけないように2倍）


def main():
    out_dir = os.path.join(ROOT, "site", "photos", "thumbs")
    os.makedirs(out_dir, exist_ok=True)
    for src in sorted(glob.glob(os.path.join(ROOT, "site", "photos", "*.jpg"))):
        im = Image.open(src).convert("RGB")
        im.thumbnail(SIZE, Image.LANCZOS)
        im.save(os.path.join(out_dir, os.path.basename(src)), quality=82, progressive=True)
        print(os.path.basename(src))


if __name__ == "__main__":
    main()
