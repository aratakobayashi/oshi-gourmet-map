"""
fetch_video_meta.py
店のページの構造化データ（VideoObject）用に、店に付いている YouTube 動画の公開日・長さ・題名を
YouTube Data API（videos.list）から取り、_data/yt_meta.json（動画ID → [公開日時, 長さ(ISO8601), 題名, チャンネル名]）に書く。2026-12-11〜。

- まだ取っていない動画だけ読む（何度実行しても同じ。--all で全部読み直す）
- 非公開・削除で返ってこない動画は null にして、次からは読まない（VideoObject は出さない）
- YOUTUBE_API_KEY がなければ何もしない（build_pages.sh から呼ぶため。キーはログに出さない）
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, '_data', 'yt_meta.json')


def main():
    key = os.environ.get('YOUTUBE_API_KEY')
    if not key:
        print('fetch_video_meta: YOUTUBE_API_KEY がないので飛ばしました')
        return
    shops = json.load(open(os.path.join(ROOT, 'data', 'shops.json'), encoding='utf-8'))
    meta = {} if '--all' in sys.argv or not os.path.exists(OUT) else json.load(open(OUT, encoding='utf-8'))
    ids = sorted({s['youtube_id'] for s in shops if s.get('youtube_id') and len(s['youtube_id']) == 11} - set(meta))
    got = 0
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        q = urllib.parse.urlencode({'part': 'snippet,contentDetails', 'id': ','.join(chunk), 'key': key, 'maxResults': 50})
        try:
            with urllib.request.urlopen('https://www.googleapis.com/youtube/v3/videos?' + q, timeout=30) as r:
                items = json.load(r).get('items', [])
        except Exception as e:  # キーを含むURLは出さない
            print(f'fetch_video_meta: 読めませんでした（{type(e).__name__}）。ここまでを保存します')
            break
        found = {it['id']: it for it in items}
        for vid in chunk:
            it = found.get(vid)
            if it:
                sn = it['snippet']
                meta[vid] = [sn.get('publishedAt'), it['contentDetails'].get('duration'), sn.get('title'), sn.get('channelTitle')]
                got += 1
            else:
                meta[vid] = None
        time.sleep(0.2)
    with open(OUT, 'w', encoding='utf-8') as fp:
        json.dump(meta, fp, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(f'fetch_video_meta: 新しく {len(ids)}本を確認（取れた {got}本）／合計 {sum(1 for v in meta.values() if v)}本')


if __name__ == '__main__':
    main()
