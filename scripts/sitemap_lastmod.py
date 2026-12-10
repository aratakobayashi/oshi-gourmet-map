"""
sitemap_lastmod.py
サイトマップの更新日（lastmod）を作る。2026-12-11〜。

- ページの元ファイル（_shop_pages・_list_pages・_group_pages・_area_pages・_posts・_guides）の中身のハッシュを
  scripts/lastmod_state.json に覚えておき、中身が変わったファイル・新しいファイルだけ今日（日本時間）の日付にする
- 記事・ガイドは front matter の last_modified_at（なければ date）を優先する
- 結果は _data/lastmod.json（"<元ファイルの相対パス>" → "YYYY-MM-DD"）。サイトマップ（sitemaps/*.xml）が読む
- git の履歴が浅いところ（Actions）でも動くよう、履歴ではなくハッシュで比べる。何度実行しても同じ
- build_pages.sh の最後（ページを全部作ったあと）に実行する
"""
import datetime
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, 'scripts', 'lastmod_state.json')
OUT = os.path.join(ROOT, '_data', 'lastmod.json')
DIRS = ['_shop_pages', '_list_pages', '_group_pages', '_area_pages', '_posts', '_guides']


def fm_date(text, key):
    m = re.search(rf'^{key}:\s*[\'"]?(\d{{4}}-\d{{2}}-\d{{2}})', text, re.M)
    return m.group(1) if m else None


def main():
    jst = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
    today = jst.strftime('%Y-%m-%d')
    state = json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}
    new_state, out, changed = {}, {}, 0
    for d in DIRS:
        base = os.path.join(ROOT, d)
        if not os.path.isdir(base):
            continue
        for f in sorted(os.listdir(base)):
            if not (f.endswith('.md') or f.endswith('.html')):
                continue
            rel = f'{d}/{f}'
            text = open(os.path.join(base, f), encoding='utf-8').read()
            h = hashlib.sha1(text.encode('utf-8')).hexdigest()[:10]
            old = state.get(rel)
            date = old[1] if old and old[0] == h else today
            if not old or old[0] != h:
                changed += 1
            if d in ('_posts', '_guides'):
                date = fm_date(text, 'last_modified_at') or fm_date(text, 'date') or (f[:10] if d == '_posts' else date)
            new_state[rel] = [h, date]
            out[rel] = date
    with open(STATE, 'w', encoding='utf-8') as fp:
        json.dump(new_state, fp, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    with open(OUT, 'w', encoding='utf-8') as fp:
        json.dump(out, fp, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(f'sitemap_lastmod: {len(out)}ファイル（中身が変わった・新しい {changed}）')


if __name__ == '__main__':
    main()
