#!/usr/bin/env python3
"""
build_site_data.py
shops.json から、ページをビルド時に組み立てるための _data/ ファイルを作る（リニューアル「巡礼帳」用）。
JS でデータを読み込む前に、最初の一覧や「近くの聖地グルメ」を HTML に出しておくため（表示速度・SEO）。

出力
  _data/group_meta.json  グループ一覧（件数順）: id, label, color, kana, count, prefs, members[{name,count}]
  _data/shop_cards.json  店舗カード用の最小データ（id → {n,u,g,gr,st,w,v,t,r,m,p,src,hk,hj}）
  _data/group_ix.json    グループID → {l: 表示名, c: 色, n: 件数}（Liquid から引く用）
  _data/group_detail.json グループID → {ids: 新着24件, genres/prefs/stations: [[名前, 件数]], by_genre: {ジャンル: [ID]}}
  _data/nearby.json      店舗ID → 近い順の店舗ID（3km以内・最大6件）と距離m
  _data/same_place.json  店舗ID → [[同じお店のほかの回の店ID, 「グループ名・年.月」], …]（店のページの「この店に来たほかの推し・番組」）
  _data/same_group.json  店舗ID → [同じ主グループのほかの店ID, 同じメンバー] の配列（最大6件。店のページの「○○がほかに行ったお店」）
  _data/venue_nearby.json 会場キー → {n: r km以内の件数, r: 3（少ない会場は10）, ids: 近い順8件}
  data/explore.json      /shops/ の絞り込み用（配列: id,name,slug,genre,groups,pref,city,station,walk,lat,lng,
                         youtube_id,thumb,reservable,members,source,visited_date,closed）
  _data/site_stats.json  件数・新着・よく出る駅・都道府県・ジャンル件数

使い方:
  python scripts/build_site_data.py
"""
import json
import math
import os
import re
import urllib.parse
import zlib
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# ジャンル → 写真のない店に使うイラストの枚数（_data/genres.json の art。assets/img/genre/<ジャンル>.svg, -2.svg, -3.svg）
GENRE_ART = {k: v.get('art', 1) for k, v in json.load(open(os.path.join(ROOT, '_data', 'genres.json'), encoding='utf-8')).items()}
DATA = os.path.join(ROOT, '_data')

# グループ名の読み（絞り込みシートの五十音タブ・検索用）
READINGS = {
    'yonino': 'よにのちゃんねる', 'snowman': 'すのーまん', 'sixtones': 'すとーんず', 'equal_love': 'いこらぶ',
    'notme': 'のっといこーるみー', 'neajoy': 'にあじょい', 'naniwa': 'なにわだんし', 'kamenashi': 'かめなしかずや',
    'ginga': 'なかまるゆういち', 'kamaitachi': 'かまいたち', 'kodoku_no_gurume': 'こどくのぐるめ',
    'heysayjump': 'へいせいじゃんぷ', 'nogizaka46': 'のぎざか', 'hinatazaka46': 'ひなたざか', 'sakurazaka46': 'さくらざか',
    'timelesz': 'たいむれす', 'shiori': 'しおり', 'kingprince': 'きんぐあんどぷりんす', 'arashi': 'あらし',
    'kimura': 'きむらたくや', 'kpop_enhypen': 'えんはいぷん', 'kpop_seventeen': 'せぶんてぃーん', 'kpop_riize': 'らいず',
    'kpop_nct': 'えぬしーてぃー', 'west': 'うえすと', 'kinkikids': 'きんききっず', 'kanjani': 'かんじゃにえいと',
    'kattun': 'かとぅーん', 'v6': 'ぶいしっくす', 'smap': 'すまっぷ', 'numberi': 'なんばーあい',
    'travisjapan': 'とらびすじゃぱん', 'kismai': 'きすまいふっとつー', 'agroup': 'えーぇぐるーぷ',
    'kpop_bts': 'びーてぃーえす', 'kpop_twice': 'とぅわいす', 'kpop_blackpink': 'ぶらっくぴんく',
    'kpop_newjeans': 'にゅーじーんず', 'kpop_aespa': 'えすぱ', 'kpop_ive': 'あいぶ',
    'kpop_lesserafim': 'るせらふぃむ', 'kpop_straykids': 'すとれいきっず',
}


def jekyll_slug(name):
    """Jekyll の :name と同じ変換（英数字以外は - にまとめ、前後の - を除き小文字に）"""
    return re.sub(r'(?:[^\w]|_)+', '-', name).strip('-').lower()


def slug(shop_id):
    """店舗ページのURLの名前部分（_shop_pages のファイル名 → Jekyll の :name）"""
    return jekyll_slug(re.sub(r'-+$', '', shop_id.replace('_', '-')))


LINE_PREFIX = re.compile(r'^(JR|ＪＲ|東京メトロ|都営|東急|京王|小田急|西武|東武|京急|京成|相鉄|阪急|阪神|近鉄|南海|京阪|地下鉄|大阪メトロ|名鉄|りんかい線|ゆりかもめ)')


def station_of(s):
    """'JR「飯田橋駅」徒歩5分' → ('飯田橋駅', '徒歩5分')"""
    st = re.sub(r'[「」『』"]', '', (s.get('nearest_station') or '').strip())
    m = re.search(r'([^\s、,・/／（()）]+?駅)', st)
    if not m:
        return '', ''
    name = LINE_PREFIX.sub('', m.group(1))
    name = re.sub(r'^.*線', '', name)
    if len(name) < 2:
        return '', ''
    w = re.search(r'徒歩\s*(\d+)\s*分', st)
    return name, ('徒歩' + w.group(1) + '分') if w else ''


# じゃらん・楽天トラベルで検索しても宿が0件だった検索語（2026-12-20 のリンク点検で確かめた。scripts/stay_kw_zero.json）。
# 店の「周辺に泊まる」はこれを飛ばして、次の候補（市区町村→政令市→都道府県）にする
_ZERO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stay_kw_zero.json')
STAY_ZERO = set(json.load(open(_ZERO_PATH, encoding='utf-8'))['zero']) if os.path.exists(_ZERO_PATH) else set()


