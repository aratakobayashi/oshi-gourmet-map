"""
venue_hotels_page.py
会場のホテルのページ（/guide/<会場>/hotels/。「東京ドーム ホテル」「京セラドーム 近く 泊まる」などの検索向け）を作る。
_guides/<会場>-hotels.html（guide_category: hotels・venue_key・permalink）と見出し画像 assets/img/guide/<会場>-hotels.webp。

- 宿のデータは _data/venue_hotels.json の all（scripts/fetch_venue_hotels.py。楽天トラベルの公式API）。
  載せるのは 宿名・会場からの直線距離・最寄り駅・宿が出しているアクセスの文（API の値のまま）・画像・楽天トラベルへのリンクだけ。
  料金・空室・口コミ点数・おすすめ順位・体験談は書かない
- 楽天の規約: APIのデータを出す箱（.vhotels）の中には楽天以外へのリンクを置かない（ページ内リンクも置かない）。
  じゃらんのボタンは別の箱。クレジットは公式のHTMLのまま。宿名・駅名・アクセスの文は改変しない
- 要点・FAQ・題名の数は、作ったときのデータから書く。宿のデータを取り直したら、このスクリプトも実行し直す（何度実行しても同じ。公開日は最初のまま）
- 見出し画像に Chromium が要る（scripts/render_png.js。venue_guide_images.py と同じ）。--no-thumb で画像を作らない
使い方: python scripts/venue_hotels_page.py <会場キー> … | --all   [--no-thumb]
"""
import datetime
import html
import json
import math
import os
import re
import subprocess
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import venue_guide_images as V  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()
WALK_MAX = 40    # これより長くかかる宿には徒歩の時間を出さない（電車・バスで行く距離）
MIN_HOTELS = 5   # これより少ない会場はページを作らない（会場ガイドの「会場から近い宿」で足りる）


def J(p):
    return json.load(open(os.path.join(ROOT, p), encoding='utf-8'))


def esc(s):
    return html.escape(s or '', quote=True)


def dist(m):
    return f'約{m / 1000:.1f}km' if m >= 1000 else f'約{m}m'


def old_date(key):
    p = os.path.join(ROOT, '_guides', f'{key}-hotels.html')
    if os.path.exists(p):
        m = re.search(r'^date: (\S+)', open(p, encoding='utf-8').read(), re.M)
        if m:
            return m.group(1).strip("'\"")
    return None


def sname(s):
    """記事の文（題名・要点・見出し）で使う駅名。APIの「春日（東京）」の区別の括弧を外し「駅」を付ける（宿の行はAPIの値のまま）"""
    return re.sub(r'（[^）]*）$', '', s) + '駅'


def hno(h):
    return re.search(r'f_no%3D(\d+)', h['u']).group(1)


def row(h, no=None):
    num = f'<i class="vhotels__no" aria-label="地図の{no}">{no}</i>' if no else ''
    img = (f'<img src="{esc(h["img"])}" alt="" width="56" height="56" loading="lazy" decoding="async">' if h.get('img')
           else '<span class="vhotels__ph" aria-hidden="true">🏨</span>')
    meta = (f'<b class="vhotels__walk">徒歩約{h["w"][1]}分</b>' if h.get('w') and h['w'][1] <= WALK_MAX else '') + dist(h['m']) + (f'・<span class="vhotels__sta">最寄り {esc(h["st"])}</span>' if h.get('st') else '')
    ac = f'<span class="vhotels__ac">{esc(h["ac"])}</span>' if h.get('ac') else ''
    return (f'    <li><a href="{esc(h["u"])}" target="_blank" rel="sponsored noopener" data-aff="rakuten">{num}{img}'
            f'<span class="vhotels__b"><b>{esc(h["n"])}</b><small>{meta}</small>{ac}</span>'
            f'<span class="vhotels__go" aria-hidden="true">楽天<br>トラベル</span></a></li>')


