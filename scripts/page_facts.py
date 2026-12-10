"""
page_facts.py
グループページ（_group_pages）とグループ×ジャンルの一覧（_list_pages）に、店のデータから
「数字で見る」の要点とよくある質問（FAQPage の構造化データにもなる）を作る。2026-12-11〜。

- _data/page_facts.json: キー "<group>" と "<group>|<genre>" → {asof, points: [文], faq: [{q, a, links: [[文字, URL]]}]}
- _group_pages/*.md・_list_pages/*.md の title / description を、件数・時点・エリア・ジャンルの数字入りに書き直す
  （本文・ほかの項目はさわらない。何度実行しても同じ。月が変わると時点だけ変わる）

書くのは店のデータで数えられる事実だけ（件数・エリア・ジャンル・メンバー・いちばん新しい回）。
評判・値段・営業時間は書かない。build_pages.sh で refresh_group_titles.py のあとに実行する。
"""
import datetime
import json
import os
import re
import urllib.parse
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '_data')


def load(p):
    return json.load(open(p, encoding='utf-8'))


GENRES = load(os.path.join(DATA, 'genres.json'))
GCLASS = load(os.path.join(DATA, 'group_class.json'))['groups']


def glabel(k):
    return GENRES.get(k, {}).get('label', k)


def area_of(s):
    """東京は区（市部は市）、ほかは都道府県"""
    p = s.get('prefecture') or ''
    if p == '東京都' and s.get('city'):
        return s['city']
    return p


def ym(d):
    try:
        y, m = d[:7].split('-')
        return f'{int(y)}年{int(m)}月'
    except Exception:
        return ''


def jp_list(xs):
    return '・'.join(xs)


def is_drama(items):
    return sum(1 for s in items if s.get('source_type') == 'drama') > len(items) / 2


def source_of(s):
    t = s.get('program') or ''
    if not t and s.get('source_video_title'):
        t = re.sub(r'\s*[（(][^）)]*[）)]?\s*$', '', s['source_video_title']).strip()
        if len(t) > 40:
            t = t[:40] + '…'
    return t


def verb_of(key, items):
    """ドラマ＝登場した／テレビ番組＝出てきた／人・グループ＝行った"""
    if is_drama(items):
        return '登場した', 'に'
    if GCLASS.get(key, {}).get('t') == 'tv':
        return '出てきた', 'に'
    return '行った', 'が'


