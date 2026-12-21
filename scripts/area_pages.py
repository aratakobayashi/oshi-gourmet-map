"""
area_pages.py
グループ×エリアの一覧ページ（_area_pages/）を店のデータから作る。2026-12-11〜。

- エリア＝都道府県（国内）と東京23区。そのグループの店が3軒以上ある組み合わせだけ
  （都道府県がグループの店の9割以上を占めるときは、グループページと同じ中身になるので作らない）
- URL は /groups/<グループのページ名>/<エリアのローマ字>/（例 /groups/snowman/shibuya/）
- 一度作ったページは消さない（URLを変えないため）。3軒未満になっても1軒以上あれば残し、
  0軒になったらグループページへの転送ページにする
- _data/area_ix.json（グループ → エリアページの一覧）をグループページ・一覧ページの入口に、_data/area_lk.json（"<group>@<エリア>" → [URL, 軒数]）を店のページの「関連」に使う
- 「数字で見る」とよくある質問は _data/page_facts.json のキー "<group>@<エリア>" に足す
  （page_facts.py のあとに実行。page_facts.json を読み直して足す）

書くのは店のデータで数えられる事実だけ（件数・駅・市区町村・ジャンル・メンバー・いちばん新しい回）。
何度実行しても同じ（月が変わると時点だけ変わる）。build_pages.sh で page_facts.py のあとに実行する。
"""
import datetime
import json
import os
import re
import sys
import urllib.parse
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from page_facts import load, glabel, verb_of, ym, jp_list, source_of, GCLASS  # noqa: E402
from build_site_data import station_of  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '_data')
OUT = os.path.join(ROOT, '_area_pages')
MIN = 3

PREF = {
    '北海道': 'hokkaido', '青森県': 'aomori', '岩手県': 'iwate', '宮城県': 'miyagi', '秋田県': 'akita',
    '山形県': 'yamagata', '福島県': 'fukushima', '茨城県': 'ibaraki', '栃木県': 'tochigi', '群馬県': 'gunma',
    '埼玉県': 'saitama', '千葉県': 'chiba', '東京都': 'tokyo', '神奈川県': 'kanagawa', '新潟県': 'niigata',
    '富山県': 'toyama', '石川県': 'ishikawa', '福井県': 'fukui', '山梨県': 'yamanashi', '長野県': 'nagano',
    '岐阜県': 'gifu', '静岡県': 'shizuoka', '愛知県': 'aichi', '三重県': 'mie', '滋賀県': 'shiga',
    '京都府': 'kyoto', '大阪府': 'osaka', '兵庫県': 'hyogo', '奈良県': 'nara', '和歌山県': 'wakayama',
    '鳥取県': 'tottori', '島根県': 'shimane', '岡山県': 'okayama', '広島県': 'hiroshima', '山口県': 'yamaguchi',
    '徳島県': 'tokushima', '香川県': 'kagawa', '愛媛県': 'ehime', '高知県': 'kochi', '福岡県': 'fukuoka',
    '佐賀県': 'saga', '長崎県': 'nagasaki', '熊本県': 'kumamoto', '大分県': 'oita', '宮崎県': 'miyazaki',
    '鹿児島県': 'kagoshima', '沖縄県': 'okinawa',
}
WARD = {
    '千代田区': 'chiyoda', '中央区': 'chuo', '港区': 'minato', '新宿区': 'shinjuku', '文京区': 'bunkyo',
    '台東区': 'taito', '墨田区': 'sumida', '江東区': 'koto', '品川区': 'shinagawa', '目黒区': 'meguro',
    '大田区': 'ota', '世田谷区': 'setagaya', '渋谷区': 'shibuya', '中野区': 'nakano', '杉並区': 'suginami',
    '豊島区': 'toshima', '北区': 'kita', '荒川区': 'arakawa', '板橋区': 'itabashi', '練馬区': 'nerima',
    '足立区': 'adachi', '葛飾区': 'katsushika', '江戸川区': 'edogawa',
}


# 呼び名で探されるグループ（Search Console で呼び名の検索があるもの）。題名と説明の頭を「呼び名（グループ名）」に
NICK = {'keytolit': 'キテレツ', 'equal_love': 'イコラブ', 'sixtones': 'ストーンズ', 'kismai': 'キスマイ',
        'kingprince': 'キンプリ', 'travisjapan': 'トラジャ', 'neajoy': 'ニアジョイ', 'notme': 'ノイミー',
        'acees': 'エイシーズ', 'bandzai': 'バンザイ'}


