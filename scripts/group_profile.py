#!/usr/bin/env python3
"""グループの紹介ページ（/guide/<slug>/）を事実のデータから作る。

  python scripts/group_profile.py <slug>   # scripts/group_profile_data/<slug>.json → _guides/<slug>.html
  python scripts/group_profile.py --all

データの形は scripts/group_profile_data/ の JSON（公式と大手報道で確かめた事実だけ。出典つき）。
お店の章（このサイトに載っているお店・地図・まとめ記事・メンバー別記事）と、
はじめてのライブ・ライブまとめへのリンクはサイトのデータから自動で作る。何度実行しても同じ（公開日は最初のまま）。
"""
import glob
import html
import json
import os
import re
import sys
from collections import Counter
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'scripts', 'group_profile_data')
SITE = 'https://gourmet.oshikatsu-guide.com'
WD = '月火水木金土日'


def load(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return json.load(f)


def esc(s):
    return html.escape(str(s), quote=True)


def ymd(s):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', s or '')
    return f'{int(m[1])}年{int(m[2])}月{int(m[3])}日' if m else ''


def yq(s):
    """YAML の1行の値（必ず ' で囲む）"""
    return "'" + str(s).replace("'", "''") + "'"


def front_matter(path):
    if not os.path.exists(path):
        return {}
    t = open(path, encoding='utf-8').read()
    m = re.match(r'---\n(.*?)\n---', t, re.S)
    out = {}
    if m:
        for line in m[1].splitlines():
            mm = re.match(r"(date|thumbnail): '?([^']*)'?$", line)
            if mm:
                out[mm[1]] = mm[2]
    return out


def posts_by(kind):
    """article_type が kind の記事 → [(front matter の辞書, URL)]"""
    res = []
    for p in sorted(glob.glob(os.path.join(ROOT, '_posts', '*.md'))):
        t = open(p, encoding='utf-8').read(3000)
        if f'article_type: {kind}' not in t:
            continue
        fm = {}
        for k in ('group', 'member', 'title'):
            m = re.search(rf'^{k}: (.+)$', t, re.M)
            if m:
                fm[k] = m[1].strip().strip("'\"")
        b = os.path.basename(p)[:-3]
        m = re.match(r'(\d{4})-(\d{2})-(\d{2})-(.+)', b)
        res.append((fm, f'/articles/{m[1]}/{m[2]}/{m[3]}/{m[4]}/'))
    return res


def member_guides():
    """メンバー個人の紹介ページ（scripts/profile_data/<slug>.json の member と _guides/<slug>.html）→ {名前: URL}"""
    res = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'scripts', 'profile_data', '*.json'))):
        slug = os.path.basename(p)[:-5]
        if not os.path.exists(os.path.join(ROOT, '_guides', f'{slug}.html')):
            continue
        d = json.load(open(p, encoding='utf-8'))
        for n in [d.get('member')] + (d.get('aliases') or []):
            if n:
                res[norm(n).lower()] = f'/guide/{slug}/'
    return res


def guides_for(group):
    """はじめてのライブ・ライブまとめのガイド（group が同じもの）"""
    res = {}
    for p in sorted(glob.glob(os.path.join(ROOT, '_guides', '*.html'))):
        t = open(p, encoding='utf-8').read(4000)
        g = re.search(r'^group: (.+)$', t, re.M)
        c = re.search(r'^guide_category: (.+)$', t, re.M)
        if not g or not c or g[1].strip() != group:
            continue
        pl = re.search(r'^permalink: (.+)$', t, re.M)
        url = pl[1].strip() if pl else '/guide/' + os.path.basename(p)[:-5].replace('_', '-') + '/'
        ti = re.search(r'^title: (.+)$', t, re.M)
        res.setdefault(c[1].strip(), []).append((url, ti[1].strip().strip("'\"") if ti else ''))
    return res


def tag(who):
    """「食」の札。6字まではそのまま。長い英字の名前は途中で切らず、6字以内の名前か頭文字に"""
    if len(who) <= 6:
        return who
    m = re.match(r'[A-Za-z][A-Za-z.\- ]*', who)
    if m:
        w = m.group(0).strip()
        return w if len(w) <= 6 else w[0]
    return who[:6]