# 全国にある名前で、検索すると別の地域の宿ばかり出る検索語（じゃらんで1,000件の上限に達した）
STAY_VAGUE = {'駅前', '中央', '北', '港', '中央区', '北区', '港区'}


def hotel_keyword(s, st):
    """「周辺に泊まる」の検索語: 駅名（駅を除く）→ 市区町村（郡は外した形も）→ 政令市 → 都道府県。国内のみ。
    宿が0件になる検索語（STAY_ZERO）は飛ばす"""
    pref = s.get('prefecture') or ''
    if not re.search(r'[都道府県]$', pref):
        return ''
    cands = []
    if st:
        cands.append(re.sub(r'駅$', '', st))
    c = s.get('city') or ''
    if c:
        # 東京の区は「東京都中央区」に（「中央区」「北区」「港区」だけだと札幌・大阪・名古屋などの宿も出るため）
        cands.append('東京都' + c if pref == '東京都' and re.fullmatch(r'.{1,4}区', c) else c)
        if '郡' in c:
            cands.append(re.sub(r'^.+?郡', '', c))
        m = re.match(r'(.+?市).+区$', c)
        if m:
            cands.append(m.group(1))
    cands.append(pref)
    for k in cands:
        if k and k not in STAY_ZERO and k not in STAY_VAGUE:
            return k
    return pref