def facts_for(label, key, items, cards, members, list_urls, gurl, genre=None):
    """items: その一覧の店（閉店を含む）"""
    n = len(items)
    live = [s for s in items if not s.get('closed')]
    closed = n - len(live)
    verb, ga = verb_of(key, items)
    tv = GCLASS.get(key, {}).get('t') == 'tv'
    what = glabel(genre) if genre and genre != 'others' else 'お店'
    shops_q = '/shops/?g=' + key + (f'&genre={genre}' if genre else '')
    points, faq = [], []

    # 1. 件数
    vids = sum(1 for s in items if s.get('youtube_id'))
    prefs = Counter(s.get('prefecture') for s in items if s.get('prefecture'))
    t = f'{label}{ga}{verb}{what}は{n}軒'
    if closed:
        t += f'（閉店した{closed}軒を含む）'
    t += '。'
    if len(prefs) > 1:
        t += f'{len(prefs)}都道府県にあります。'
    if vids:
        t += f'出てきた動画が見られるのは{vids}軒です。'
    points.append(t)
    faq.append({'q': f'{label}{ga}{verb}{what}は何軒ありますか？',
                'a': f'このサイトに載っている{t}',
                'links': [[f'{n}軒を地図で見る', shops_q + '&view=map']]})

    # 2. エリア
    if prefs:
        top3 = prefs.most_common(3)
        t = f'都道府県では{jp_list([f"{a}{c}軒" for a, c in top3])}' + ('の順に多くあります。' if len(top3) > 1 else 'です。')
        wards = Counter(s['city'] for s in items if s.get('prefecture') == '東京都' and (s.get('city') or '').endswith('区')).most_common(3)
        if sum(c for _, c in wards) >= 3:
            t += f'東京23区では{jp_list([f"{a}{c}軒" for a, c in wards])}が多めです。'
        points.append(t)
        links = [[f'{a}のお店を地図で見る', shops_q + '&pref=' + urllib.parse.quote(a) + '&view=map'] for a, _ in top3[:2]]
        faq.append({'q': f'{label}の{"" if not genre else what + "の"}聖地が多いエリアはどこですか？',
                    'a': t + 'どのお店も地図から探せます。', 'links': links})

    # 3. ジャンル（グループページだけ）
    if not genre:
        gs = Counter(s.get('genre') for s in items if s.get('genre') and s.get('genre') != 'others').most_common(3)
        if gs:
            t = f'ジャンルは{jp_list([f"{glabel(g)}{c}軒" for g, c in gs])}の順に多くあります。'
            points.append(t)
            links = [[f'{label}{ga}{verb}{glabel(g)}', list_urls[g]] for g, _ in gs if g in list_urls]
            faq.append({'q': f'{label}{ga}{verb}のはどんなジャンルのお店が多いですか？', 'a': t, 'links': links})

    # 4. 出典の種類（データがそろっているときだけ）
    kinds = Counter(s.get('visit_kind') for s in items if s.get('visit_kind'))
    if n >= 5 and sum(kinds.values()) >= n * 0.8:
        names = {'youtube': '公式YouTube', 'own_tv': '冠番組', 'guest_tv': '出演した番組', 'drama': 'ドラマのロケ地', 'magazine': '雑誌', 'other': 'そのほか'}
        ks = [f'{names.get(k, k)}{c}軒' for k, c in kinds.most_common() if k in names]
        studio = sum(1 for s in items if s.get('studio_only'))
        t = f'出典の内訳は{jp_list(ks)}。'
        if studio:
            t += f'うち{studio}軒は番組のスタジオに料理が出た店です。'
        points.append(t)

    # 5. メンバー（グループページだけ・2人以上）
    if not genre and len(members) >= 2 and verb != '登場した':
        ms = members[:4]
        who = '出演者' if tv else 'メンバー'
        t = f'お店が多い{who}は{jp_list([m["name"] + str(m["count"]) + "軒" for m in ms])}。'
        points.append(t)
        faq.append({'q': f'{label}の{who}ごとにお店を探せますか？',
                    'a': t + f'{who}を選ぶと、その人のお店だけを地図と一覧で見られます。',
                    'links': [[f'{m["name"]}のお店', f'/shops/?g={key}&m={key}:{urllib.parse.quote(m["name"])}'] for m in ms[:3]]})

    # 6. いちばん新しい回
    # ほかのグループが主の店（その回はほかのグループの回）は使わない
    cand = [s for s in live if s.get('visited_date') and not s.get('studio_only') and (s.get('group') or key) == key]
    if cand:
        s = max(cand, key=lambda s: (s['visited_date'], 1 if s.get('youtube_id') else 0))
        src = source_of(s)
        place = area_of(s)
        t = f'いちばん新しいのは{ym(s["visited_date"])}の{"「" + src + "」で" if src else ""}{verb}「{s["name"]}」（{place}）。' if place else \
            f'いちばん新しいのは{ym(s["visited_date"])}の{"「" + src + "」で" if src else ""}{verb}「{s["name"]}」。'
        points.append(t)
        u = cards.get(s['id'], {}).get('u')
        faq.append({'q': f'{label}{ga}いちばん最近{verb}{what}はどこですか？',
                    'a': t + '日付は動画の公開日・番組の放送日などです。',
                    'links': [[s['name'], u]] if u else []})
    return points, faq


def title_desc_group(label, key, items, asof_t):
    n = len(items)
    verb, ga = verb_of(key, items)
    tokyo = sum(1 for s in items if s.get('prefecture') == '東京都')
    title = f'{label}の聖地巡礼・ロケ地グルメ{n}軒【{asof_t}】'
    if tokyo and tokyo != n and tokyo * 2 >= n:
        title += f'｜東京{tokyo}軒ほか'
    areas = Counter(s.get('prefecture') for s in items if s.get('prefecture')).most_common(3)
    gs = Counter(s.get('genre') for s in items if s.get('genre') and s.get('genre') != 'others').most_common(2)
    d = f'【{asof_t}時点】{label}{ga}{"訪れた" if verb == "行った" else verb}お店{n}軒の聖地巡礼・ロケ地まとめ。'
    if areas:
        d += f'多いのは{jp_list([f"{a}{c}軒" for a, c in areas])}、'
    if gs:
        d += f'{jp_list([f"{glabel(g)}{c}軒" for g, c in gs])}など。'
    d += '出てきた動画・番組つきで地図から探せます。'
    return title, d[:180]


