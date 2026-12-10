#!/bin/bash
# build_pages.sh
# データ更新後に実行するページ生成パイプライン
#
# 使い方:
#   bash scripts/build_pages.sh
#   bash scripts/build_pages.sh --push   # git pushまで自動実行
#   bash scripts/build_pages.sh --no-commit  # ページを作るだけ（git add/commit しない。週1回の自動更新が使う）

set -e

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_DIR"

echo "=== ① お店個別ページ生成 ==="
python scripts/generate_shop_pages.py

echo ""
echo "=== ② グループ×ジャンル一覧ページ生成 ==="
python scripts/generate_list_pages.py

echo ""
echo "=== ③ 一覧・近くの店・検索用データ生成（_data/*.json と data/explore.json） ==="
python scripts/build_site_data.py
python scripts/refresh_group_titles.py
python scripts/page_facts.py  # グループ・一覧ページの数字の要点・FAQ・タイトル（_data/page_facts.json。refresh_group_titles のあと）
python scripts/area_pages.py  # グループ×エリアの一覧（_area_pages/・_data/area_ix.json。page_facts のあと）
python scripts/enrich_rows.py >/dev/null  # まとめ記事のお店の行に、頼んだ物・座った席を書き足す（何度実行しても同じ）

python scripts/fetch_video_meta.py  # 店の動画の公開日・長さ（_data/yt_meta.json。新しい動画だけ。YOUTUBE_API_KEY がなければ飛ばす）
python scripts/sitemap_lastmod.py  # サイトマップの更新日（_data/lastmod.json。中身が変わったページだけ今日の日付。ページを全部作ったあと）

echo ""
echo "=== ③' 特集記事の店舗IDの確認（shops.json にないIDがあれば表示。直すときは --fix） ==="
python scripts/check_articles.py

if [[ "$1" == "--no-commit" ]]; then
  echo ""
  echo "✓ 完了: ページを作りました（--no-commit のため git には触れていません）"
  exit 0
fi

echo ""
echo "=== ④ git add ==="
git add _shop_pages/ _list_pages/ _group_pages/ _area_pages/ _data/ data/explore.json scripts/lastmod_state.json

# 変更がある場合のみコミット
if git diff --cached --quiet; then
  echo "変更なし。コミットをスキップします。"
else
  echo ""
  echo "=== ⑤ git commit ==="
  git commit -m "build: ページ自動生成（shop_pages + list_pages）

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"

  if [[ "$1" == "--push" ]]; then
    echo ""
    echo "=== ⑥ git push ==="
    git push
    echo ""
    echo "✓ 完了: ビルド＆プッシュしました"
  else
    echo ""
    echo "✓ 完了: コミットしました（pushはまだです）"
    echo "  push するには: git push"
  fi
fi
