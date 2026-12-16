# Inns Japanese Love

`https://innsjapaneselove.com/` のソース。日本の小さな宿を、Google マップの日本語のクチコミを読んで英語で紹介する。

- `data/site.json` サイトの名前・公開したか（`launched`）
- `data/areas/*.json` 場所ごとの宿（`status: ready` の宿だけページになる）
- `scripts/build.py` ページを作る（`_site/`）
- `site/assets/` CSS・アイコン
- 決まりは `CLAUDE.md`