def title_desc_list(label, key, genre, items, asof_t, old_title):
    n = len(items)
    gw = 'グルメ' if genre == 'others' else glabel(genre)
    what = 'お店（そのほか）' if genre == 'others' else glabel(genre)
    verb, ga = verb_of(key, items)
    if old_title.startswith('「'):
        title = f'「{label}」の{gw}聖地巡礼・ロケ地{n}軒【{asof_t}】'
    else:
        title = f'{label}の{gw}聖地巡礼｜{verb}{what}{n}軒【{asof_t}】'
    areas = Counter(s.get('prefecture') for s in items if s.get('prefecture')).most_common(3)
    d = f'【{asof_t}時点】{label}{ga}{"実際に訪れた" if verb == "行った" else verb}{what}{n}軒をまとめました。'
    if len(areas) >= 2:
        d += f'多いのは{jp_list([f"{a}{c}軒" for a, c in areas])}。'
    d += '出てきた動画・番組つきで、聖地巡礼・ロケ地めぐりの参考に。'
    return title, d[:180]


def set_fm(text, k, v):
    v = v.replace('"', '”')
    return re.sub(rf'^{k}: ".*"$', f'{k}: "{v}"', text, count=1, flags=re.M)


def main():
    shops = load(os.path.join(ROOT, 'data', 'shops.json'))
    labels = load(os.path.join(DATA, 'groups.json'))
    cards = load(os.path.join(DATA, 'shop_cards.json'))
    meta = {m['id']: m for m in load(os.path.join(DATA, 'group_meta.json'))}
    jst = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
    asof_t = f'{jst.year}年{jst.month}月'
    by_group = {}
    for s in shops:
        for g in s.get('groups') or [s.get('group')]:
            if g:
                by_group.setdefault(g, []).append(s)

    # 一覧ページの URL（group|genre → URL）
    list_files = {}
    for f in sorted(os.listdir(os.path.join(ROOT, '_list_pages'))):
        t = open(os.path.join(ROOT, '_list_pages', f), encoding='utf-8').read()
        g = re.search(r'^group: (\S+)', t, re.M)
        ge = re.search(r'^genre: (\S+)', t, re.M)
        if g and ge:
            list_files[(g.group(1), ge.group(1))] = f
    list_urls = {}
    for (g, ge), f in list_files.items():
        list_urls.setdefault(g, {})[ge] = '/list/' + f[:-3] + '/'

    out = {}
    changed = 0
    for f in sorted(os.listdir(os.path.join(ROOT, '_group_pages'))):
        path = os.path.join(ROOT, '_group_pages', f)
        text = open(path, encoding='utf-8').read()
        m = re.search(r'^group_key: "([^"]+)"', text, re.M)
        if not m or m.group(1) not in by_group:
            continue
        g = m.group(1)
        items = by_group[g]
        label = labels.get(g, g)
        pts, faq = facts_for(label, g, items, cards, meta.get(g, {}).get('members', []), list_urls.get(g, {}), meta.get(g, {}).get('url'))
        out[g] = {'asof': asof_t, 'points': pts, 'faq': faq}
        title, desc = title_desc_group(label, g, items, asof_t)
        new = set_fm(set_fm(text, 'title', title), 'description', desc)
        if new != text:
            open(path, 'w', encoding='utf-8').write(new)
            changed += 1

    for (g, ge), f in list_files.items():
        path = os.path.join(ROOT, '_list_pages', f)
        text = open(path, encoding='utf-8').read()
        items = [s for s in by_group.get(g, []) if (s.get('genre') or 'others') == ge]
        if not items:
            continue
        label = labels.get(g, g)
        pts, faq = facts_for(label, g, items, cards, [], {}, None, genre=ge)
        out[f'{g}|{ge}'] = {'asof': asof_t, 'points': pts, 'faq': faq}
        old = re.search(r'^title: "(.*)"$', text, re.M).group(1)
        title, desc = title_desc_list(label, g, ge, items, asof_t, old)
        new = set_fm(set_fm(text, 'title', title), 'description', desc)
        if new != text:
            open(path, 'w', encoding='utf-8').write(new)
            changed += 1

    with open(os.path.join(DATA, 'page_facts.json'), 'w', encoding='utf-8') as fp:
        json.dump(out, fp, ensure_ascii=False, separators=(',', ':'))
    print(f'page_facts: {len(out)}ページ分 / タイトル・説明を更新 {changed}件')


if __name__ == '__main__':
    main()