def hotel_map(key, v, allh):
    """会場と近くの宿（番号）・会場の公式の案内にある駅の位置の図（SVG）。宿の位置がない（取り直す前の）会場は作らない。
    道路は描かない位置関係の目安。番号は宿の一覧の番号と同じ（会場から近い順）"""
    MAXN = 15   # 宿が多い会場は番号が重なるので、近い15軒だけ
    pts = [(i + 1, h) for i, h in enumerate(allh) if h.get('la') and h.get('lo')][:MAXN]
    if len(pts) < 2:
        return ''
    import math
    vla, vlo = v['lat'], v['lng']
    kx = 111320 * math.cos(math.radians(vla))
    xy = lambda la, lo: ((lo - vlo) * kx, (vla - la) * 110540)   # m（東が+x、南が+y）
    sts = []
    p = os.path.join(ROOT, 'scripts/venue_data', key + '.json')
    if os.path.exists(p):
        sts = [x for x in J(f'scripts/venue_data/{key}.json').get('stations', []) if x.get('lat') and x.get('lng')]
    # 図の広さは会場から1.5km以内の宿と駅が入る大きさ。それより遠い宿は図のふちに置き、距離を書く
    near = [math.hypot(*xy(h['la'], h['lo'])) for _, h in pts]
    # 1.5km以内に宿の6割があれば、その宿が入る広さ。宿が会場から離れた街に集まる会場（盛岡など）は、近い15軒の8割が入る広さ（〜3km）
    inside = [d for d in near if d <= 1500]
    if len(inside) >= len(near) * 0.6:
        hx_ext = max(inside + [400])
    else:
        hx_ext = min(sorted(near)[max(0, -(-len(near) * 4 // 5) - 1)], 3000)
    ext = max([hx_ext] + [math.hypot(*xy(x['lat'], x['lng'])) for x in sts if math.hypot(*xy(x['lat'], x['lng'])) <= max(hx_ext * 1.4, 800)])
    W, H, pad = 420, 400, 34
    sc = (min(W, H) / 2 - pad) / (ext * 1.04)
    cx, cy = W / 2, H / 2
    P = lambda m: (cx + m[0] * sc, cy + m[1] * sc)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="sans-serif">',
         f'<rect width="{W}" height="{H}" fill="#F7F3EC"/>']
    hp = [P(xy(h['la'], h['lo'])) for _, h in pts]
    def crowd(x, y):
        return sum(1 for a, b2 in hp if abs(a - x) < 30 and abs(b2 - y) < 22)
    # 距離の円の文字は、宿の少ない斜めの向きに
    dg = min([(1, -1), (1, 1), (-1, 1), (-1, -1)], key=lambda q: sum(crowd(cx + q[0] * r * sc * .707, cy + q[1] * r * sc * .707) for r in (500, 1000)))
    for r in (500, 1000, 2000, 3000):
        if r <= ext * 1.04:
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * sc:.1f}" fill="none" stroke="#c9bfae" stroke-dasharray="4 4"/>')
            lab = f'{r // 1000}km' if r >= 1000 else f'{r}m'
            o.append(f'<text x="{cx + dg[0] * r * sc * 0.707:.1f}" y="{cy + dg[1] * r * sc * 0.707 + 4:.1f}" font-size="12" text-anchor="middle" fill="#8a7f6e" stroke="#F7F3EC" stroke-width="3" paint-order="stroke">{lab}</text>')
    boxes = []
    for x in sts:
        m = xy(x['lat'], x['lng'])
        if math.hypot(*m) > ext * 1.05:
            continue
        sx, sy = P(m)
        nm = V.esc(x['name'])
        tw = len(x['name']) * 12
        # 駅の名前は会場と反対の側に。図からはみ出すときは駅の下に、図の中におさめて置く
        if sx >= cx and sx + 9 + tw <= W - 4:
            tx, ty, anchor = sx + 9, sy + 4, 'start'
        elif sx < cx and sx - 9 - tw >= 4:
            tx, ty, anchor = sx - 9, sy + 4, 'end'
        else:
            tx, ty, anchor = min(max(sx, tw / 2 + 4), W - tw / 2 - 4), sy + 22, 'middle'
        x0 = tx if anchor == 'start' else (tx - tw if anchor == 'end' else tx - tw / 2)
        k = 0
        while any(x0 < b[2] and x0 + tw > b[0] and abs(ty - b[1]) < 15 for b in boxes) and k < 6:   # 駅の名前どうしが重なるときはずらす
            ty += 15 if sy >= cy else -15
            k += 1
        boxes.append((x0, ty, x0 + tw))
        o.append(f'<rect x="{sx - 6:.1f}" y="{sy - 6:.1f}" width="12" height="12" rx="2" fill="#fff" stroke="#3d3428" stroke-width="2"/>'
                 f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="12" text-anchor="{anchor}" fill="#3d3428" stroke="#F7F3EC" stroke-width="3" paint-order="stroke">{nm}</text>')
    placed = []
    for no, h in pts:
        m = xy(h['la'], h['lo'])
        dm = math.hypot(*m)
        far_lab = ''
        if dm > ext * 1.04:   # 図の外の宿はふちに置く
            m = (m[0] * ext * 1.04 / dm, m[1] * ext * 1.04 / dm)
            far_lab = dist(h['m'])
        hx, hy = P(m)
        j = 0
        bx, by = hx, hy
        while (any(math.hypot(hx - a, hy - b2) < 21 for a, b2 in placed) or math.hypot(hx - cx, hy - cy) < 18) and j < 40:   # 重なる宿は少しずつ外へずらす
            j += 1
            rr = 21 * (1 + j // 8)
            hx, hy = bx + rr * math.cos(j * 0.785), by + rr * math.sin(j * 0.785)
        placed.append((hx, hy))
        o.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="10" fill="#b4452f" stroke="#fff" stroke-width="2"/>'
                 f'<text x="{hx:.1f}" y="{hy + 4.5:.1f}" font-size="12" font-weight="700" text-anchor="middle" fill="#fff">{no}</text>')
        if far_lab and h['m'] >= 1000 and sum(1 for d in near if d > ext * 1.04) <= 4:
            o.append(f'<text x="{hx:.1f}" y="{hy + (24 if hy >= cy else -15):.1f}" font-size="12" text-anchor="middle" fill="#b4452f" stroke="#F7F3EC" stroke-width="3" paint-order="stroke">{far_lab}</text>')
    vn = V.esc(v['name'])
    o.append(f'<path d="M{cx:.1f},{cy - 13:.1f} l4.2,8.6 9.4,1.4 -6.8,6.6 1.6,9.4 -8.4,-4.4 -8.4,4.4 1.6,-9.4 -6.8,-6.6 9.4,-1.4z" fill="#20160f" stroke="#fff" stroke-width="1.5"/>')
    vw = len(v['name']) * 7
    # 会場の名前は、宿の番号と重ならない向き（下・上・右・左）に
    cands = [(cx, cy + 30, 'middle'), (cx, cy - 19, 'middle'), (cx + 16, cy + 5, 'start'), (cx - 16, cy + 5, 'end')]
    def vhit(c):
        x0 = c[0] - vw if c[2] == 'middle' else (c[0] if c[2] == 'start' else c[0] - 2 * vw)
        out = 99 if x0 < 4 or x0 + 2 * vw > W - 4 else 0
        return out + sum(1 for a, b2 in placed if x0 - 10 < a < x0 + 2 * vw + 10 and abs(b2 - (c[1] - 4)) < 16)
    vx, vy, van = min(cands, key=vhit)
    o.append(f'<text x="{vx:.1f}" y="{vy:.1f}" font-size="13" font-weight="700" text-anchor="{van}" fill="#20160f" stroke="#F7F3EC" stroke-width="4" paint-order="stroke">{vn}</text>')
    o.append(f'<text x="{W - 12}" y="24" font-size="12" text-anchor="end" fill="#3d3428">↑北</text>')
    o.append(f'<text x="12" y="{H - 12}" font-size="12" fill="#8a7f6e">★会場　●宿（番号は一覧と同じ）　□駅　ふちの宿は図の外</text>')
    o.append('</svg>')
    d = os.path.join(ROOT, 'assets/img/guide', key)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'hotels-map.svg'), 'w', encoding='utf-8').write('\n'.join(o) + '\n')
    stn = '・'.join(x['name'] for x in sts)
    alt = (f'{v["name"]}と近くの宿{len(pts)}軒の位置の図。会場を中心に、会場からの距離の円と、宿を会場から近い順の番号で示しています'
           + (f'。駅は{stn}' if stn else '') + '。')
    return (f'<h2 id="map">{esc(v["name"])}と近くの宿の地図</h2>\n'
            f'<figure class="fig"><img src="/assets/img/guide/{key}/hotels-map.svg" alt="{esc(alt)}" width="{W}" height="{H}" loading="lazy" decoding="async">'
            f'<figcaption>宿の番号は、下の一覧の番号と同じです（会場から近い順。図には近い{len(pts)}軒）。宿が重なる所は、番号を少しずらしています。図のふちにある宿は、図の外（書いてある距離）にあります。宿の位置は楽天トラベルの情報、駅は{esc(v["name"])}の公式サイトが案内している駅です。'
            '道路は描いていない、位置関係の目安です。</figcaption></figure>')


def thumb_html(name, n, far, stations):
    chips = [f'近い順に{n}軒', '全部 会場から1km以内' if far < 1000 else f'会場から{dist(far)}以内'] + [sname(s) for s in stations[:2]]
    size = 120 if len(name) <= 5 else (100 if len(name) <= 7 else (84 if len(name) <= 9 else 70))
    chip_html = ''.join(f'<span>{V.esc(c)}</span>' for c in chips)
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0}}
#t{{position:relative;width:1200px;height:675px;overflow:hidden;font-family:"IPAPGothic","IPAGothic","Hiragino Sans","Noto Sans JP",sans-serif}}
#t img{{position:absolute;top:0;width:1200px;height:675px}}
#t .bg{{left:-420px;filter:blur(3px)}}
#t .fg{{left:260px;-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 140px)}}
.shade{{position:absolute;inset:0;background:linear-gradient(90deg,rgba(18,14,34,.97) 0%,rgba(18,14,34,.9) 44%,rgba(18,14,34,.35) 68%,rgba(18,14,34,0) 84%)}}
.badge{{position:absolute;left:96px;top:62px;background:#2F6F8F;color:#fff;font-size:32px;font-weight:700;padding:8px 24px;border-radius:999px;letter-spacing:.06em}}
.t1{{position:absolute;left:92px;top:{140 + (120 - size) // 2}px;color:#fff;font-size:{size}px;font-weight:700;-webkit-text-stroke:3px #fff;text-shadow:0 6px 24px rgba(0,0,0,.45);white-space:nowrap}}
.t2{{position:absolute;left:96px;top:300px;color:#FFD27A;font-size:84px;font-weight:700;-webkit-text-stroke:1.5px #FFD27A}}
.chips{{position:absolute;left:96px;top:440px;width:760px;display:flex;flex-wrap:wrap;gap:12px}}
.chips span{{background:rgba(255,255,255,.95);color:#241F1A;font-size:30px;font-weight:700;padding:6px 18px;border-radius:12px;-webkit-text-stroke:.6px #241F1A}}
.site{{position:absolute;right:60px;top:610px;color:rgba(255,255,255,.85);font-size:24px;background:rgba(18,14,34,.55);padding:6px 16px;border-radius:999px}}
</style></head><body><div id="t">
<img class="bg" src="illust.png"><img class="fg" src="illust.png"><div class="shade"></div>
<div class="badge">ライブ遠征で泊まる</div>
<div class="t1">{V.esc(name)}</div>
<div class="t2">近くのホテル</div>
<div class="chips">{chip_html}</div>
<div class="site">推しグルメ巡礼MAP</div>
</div></body></html>'''


OLD_NAMES = {'nippon-gaishi-hall': '日本ガイシホール', 'saitama-super-arena': 'さいたまスーパーアリーナ',
             'musashino-forest-sport-plaza': '武蔵野の森総合スポーツプラザ', 'sapporo-dome': '札幌ドーム',
             'kobe-world-kinen-hall': '神戸ワールド記念ホール', 'okayama-zip-arena': 'ジップアリーナ岡山',
             'kitakyushu-messe': '西日本総合展示場新館', 'orix-theater': '大阪厚生年金会館', 'rohm-theatre-kyoto': '京都会館'}


# 検索でよく使われる呼び名（Search Console の検索語から。旧名は OLD_NAMES）
ALIASES = {'nippon-budokan': '武道館', 'yoyogi-national-gymnasium': '代々木第一体育館', 'musashino-forest-sport-plaza': '京王アリーナ',
           'marine-messe-fukuoka': 'マリンメッセ', 'tokyo-garden-theater': 'ガーデンシアター', 'hokkai-kitaeru': 'きたえーる',
           'k-arena-yokohama': 'Kアリーナ', 'lala-arena-tokyo-bay': 'ららアリーナ', 'mizuho-paypay-dome': 'PayPayドーム',
           'kyocera-dome-osaka': '京セラドーム', 'glion-arena-kobe': 'ジーライオンアリーナ神戸', 'shizuoka-ecopa-arena': 'エコパ',
           'xebio-arena-sendai': 'ゼビオアリーナ', 'ig-arena': '愛知国際アリーナ', 'anabuki-arena-kagawa': '香川県立アリーナ',
           'toyota-arena-tokyo': 'トヨタアリーナ東京', 'vantelin-dome-nagoya': 'ナゴヤドーム', 'aichi-sky-expo': '愛知県国際展示場',
           'zozo-marine': 'ZOZOマリン', 'yanmar-nagai': '長居スタジアム', 'grandcube-osaka': '大阪国際会議場',
           'kanamoto-hall': '札幌市民ホール', 'okinawa-arena': '沖縄アリーナ', 'makomanai-ice-arena': '真駒内アイスアリーナ',
           'es-con-field': 'エスコンフィールド', 'omiya-sonic-city': 'ソニックシティ', 'tokyo-international-forum': '国際フォーラム',
           'pacifico-yokohama': 'パシフィコ横浜', 'tachikawa-stage-garden': 'ステージガーデン', 'kt-zepp-yokohama': 'Zepp横浜',
           'zepp-namba': 'Zeppなんば', 'zepp-haneda': 'Zepp羽田', 'zepp-divercity': 'Zeppダイバーシティ', 'zepp-shinjuku': 'Zepp新宿', 'yokohama-stadium': 'ハマスタ',
           'asty-tokushima': 'アスティ徳島', 'saitama-super-arena': 'GMOアリーナ', 'pia-arena-mm': 'ぴあアリーナ', 'zepp-fukuoka': 'Zepp福岡',
           'zepp-sapporo': 'Zepp札幌', 'zepp-nagoya': 'Zepp名古屋', 'zepp-osaka-bayside': 'Zepp大阪ベイサイド', 'national-stadium': 'MUFGスタジアム',
           'sapporo-dome': 'プレミストドーム', 'morioka-takaya-arena': 'タカヤアリーナ', 'namba-hatch': 'なんばハッチ',
           'fukuoka-sunpalace': 'サンパレス', 'rohm-theatre-kyoto': 'ロームシアター', 'ykk-ap-arena': '富山市まちなかアリーナ',
           'yoyogi-2nd-gymnasium': '代々木第二体育館', 'toyosu-pit': '豊洲ピット', 'chiba-port-arena': '千葉ポートアリーナ', 'sendai-gigs': '仙台GIGS',
           'happiness-arena': 'ハピネスアリーナ', 'diamond-hall': 'ダイアモンドホール', 'hbg-hall': '広島市文化交流会館',
           'ueno-gakuen-hall': '広島県立文化芸術ホール', 'rexxam-hall': '香川県県民ホール', 'link-station-hall-aomori': '青森市文化会館',
           'kenshin-koriyama': '郡山市民文化センター', 'iichiko-grand-theatre': 'iichiko総合文化センター',
           'granship': '静岡県コンベンションアーツセンター'}


# ホテルのページで使う短い会場名。「国立競技場（MUFGスタジアム） 近くのホテル」のように括弧やホール名がはさまると、
# 検索される言葉（「国立競技場 近くのホテル」）と離れるため（2026-12-26。「国立競技場 ホテル」が46.8位だった）。括弧の中の名前は ALIASES に
SHORT = {'pacifico-yokohama': 'パシフィコ横浜', 'tokyo-international-forum': '東京国際フォーラム', 'omiya-sonic-city': '大宮ソニックシティ',
         'fukuoka-sunpalace': '福岡サンパレス', 'rohm-theatre-kyoto': 'ロームシアター京都', 'niigata-kenmin-kaikan': '新潟県民会館',
         'granship': 'グランシップ', 'rexxam-hall': 'レクザムホール', 'zepp-haneda': 'Zepp Haneda', 'zepp-divercity': 'Zepp DiverCity',
         'zepp-shinjuku': 'Zepp Shinjuku', 'zepp-namba': 'Zepp Namba'}


def short_name(key, name):
    return SHORT.get(key) or re.sub(r'（[^）]*）$', '', name)


# 宿の多い駅から会場までが歩けない会場の行き方（会場の公式サイトの案内で確かめた事実だけ）。
# 題名・冒頭の箱・FAQ に出す（2026-12-15。「盛岡駅からタカヤアリーナ」で探されていたため）
ROUTES = {
    'morioka-takaya-arena': {'from': '盛岡駅', 'short': '駅からバス約11分',
                             'text': '盛岡駅前の東口10番のりばから、岩手県交通のバス（盛南ループ「200」下川原先廻り）で「総合アリーナ前」まで約11分',
                             'src': '盛岡市スポーツ協会の公式サイトの案内より。運行時刻は岩手県交通で確かめてください',
                             'src_url': 'https://iwatekenkotsu.co.jp/'},
}


def station_notes(key):
    """会場データ（公式で確かめた駅と出口・徒歩分）。{'笠寺駅': ['JR 笠寺駅から：徒歩約3分'], ...}"""
    p = os.path.join(ROOT, 'scripts/venue_data', key + '.json')
    if not os.path.exists(p):
        return []
    return [(x['name'], x.get('exit') or '') for x in J(f'scripts/venue_data/{key}.json').get('stations', []) if x.get('exit')]


def build(key, venues, hotels, vnear):
    vh = hotels.get(key) or {}
    allh = vh.get('all') or []
    hubs = vh.get('hubs') or []
    nhub = sum(len(x['hotels']) for x in hubs)
    if len(allh) + nhub < MIN_HOTELS or not allh:
        print(key, f'宿が{len(allh)}軒なので作らない')
        return None
    vfull = venues[key]['name']
    vname = short_name(key, vfull)
    v = dict(venues[key], name=vname)
    wk = (J('_data/venue_walk.json').get(key) or {}).get('w', {})
    def foot(h):
        w = wk.get(hno(h))
        # 会場のすぐ隣の宿は、会場の点が建物の反対側の道に寄って長く出ることがあるので、直線距離の1.3倍・分速75mで計算する
        # （例: 広島サンプラザの中のホテルが11分・横浜スタジアム前の東横INNが9分になっていた）
        if h['m'] <= 350 and wk and (not w or w[0] > h['m'] * 2.5):
            w = [round(h['m'] * 1.3), max(1, math.ceil(h['m'] * 1.3 / 75))]
        return w
    allh = [dict(h, w=foot(h)) for h in allh]   # w＝[歩く道のりm, 徒歩の分]（fetch_venue_walk.py）
    feet = sorted((h for h in allh if h['w'] and h['w'][1] <= WALK_MAX), key=lambda h: h['w'])
    wt = lambda h: f'徒歩約{h["w"][1]}分' if h.get('w') and h['w'][1] <= WALK_MAX else dist(h['m'])
    wmin = feet[0]['w'][1] if feet else 99
    old = OLD_NAMES.get(key)
    alias = ALIASES.get(key)
    tname = f'{vname}（旧 {old}）' if old else vname   # 題名・説明には旧名も（旧名で探す人が多い）
    also = '・'.join(x for x in (alias, old) if x)
    full_note = vfull if vfull != vname and not (alias and alias in vfull) else ''
    at = vh.get('at') or TODAY
    atl = f'{at[:4]}年{int(at[5:7])}月'
    n = len(allh)
    far = allh[-1]['m']
    # 最寄り駅ごと（いちばん近い宿の順）。1〜2軒の駅は「そのほかの駅」にまとめる
    # 「三ノ宮」（JR）と「三宮」（阪急・阪神・地下鉄）のように「ノ」だけ違う駅名は同じ駅のまわりなので1つにまとめる
    groups, order, alts = {}, [], {}
    for h in allh:
        st0 = h.get('st') or ''
        if st0 == '那覇空港':   # 沖縄市・北谷などの宿も「最寄り 那覇空港」になっているが、近くではないので駅で分けない
            st0 = ''
        st = next((o for o in order if o.replace('ノ', '') == st0.replace('ノ', '')), st0)
        if st not in groups:
            groups[st] = []
            order.append(st)
        if st0 != st:
            alts.setdefault(st, [])
            if st0 not in alts[st]:
                alts[st].append(st0)
        groups[st].append(h)
    for st in list(alts):  # 題名・要点では短いほう（「三宮」）で呼ぶ。検索で使われる名前のため
        short = min([st] + alts[st], key=len)
        if short != st:
            groups[short] = groups.pop(st)
            alts[short] = [x for x in [st] + alts.pop(st) if x != short]
            order[order.index(st)] = short
    big = [s for s in order if s and len(groups[s]) >= 3]
    # 会場の公式の案内にある駅（会場データ）は、宿が1〜2軒でも区分を分けて先に出す（2026-12-20。いちばん近い宿が「そのほか」に入っていたため）
    offi = {}
    for nm, ex in station_notes(key):
        sn = nm.split()[-1].removesuffix('駅').replace('ノ', '')
        offi.setdefault(sn, ex)
    okey = lambda s: re.sub(r'（[^）]*）$', '', s).replace('ノ', '')
    is_off = lambda s: bool(s) and okey(s) in offi
    secs = [s for s in order if is_off(s)] + [s for s in big if not is_off(s)]
    rest = [h for s in order if s not in secs for h in groups[s]]
    def offwalk(s):  # 会場データの出口の文から「徒歩5分」だけ
        m = re.search(r'徒歩(約)?[0-9０-９〜~]+分', offi.get(okey(s), ''))
        return m.group(0) if m else ''
    off_lb = lambda s: (f'（会場まで{offwalk(s)}）' if offwalk(s) else '（会場の案内にある駅）') if is_off(s) else ''
    sections = [(s, '・'.join(sname(x) for x in [s] + alts.get(s, [])) + off_lb(s) + 'が最寄りの宿', groups[s]) for s in secs]
    if rest:
        sections.append(('', 'そのほかの駅が最寄りの宿' if secs else '会場から近い宿', rest))
    top_st = sorted(big, key=lambda s: -len(groups[s]))
    near1, near2 = allh[0], (allh[1] if len(allh) > 1 else None)
    has_guide = os.path.exists(os.path.join(ROOT, '_guides', f'{key}.html'))
    vn = vnear.get(key) or {}
    hk, hj = vn.get('hk') or vname, vn.get('hj') or ''

    st_txt = '・'.join(sname(s) for s in top_st[:3])
    hub_txt = '・'.join(sname(x['name']) for x in hubs)
    # 題名の頭は「会場名 近くのホテル・周辺の宿」（検索語の形。2026-12-04 Search Console から）
    rng = '1km以内' if far < 1000 else f'{dist(far).replace("約", "")}以内'
    few = n < 30 or far > 2000   # 会場のまわりの宿が少ない（大きな駅の章は「宿が少ないとき」の案内になる）
    route = ROUTES.get(key)
    # 題名は「会場名 近くのホテル」で始める（検索語の形のまま）。旧名は最後に（2026-12-17。「クロコくんホール 近くのホテル」が約10位だったため）
    tail = f'｜旧 {old}' if old else ''
    tname = vname
    # 題名: 会場名 近くのホテル・周辺の宿○軒｜会場まで徒歩○分から（2026-12-26。上位のページが「徒歩圏」を題名の前に出していたため）
    head = f'{tname} 近くのホテル・周辺の宿{n}軒'
    wlab = f'｜会場まで徒歩{wmin}分から' if wmin <= 25 else ''
    if route:
        title = f'{head}｜{route["from"]}周辺・{route["short"]}（会場への行き方つき）【{atl}】{tail}'
    elif hubs:
        title = f'{head}{wlab}＋{hub_txt}周辺{nhub}軒【{atl}】' + tail
    elif st_txt:
        title = f'{head}{wlab or "｜会場から" + rng}・最寄り駅ごと（{st_txt}）【{atl}】{tail}'
    else:
        title = f'{head}{wlab or "｜会場から" + rng}（最寄り駅・アクセスつき）【{atl}】{tail}'
    desc = (f'{vname}{"（旧 " + old + "）" if old else ""}{"（" + alias + "）" if alias else ""}の近くのホテル・周辺の宿を、会場から近い順に{n}軒。'
            + (f'歩いて行けるのは{feet[0]["n"]}（{wt(feet[0])}）など。' if wmin <= 25 else '')
            + f'楽天トラベルに載っている宿'
            f'を、徒歩の時間・最寄り駅・宿が案内しているアクセスと一緒にまとめました'
            + (f'。会場のまわりの宿が少ないので、{hub_txt}の近くの宿{nhub}軒と、そこから会場への行き方も載せています' if hubs else '')
            + f'（{atl}時点）。')
    summary = [f'{vname}からいちばん近いのは{near1["n"]}（{dist(near1["m"])}）' + (f'、次が{near2["n"]}（{dist(near2["m"])}）' if near2 else '') + '。距離は会場からの直線距離',
               f'この記事では、楽天トラベルに載っている宿を会場から近い順に{n}軒（いちばん遠い宿で{dist(far)}）、最寄り駅ごとに載せています（{atl}時点）']
    if route:
        summary.insert(1, f'{route["from"]}から会場へは、{route["text"]}（{route["src"]}）')
    for x in hubs:
        summary.append((f'会場のまわりの宿は多くありません。' if few else '大きな駅の近くに泊まるなら、')
                       + f'{sname(x["name"])}の近くの宿も{len(x["hotels"])}軒載せています（{x["access"]}）')
    if top_st:
        summary.append('最寄り駅で多いのは ' + '、'.join(f'{sname(s)}（{len(groups[s])}軒）' for s in top_st[:3]))
    offs = [s for s in secs if is_off(s)]
    if offs:
        summary.append('会場の公式の案内にある駅が最寄りの宿は、' + '、'.join(sname(s) + (f'（会場まで{offwalk(s)}）' if offwalk(s) else '') + f'{len(groups[s])}軒' for s in offs))
    n1k = sum(1 for h in allh if h['m'] <= 1000)
    band = next((b for b in (15, 20, 30) if any(h['w'][1] <= b for h in feet)), None)   # 歩いて行ける宿の目安の時間
    inb = [h for h in feet if band and h['w'][1] <= band]
    if inb:
        summary.insert(1, f'会場まで歩いて{band}分以内の宿は{len(inb)}軒。' + '、'.join(f'{h["n"]}（{wt(h)}）' for h in inb[:3]) + ('など' if len(inb) > 3 else '') + f'（{atl}時点・徒歩は道のりから計算した目安）')
    if inb:   # 「いちばん近い（直線）」の点は、歩く時間の点と中身が重なるので出さない
        summary.pop(0)
    summary.append('料金・空室は日によって変わるので、楽天トラベルの宿のページで確かめてください')

    faq = [{'q': f'{vname}からいちばん近い宿はどこですか？',
            'a': f'楽天トラベルに載っている宿では、{near1["n"]}（会場から{dist(near1["m"])}・直線距離）です。' + (f'次が{near2["n"]}（{dist(near2["m"])}）です' if near2 else '会場から3km以内の宿はこの1軒です') + f'（{atl}時点）。'}]
    if top_st:
        faq.append({'q': f'{vname}の近くの宿は、どの駅の近くに多いですか？',
                    'a': f'この記事に載せた{n}軒では、最寄り駅が' + '、'.join(f'{sname(s)}の宿が{len(groups[s])}軒' for s in top_st[:3]) + f'です（{atl}時点・楽天トラベルの情報）。'})
    if offs:  # 「日本武道館 最寄り駅 ホテル」のような検索に（2026-12-20）
        faq.append({'q': f'{vname}の最寄り駅の近くに泊まれる宿はありますか？',
                    'a': f'{vname}の公式の案内にある駅のうち、' + '、'.join(sname(s) + (f'（会場まで{offwalk(s)}）' if offwalk(s) else '') + f'が最寄りの宿が{len(groups[s])}軒' for s in offs)
                         + f'です（{atl}時点・楽天トラベルの情報）。駅から会場までの時間は会場の公式の案内、駅から宿までは各宿の案内です。'})
    if route:
        faq.insert(1, {'q': f'{route["from"]}から{vname}への行き方は？',
                       'a': f'{route["text"]}です（{route["src"]}）。この記事に載せた宿は、どれも最寄り駅が{route["from"]}です（{atl}時点・楽天トラベルの情報）。'})
    if hubs:
        faq.append({'q': f'{vname}の近くに宿が' + ('少ないときは' if few else '取れないときは') + 'どこに泊まればいいですか？',
                    'a': f'{hub_txt}の近くに泊まる方法があります。' + ''.join(
                        f'{sname(x["name"])}からは{x["access"]}です（{x.get("src") or vname + "の公式サイトの案内より"}）。' for x in hubs)
                         + 'この記事に、' + '、'.join(f'{sname(x["name"])}から1km以内の宿を{len(x["hotels"])}軒' for x in hubs) + f'載せています（{atl}時点・楽天トラベルの情報）。'})
    if inb:
        faq.insert(1, {'q': f'{vname}から歩いて行けるホテルはありますか？',
                       'a': f'会場まで歩いて{band}分以内の宿は、楽天トラベルに載っている宿では{len(inb)}軒です：'
                            + '、'.join(f'{h["n"]}（{wt(h)}・道のり約{h["w"][0] / 1000:.1f}km）' for h in inb[:6])
                            + f'{"など" if len(inb) > 6 else ""}（{atl}時点）。徒歩の時間は地図の道のりから計算した目安で、入口の位置や信号、終演後の混雑で変わります。'})
    if old:
        faq.append({'q': f'{old}の近くのホテルを探しています。',
                    'a': f'{old}は、今の{vname}です。この記事の宿は、{vname}（旧 {old}）から近い順に並べています（{atl}時点・楽天トラベルの情報）。'})
    for h in allh[:3]:
        faq.append({'q': f'{h["n"]}から{vname}まではどのくらいですか？',
                    'a': (f'歩いて約{h["w"][1]}分（道のり約{h["w"][0] / 1000:.1f}km・目安）、' if h.get('w') and h['w'][1] <= WALK_MAX else '') + f'直線距離で{dist(h["m"])}です' + (f'（最寄り駅は{sname(h["st"])}）' if h.get('st') else '')
                         + (f'。宿の案内では「{h["ac"]}」となっています' if h.get('ac') else '') + f'（{atl}時点・楽天トラベルの情報）。'})
    faq.append({'q': '宿の料金や空室はこの記事でわかりますか？',
                'a': '料金・空室は日によって変わるので載せていません。宿の名前を押すと楽天トラベルの宿のページが開くので、そこで泊まる日の料金と空室を確かめてください。'})
    if has_guide:
        faq.append({'q': f'{vname}への行き方や持ち込めないものは？',
                    'a': f'「{vname} ライブ参戦ガイド」に、最寄り駅と出口・ゲートと座席・持ち込めないもの・当日の準備をまとめています。'})

    fm = {'title': title, 'description': desc, 'date': old_date(key) or TODAY, 'last_modified_at': TODAY,
          'guide_category': 'hotels', 'venue_key': key, 'permalink': f'/guide/{key}/hotels/',
          'thumbnail': f'/assets/img/guide/{key}-hotels.webp', 'thumbnail_note': f'イラスト（{vname}と周辺のイメージ）',
          'checked_at': at, 'pr': True,
          'sources': [{'label': '楽天トラベル（楽天ウェブサービスの施設検索）', 'url': 'https://travel.rakuten.co.jp/'}],
          'summary': summary, 'faq': faq}
    import yaml
    fm_txt = yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000)

    # 冒頭で「どこに泊まれるか」に先に答える（2026-12-26）
    ans = f'{esc(vname)}の近くのホテルを探している人へ。'
    if inb:
        ans += (f'<strong>会場まで歩いて{band}分以内の宿は{len(inb)}軒</strong>あり、' + f'いちばん近いのは{esc(feet[0]["n"])}（{wt(feet[0])}）です。')
    else:
        ans += f'会場からいちばん近い宿は{esc(near1["n"])}（直線で{dist(near1["m"])}）' + ('で、歩いて行くには遠い距離です。' if wk and not feet else 'です。')
    if hubs:
        ans += f'{esc(hub_txt)}の近くの宿と、会場への行き方ものせています。'
    elif top_st:
        ans += f'宿が多いのは{esc(sname(top_st[0]))}の近くです。'
    b = [f'<p>{ans}会場から近い順に{n}軒を、徒歩の時間と最寄り駅つきでまとめました。宿の名前を押すと、楽天トラベルの宿のページが開きます。</p>']
    # 公演の日の空室検索（公演がある会場だけ出る）を、いちばん上に。ライブの日が決まっている人はここから探せる
    b.append(f'{{% include stay-dates.html key="{key}" %}}')
    # 日付・泊数・人数を選んで探す入力欄（公演の日のボタンが出ない会場・公演の日以外・2泊・2人以上のため。2026-12-20）
    b.append(f'{{% include stay-search.html key="{key}" %}}')
    top5 = allh[:5]
    b.append(f'<div class="vhotels vhotels--top5">\n  <h2 class="vhotels__h" id="near">{esc(vname)}からいちばん近い宿{len(top5)}軒<span>会場からの直線距離</span><small class="stay-in__pr">PR</small></h2>\n  <ul>')
    nos = {h['u']: i + 1 for i, h in enumerate(allh)} if any(h.get('la') for h in allh) else {}
    b += [row(h, nos.get(h['u'])) for h in top5]
    b.append('  </ul>\n</div>')
    if route:
        b.append(f'<div class="hub-route"><p class="hub-route__h">🚌 {esc(route["from"])}から{esc(vname)}へ</p>'
                 f'<p>{esc(route["text"])}です（{esc(route["src"])}：<a href="{route["src_url"]}" target="_blank" rel="noopener">岩手県交通</a>）。'
                 f'この記事の宿は、最寄り駅が{esc(route["from"])}の宿です。駅の近くに泊まるなら、このバスで会場へ向かえます。</p></div>')
    # 目的別の早見（どこに泊まるか）。書くのは時間・軒数・公式の行き方だけで、おすすめの順位はつけない
    pk = []
    if inb:
        pk.append(('🚶', '終演後に歩いて帰りたい', f'会場まで歩いて{band}分以内：{len(inb)}軒', '、'.join(f'{h["n"]}（{wt(h)}）' for h in inb[:3]) + ('など' if len(inb) > 3 else '')))
    if offs:
        pk.append(('🚉', '会場の最寄り駅の近くがいい', '・'.join(f'{sname(s)}：{len(groups[s])}軒' for s in offs[:3]),
                   '会場までは、' + '、'.join(f'{sname(s)}から{offwalk(s)}' for s in offs[:3] if offwalk(s)) + '（会場の公式の案内）' if any(offwalk(s) for s in offs[:3]) else '会場の公式の案内にある駅です'))
    if hubs:
        for x in hubs:
            pk.append(('🚄', f'{sname(x["name"])}の近くに泊まりたい', f'{sname(x["name"])}から1km以内：{len(x["hotels"])}軒', f'会場へは、{x["access"]}'))
    elif top_st and top_st[0] not in offs:
        ws = [h['w'][1] for h in groups[top_st[0]] if h.get('w') and h['w'][1] <= WALK_MAX]
        pk.append(('🏨', '選べる宿が多いところがいい', f'最寄り駅が{sname(top_st[0])}の宿：{len(groups[top_st[0]])}軒',
                   (f'会場まで歩いて約{min(ws)}〜{max(ws)}分の宿があります' if ws and min(ws) != max(ws) else f'会場まで歩いて約{ws[0]}分です' if ws else '歩くには遠いので、電車やバスで会場へ向かう場所です')))
    if len(pk) > 1:
        b.append(f'<h2 id="choose">{esc(vname)}のライブ、どこに泊まる？</h2>\n<ul class="hpick">\n' + '\n'.join(
            f'  <li><span class="hpick__i" aria-hidden="true">{i}</span><div><p class="hpick__q">{esc(q)}</p><p class="hpick__a">{esc(a)}</p><p class="hpick__t">{esc(t)}</p></div></li>'
            for i, q, a, t in pk) + '\n</ul>')
    if also or full_note:
        _pre = f'{esc(vname)}の会場名は、くわしくは「{esc(full_note)}」です。' if full_note else ''
        if not also:
            b.append(f'<p class="note">{_pre}</p>')
    if also:
        _t = (f'「{esc(alias)}」とも呼ばれます。' if alias else '') + (f'以前の名前は「{esc(old)}」です。' if old else '')
        _t = _t if alias else _t.replace('以前の名前は', 'の以前の名前は', 1)
        b.append(f'<p class="note">{_pre}{esc(vname)}{"は" if alias else ""}{_t}</p>')
    if len(sections) > 1 or hubs:
        b.append('<nav class="live-jump" aria-label="最寄り駅で選ぶ">' + ''.join(
            f'<a class="chip chip--area" href="#st{i + 1}">{esc(sname(s)) if s else "そのほか"}<span class="cnt">{len(hs)}</span></a>'
            for i, (s, _, hs) in enumerate(sections)) + ''.join(
            f'<a class="chip chip--area" href="#hub{i + 1}">{esc(sname(x["name"]))}周辺<span class="cnt">{len(x["hotels"])}</span></a>'
            for i, x in enumerate(hubs)) + '</nav>')
    mp = hotel_map(key, v, allh)
    if mp:
        b.append(mp)
    b.append(f'<h2 id="hotels">{esc(vname)}周辺のホテルを最寄り駅で選ぶ</h2>')
    notes = station_notes(key)
    for i, (s, label, hs) in enumerate(sections):
        nt = [f'{nm}から会場へ：{ex}' for nm, ex in notes if s and sname(s).replace('ノ', '') in nm.replace(' ', '').replace('ノ', '')]  # 三ノ宮（JR）と三宮は同じ駅のまわり
        if nt:
            b.append(f'<p class="vhotels__st" id="st{i + 1}h">🚉 ' + '／'.join(esc(x) for x in nt) + f'（{esc(vname)}の公式の案内より）</p>')
        b.append(f'<div class="vhotels vhotels--full" id="st{i + 1}">\n  <h3 class="vhotels__h">{esc(label)}<span>{len(hs)}軒・会場から近い順</span><small class="stay-in__pr">PR</small></h3>\n  <ul>')
        b += [row(h, nos.get(h['u'])) for h in hs]
        b.append('  </ul>\n</div>')
    for i, x in enumerate(hubs):
        hn = sname(x['name'])
        b.append(f'<h2 id="hub{i + 1}">{esc(hn)}の近くに泊まる</h2>')
        b.append((f'<p>{esc(vname)}のまわりは宿が多くないので、' if few else f'<p>会場の近くの宿が取れないときは、')
                 + f'{esc(hn)}の近くに泊まって電車やバスで行く方法もあります。'
                 f'<strong>{esc(hn)}からは{esc(x["access"])}</strong>です（{esc(x.get("src") or vname + "の公式サイトの案内より")}。くわしくは'
                 + (f'<a href="/guide/{key}/">{esc(vname)} ライブ参戦ガイド</a>' if has_guide else '会場の公式サイト') + '）。</p>')
        b.append(f'<div class="vhotels vhotels--full">\n  <h3 class="vhotels__h">{esc(hn)}から1km以内の宿<span>{len(x["hotels"])}軒・駅から近い順</span><small class="stay-in__pr">PR</small></h3>\n  <ul>')
        b += [row(h).replace('<small>' + dist(h['m']), '<small>駅から' + dist(h['m'])) for h in x['hotels']]
        b.append('  </ul>\n</div>')
    b.append(f'<p class="note vhotels__credit">宿の情報は{atl}時点の楽天トラベルの情報です。距離は{esc(vname)}（大きな駅の近くの宿は駅）からの直線距離です。徒歩の時間は、<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a> の道路の地図から'
             '経路サービス（<a href="https://routing.openstreetmap.de/about.html" target="_blank" rel="noopener">FOSSGIS / OSRM</a>）で計算した目安で、入口の位置・信号・終演後の混雑で変わります。広い会場は、着く入口によって10分ほど違うことがあります（<a href="https://www.openstreetmap.org/fixthemap" target="_blank" rel="noopener">地図の間違いを知らせる</a>）。'
             '最寄り駅とアクセスは各宿の案内です。料金・空室は楽天トラベルで確かめてください。'
             '<a href="https://developers.rakuten.com/" target="_blank">Supported by Rakuten Developers</a></p>')

    b.append('<h2 id="search">じゃらん・楽天トラベルで探す</h2>')
    b.append(f'<p>この記事に載せた{n}軒のほかにも、{esc(vname)}の周辺には宿があります。泊まる日を決めて空室を探すなら、宿の予約サイトで検索できます。</p>')
    b.append('<div class="stay-in">\n  <p class="stay-in__h"><span aria-hidden="true">🛏</span> ' + esc(hk) + '周辺に泊まる<small class="stay-in__pr">PR</small></p>\n  <div class="btn-row">\n'
             + (f'    {{% include affiliate-link.html url="https://www.jalan.net/uw/uwp2011/uww2011init.do?keyword={hj}" label="じゃらんで探す" class="btn btn--accent" service="jalan" %}}\n' if hj else '')
             + f'    {{% include affiliate-link.html url="https://kw.travel.rakuten.co.jp/keyword/Search.do?charset=utf-8&f_query={urllib.parse.quote(hk)}" label="楽天トラベルで探す" class="btn" service="rakuten" %}}\n'
             '  </div>\n</div>')
    b.append(f'{{% include travel-pack.html key="{key}" %}}')

    b.append(f'{{% include live-list.html venue="{key}" title="{esc(vname)}でこれからある公演" %}}')

    # 泊まる日に寄れる、会場の近くの推しの聖地（このサイトの店のデータ。会場から近い順）
    cards = J('_data/shop_cards.json') if not hasattr(build, 'cards') else build.cards
    build.cards = cards
    pick, seen, place = [], set(), set()
    for once in (True, False):   # まず1グループ1軒（いろいろな推しの店が並ぶように）、足りなければ同じグループからも
        for x in vn.get('ids') or []:
            c = cards.get(x['id'])
            if not c or c['n'] in place or (once and c['gr'] in seen) or len(pick) >= 4:
                continue
            seen.add(c['gr'])
            place.add(c['n'])
            pick.append(x)
    pick.sort(key=lambda x: x['m'])
    if len(pick) >= 2:
        b.append(f'<h2 id="shops">泊まる日に寄れる、{esc(vname)}の近くの推しの聖地</h2>\n'
                 f'<p>会場から{vn.get("r", 3)}km以内に、アイドルや番組が訪れたお店が{vn["n"]}軒あります（{atl}時点）。チェックインの前や、ライブの次の日のごはんに。</p>\n'
                 '<div class="cards">\n' + '\n'.join(f'{{% include card.html id="{x["id"]}" from="会場" m={x["m"]} %}}' for x in pick) + '\n</div>\n'
                 f'<p><a class="btn" href="/shops/?near={v["lat"]},{v["lng"]}&amp;nl={urllib.parse.quote(vname)}">地図で会場の近くのお店を見る</a></p>')

    b.append('<h2 id="more">会場への行き方・持ち込み</h2>')
    more = []
    if has_guide:
        more.append(f'<li><a href="/guide/{key}/">{esc(vname)} ライブ参戦ガイド</a>：最寄り駅と出口・ゲートと座席・持ち込めないもの・当日の準備</li>')
    more += ['<li><a href="/guide/live-ensei-checklist/">ライブ遠征の準備チェックリスト</a>：持ち物・宿・当日の動き方</li>',
             '<li><a href="/guide/live-ensei-transport/">ライブ遠征の交通手段ガイド</a>：新幹線・飛行機・高速バスの使い分け</li>',
             '<li><a href="/ensei/">ライブ遠征×聖地巡礼</a>：全国の会場の近くの聖地と宿</li>']
    b.append('<ul>\n' + '\n'.join('  ' + x for x in more) + '\n</ul>')

    out = os.path.join(ROOT, '_guides', f'{key}-hotels.html')
    open(out, 'w', encoding='utf-8').write('---\n' + fm_txt + '---\n' + '\n\n'.join(b) + '\n')
    print(out, f'{n}軒・{len(sections)}区分')
    vd = os.path.join(ROOT, 'scripts/venue_data', key + '.json')
    if os.path.exists(vd):
        vv = J(f'scripts/venue_data/{key}.json')
        return key, vv, thumb_html(vv.get('short', vname), n, far, top_st)
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    venues, hotels, vnear = J('_data/venues.json'), J('_data/venue_hotels.json'), J('_data/venue_nearby.json')
    keys = sorted(hotels) if '--all' in sys.argv else args
    jobs = [j for j in (build(k, venues, hotels, vnear) for k in keys) if j]
    if '--no-thumb' in sys.argv or not jobs:
        return
    tmp = os.environ.get('HOTELS_TMP', '/tmp/venue_hotels_thumbs')
    dirs = []
    for key, vv, th in jobs:
        d = os.path.join(tmp, key)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'illust.svg'), 'w', encoding='utf-8').write(V.illustration(vv))
        open(os.path.join(d, 'thumb.html'), 'w', encoding='utf-8').write(th)
        dirs.append((key, d))
    os.chdir(ROOT)
    subprocess.run(['node', 'scripts/render_png.js'] + [d for _, d in dirs], check=True)
    from PIL import Image
    for key, d in dirs:
        im = Image.open(os.path.join(d, 'thumb.png')).convert('RGB')
        im.save(os.path.join(ROOT, 'assets/img/guide', f'{key}-hotels.webp'), 'WEBP', quality=82, method=6)
        im.resize((600, 338), Image.LANCZOS).save(os.path.join(ROOT, 'assets/img/guide', f'{key}-hotels_600.webp'), 'WEBP', quality=82, method=6)
        print(f'{key}: assets/img/guide/{key}-hotels.webp')


if __name__ == '__main__':
    main()