def short_pref(p):
    """検索で使われる短い呼び名（東京都→東京、北海道はそのまま）"""
    return p if p == '北海道' else re.sub(r'[都府県]$', '', p)


def short_city(c):
    """検索で使われる市町村の呼び名（北佐久郡軽井沢町→軽井沢、横浜市中区→横浜、渋谷区→渋谷区）"""
    c = re.sub(r'^.+?郡(?=.+[町村]$)', '', c or '')
    c = re.sub(r'市[^市]+区$', '市', c)
    if c.endswith('区'):
        return c
    return re.sub(r'[市町村]$', '', c)


def short_station(s):
    """'明治神宮前〈原宿〉駅' → '原宿'"""
    n = re.sub(r'駅$', '', station_of(s)[0])
    m = re.search(r'〈(.+?)〉', n)
    return m.group(1) if m else n


def title_places(items, kind, area):
    """題名の（）に入れる場所: 都道府県＝多い市区町村、東京の区＝多い駅。2軒以上を2つまで（なければ1つめ）"""
    if kind == 'ward':
        cs = Counter(short_station(s) for s in items if station_of(s)[0])
    else:
        cs = Counter(short_city(s.get('city')) for s in items if s.get('city'))
    pn = short_pref(area) if kind == 'pref' else re.sub(r'区$', '', area)
    cs = [(a, c) for a, c in cs.most_common() if a and a != pn and a != area]
    top = [a for a, c in cs if c >= 2][:2] or [a for a, _ in cs[:1]]
    return top


def in_area(s, kind, area):
    if kind == 'ward':
        return s.get('prefecture') == '東京都' and s.get('city') == area
    return s.get('prefecture') == area


def facts_area(label, key, area, kind, items, cards, ward_urls):
    """items: そのグループ×エリアの店（閉店を含む）"""
    n = len(items)
    live = [s for s in items if not s.get('closed')]
    closed = n - len(live)
    verb, ga = verb_of(key, items)
    tv = GCLASS.get(key, {}).get('t') == 'tv'
    q = '/shops/?g=' + key + ('&city=' if kind == 'ward' else '&pref=') + urllib.parse.quote(area)
    points, faq = [], []

    vids = sum(1 for s in items if s.get('youtube_id'))
    t = f'{label}{ga}{area}で{verb}お店は{n}軒'
    if closed:
        t += f'（閉店した{closed}軒を含む）'
    t += '。'
    if vids:
        t += f'出てきた動画が見られるのは{vids}軒です。'
    points.append(t)
    faq.append({'q': f'{label}{ga}{area}で{verb}お店は何軒ありますか？',
                'a': f'このサイトに載っている{t}',
                'links': [[f'{n}軒を地図で見る', q + '&view=map']]})

    # 場所（都道府県＝市区町村、区＝最寄り駅）
    if kind == 'pref':
        cs = Counter(s.get('city') for s in items if s.get('city')).most_common(3)
        if len(cs) > 1:
            t = f'市区町村では{jp_list([f"{a}{c}軒" for a, c in cs])}の順に多くあります。'
            points.append(t)
            links = [[f'{a}のお店', ward_urls[a]] for a, _ in cs if a in ward_urls]
            faq.append({'q': f'{label}の{short_pref(area)}の聖地はどのあたりに多いですか？', 'a': t, 'links': links})
    sts = [(a, c) for a, c in Counter(station_of(s)[0] for s in items if station_of(s)[0]).most_common(3) if c >= 2]
    if sts:
        t = f'最寄り駅では{jp_list([f"{a}{c}軒" for a, c in sts])}' + ('が多めです。' if len(sts) > 1 else 'です。')
        points.append(t)
        faq.append({'q': f'{label}の{area}の聖地は何駅の近くにありますか？',
                    'a': t + '駅を選んで地図で探せます。',
                    'links': [[f'{a}の近くのお店', '/shops/?g=' + key + '&st=' + urllib.parse.quote(a) + '&view=map'] for a, c in sts[:2] if c >= 2]})

    gs = Counter(s.get('genre') for s in items if s.get('genre') and s.get('genre') != 'others').most_common(3)
    if gs:
        points.append(f'ジャンルは{jp_list([f"{glabel(g)}{c}軒" for g, c in gs])}' + ('の順に多くあります。' if len(gs) > 1 else 'です。'))

    mc = Counter(m for s in items if not s.get('studio_only') for m in (s.get('members') or []))
    if len(mc) >= 2 and verb != '登場した':
        who = '出演者' if tv else 'メンバー'
        ms = [(m, c) for m, c in mc.most_common(4) if c >= 2]
        if ms:
            points.append(f'{area}のお店が多い{who}は{jp_list([f"{m}{c}軒" for m, c in ms])}。')

    cand = [s for s in live if s.get('visited_date') and not s.get('studio_only') and (s.get('group') or key) == key]
    if cand:
        s = max(cand, key=lambda s: (s['visited_date'], 1 if s.get('youtube_id') else 0))
        src = source_of(s)
        t = f'{area}でいちばん新しいのは{ym(s["visited_date"])}の{"「" + src + "」で" if src else ""}{verb}「{s["name"]}」。'
        points.append(t)
        u = cards.get(s['id'], {}).get('u')
        faq.append({'q': f'{label}{ga}{area}でいちばん最近{verb}お店はどこですか？',
                    'a': t + '日付は動画の公開日・番組の放送日などです。',
                    'links': [[s['name'], u]] if u else []})
    return points, faq