def norm(n):
    return re.sub(r'\s', '', n or '')


def shops_of(group):
    s = load('data/shops.json')
    s = s if isinstance(s, list) else s['shops']
    mine = [x for x in s if group == x.get('group') or group in (x.get('groups') or [])]
    live = [x for x in mine if not x.get('closed') and not x.get('studio_only')]
    def key(x):
        pic = 1 if (x.get('youtube_id') or x.get('hotpepper_photo')) else 0
        main = 1 if x.get('group') == group else 0
        return (main, pic, x.get('visited_date') or '')
    live.sort(key=key, reverse=True)
    return mine, live


def link(url, label):
    return f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(label)}</a>'


def build(slug):
    d = load(f'scripts/group_profile_data/{slug}.json')
    if d.get('skip'):
        print('skip', slug)
        return
    g = d['group']
    name = d['name']
    out_path = os.path.join(ROOT, '_guides', f'{slug}.html')
    old = front_matter(out_path)
    date = old.get('date') or d.get('checked_at')
    ix = load('_data/group_ix.json').get(g, {})
    gl = guides_for(g)
    mem_guides = member_guides()
    mem_posts = {norm(fm.get('member')): url for fm, url in posts_by('member') if fm.get('group') == g}
    matome = [url for fm, url in posts_by('matome') if fm.get('group') == g]
    mine, live = shops_of(g)

    thumb = f'/assets/img/guide/{slug}.webp'
    fm = ['---', f'title: {yq(d["title"])}', f'description: {yq(d["description"])}', f'date: {yq(date)}',
          f'last_modified_at: {yq(d["checked_at"])}', 'guide_category: profile', f'group: {g}', 'pr: true']
    if os.path.exists(os.path.join(ROOT, thumb.lstrip('/'))):
        fm.append(f'thumbnail: {thumb}')
    fm.append(f'checked_at: {yq(d["checked_at"])}')
    fm.append('sources:')
    for s in d['sources']:
        fm += [f'- label: {yq(s["label"])}', f'  url: {s["url"]}']
    fm.append('summary:')
    fm += [f'- {yq(x)}' for x in d['summary']]
    fm.append('faq:')
    for f in d['faq']:
        fm += [f'- q: {yq(f["q"])}', f'  a: {yq(f["a"])}']
    fm.append('---')

    b = [f'<div class="pf" style="--pc:{d["color"]}">']
    b.append(f'<div class="pf-answer"><p>{d["answer"]}</p></div>\n')
    b += [f'<p>{p}</p>' for p in d['lead']]

    # メンバー
    mem = d.get('members') or []
    b.append(f'\n<h2 id="members">{esc(d["members_heading"])}</h2>')
    if d.get('members_note'):
        b.append(f'<p>{d["members_note"]}</p>')
    if mem:
        b.append('<ul class="pf-works">')
        last_gen = None
        for m in mem:
            if m.get('gen') and m['gen'] != last_gen:
                last_gen = m['gen']
            # 色がないメンバーの札: 英字の名前は、グループの全員が6字以内ならそのまま、長い人がいれば頭文字（途中で切らない）。日本語は頭の2字（姓が3字なら k に書く）
            en = [x['name'] for x in d['members'] if re.match(r'[A-Za-z]', x['name'])]
            k = m.get('color') or m.get('k') or (m['name'][:2] if m['name'] not in en else m['name'] if max(map(len, en)) <= 6 else m['name'][0])
            bits = []
            if m.get('gen'):
                bits.append(esc(m['gen']))
            if m.get('birth'):
                bits.append(ymd(m['birth']) + '生まれ')
            if m.get('from'):
                bits.append(esc(m['from']) + '出身')
            line = '・'.join(bits)
            if m.get('note'):
                line += ('｜' if line else '') + esc(m['note'])
            pm = mem_posts.get(norm(m['name']))
            more = f' <a href="{pm}">{esc(m["name"])}が行ったお店</a>' if pm else ''
            yomi = f'（{esc(m["yomi"])}）' if m.get('yomi') else ''
            mg = mem_guides.get(norm(m['name']).lower())
            nm = f'<a href="{mg}">{esc(m["name"])}</a>' if mg else esc(m['name'])
            b.append(f'  <li><span class="k">{esc(k)}</span><div><b>{nm}{yomi}</b><span>{line}{more}</span></div></li>')
        b.append('</ul>')
    if not mem:
        # メンバー表がないグループ（坂道など）でも、個人の紹介ページがあれば並べる
        own = []
        for gp in sorted(glob.glob(os.path.join(ROOT, '_guides', '*.html'))):
            gs = os.path.basename(gp)[:-5]
            if not os.path.exists(os.path.join(ROOT, 'scripts', 'profile_data', f'{gs}.json')):
                continue
            gt = open(gp, encoding='utf-8').read(3000)
            if re.search(rf'^group: *["\']?{re.escape(g)}["\']?\s*$', gt, re.M):
                pd = json.load(open(os.path.join(ROOT, 'scripts', 'profile_data', f'{gs}.json'), encoding='utf-8'))
                own.append((pd.get('member') or gs, f'/guide/{gs}/'))
        if own:
            b.append('<p>メンバー個人の紹介ページ：' + '・'.join(f'<a href="{u}">{esc(n)}</a>' for n, u in own) + '</p>')
    if d.get('former'):
        b.append('<p>これまでのメンバー：' + '／'.join(f'{esc(x["name"])}（{esc(x["note"])}）' for x in d['former']) + '</p>')

    # ひと目でわかる
    c = d['card']
    b.append(f'\n<h2>ひと目でわかる{esc(name)}</h2>')
    b.append('<div class="pf-card">\n  <div class="pf-card__head">')
    b.append(f'    <small>{esc(c.get("label", ""))}</small>\n    <p class="pf-card__name">{esc(name)}</p>\n    <p class="pf-card__yomi">{esc(d["yomi"])}</p>')
    if c.get('count'):
        b.append(f'    <span class="pf-card__color"><i></i>{esc(c["count"])}</span>')
    b.append('  </div>\n  <dl class="pf-card__facts">')
    for dt, dd in c['facts']:
        b.append(f'    <div><dt>{esc(dt)}</dt><dd>{dd}</dd></div>')
    b.append('  </dl>\n</div>')
    if d.get('nums'):
        b.append('<div class="pf-nums">')
        for n in d['nums']:
            b.append(f'  <div><b>{esc(n["n"])}<small>{esc(n.get("u", ""))}</small></b><span>{esc(n["t"])}</span></div>')
        b.append('</div>')

    # 歩み
    b.append(f'\n<h2>{esc(d["history_heading"])}</h2>\n<ul>')
    b += [f'  <li><strong>{esc(w)}</strong>：{t}</li>' for w, t in d['history']]
    b.append('</ul>')

    if d.get('quotes'):
        b.append('\n<h2>本人たちの言葉</h2>\n<div class="pf-quotes">')
        for q in d['quotes']:
            when = f'・{esc(q["date"])}' if q.get('date') else ''
            b.append(f'<blockquote class="pf-quote"><p>{esc(q["text"])}</p><footer>{esc(q["who"])}（{link(q["url"], q["src"])}{when}）</footer></blockquote>')
        b.append('</div>')

    if d.get('videos'):
        b.append('\n<h2>はじめて見るならこの動画</h2>')
        yt = f'（{link(d["youtube"], "公式チャンネル")}）' if d.get('youtube') else ''
        # videos_text: グループの公式チャンネルがまだないとき（前のグループの動画など）の説明
        b.append(f'<p>{d.get("videos_text") or f"{esc(name)}の公式YouTubeの動画です{yt}。タップすると再生します。"}</p>\n<div class="pf-videos">')
        for v in d['videos']:
            t = esc(v['title'])
            b.append(f'  <figure><button type="button" class="yt" data-yt="{esc(v["id"])}" aria-label="{t}を再生"><img src="https://i.ytimg.com/vi_webp/{esc(v["id"])}/hqdefault.webp" alt="{esc(name)} {t}（公式YouTube）のサムネイル" width="480" height="360" loading="lazy" decoding="async"><span class="play"></span></button><figcaption><b>{t}</b>{esc(v.get("sub", ""))}</figcaption></figure>')
        b.append('</div>')

    # ライブ
    fl = gl.get('firstlive', [])
    lv = gl.get('lives', [])
    if d.get('live_html') or fl or lv:
        b.append('\n<h2>ライブ</h2>')
        for url, _ in fl:
            b.append(f'<p class="first-live">🎤 ペンライトの色・コール・持ち物・当日の流れは：<a href="{url}">{esc(name)}のライブ初参戦ガイド</a></p>')
        for url, _ in lv:
            b.append(f'<p class="first-live">🎤 これまでのツアーと次の公演は：<a href="{url}">{esc(name)}のライブ・ツアーまとめ</a></p>')
        if d.get('live_html'):
            b.append(f'<p>{d["live_html"]}</p>')

    # 食
    b.append(f'\n<h2 id="food">{esc(name)}と「食」</h2>')
    if d.get('food'):
        b.append('<ul class="pf-works">')
        for f in d['food']:
            b.append(f'  <li><span class="k">{esc(tag(f["who"]))}</span><div><b>{esc(f["who"])}</b><span>{f["html"]}</span></div></li>')
        b.append('</ul>')
    if live:
        n = len([x for x in mine if not x.get('closed')])
        prefs = Counter(x.get('prefecture') for x in live if x.get('prefecture')).most_common(3)
        ps = '・'.join(f'{p}{k}軒' for p, k in prefs)
        b.append(f'<p>このサイトには、{esc(name)}がYouTubeや番組で訪れたお店が{n}軒載っています（{ps}など）。新しく行った回の、写真のあるお店から8軒です。</p>')
        ids = ','.join(x['id'] for x in live[:8])
        b.append(f'{{% include inline-shop-grid.html ids="{ids}" %}}')
        b.append('<div class="pf-cta">')
        b.append(f'  <p>{esc(name)}が訪れたお店を、地図で全部見る</p>')
        b.append('  <span>行きたいお店を保存して、聖地巡礼の計画に。</span>')
        b.append(f'  <a class="btn" href="/shops/?g={quote(g)}&amp;view=map">地図で{esc(name)}のお店を見る</a>')
        b.append('</div>')
        b.append('<ul>')
        if ix.get('u'):
            b.append(f'  <li><a href="{ix["u"]}">{esc(name)}が行ったお店（グループのページ）</a></li>')
        for url in matome:
            b.append(f'  <li><a href="{url}">{esc(name)}の聖地巡礼・ロケ地まとめ</a></li>')
        b.append('</ul>')
    elif d.get('food_shops'):
        # まだグループとしてのお店がなく、メンバーが前のグループで訪れたお店を案内するとき {html, ids, cta, url}
        fs = d['food_shops']
        b.append(f'<p>{fs["html"]}</p>\n{{% include inline-shop-grid.html ids="{fs["ids"]}" %}}')
        b.append(f'<div class="pf-cta">\n  <p>{esc(fs["cta"])}</p>\n  <span>行きたいお店を保存して、聖地巡礼の計画に。</span>\n  <a class="btn" href="{esc(fs["url"])}">地図でお店を見る</a>\n</div>')
    else:
        b.append(f'<p>このサイトには、{esc(name)}が訪れたお店はまだ載っていません。確かな出典のあるお店が見つかったら追加します。</p>')

    # 構造化データ
    ld = {'@context': 'https://schema.org', '@type': 'MusicGroup', 'name': d.get('official_name') or name,
          'alternateName': [x for x in [name, d['yomi'], *d.get('nick', [])] if x and x != (d.get('official_name') or name)],
          'url': f'{SITE}/guide/{slug}/'}
    if d.get('same_as'):
        ld['sameAs'] = d['same_as']
    if mem:
        ld['member'] = [{'@type': 'OrganizationRole', 'roleName': 'メンバー', 'member': {'@type': 'Person', 'name': m['name']}} for m in mem]
    b.append('<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + '</script>')
    b.append('</div>')

    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(fm) + '\n' + '\n'.join(b) + '\n')
    print('wrote', out_path)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    slugs = [os.path.basename(p)[:-5] for p in sorted(glob.glob(os.path.join(DATA, '*.json')))] if a[0] == '--all' else a
    for s in slugs:
        build(s)


if __name__ == '__main__':
    main()