def km(a, b):
    r = math.pi / 180
    dlat, dlng = (b[0] - a[0]) * r, (b[1] - a[1]) * r
    h = math.sin(dlat / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin(dlng / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def front_matter(path):
    t = open(path, encoding='utf-8').read()
    if not t.startswith('---'):
        return {}
    import yaml
    return yaml.safe_load(t.split('---', 2)[1]) or {}


def build_group_lives():
    """グループごとの公演の参戦ガイド（終わっていないもの。live_end の順）と、はじめてのライブ・ライブまとめのURL。
    _includes/next-live.html が使う（店のページ1万ページで site.posts を回さないため。終わったかどうかは Liquid が今日の日付で見る）"""
    import datetime
    today = datetime.date.today().isoformat()
    out = {}
    vh = json.load(open(os.path.join(ROOT, '_data', 'venue_hotels.json'), encoding='utf-8'))
    hotels = {k: v.get('n') or len(v.get('all') or []) for k, v in vh.items()
              if isinstance(v, dict) and os.path.exists(os.path.join(ROOT, '_guides', k + '-hotels.html'))}

    def day_label(ds):
        d = [datetime.date.fromisoformat(x) for x in ds]
        w = lambda x: '月火水木金土日'[x.weekday()]
        if not d:
            return ''
        s = f'{d[0].month}/{d[0].day}（{w(d[0])}）'
        if len(d) == 1:
            return s
        e = d[-1]
        return s + ('・' if len(d) == 2 else '〜') + (f'{e.day}' if e.month == d[0].month else f'{e.month}/{e.day}') + f'（{w(e)}）'
    for f in sorted(os.listdir(os.path.join(ROOT, '_posts'))):
        if not f.endswith('.md'):
            continue
        fm = front_matter(os.path.join(ROOT, '_posts', f))
        if fm.get('article_type') != 'live' or not fm.get('group') or str(fm.get('live_end', '')) < today:
            continue
        ds = [str(x) for x in (fm.get('live_dates') or [])]
        out.setdefault(fm['group'], {}).setdefault('l', []).append(
            [str(fm['live_end']), f'/articles/{f[:4]}/{f[5:7]}/{f[8:10]}/{f[11:-3]}/', fm.get('venue_key', ''), ds[0] if ds else '', ds[-1] if ds else '',
             # 近くのホテルのページがある会場は宿の数（なければ0）と、表示用の日付
             hotels.get(fm.get('venue_key', ''), 0), day_label(ds)])
    for f in sorted(os.listdir(os.path.join(ROOT, '_guides'))):
        if not f.endswith('.html'):
            continue
        fm = front_matter(os.path.join(ROOT, '_guides', f))
        k = {'firstlive': 'fl', 'lives': 'lv'}.get(fm.get('guide_category'))
        if k and fm.get('group'):
            out.setdefault(fm['group'], {})[k] = [fm.get('permalink') or f'/guide/{jekyll_slug(f[:-5])}/', str(fm.get('title', '')).split('｜')[0]]
    for v in out.values():
        v.get('l', []).sort()
    return out


def build_profile_ix(shops, group_pages):
    """紹介ページへのリンクの対応表（_includes/know-group.html と店のページのメンバー名）。
    g＝グループ → {u: グループの紹介ページ, m: [[メンバー, URL], …]}・p＝「主グループ|店のデータの名前」→ メンバーの紹介ページ。
    x＝お店の記録がまだなくグループページもないグループの紹介ページ [[名前, URL], …]（/groups/ と、その紹介ページどうしのリンク）。
    カナ・英字だけの名前（V・K・リサ など）は同名の別人がいるので、店のグループと本人のグループが同じときだけつなぐ"""
    import glob as _g
    norm = lambda n: re.sub(r'\s', '', str(n or '')).lower().replace('髙', '高').replace('﨑', '崎')
    kanji = lambda n: len(n) >= 3 and re.search(r'[一-龥]', n)
    out, people, noshop = {}, {}, []
    labels = json.load(open(os.path.join(ROOT, '_data', 'groups.json'), encoding='utf-8'))
    for f in sorted(_g.glob(os.path.join(ROOT, '_guides', '*.html'))):
        fm = front_matter(f)
        g, slug = fm.get('group'), os.path.basename(f)[:-5]
        if fm.get('guide_category') != 'profile':
            continue
        url = f'/guide/{jekyll_slug(slug)}/'
        if slug.endswith('-profile') and g not in group_pages:
            noshop.append([labels.get(g) or re.split('[（｜のメ]', str(fm.get('title', '')))[0], url])
        if not g:
            continue
        pd = os.path.join(ROOT, 'scripts', 'profile_data', slug + '.json')
        d = json.load(open(pd, encoding='utf-8')) if os.path.exists(pd) else {}
        if slug.endswith('-profile'):
            out.setdefault(g, {})['u'] = url
        elif d.get('member'):
            out.setdefault(g, {}).setdefault('m', []).append([d['member'], url])
            for n in [d['member']] + (d.get('aliases') or []):
                people.setdefault(norm(n), []).append((g, url))
    pairs, clash = {}, set()
    for s in shops:
        gs = set(s.get('groups') or []) | {s.get('group')}
        for m in s.get('members') or []:
            n = norm(m)
            hit = {u for g, u in people.get(n, []) if g in gs} or ({u for _, u in people.get(n, [])} if kanji(n) else set())
            if len(hit) != 1:
                continue
            k, u = f"{s.get('group')}|{m}", hit.pop()
            if pairs.setdefault(k, u) != u:
                clash.add(k)
    for k in clash:
        pairs.pop(k)
    return {'g': out, 'p': pairs, 'x': noshop}


def build_group_album():
    """グループごとの CD・円盤の箱（_includes/album-buy.html）のデータ。scripts/first_live_data の album（予習するならこのアルバム）と
    scripts/album_extra.json から。t＝作品名（空ならグループ名の検索）・u＝楽天ブックスの検索URL"""
    import glob as _g
    out = {}
    for f in sorted(_g.glob(os.path.join(ROOT, 'scripts', 'first_live_data', '*.json'))):
        d = json.load(open(f, encoding='utf-8'))
        al = d.get('album') or {}
        if d.get('group') and al.get('title') and not al.get('no_box'):
            if al.get('no_buy'):   # 楽天ブックスでCDが見つからない作品はグループ名の検索に
                out[d['group']] = {'n': d['name'], 't': '', 'q': d['name']}
            else:
                out[d['group']] = {'n': d['name'], 't': al['title'], 'label': 'アルバム', 'q': f"{d['name']} {al['title']}"}
    ex = json.load(open(os.path.join(ROOT, 'scripts', 'album_extra.json'), encoding='utf-8'))
    for g, v in ex.items():
        if not g.startswith('_') and g not in out:
            out[g] = dict(v, q=v.get('q') or (f"{v['n']} {v['t']}" if v.get('t') else v['n']))
    for v in out.values():
        # 作品名の検索は CD（g=002）に絞る（絞らないとライブの映像が先に出ることがある）
        # g＝分類で絞る（002 CD・003 DVD）（グループ名だけだと関係のない本・雑誌が混ざる HANA など）。o＝改名前の名前（もう1つのボタンで探す）
        gc = v.pop('g', '') or ('002' if v.get('t') else '')
        v['u'] = 'https://books.rakuten.co.jp/search?sitem=' + urllib.parse.quote(v.pop('q')) + (f'&g={gc}' if gc else '')
        if v.get('o'):
            v['ou'] = 'https://books.rakuten.co.jp/search?sitem=' + urllib.parse.quote(v['o']) + (f"&g={v.pop('og')}" if v.get('og') else '')
    return out


def venue_hotel_nos(v):
    """会場の近くの宿の楽天トラベルの宿番号（近い順に最大30。少ない会場は大きな駅の近くの宿も）"""
    rows = list(v.get('all') or v.get('hotels') or [])
    if len(rows) < 10:
        for hb in v.get('hubs') or []:
            rows += hb.get('hotels') or []
    nos = []
    for h in rows:
        m = re.search(r'f_no%3D(\d+)', h.get('u', ''))
        if m and m.group(1) not in nos:
            nos.append(m.group(1))
    return nos[:30]


def build_venue_nos():
    """会場ごとの近くの宿の宿番号（_includes/stay-search.html の「日付を選んで空室を探す」が使う。2026-12-20）"""
    vh = json.load(open(os.path.join(ROOT, '_data', 'venue_hotels.json'), encoding='utf-8'))
    out = {}
    for k in sorted(vh):
        nos = venue_hotel_nos(vh[k])
        if nos:
            out[k] = {'n': len(nos), 'no': ','.join(nos)}
    return out


def build_venue_dates():
    """会場ごとの、これからある公演の日（このサイトに参戦ガイドがある公演）と、その日に空室がある近くの宿を楽天トラベルで探すURL。
    _includes/stay-dates.html が使う。宿は _data/venue_hotels.json の近い順（最大30軒。少ない会場は大きな駅の近くの宿も）。
    URL は楽天トラベルの空室検索（宿番号の一覧＋チェックイン・チェックアウト。1部屋1人。人数は楽天トラベルで変えられる）"""
    import datetime
    today = datetime.date.today()
    vh = json.load(open(os.path.join(ROOT, '_data', 'venue_hotels.json'), encoding='utf-8'))
    wd = '月火水木金土日'
    days = defaultdict(dict)
    for f in sorted(os.listdir(os.path.join(ROOT, '_posts'))):
        if not f.endswith('.md'):
            continue
        fm = front_matter(os.path.join(ROOT, '_posts', f))
        k = fm.get('venue_key')
        if fm.get('article_type') != 'live' or not k or not fm.get('group') or k not in vh:
            continue
        for d in fm.get('live_dates') or []:
            d = str(d)
            if d >= today.isoformat():
                days[k].setdefault(d, [])
                if fm['group'] not in days[k][d]:
                    days[k][d].append(fm['group'])
    out = {}
    for k, dd in sorted(days.items()):
        v = vh[k]
        nos = venue_hotel_nos(v)
        if not nos:
            continue
        lst = []
        for d in sorted(dd):
            a = datetime.date.fromisoformat(d)
            b = a + datetime.timedelta(days=1)
            q = [('f_nen1', a.year), ('f_tuki1', a.month), ('f_hi1', a.day), ('f_nen2', b.year), ('f_tuki2', b.month), ('f_hi2', b.day),
                 ('f_heya_su', 1), ('f_otona_su', 1), ('f_s1', 0), ('f_s2', 0), ('f_y1', 0), ('f_y2', 0), ('f_y3', 0), ('f_y4', 0),
                 ('f_no', ','.join(nos)), ('f_image', 1), ('f_hyoji', 30), ('f_dai', 'japan'), ('f_sort', 'hotel'), ('f_teikei', '')]
            lst.append({'d': d, 'l': f'{a.month}月{a.day}日（{wd[a.weekday()]}）', 'g': dd[d],
                        'u': 'https://search.travel.rakuten.co.jp/ds/vacant/searchVacant?' + urllib.parse.urlencode(q)})
        out[k] = {'n': len(nos), 'd': lst}
    return out


def build_venue_neighbors():
    """会場ごとに、近くのほかの会場（ホテルのページがあるもの・30km以内・近い順に4つ）。ホテルのページの「近くの会場のホテル」に使う"""
    venues = json.load(open(os.path.join(ROOT, '_data', 'venues.json'), encoding='utf-8'))
    has = {k for k in venues if os.path.exists(os.path.join(ROOT, '_guides', f'{k}-hotels.html'))}
    out = {}
    for k, v in venues.items():
        near = []
        for k2 in has:
            if k2 == k:
                continue
            v2 = venues[k2]
            d = km((v['lat'], v['lng']), (v2['lat'], v2['lng']))
            if d <= 30:
                near.append((round(d, 1), k2))
        near.sort()
        if near:
            out[k] = [[k2, d] for d, k2 in near[:4]]
    return out


def build_article_rel(shops, venues, venue_nearby, by_id):
    """記事（_posts）とガイド（_guides）ごとに、関連する記事・ガイドを並べる。
    キーは 'p:<記事のslug>' / 'g:<ガイドのslug>'。値は {'posts': [...], 'guides': [...]}（各要素は表示用のカード）"""
    docs = {}
    for f in sorted(os.listdir(os.path.join(ROOT, '_posts'))):
        if not f.endswith('.md'):
            continue
        fm = front_matter(os.path.join(ROOT, '_posts', f))
        y, mo, d, name = f[:4], f[5:7], f[8:10], f[11:-3]
        thumb = ''
        if fm.get('thumbnail_video_id'):
            thumb = f"https://i.ytimg.com/vi_webp/{fm['thumbnail_video_id']}/mqdefault.webp"
        elif fm.get('thumbnail'):
            thumb = fm['thumbnail']
        ids = [i for i in (fm.get('shop_ids') or []) if i in by_id]
        docs['p:' + name] = {'u': f'/articles/{y}/{mo}/{d}/{name}/', 't': fm.get('title', ''), 'img': thumb,
                             'cat': fm.get('article_type') or '', 'group': fm.get('group') or '', 'ids': ids,
                             'date': f'{y}-{mo}-{d}', 'kind': 'post'}
    for f in sorted(os.listdir(os.path.join(ROOT, '_guides'))):
        if not f.endswith('.html'):
            continue
        fm = front_matter(os.path.join(ROOT, '_guides', f))
        name = f[:-5]
        th = fm.get('thumbnail') or ''
        if th.startswith('/') and th.endswith('.webp'):
            th = th[:-5] + '_600.webp'
        docs['g:' + name] = {'u': fm.get('permalink') or f'/guide/{jekyll_slug(name)}/', 'vk': fm.get('venue_key') or '', 't': fm.get('title', ''), 'img': th,
                             'cat': fm.get('guide_category') or '', 'group': '', 'ids': [], 'kind': 'guide',
                             'new': 1 if fm.get('checked_at') else 0}

    def card(k, meta=''):
        d = docs[k]
        return {'u': d['u'], 't': d['t'], 'img': d['img'], 'cat': d['cat'], 'kind': d['kind'], 'meta': meta}

    venue_shops = {k: set(v.get('all', [])) for k, v in venue_nearby.items()}
    venue_shops3 = {k: set(v.get('all3', [])) for k, v in venue_nearby.items()}  # 記事→会場は3km以内だけ
    rel = {}
    for k, d in docs.items():
        posts, guides = [], []
        if d['kind'] == 'post':
            mine = set(d['ids'])
            score = []
            for k2, d2 in docs.items():
                if k2 == k or d2['kind'] != 'post':
                    continue
                s = (3 if d['group'] and d2['group'] == d['group'] else 0) + len(mine & set(d2['ids'])) + (1 if d2['cat'] == d['cat'] else 0)
                score.append((-s, d2['date'] and -int(d2['date'].replace('-', '')), k2))
            posts = [card(k2, f"{len(docs[k2]['ids'])}軒" if docs[k2]['ids'] else '') for _, _, k2 in sorted(score)[:6]]
            # 記事のお店の近くにある会場のガイド（近くのお店が多い順）
            vs = sorted(((len(mine & venue_shops3.get(vk, set())), vk) for vk in venues if 'g:' + vk in docs), reverse=True)
            guides = [card('g:' + vk, f'この記事のお店{c}軒が近く') for c, vk in vs if c > 0][:3]
        else:
            slug = k[2:]
            if d['cat'] == 'hotels' and d.get('vk') in venues:
                slug = d['vk']  # ホテルのページは、その会場のガイドと近くの会場のガイド（近くのホテルのページは hotels-near.html）
            if slug in venues:
                v0 = venues[slug]
                near = sorted((km((v0['lat'], v0['lng']), (v['lat'], v['lng'])), vk) for vk, v in venues.items() if (vk != slug or k != 'g:' + slug) and 'g:' + vk in docs)
                guides = [card('g:' + vk, 'この会場の参戦ガイド' if vk == slug else f'ここから{dk:.0f}km' if dk >= 1 else f'ここから{dk * 1000:.0f}m') for dk, vk in near[:6]]
                mine = venue_shops.get(slug, set())
                ps = sorted(((len(mine & set(docs[pk]['ids'])), pk) for pk in docs if pk.startswith('p:')), reverse=True)
                posts = [card(pk, f'会場の近くのお店{c}軒') for c, pk in ps if c > 0][:4]
            else:
                same = [k2 for k2, d2 in docs.items() if d2['kind'] == 'guide' and k2 != k and d2['cat'] == d['cat']]
                guides = [card(k2) for k2 in same[:6]]
                newv = sorted((k2 for k2, d2 in docs.items() if d2['kind'] == 'guide' and d2.get('new') and d2['cat'] == 'venue'),
                              key=lambda k2: -venue_nearby.get(k2[2:], {}).get('n', 0))
                posts = [card(k2, f"周辺の聖地{venue_nearby.get(k2[2:], {}).get('n', 0)}軒") for k2 in newv[:4]]
        rel[k] = {'posts': posts, 'guides': guides}
    return rel


def main():
    shops = json.load(open(os.path.join(ROOT, 'data', 'shops.json'), encoding='utf-8'))
    labels = json.load(open(os.path.join(DATA, 'groups.json'), encoding='utf-8'))

    # グループ色は _group_pages の group_color が正
    colors, colors2, gurls = {}, {}, {}
    for f in os.listdir(os.path.join(ROOT, '_group_pages')):
        t = open(os.path.join(ROOT, '_group_pages', f), encoding='utf-8').read()
        k = re.search(r'^group_key: "(.*?)"', t, re.M)
        c = re.search(r'^group_color: "(.*?)"', t, re.M)
        c2 = re.search(r'^group_color2: "(.*?)"', t, re.M)
        if k and c:
            colors[k.group(1)] = c.group(1)
        if k and c2:
            colors2[k.group(1)] = c2.group(1)
        if k:
            gurls[k.group(1)] = '/groups/' + jekyll_slug(f[:-3]) + '/'

    # --- 店舗カード ---
    # 動画も店の写真もなく、番組のポスターなど同じ画像を4軒以上で使っている店（一覧では看板風のサムネイルにする）
    shared_img = Counter(s.get('thumbnail_url') for s in shops
                         if not s.get('youtube_id') and not s.get('hotpepper_photo') and s.get('thumbnail_url'))
    cards = {}
    for s in shops:
        st, walk = station_of(s)
        # 予約可 = ネット予約できるリンクがある（ホットペッパー・一休など）。食べログは予約できない店もあるので含めない
        reservable = bool(s.get('hotpepper_url') or
                          any('予約' in (l.get('label') or '') for l in s.get('affiliate_links') or []))
        cards[s['id']] = {
            'n': s['name'], 'u': '/shops/' + slug(s['id']) + '/', 'g': s.get('genre', ''),
            'gr': s.get('group', ''), 'st': st, 'w': walk, 'v': s.get('youtube_id') or '',
            # TMDB は一覧の大きさに合わせて w300（元は w500）
            't': (s.get('hotpepper_photo') or s.get('thumbnail_url') or '').replace('image.tmdb.org/t/p/w500/', 'image.tmdb.org/t/p/w300/'),
            'r': 1 if reservable else 0,
            'm': (s.get('members') or [])[:2], 'p': s.get('prefecture', ''),
            'src': (s.get('source_video_title') or '')[:40],
        }
        # 記事の店の行の判子に出す年月
        if s.get('visited_date'):
            cards[s['id']]['d'] = s['visited_date'][:7].replace('-', '.')
        # 記事の店の行に出す予約・食べログのボタン（食べログは店ページを確かめた店だけ）
        if s.get('hotpepper_url'):
            cards[s['id']]['hp'] = s['hotpepper_url']
        if s.get('tabelog_verified') and s.get('tabelog_url'):
            cards[s['id']]['tb'] = s['tabelog_url']
        if not s.get('youtube_id') and not s.get('hotpepper_photo') and shared_img[s.get('thumbnail_url')] >= 4:
            cards[s['id']]['sp'] = 1
        # 写真のない店のイラスト（assets/img/genre/<a>.svg）。ジャンルに絵が何枚かあれば店IDで1枚に決める（一覧で同じ絵が続かないように）
        c = cards[s['id']]
        if not c['v'] and (not c['t'] or c.get('sp')):
            ga = c['g'] if c['g'] in GENRE_ART else 'others'
            k = zlib.crc32(s['id'].encode()) % GENRE_ART[ga]
            c['a'] = ga + ('-%d' % (k + 1) if k else '')
        hk = hotel_keyword(s, st)
        if hk:
            # じゃらんの検索は Shift_JIS のため、ここでエンコードしておく
            cards[s['id']]['hk'] = hk
            cards[s['id']]['hj'] = urllib.parse.quote(hk, encoding='cp932', errors='ignore')

    # --- グループ ---
    by_group = defaultdict(list)
    for s in shops:
        for g in s.get('groups') or [s.get('group')]:
            if g:
                by_group[g].append(s)
    # 種類（アイドル・K-POP・テレビ番組・YouTuber・芸人）と小見出し・ふりがな。/shops/ の「推し」の絞り込みで使う
    GCLASS = json.load(open(os.path.join(ROOT, '_data', 'group_class.json'), encoding='utf-8'))['groups']
    meta = []
    for g, items in by_group.items():
        # メンバーは、そのグループが主の店（group が一致）に出てくる人だけ（複数グループの店で他グループのメンバーが混ざらないように）。
        # 番組の店をグループにも足したもの（横尾渉の『ぶらり』など）は、その人の分だけ数える
        own = {m for s in items if (s.get('group') or g) == g for m in (s.get('members') or [])}
        mem = Counter(m for s in items for m in (s.get('members') or []) if m and len(m) < 15 and m in own)
        meta.append({
            'id': g, 'label': labels.get(g, g), 'color': colors.get(g, '#9a8f80'), 'url': gurls.get(g, '/groups/'),
            'kana': GCLASS.get(g, {}).get('k') or READINGS.get(g, ''), 'count': len(items),
            'type': GCLASS.get(g, {}).get('t', 'other'), 'org': GCLASS.get(g, {}).get('o', ''),
            'prefs': len({s.get('prefecture') for s in items if s.get('prefecture')}),
            'members': [{'name': n, 'count': c} for n, c in mem.most_common(12) if c >= 2],
        })
    meta.sort(key=lambda x: -x['count'])

    # グループの表紙の画像: いちばん新しい動画のサムネイル（assets/images/groups のロゴ画像は使わない） → 店の写真 → 番組の画像（いちばん多く使われているもの）
    def recent_key(s):
        return (s.get('visited_date') or '', 1 if s.get('youtube_id') else 0)
    for m in meta:
        items = sorted(by_group[m['id']], key=recent_key, reverse=True)
        img = ''
        if True:
            v = next((s['youtube_id'] for s in items if s.get('youtube_id') and not s.get('closed')), '')
            img = f'https://i.ytimg.com/vi_webp/{v}/mqdefault.webp' if v else ''
        if not img:
            tm = Counter(s.get('thumbnail_url') for s in items if s.get('thumbnail_url'))
            if tm:
                img = tm.most_common(1)[0][0].replace('image.tmdb.org/t/p/w500/', 'image.tmdb.org/t/p/w342/')
        if not img:
            img = next((s['hotpepper_photo'] for s in items if s.get('hotpepper_photo')), '')
        m['img'] = img

    # 写真（動画のサムネイル・店の写真・回ごとの画像）がある店。ない店はイラストになるので、一覧の初めの並び（おすすめ順）ではあとに回す
    def no_photo(s):
        return 1 if cards[s['id']].get('a') else 0

    # グループページ用: 初めの24件（写真のある店を先に・新しい順）・よく行くジャンル／エリア／駅
    detail = {}
    for g, items in by_group.items():
        live = [s for s in items if not s.get('closed')]
        detail[g] = {
            'ids': [s['id'] for s in sorted(sorted(live, key=recent_key, reverse=True), key=no_photo)[:24]],
            'genres': Counter(s.get('genre') for s in items if s.get('genre')).most_common(),
            'prefs': Counter(s.get('prefecture') for s in items if s.get('prefecture')).most_common(6),
            'stations': Counter(st for st in (station_of(s)[0] for s in items) if st).most_common(6),
            # グループ×ジャンル一覧（/list/）用: ジャンル → 店舗ID（閉店は最後・写真のある店を先に・新着順）
            'by_genre': {},
        }
        for s in sorted(sorted(items, key=recent_key, reverse=True), key=lambda s: (1 if s.get('closed') else 0, no_photo(s))):
            detail[g]['by_genre'].setdefault(s.get('genre') or 'others', []).append(s['id'])
        # グループページ上部の写真（新しい順に、違う画像を4枚まで: 動画のサムネイル・店の写真・回ごとの画像）
        strip = []
        for s in sorted(live, key=recent_key, reverse=True):
            c = cards[s['id']]
            img = f"https://i.ytimg.com/vi_webp/{c['v']}/mqdefault.webp" if c['v'] else (c['t'] if c['t'] and not c.get('sp') else '')
            if img and img not in strip:
                strip.append(img)
            if len(strip) == 4:
                break
        detail[g]['strip'] = strip if len(strip) >= 2 else []

    # --- 近くの聖地グルメ（3km以内・最大6件） ---
    by_id = {s['id']: s for s in shops}
    pts = [(s['id'], (s['lat'], s['lng'])) for s in shops if s.get('lat') and s.get('lng') and not s.get('closed')]
    # 「近くの店」に出してよい店: 住所が番地まであり、座標がほかの店と重なっていないもの。
    # 住所が「東京都文京区」までの店は区役所あたりの座標になっていて、実際の場所と離れているため
    same_xy = Counter((round(q[0], 5), round(q[1], 5)) for _, q in pts)
    addr = {s['id']: s.get('address') or '' for s in shops}
    unverified = {s['id'] for s in shops if s.get('location_unverified')}  # 場所の確認待ち（shops.json で付ける）
    pts_near = [(oid, q) for oid, q in pts
                if re.search(r'[0-9０-９]', addr[oid]) and same_xy[(round(q[0], 5), round(q[1], 5))] < 3
                and oid not in unverified]
    nearby = {}
    for sid, p in pts:
        cand = []
        for oid, q in pts_near:
            if oid == sid or abs(q[0] - p[0]) > 0.03 or abs(q[1] - p[1]) > 0.04:
                continue
            d = km(p, q)
            if d <= 3:
                cand.append((d, oid))
        cand.sort()
        nearby[sid] = [{'id': oid, 'm': int(round(d * 1000, -1))} for d, oid in cand[:6]]

    # --- 同じ推しのほかのお店（店のページの「○○がほかに行ったお店」。最大6件） ---
    # 主グループの閉店していない店から。同じメンバーが多い店 → 写真（動画・店の写真）のある店 → 同じ市区町村 → 近い店 → 新しい回 の順
    def real_img(s):
        return 1 if s.get('youtube_id') or s.get('hotpepper_photo') else 0
    # 同じお店のほかの回（同じ店名・住所で、別の推し・番組・回の記録が別のページになっている店）
    # 店ID → [[ほかの回の店ID, 「グループ名・年.月」], …]（店のページの「この店に来たほかの推し・番組」）
    def place_key(s):
        a = re.sub(r'[\s　\-－‐ー−]', '', s.get('address') or '')
        a = re.sub(r'丁目|番地|番|号', '', a)
        return (re.sub(r'\s', '', s.get('name') or ''), a) if a and s.get('name') else None
    by_place = defaultdict(list)
    for s in shops:
        if place_key(s):
            by_place[place_key(s)].append(s)
    same_place = {}
    for v in by_place.values():
        if len(v) < 2:
            continue
        v = sorted(v, key=lambda o: o.get('visited_date') or '', reverse=True)
        for s in v:
            same_place[s['id']] = [[o['id'], labels.get(o.get('group'), o.get('group') or '')
                                    + ('・' + o['visited_date'][:7].replace('-', '.') if o.get('visited_date') else '')]
                                   for o in v if o['id'] != s['id']]
    same_group = {}
    for s in shops:
        g = s.get('group')
        if not g or s.get('closed'):
            continue
        mem = set(s.get('members') or [])
        p = (s.get('lat'), s.get('lng')) if s.get('lat') and s.get('lng') else None
        cand = []
        for o in by_group.get(g, []):
            if o['id'] == s['id'] or o.get('closed') or o.get('group') != g or place_key(o) == place_key(s):
                continue
            q = (o.get('lat'), o.get('lng')) if o.get('lat') and o.get('lng') else None
            d = km(p, q) if p and q else 9999
            cand.append((-len(mem & set(o.get('members') or [])), -real_img(o),
                         0 if o.get('city') and o.get('city') == s.get('city') else 1,
                         round(d, 1), [-ord(ch) for ch in (o.get('visited_date') or '')], o['id']))
        cand.sort()
        if cand:
            # [店ID, この店と同じメンバー（最大2人。カードの上段に出す）]
            same_group[s['id']] = [[c[-1], [m for m in (by_id[c[-1]].get('members') or []) if m in mem][:2]] for c in cand[:6]]

    # --- 会場ガイド: 会場から3km以内の店（近い順・最大8件）と件数 ---
    venues = json.load(open(os.path.join(DATA, 'venues.json'), encoding='utf-8'))
    venue_nearby = {}
    for key, v in venues.items():
        p = (v['lat'], v['lng'])
        cand = sorted((km(p, q), oid) for oid, q in pts_near
                      if abs(q[0] - p[0]) < 0.03 and abs(q[1] - p[1]) < 0.04 and km(p, q) <= 3)
        radius = 3
        within3 = [oid for _, oid in cand]
        if len(cand) < 3:
            # 3km以内に少ない会場は10kmまで広げて近い順に出す（件数 n も10km以内の数）
            cand = sorted((km(p, q), oid) for oid, q in pts_near
                          if abs(q[0] - p[0]) < 0.1 and abs(q[1] - p[1]) < 0.12 and km(p, q) <= 10)
            radius = 10
        gc = Counter(g for _, oid in cand for g in (by_id[oid].get('groups') or [by_id[oid].get('group')]) if g)
        venue_nearby[key] = {'n': len(cand), 'r': radius, 'ids': [{'id': oid, 'm': int(round(d * 1000, -1))} for d, oid in cand[:8]],
                             'all': [oid for _, oid in cand], 'all3': within3,
                             'gc': [[g, c] for g, c in gc.most_common(6)], 'lat': v['lat'], 'lng': v['lng'],
                             'hk': v.get('stay_kw') or v['name'], 'hj': urllib.parse.quote(v.get('stay_kw') or v['name'], encoding='cp932', errors='ignore')}

    # --- 店舗ページの「近くのライブ会場」: 会場から2.5km以内の店に、いちばん近い会場（ガイドのある会場だけ）---
    guide_keys = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(ROOT, '_guides'))}
    near_venue = {}
    for key, v in venues.items():
        if key not in guide_keys:
            continue
        p = (v['lat'], v['lng'])
        for oid, q in pts_near:
            if abs(q[0] - p[0]) < 0.03 and abs(q[1] - p[1]) < 0.04:
                d = km(p, q)
                if d <= 2.5 and (oid not in near_venue or d < near_venue[oid][0]):
                    near_venue[oid] = (d, key, v['name'])
    for oid, (d, key, name) in near_venue.items():
        if oid in cards:
            cards[oid]['vv'] = [key, name, int(round(d * 1000, -1))]

    # --- 記事どうしの関連（サムネイルつきの「あわせて読みたい」用）---
    article_rel = build_article_rel(shops, venues, venue_nearby, by_id)
    for v in venue_nearby.values():
        v.pop('all', None)
        v.pop('all3', None)

    # --- サイト全体の数字 ---
    # 「おすすめ順」（/shops/ の初めの並び・トップの新着）: 推しの新しい回を先に。
    # 種類の順 アイドル・K-POP → YouTuber・芸人 → テレビ番組。先頭はアイドル・K-POP の店（スタジオだけの店を除く）を20軒ごとに1グループ2軒までにして、いろいろな推しが並ぶようにする
    TIER = {'idol': 0, 'kpop': 0, 'youtube': 1, 'talent': 1, 'tv': 2}
    def tier(s):
        g = (s.get('groups') or [s.get('group')])[0]
        return TIER.get((GCLASS.get(g) or {}).get('t'), 1)
    by_new = sorted((s for s in shops if not s.get('closed')), key=recent_key, reverse=True)
    # 20軒ずつ5回（100軒）まで、1グループ2軒までにして混ぜる。そのあとは種類の順・新しい順
    head, used = [], set()
    for _ in range(5):
        per, block = Counter(), []
        for s in by_new:
            g = (s.get('groups') or [s.get('group')])[0]
            if s['id'] not in used and tier(s) == 0 and not s.get('studio_only') and per[g] < 2:
                per[g] += 1
                block.append(s['id'])
                used.add(s['id'])
                if len(block) == 20:
                    break
        # 20軒の中では、動画・店の写真がある店を先に（番組のポスターや絵だけの店はあと）
        head += sorted(block, key=lambda i: 0 if (cards[i]['v'] or by_id[i].get('hotpepper_photo')) else 1)
    latest = head[:20]
    # 101軒目からは 種類の順 → 写真のある店 → 新しい順（写真のない店は種類ごとにあと）
    pick_order = head + [s['id'] for s in sorted(by_new, key=lambda s: (tier(s), no_photo(s))) if s['id'] not in used]
    pick_rank = {sid: i for i, sid in enumerate(pick_order)}
    # トップの「動画あり」: 同じ考え方で、動画のある店を種類の順・1グループ2軒まで
    latest_video, per = [], Counter()
    for s in sorted(by_new, key=tier):
        g = (s.get('groups') or [s.get('group')])[0]
        if s.get('youtube_id') and not s.get('studio_only') and per[g] < 2:
            per[g] += 1
            latest_video.append(s['id'])
            if len(latest_video) == 6:
                break
    stations = Counter(station_of(s)[0] for s in shops if station_of(s)[0])
    prefs = Counter(s.get('prefecture') for s in shops if s.get('prefecture'))
    genres = Counter(s.get('genre') for s in shops if s.get('genre'))
    stats = {
        'shops': len(shops), 'groups': len(meta), 'prefs': len(prefs),
        'hp_photos': sum(1 for s in shops if s.get('hotpepper_photo')),  # 1件以上でフッターにクレジット
        'latest': latest,
        'latest_video': latest_video,
        'stations': [{'name': n, 'count': c} for n, c in stations.most_common(12)],
        'prefectures': [{'name': n, 'count': c} for n, c in prefs.most_common(10)],
        'genres': dict(genres),
    }

    # --- お店を探す（/shops/）用の軽量データ（data/explore.json。表示後に読み込む） ---
    explore = []
    for sh in shops:
        cd = cards[sh['id']]
        t = cd['t'] if cd['t'] and 'youtube.com' not in cd['t'] and 'ytimg' not in cd['t'] and not cd.get('sp') else ''
        explore.append([
            # u は店舗IDと同じなら空（データを軽くするため。JS は空なら id を使う）
            sh['id'], cd['n'], '' if cd['u'][len('/shops/'):-1] == sh['id'] else cd['u'][len('/shops/'):-1], cd['g'],
            [g for g in (sh.get('groups') or [sh.get('group')]) if g],
            cd['p'], sh.get('city') or '', cd['st'], cd['w'],
            round(sh['lat'], 4) if sh.get('lat') else 0, round(sh['lng'], 4) if sh.get('lng') else 0,
            cd['v'], t, cd['r'], [m for m in (sh.get('members') or []) if m and len(m) < 15],
            cd['src'][:28], sh.get('visited_date') or '', 1 if sh.get('closed') else 0, cd.get('sp', 0), cd.get('a', ''), pick_rank.get(sh['id'], len(pick_rank)),
        ])
    with open(os.path.join(ROOT, 'data', 'explore.json'), 'w', encoding='utf-8') as f:
        json.dump(explore, f, ensure_ascii=False, separators=(',', ':'))

    def dump(name, obj):
        with open(os.path.join(DATA, name), 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))

    dump('shop_cards.json', cards)
    dump('group_meta.json', meta)
    dump('group_ix.json', {g['id']: {'l': g['label'], 'c': g['color'], 'c2': colors2.get(g['id'], g['color']), 'n': g['count'], 'u': g['url'],
                                  'ph': 1 if os.path.exists(os.path.join(ROOT, 'assets', 'images', 'groups', g['id'] + '_120.webp')) else 0}
                            for g in meta})
    dump('nearby.json', nearby)
    dump('same_group.json', same_group)
    dump('same_place.json', same_place)
    dump('group_detail.json', detail)
    dump('venue_nearby.json', venue_nearby)
    dump('article_rel.json', article_rel)
    # OGP画像のあるグループ（head.html が、無いグループは default.png にする）
    dump('ogp_groups.json', sorted(f[:-4] for f in os.listdir(os.path.join(ROOT, 'assets', 'images', 'ogp')) if f.endswith('.png') and f != 'default.png'))
    gl = build_group_lives()
    dump('group_lives.json', gl)
    # /guide/hotels/ の「公演の日から探す」: [終わる日, 初日, 表示用の日付, 会場, グループ, 宿の数]（近い順）
    dump('live_calendar.json', sorted(([x[0], x[3], x[6], x[2], g, x[5]] for g, v in gl.items() for x in v.get('l', []) if x[5]), key=lambda r: (r[1], r[0])))
    dump('venue_dates.json', build_venue_dates())
    dump('venue_nos.json', build_venue_nos())
    dump('profile_ix.json', build_profile_ix(shops, {g['id'] for g in meta}))
    dump('group_album.json', build_group_album())
    dump('venue_neighbors.json', build_venue_neighbors())

    # --- 店舗ページの「関連」用の対応表（ページごとに全記事・全一覧を検索しないで済むように。1万ページでの生成時間対策） ---
    list_ix = {}
    for f in sorted(os.listdir(os.path.join(ROOT, '_list_pages'))):
        fm = front_matter(os.path.join(ROOT, '_list_pages', f))
        if fm.get('group') and fm.get('genre'):
            list_ix[f"{fm['group']}|{fm['genre']}"] = {'u': f'/list/{jekyll_slug(f[:-3])}/', 'n': fm.get('shop_count', 0)}
    dump('list_ix.json', list_ix)
    shop_posts = {}
    for f in sorted(os.listdir(os.path.join(ROOT, '_posts')), reverse=True):
        fm = front_matter(os.path.join(ROOT, '_posts', f))
        y, mo, d, pslug = f[:4], f[5:7], f[8:10], f[11:].rsplit('.', 1)[0]
        for sid in fm.get('shop_ids') or []:
            lst = shop_posts.setdefault(sid, [])
            if len(lst) < 3:
                lst.append([f'/articles/{y}/{mo}/{d}/{pslug}/', fm.get('title', '')])
    dump('shop_posts.json', shop_posts)

    # --- 記事・ガイドの「この街に泊まる」の検索語（front matter の stay_area）。じゃらんは Shift_JIS ---
    stay_kw = {}
    for d in ('_posts', '_guides'):
        for f in sorted(os.listdir(os.path.join(ROOT, d))):
            areas = front_matter(os.path.join(ROOT, d, f)).get('stay_area') or []
            for a in ([areas] if isinstance(areas, str) else areas):
                stay_kw[a] = urllib.parse.quote(a, encoding='cp932', errors='ignore')
    dump('stay_kw.json', stay_kw)
    dump('site_stats.json', stats)
    print(f'cards {len(cards)} / groups {len(meta)} / nearby {sum(1 for v in nearby.values() if v)}件に近くの店あり')


if __name__ == '__main__':
    main()
