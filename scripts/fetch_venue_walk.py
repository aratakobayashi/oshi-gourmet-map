"""
fetch_venue_walk.py
会場から近い宿までの「歩く道のりと時間」を _data/venue_walk.json に書く（会場のホテルのページ用）。
{会場: {"at": 日付, "w": {楽天の宿番号: [道のりm, 徒歩の分]}}}

- FOSSGIS の経路サービス routing.openstreetmap.de（OSRM・OpenStreetMap の道路）を使う。
  決まり: 1秒に1回まで・大量に使わない・出典の表示。会場1つにつき1回だけ読む（全会場で約90回）
- fetch_venue_hotels.py で宿を取り直したあとに実行 → venue_hotels_page.py
- 使い方: python scripts/fetch_venue_walk.py <会場> … / --all（まだない宿がある会場だけ） / --all --force
"""
import datetime
import json
import math
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, '_data/venue_walk.json')


def no(h):
    return re.search(r'f_no%3D(\d+)', h['u']).group(1)


def main():
    J = lambda p: json.load(open(os.path.join(ROOT, p), encoding='utf-8'))
    venues, hotels = J('_data/venues.json'), J('_data/venue_hotels.json')
    out = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    keys = sorted(hotels) if '--all' in sys.argv else [a for a in sys.argv[1:] if not a.startswith('--')]
    for k in keys:
        hs = [h for h in hotels[k].get('all') or [] if h.get('la') and h.get('lo')]
        if not hs or ('--force' not in sys.argv and all(no(h) in out.get(k, {}).get('w', {}) for h in hs)):
            continue
        v = venues[k]
        pts = ';'.join([f'{v["lng"]},{v["lat"]}'] + [f'{h["lo"]},{h["la"]}' for h in hs])
        url = f'https://routing.openstreetmap.de/routed-foot/table/v1/foot/{pts}?sources=0&annotations=distance,duration'
        req = urllib.request.Request(url, headers={'User-Agent': 'venue-hotel-walk/1.0'})
        d = json.load(urllib.request.urlopen(req, timeout=40))
        w = {}
        for h, m, s, p in zip(hs, d['distances'][0][1:], d['durations'][0][1:], d['destinations'][1:]):
            # 道が見つからない・宿の位置が道から遠い・直線距離より短い（位置のずれ）ものは出さない
            if m is None or p['distance'] > 150 or m < h['m'] * 0.7:
                continue
            w[no(h)] = [round(m), math.ceil(s / 60)]
        out[k] = {'at': datetime.date.today().isoformat(), 'w': w}
        print(k, f'{len(w)}/{len(hs)}軒', '会場の点と道', round(d['sources'][0]['distance']), 'm', flush=True)
        json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        time.sleep(1.5)


if __name__ == '__main__':
    main()