HUB_MIN = 5  # エリアの入口ページ（全部の推し）を作る最少の店数


def stay_kw_of(kind, a):
    """「この近くに泊まる」の検索語。じゃらんは Shift_JIS。東京の区は「東京都港区」（「港」「北」だけだと全国の宿が出る・「大田」は島根県大田市が出るため。2026-12-20）。
    都府県は「都府県」を外す（北海道はそのまま）"""
    return '東京都' + a if kind == 'ward' else (a if a == '北海道' else re.sub(r'[都府県]$', '', a))


def build_hubs(shops, gix, labels, cards, lk, asof_t, facts):
    """エリアの入口ページ（/area/<エリア>/）: そのエリアの全部の推しの店。_area_pages/area-<エリア>.md"""
    uniq = {s['id']: s for s in shops if s.get('id') in cards}.values()
    areas = []
    for p in PREF:
        areas.append(('pref', p, [s for s in uniq if s.get('prefecture') == p]))
    for w in WARD:
        areas.append(('ward', w, [s for s in uniq if s.get('prefecture') == '東京都' and s.get('city') == w]))
    hub_url = {}
    for kind, a, items in areas:
        old = os.path.exists(os.path.join(OUT, f'area-{(WARD if kind == "ward" else PREF)[a]}.md'))
        if len(items) >= HUB_MIN or (old and items):
            hub_url[(kind, a)] = f'/area/{(WARD if kind == "ward" else PREF)[a]}/'
    n_written = 0
    for kind, a, items in areas:
        if (kind, a) not in hub_url:
            continue
        items = sorted(items, key=recent_key, reverse=True)
        n = len(items)
        aname = a if kind == 'ward' else short_pref(a)
        gc = Counter(g for s in items for g in (s.get('groups') or [s.get('group')]) if g in gix)
        groups = []
        for g, c in gc.most_common():
            ent = lk.get(f'{g}@{a}')
            u = ent[0] if ent else '/shops/?g=' + g + ('&city=' if kind == 'ward' else '&pref=') + urllib.parse.quote(a)
            groups.append([g, u, c])
        # 都道府県の入口: 東京は区の入口、ほかは市区町村の数
        subs = []
        if kind == 'pref' and a == '東京都':
            subs = sorted([[w, hub_url[('ward', w)], sum(1 for s in items if s.get('city') == w)] for w in WARD if ('ward', w) in hub_url], key=lambda x: -x[2])
        parent = hub_url.get(('pref', '東京都')) if kind == 'ward' else None
        # 要点・FAQ
        q = '/shops/?' + ('city=' if kind == 'ward' else 'pref=') + urllib.parse.quote(a)
        pts, faq = [], []
        t = f'{a}の聖地グルメは{n}軒。{len(gc)}組の推し・番組のお店があります。'
        pts.append(t)
        faq.append({'q': f'{aname}の聖地巡礼・ロケ地のお店は何軒ありますか？', 'a': f'このサイトに載っている{t}', 'links': [[f'{n}軒を地図で見る', q + '&view=map']]})
        top = gc.most_common(5)
        t = f'お店が多いのは{jp_list([f"{labels.get(g, g)}{c}軒" for g, c in top])}。'
        pts.append(t)
        faq.append({'q': f'{aname}でお店が多い推し・番組はどこですか？', 'a': t + '推しを選ぶと、その推しの' + a + 'のお店だけを見られます。',
                    'links': [[labels.get(g, g) + 'の' + aname + 'のお店', u] for g, u, c in groups[:3]]})
        if kind == 'pref' and a != '東京都':
            cs = Counter(s.get('city') for s in items if s.get('city')).most_common(3)
            if len(cs) > 1:
                pts.append(f'市区町村では{jp_list([f"{x}{c}軒" for x, c in cs])}の順に多くあります。')
        elif subs:
            pts.append(f'東京23区では{jp_list([f"{w}{c}軒" for w, _, c in subs[:3]])}の順に多くあります。')
        sts = [(x, c) for x, c in Counter(station_of(s)[0] for s in items if station_of(s)[0]).most_common(3) if c >= 2]
        if sts:
            t = f'最寄り駅では{jp_list([f"{x}{c}軒" for x, c in sts])}が多めです。'
            pts.append(t)
            faq.append({'q': f'{aname}の聖地は何駅の近くに多いですか？', 'a': t,
                        'links': [[f'{x}の近くのお店', '/shops/?st=' + urllib.parse.quote(x) + '&view=map'] for x, _ in sts[:2]]})
        gs = Counter(s.get('genre') for s in items if s.get('genre') and s.get('genre') != 'others').most_common(3)
        if gs:
            pts.append(f'ジャンルは{jp_list([f"{glabel(x)}{c}軒" for x, c in gs])}の順に多くあります。')
        cand = [s for s in items if s.get('visited_date') and not s.get('studio_only') and not s.get('closed')]
        if cand:
            s = max(cand, key=lambda s: (s['visited_date'], 1 if s.get('youtube_id') else 0))
            g = s.get('group')
            src = source_of(s)
            if src and (labels.get(g, g) in src or src in labels.get(g, g)):
                src = ''
            t = f'いちばん新しいのは{ym(s["visited_date"])}の{labels.get(g, g)}{"「" + src + "」" if src else ""}に出てきた「{s["name"]}」。'
            pts.append(t)
            u = cards.get(s['id'], {}).get('u')
            faq.append({'q': f'{aname}でいちばん最近の聖地はどこですか？', 'a': t + '日付は動画の公開日・番組の放送日などです。', 'links': [[s['name'], u]] if u else []})
        facts[f'@{a}'] = {'asof': asof_t, 'points': pts, 'faq': faq}
        title = f'{aname}の聖地巡礼・ロケ地グルメ{n}軒【{asof_t}】｜{len(gc)}組の推し・番組'
        d = (f'【{asof_t}時点】{a}にある、アイドル・芸人・YouTuber・テレビ番組に出てきたお店{n}軒の聖地巡礼まとめ。'
             f'多いのは{jp_list([labels.get(g, g) for g, _ in top[:3]])}など。推し・駅・ジャンルで地図から探せます。')
        slug = (WARD if kind == 'ward' else PREF)[a]
        # 「この近くに泊まる」の検索語。じゃらんは Shift_JIS。東京の区は「東京都港区」（「港」「北」だけだと全国の宿が出る・「大田」は島根県大田市が出るため。2026-12-20）
        # 都府県は「都府県」を外す（北海道はそのまま）
        skw = stay_kw_of(kind, a)
        text = ('---\nlayout: area_hub\n'
                f'title: {q_(title)}\n'
                f'description: {q_(d[:180])}\n'
                f'hub_kind: {kind}\n'
                f'area: {q_(a)}\n'
                f'area_name: {q_(aname)}\n'
                f'permalink: /area/{slug}/\n'
                f'shop_count: {n}\n'
                f'stay_kw: {q_(skw)}\n'
                f'stay_hj: {q_(urllib.parse.quote(skw, encoding="cp932", errors="ignore"))}\n'
                + (f'parent_url: {parent}\n' if parent else '')
                + fm_list('ids', [s['id'] for s in items[:24]])
                + fm_list('groups', groups)
                + fm_list('subs', subs)
                + '---\n')
        path = os.path.join(OUT, f'area-{slug}.md')
        cur = open(path, encoding='utf-8').read() if os.path.exists(path) else None
        if cur != text:
            open(path, 'w', encoding='utf-8').write(text)
        n_written += 1
    with open(os.path.join(DATA, 'area_hubs.json'), 'w', encoding='utf-8') as fp:
        json.dump({a: u for (k, a), u in hub_url.items()}, fp, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    return n_written


def recent_key(s):
    return (s.get('visited_date') or '', 1 if s.get('youtube_id') else 0)


def fm_list(name, xs):
    if not xs:
        return f'{name}: []\n'
    return f'{name}:\n' + ''.join(f'  - {json.dumps(x, ensure_ascii=False)}\n' for x in xs)


def q_(v):
    return json.dumps(v, ensure_ascii=False)


def q(v):
    return json.dumps(v, ensure_ascii=False)


def main():
    shops = load(os.path.join(ROOT, 'data', 'shops.json'))
    labels = load(os.path.join(DATA, 'groups.json'))
    gix = load(os.path.join(DATA, 'group_ix.json'))
    cards = load(os.path.join(DATA, 'shop_cards.json'))
    facts_path = os.path.join(DATA, 'page_facts.json')
    facts = load(facts_path)
    facts = {k: v for k, v in facts.items() if '@' not in k}
    jst = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
    asof_t = f'{jst.year}年{jst.month}月'

    by_group = {}
    for s in shops:
        if s.get('id') not in cards:  # ページのない店（外した店など）は数えない
            continue
        for g in s.get('groups') or [s.get('group')]:
            if g:
                by_group.setdefault(g, []).append(s)

    # 作る組み合わせ: (group, kind, area)
    pages = {}
    for g, items in by_group.items():
        if g not in gix:
            continue
        gslug = gix[g]['u'].strip('/').split('/')[-1]
        total = len(items)
        pc = Counter(s.get('prefecture') for s in items if s.get('prefecture') in PREF)
        for p, c in pc.items():
            if c >= MIN and c < total * 0.9:
                pages[f'{gslug}-{PREF[p]}'] = (g, 'pref', p)
        wc = Counter(s.get('city') for s in items if s.get('prefecture') == '東京都' and s.get('city') in WARD)
        for w, c in wc.items():
            if c >= MIN:
                pages[f'{gslug}-{WARD[w]}'] = (g, 'ward', w)

    os.makedirs(OUT, exist_ok=True)
    # 前に作ったページは残す（店が0軒になったら転送）
    old = {}
    for f in os.listdir(OUT):
        t = open(os.path.join(OUT, f), encoding='utf-8').read()
        m = {k: re.search(rf'^{k}: (.*)$', t, re.M) for k in ('group', 'area_kind', 'area')}
        if all(m.values()):
            old[f[:-3]] = tuple(json.loads(m[k].group(1)) if m[k].group(1).startswith('"') else m[k].group(1) for k in ('group', 'area_kind', 'area'))
    for slug, v in old.items():
        pages.setdefault(slug, v)

    def items_of(g, kind, area):
        return sorted([s for s in by_group.get(g, []) if in_area(s, kind, area)], key=recent_key, reverse=True)

    def url_of(slug):
        g, kind, area = pages[slug]
        gslug = gix[g]['u'].strip('/').split('/')[-1]
        return f'/groups/{gslug}/{(WARD if kind == "ward" else PREF)[area]}/'

    live_pages = {slug: v for slug, v in pages.items() if v[0] in gix and items_of(*v)}
    # グループごとのエリアページ（兄弟リンク用）と、エリアごとのグループ（ほかの推し用）
    by_g, by_area = {}, {}
    for slug, (g, kind, area) in live_pages.items():
        n = len(items_of(g, kind, area))
        by_g.setdefault(g, []).append((slug, kind, area, n))
        by_area.setdefault((kind, area), []).append((slug, g, n))

    written = redirected = 0
    seen = set()
    for slug, (g, kind, area) in sorted(pages.items()):
        path = os.path.join(OUT, slug + '.md')
        seen.add(slug + '.md')
        if slug not in live_pages:
            gu = gix.get(g, {}).get('u', '/groups/')
            text = ('---\nlayout: redirect\n' + f'group: {g}\narea_kind: {kind}\narea: {q(area)}\n'
                    + f'permalink: {url_of(slug) if g in gix else "/area/" + slug + "/"}\n'
                    + f'redirect_to: "{gu}"\nredirect_label: "{labels.get(g, g)}のページ"\nsitemap: false\n---\n')
            redirected += 1
        else:
            items = items_of(g, kind, area)
            label = labels.get(g, g)
            n = len(items)
            verb, ga = verb_of(g, items)
            aname = area if kind == 'ward' else short_pref(area)
            tp = title_places(items, kind, area)
            tl = f'{NICK[g]}（{label}）' if g in NICK else label
            title = f'{tl}の{aname}{"（" + "・".join(tp) + "）" if tp else ""}の聖地巡礼・ロケ地グルメ{n}軒【{asof_t}】'
            ward_urls = {}
            if kind == 'pref' and area == '東京都':
                ward_urls = {a: url_of(s) for s, k, a, _ in by_g.get(g, []) if k == 'ward'}
            pts, faq = facts_area(label, g, area, kind, items, cards, ward_urls)
            facts[f'{g}@{area}'] = {'asof': asof_t, 'points': pts, 'faq': faq}
            gs = Counter(s.get('genre') for s in items if s.get('genre') and s.get('genre') != 'others').most_common(2)
            sts = Counter(station_of(s)[0] for s in items if station_of(s)[0]).most_common(2)
            d = f'【{asof_t}時点】{tl}{ga}{area}で{"訪れた" if verb == "行った" else verb}お店{n}軒の聖地巡礼・ロケ地まとめ。'
            if kind == 'pref' and tp:
                d += f'{jp_list(tp)}など、'
            elif sts and sts[0][1] >= 2:
                d += f'{jp_list([a for a, _ in sts])}の近くなど、'
            if gs:
                d += f'{jp_list([f"{glabel(x)}{c}軒" for x, c in gs])}ほか。'
            d += '出てきた動画・番組つきで地図から探せます。'
            sib = sorted(by_g[g], key=lambda x: (x[1] != kind, -x[3]))
            sib = [[(a if k == 'ward' else short_pref(a)), url_of(s2), c] for s2, k, a, c in sib if s2 != slug]
            others = sorted(by_area[(kind, area)], key=lambda x: -x[2])
            others = [[x[1], url_of(x[0]), x[2]] for x in others if x[0] != slug][:12]
            parent = None
            if kind == 'ward':
                ps = [s2 for s2, k, a, _ in by_g[g] if k == 'pref' and a == '東京都']
                if ps:
                    parent = url_of(ps[0])
            text = ('---\n'
                    f'title: {q(title)}\n'
                    f'description: {q(d[:180])}\n'
                    f'group: {g}\n'
                    f'area_kind: {kind}\n'
                    f'area: {q(area)}\n'
                    f'area_name: {q(aname)}\n'
                    f'permalink: {url_of(slug)}\n'
                    f'shop_count: {n}\n'
                    f'stay_kw: {q_(stay_kw_of(kind, area))}\n'
                    f'stay_hj: {q_(urllib.parse.quote(stay_kw_of(kind, area), encoding="cp932", errors="ignore"))}\n'
                    + (f'parent_url: {parent}\n' if parent else '')
                    + fm_list('ids', [s['id'] for s in sorted(items, key=lambda s: 1 if cards.get(s['id'], {}).get('a') else 0)])  # 写真のある店を先に（その中は新しい順）
                    + fm_list('siblings', sib)
                    + fm_list('others', others)
                    + '---\n')
            written += 1
        cur = open(path, encoding='utf-8').read() if os.path.exists(path) else None
        if cur != text:
            open(path, 'w', encoding='utf-8').write(text)

    # グループページ・一覧ページからの入口: group → {p: [[呼び名, URL, 軒数]], w: [[区, URL, 軒数]]}（多い順）
    ix = {}
    for g, xs in by_g.items():
        for s2, k, a, c in sorted(xs, key=lambda x: -x[3]):
            ix.setdefault(g, {'p': [], 'w': []})['w' if k == 'ward' else 'p'].append([a if k == 'ward' else short_pref(a), url_of(s2), c])
    with open(os.path.join(DATA, 'area_ix.json'), 'w', encoding='utf-8') as fp:
        json.dump(ix, fp, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    # 店のページから引く: "<group>@<都道府県か区>" → [URL, 軒数]
    lk = {f'{g}@{a}': [url_of(s2), c] for g, xs in by_g.items() for s2, k, a, c in xs}
    with open(os.path.join(DATA, 'area_lk.json'), 'w', encoding='utf-8') as fp:
        json.dump(lk, fp, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    hubs = build_hubs(shops, gix, labels, cards, lk, asof_t, facts)
    with open(facts_path, 'w', encoding='utf-8') as fp:
        json.dump(facts, fp, ensure_ascii=False, separators=(',', ':'))
    print(f'area_pages: {written}ページ（転送 {redirected}）／エリアの入口 {hubs}ページ')


if __name__ == '__main__':
    main()
