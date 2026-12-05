# 公開手順（GitHub Pages）

## 決めたこと（2026-12-05）
- 公開先: GitHub Pages（無料・誰でも閲覧可）。リポジトリは公開にする（データCSVと出典も公開される）。
- 未対応自治体の要望記録: Google フォーム（外部受付）。名前・コード・日付だけを送る。

## 公開する手順（あなたが行う）
1. GitHub で公開リポジトリを作り、このフォルダを push する（`site/data/*.json` は生成済みでコミット済み）。
2. リポジトリの Settings → Pages → Source を「GitHub Actions」にする。
3. main に push すると `.github/workflows/pages.yml` が、公開前チェック（`check_release.py`）に通ったときだけ公開する。URL は Actions の結果に出る。

## 要望の受け口（Google フォーム）
1. Google フォームを作り、短文の質問を3つ作る（自治体コード／自治体名／日付）。
2. フォームの「回答の事前入力リンクを取得」で、各質問の `entry.数字` を調べる。
3. 送信先は、フォームの公開URLの末尾 `/viewform` を `/formResponse` に変えたもの。
4. `site/config.json` を埋める。
```json
{"requestEndpoint": "https://docs.google.com/forms/d/e/＜フォームID＞/formResponse",
 "requestFields": {"muni_code": "entry.111", "name": "entry.222", "day": "entry.333"}}
```
5. `requestEndpoint` が空のあいだは、何も送られない（動作に影響なし）。

## データを更新するとき
`PYTHONPATH=. python3 scripts/check_release.py --today <今日>` が OK になってから、
`PYTHONPATH=. python3 scripts/build_site_data.py --raw data/raw/N03-21_210101.json --today <今日>` で `site/data` を作り直して push する。
境界データ（`data/raw`）は GitHub 上にないので、作り直しは手元（または Colab）で行う。

## 公開前に必ず確認
- 実ブラウザで地図が出ること（開発環境では確認できていない）。
- 世田谷区の未就学児の国保均等割5割軽減の根拠、川崎市の令和8年9月以降の保育料表。
