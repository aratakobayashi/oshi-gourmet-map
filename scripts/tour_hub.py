"""
tour_hub.py
ツアーまとめ（③。_posts・article_type: tourhub）を作る。1つのツアー・シリーズの全会場を1ページに:
日程と会場（あと○日）→ 会場ごと（会場のポイント・近い宿3軒・宿の検索・近くの聖地の数・参戦ガイドとホテルのページ）→
セットリスト（公演のあと。大手報道のものだけ・出典つき・閉じた <details>）→ 予習（はじめてのライブの定番曲）→ FAQ。
「<グループ> <ツアー名> 日程／会場／ホテル／セトリ」で探す人向け。

- データ: scripts/tour_hub_data/<name>.json（lives＝scripts/live_data の公演の slug。日程・会場・公式URLはそこから。
  times に公式で発表された開場・開演、setlists に公演後のセトリ [{date, venue, parts:[[見出し, 曲名…]], src:[名前, URL]}]）
- 会場のポイントは会場ガイドの summary の先頭3つ。近くの聖地は会場から3km（3軒未満なら10km）以内のグループの店の数
- 決まり: 公式・大手報道で確かめた事実だけ。値段・チケットの申し込み・体験談は書かない
- 何度実行しても同じ（公開日は最初のまま）
使い方: python scripts/tour_hub.py <name> …
"""
import datetime
import glob
import html
import json
import os
import re
import sys
import urllib.parse

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tour_article as T  # noqa: E402
import live_article as L  # noqa: E402
import first_live_article as F  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()


def J(p):
    return json.load(open(os.path.join(ROOT, p), encoding='utf-8'))


def esc(s):
    return html.escape(s or '', quote=True)


def build(name):
    d = J(f'scripts/tour_hub_data/{name}.json')
    g, slug = d['group'], d['slug']
    gix, venues, vnear = J('_data/group_ix.json'), J('_data/venues.json'), J('_data/venue_nearby.json')
    S, cards = J('data/shops.json'), J('_data/shop_cards.json')
    for _k, _c in json.load(open(os.path.join(ROOT, '_data/live_only_groups.json'), encoding='utf-8')).items():   # お店がまだないグループ（ライブのページだけ）
        gix.setdefault(_k, {'l': json.load(open(os.path.join(ROOT, '_data/groups.json'), encoding='utf-8'))[_k], 'c': _c, 'n': 0, 'u': ''})
    gl, color = gix[g]['l'], gix[g]['c']
    aka = L.AKA.get(g)
    gl_t = f'{gl}（{aka}）' if aka else gl
    lives = [J(f'scripts/live_data/{x}.json') | {'slug': x} for x in d['lives']]
    VN = lambda lv: lv.get('venue_name') or venues[lv['venue_key']]['name']   # 別の建物の名前（live_data の venue_name）
    lives.sort(key=lambda x: x['dates'][0])
    all_dates = [dt for lv in lives for dt in lv['dates']]
    times = d.get('times') or {}

    def tstr(lv, dt):
        # 時刻の文字列。ハブの times（[開場, 開演]）が優先、なければ参戦ガイドのデータ（live_data の times。「開演18:30」など公式の表記）
        if times.get(dt):
            return f'開場{times[dt][0]}／開演{times[dt][1]}'
        return (lv.get('times') or {}).get(dt, '')

    def evs(lv, dt):
        # 構造化データ。1日2回公演は2つのイベントにする（live_article.evs）
        return L.evs(lv['tour'], dt, tstr(lv, dt), lv['venue_key'], lv['official_url'], lv.get('venue_name', ''))
    n_shows = d.get('n_shows') or sum(len(evs(lv, dt)) for lv in lives for dt in lv['dates'])   # 1日2回公演は2つと数える（時刻が未発表で数えられないときは n_shows に書く）
    prev_set = d.get('setlists_prev')   # setlists が全部、前回までの公演のもの（このツアーのセトリはまだ）
    ck = d['checked_at']
    ofc = '発表' if d.get('source_note') else '公式発表'   # 公式サイトを読めないグループは報道の発表
    ckl = f'{ck[:4]}年{int(ck[5:7])}月{int(ck[8:10])}日'
    vn_names = [VN(lv) for lv in lives]
    # 章の id。同じ会場の公演が2つ（別のツアーなど）あるときは、2つめから日付を付けて id が重ならないようにする
    _seen = set()
    for lv in lives:
        lv['_aid'] = f'v-{lv["venue_key"]}' + (f'-{lv["dates"][0]}' if lv['venue_key'] in _seen else '')
        _seen.add(lv['venue_key'])
    upcoming = [lv for lv in lives if lv['dates'][-1] >= TODAY]
    nxt = (upcoming or lives[-1:])[0]

    own = [s for s in S if g in (s.get('groups') or [s.get('group')]) and not s.get('closed') and s.get('lat') and s.get('lng')
           and s['id'] in cards and not s.get('location_unverified')]

    def shrine(key):
        # 会場から近いグループの店（3km以内が3軒未満なら10kmまで）。(半径, 軒数, 近い順の[(km, 店)])
        v = venues[key]
        ds = sorted(((T.km((v['lat'], v['lng']), (s['lat'], s['lng'])), s) for s in own), key=lambda x: x[0])
        n3 = [x for x in ds if x[0] <= 3]
        if len(n3) >= 3:
            return 3, len(n3), n3
        n10 = [x for x in ds if x[0] <= 10]
        return 10, len(n10), n10

    def live_url(lv):
        return ('{% for p in site.posts %}{% if p.article_type == \'live\' and p.group == \'' + g + '\' and p.venue_key == \'' + lv['venue_key'] +
                '\' and p.live_end == \'' + lv['dates'][-1] + '\' %}{{ p.url }}{% endif %}{% endfor %}')

    # 題名は前の30字ほどに「グループ・ドーム公演/ツアー名・年・まとめ」（日程・セトリで探す人向け）
    _vt = d.get('title_venues') or '・'.join(vn_names)   # 会場が多いときはデータで短く（例「札幌・大阪・福岡・横浜」）
    title = f'{gl_t} {d.get("title_core") or d["series_long"]}まとめ｜' + _vt + 'の日程・時刻・セトリ・近くのホテル'
    desc = (f'{d["series_long"]}（' + '、'.join(f'{VN(lv)} {L.dlabel(lv["dates"])}' for lv in lives) +
            f'）の日程と会場、会場ごとの近い宿{"と近くの" + gl + "の聖地" if gix[g].get("u") else ""}、公演のあとのセットリストをまとめました。日程は{ckl}時点の{ofc}です。')
    if len(desc) > 200:   # 会場の多いツアーは、会場と初日だけの短い説明にする（検索結果で切れるため）
        def d1(lv):
            a, z = lv['dates'][0], lv['dates'][-1]
            return (f'{a[:4]}年' if a[:4] != y else '') + f'{int(a[5:7])}/{int(a[8:10])}' + ('' if a == z else '〜')
        y = lives[0]['dates'][0][:4]
        desc = (f'{d["series_long"]}の日程と会場（{y}年 ' + '・'.join(f'{VN(lv)} {d1(lv)}' for lv in lives) +
                f'）、会場から近い宿{"、近くの" + gl + "の聖地" if gix[g].get("u") else ""}をまとめました。{ckl}時点の{ofc}です。')
    summary = [f'{d["series_long"]}は' + '、'.join(f'{VN(lv)} {L.dlabel(lv["dates"])}' for lv in lives) +
               (f'など、全体で{d["total"]}（{ckl}時点の{ofc}。このページは会場ガイドのある{len(lives)}会場・{n_shows}公演）' if d.get('total') else f'の{len(lives)}会場・{n_shows}公演（{ckl}時点の{ofc}）')]
    tl = [f'{int(dt[5:7])}月{int(dt[8:10])}日は' + tstr(lv, dt).replace('／', '・') for lv in lives for dt in lv['dates'] if tstr(lv, dt)]
    if tl:
        summary.append('発表されている時刻: ' + '、'.join(tl))
    summary.append('会場ごとに、会場から近い宿（楽天トラベル）と宿の検索、' + (f'近くの{gl}の聖地、' if gix[g].get('u') else '') + '参戦ガイドをまとめています')
    summary.append('セットリストは公演のあと、大手報道のライブレポートに載ったものだけを出典つきで載せます')

    faq = [{'q': f'{d["series_long"]}の日程と会場は？',
            'a': '、'.join(f'{VN(lv)}（{L.dlabel(lv["dates"])}）' for lv in lives) + f'です。{ckl}時点の{ofc}で、変わることがあります。'}]
    if tl:
        faq.append({'q': '開場・開演の時刻は？', 'a': '、'.join(tl) + 'です' + (f'（{d["nagoya_note"].split("。")[0]}）。' if d.get('nagoya_note') else '（公式発表）。') + f'発表されていない公演の時刻は、{gl}の公式サイトで確かめてください。'})
    faq.append({'q': 'セットリストは？', 'a': d['setlist_pending'] + ('このページの「セットリスト」には、参考に前回の公演のものを載せています（ネタバレ注意）。' if prev_set else '') if prev_set or not d.get('setlists') else '公演のあと、大手報道のライブレポートに載ったセットリストをこのページの「セットリスト」に出典つきで載せています（ネタバレ注意）。'})
    if any(lv.get('tickets') for lv in lives):
        open_now = [f'{VN(lv)}の{t["name"]}（{int(t["end"][5:7])}月{int(t["end"][8:10])}日まで）' for lv in lives for t in lv.get('tickets', [])
                    if t.get('start') and t.get('end') and t['start'][:10] <= TODAY <= t['end'][:10]]
        faq.append({'q': 'チケットの受付は？', 'a': 'このページの「チケットの受付」に、会場ごとの受付の種類・期間・対象を公式のお知らせへのリンクつきで載せています（' + ckl + '時点）。値段や席ごとの条件は公式のお知らせで確かめてください。'})
    faq.append({'q': '会場の近くの宿は？', 'a': 'このページの会場ごとの「会場から近い宿」に、楽天トラベルの宿を会場から近い順に載せています。会場ごとの「近くのホテル」のページでは、最寄り駅ごとにさらに多くの宿を見られます。'})

    sources = [{'label': l, 'url': u} for l, u in d['sources']]
    old = sorted(glob.glob(os.path.join(ROOT, '_posts', f'*-{slug}.md')))
    date = os.path.basename(old[0])[:10] if old else TODAY
    fm = {'layout': 'post', 'title': title, 'date': date, 'last_modified_at': TODAY, 'checked_at': ck,
          'checked_label': '公演の日程', **({'src_kind': '公式発表と大手報道'} if d.get('source_note') else {}), 'description': desc, 'group': g, 'genre': 'ライブ', 'article_type': 'tourhub',
          'live_dates': all_dates, 'live_end': all_dates[-1],
          'tags': [gl] + ([aka] if aka else []) + [d['series_long'], *vn_names, 'ライブ', d.get('tag_kind', 'ドーム公演'), '日程', 'セトリ', '遠征'],
          'sources': sources, 'faq': faq, 'pr': True, 'summary': summary,
          'events': [e for lv in lives for dt in lv['dates'] for e in evs(lv, dt)]}
    th = f'assets/img/posts/{slug}/thumb.webp'
    if os.path.exists(os.path.join(ROOT, th)):
        fm['thumbnail'] = '/' + th

    b = [f'<div class="pf fl" style="--pc:{color}">']
    days = ''.join(f'<div><b>{a}</b><small>{w}</small></div>' for a, w in (F.md(x) for x in nxt['dates']))
    b.append(f'''<section class="fl-hero" aria-label="次の公演">
  <p class="fl-hero__k">NEXT · {esc(VN(nxt))}</p>
  <p class="fl-hero__v">{esc(d["series"])}</p>
  <p class="fl-hero__t">{esc(d["series_long"])}　{esc(d.get("total") or f"{len(lives)}会場・{n_shows}公演")}</p>
  <div class="fl-hero__days">{days}</div>
  <p class="live-cd" data-d="{nxt["dates"][0]}" data-e="{nxt["dates"][-1]}"><b>公演日</b>{F.jdate(nxt["dates"])}</p>
</section>''')
    b.append('<nav class="live-jump" aria-label="この記事の章"><a class="chip chip--area" href="#schedule">📅 日程</a>'
             + ('<a class="chip chip--area" href="#tickets">🎫 チケット</a>' if any(lv.get('tickets') for lv in lives) else '')
             + ''.join(f'<a class="chip chip--area" href="#{lv["_aid"]}">🏟 {esc(VN(lv))}{"（" + F.md(lv["dates"][0])[0] + "）" if lv["_aid"] != "v-" + lv["venue_key"] else ""}</a>' for lv in lives)
             + ('<a class="chip chip--area" href="#goods">🛍 グッズ</a>' if d.get('goods') else '') + '<a class="chip chip--area" href="#setlist">🎵 セトリ</a><a class="chip chip--area" href="#prep">🔰 はじめての人へ</a></nav>')
    b.append(f'<p>{d["lead"].rstrip("。")}（{ckl}時点）。</p>')

    b.append('<h2 id="schedule">📅 日程と会場</h2>')
    rows = []
    for lv in lives:
        vname = VN(lv)
        for i, dt in enumerate(lv['dates']):
            md_, w = F.md(dt)
            tt = tstr(lv, dt).replace('開場', '開場 ').replace('開演', '開演 ') or '時刻は未発表'
            rows.append(f'  <li{" class=\"is-past\"" if dt < TODAY else ""}><span class="tl-d"><b>{md_}</b><small>{w}</small></span>'
                        f'<span class="tl-v"><b>{esc(vname)}</b><small>{esc(tt)}</small></span>'
                        f'<a class="tl-go" href="{live_url(lv)}" aria-label="{esc(aka or gl)} {esc(vname)}公演の参戦ガイド">参戦ガイド</a></li>')
    b.append('<ol class="tl-sched">\n' + '\n'.join(rows) + '\n</ol>')
    if d.get('nagoya_note'):
        b.append(f'<p class="note">{esc(d["nagoya_note"])}</p>')
    b.append('<p class="note">日程は' + '・'.join(f'<a href="{esc(lv["official_url"])}" target="_blank" rel="noopener">{esc(VN(lv))}公演の{ofc}</a>' for lv in lives)
             + (('、時刻は' + '・'.join(f'<a href="{esc(u)}" target="_blank" rel="noopener">公式のお知らせ</a>' for u in ([d['times_src']] if isinstance(d.get('times_src'), str) else d.get('times_src') or []))) if times and d.get('times_src') else '') + f'より（{ckl}時点）。変わることがあるので、行く前に公式サイトで確かめてください。チケットの値段はこのページでは扱いません（受付の日程は「チケットの受付」に）。</p>')

    if any(lv.get('tickets') for lv in lives):
        b.append('<h2 id="tickets">🎫 チケットの受付</h2>')
        b.append(f'<p>会場ごとのチケットの受付です（{ckl}時点の{ofc}）。受付中のものは期限に気をつけてください。</p>')
        for lv in lives:
            if lv.get('tickets'):
                b.append(f'<h3 class="fl-h3">{esc(VN(lv))}（{F.jdate(lv["dates"])}）</h3>')
                b.append(L.tickets_html(lv['tickets'], lv.get('tickets_note', '') if lv is lives[-1] else ''))

    for lv in lives:
        key = lv['venue_key']
        vname = VN(lv)
        r, n, near = shrine(key)
        pts = F.guide_summary(key)[:3]
        vn = vnear.get(key) or {}
        hk, hj = vn.get('hk') or vname, vn.get('hj') or ''
        b.append(f'<h2 id="{lv["_aid"]}">🏟 {esc(vname)}（{F.jdate(lv["dates"])}）</h2>')
        if pts:
            b.append('<div class="fl-venue">\n  <p class="fl-venue__h"><b>会場のポイント</b></p>\n  <ul>' + ''.join(f'<li>{esc(x)}</li>' for x in pts) + '</ul>\n'
                     f'  <div class="btn-row"><a class="btn" href="{live_url(lv)}">{esc(gl + (f'（{aka}）' if aka else ''))} {esc(vname)}公演 参戦ガイド（座席・アクセス・近くのホテル）</a><a class="btn" href="/guide/{key}/">{esc(vname)} ライブ参戦ガイド</a></div>\n</div>')
        if n:
            b.append(f'<h3 class="fl-h3">🍽 会場の近くの{esc(gl)}の聖地（{r}km以内に{n}軒）</h3>')
            b.append('<ul class="wrs">' + ''.join(
                f'<li class="wr">{{% include wr-open.html id="{x["id"]}" %}}<span class="wr__k">{T.ym(x.get("visited_date"))}</span><b class="wr__name">{esc(x["name"])}</b>'
                f'<span class="wr__t">{esc(T.row_text(x, km, g))}</span>{{% include wr-close.html id="{x["id"]}" %}}</li>' for km, x in near[:3]) + '</ul>')
            if n > 3:
                b.append(f'<p class="tl-seichi"><a href="{live_url(lv)}#seichi">ほかの{n - 3}軒も参戦ガイドで見る</a></p>')
        b.append(f'<h3 class="fl-h3">🛏 {esc(vname)}の近くに泊まる</h3>')
        b.append('<div class="stay-in">\n  <p class="stay-in__h"><span aria-hidden="true">🛏</span> ' + esc(hk) + '周辺に泊まる<small class="stay-in__pr">PR</small></p>\n  <div class="btn-row">\n'
                 + (f'    {{% include affiliate-link.html url="https://www.jalan.net/uw/uwp2011/uww2011init.do?keyword={hj}" label="じゃらんで探す" class="btn btn--accent" service="jalan" %}}\n' if hj else '')
                 + f'    {{% include affiliate-link.html url="https://kw.travel.rakuten.co.jp/keyword/Search.do?charset=utf-8&f_query={urllib.parse.quote(hk)}" label="楽天トラベルで探す" class="btn" service="rakuten" %}}\n'
                 '  </div>\n</div>')
        b.append(f'{{% include venue-hotels.html key="{key}" limit=3 top=true %}}{{% include hotels-link.html key="{key}" %}}{{% include travel-pack.html key="{key}" %}}')


    if d.get('goods'):
        b.append('<h2 id="goods">🛍 グッズ</h2>')
        b.append('<div class="fl-goods">' + ''.join(f'<div><b>{esc(t)}</b><span>{esc(x)}（<a href="{esc(u)}" target="_blank" rel="noopener">公式のお知らせ</a>）</span></div>' for t, x, u in d['goods']) + '</div>')
    b.append('<h2 id="setlist">🎵 セットリスト</h2>')
    if d.get('setlists'):
        if prev_set:
            b.append(f'<p>{esc(d["setlist_pending"])}参考に、前回の公演のセットリストを載せます。</p>')
        for st in d['setlists']:
            det = [f'  <p><b>{esc(k)}</b>：{esc(v)}</p>' for k, v in st['parts']]
            lab, url = st['src']
            b.append(f'<details class="setl">\n  <summary>{esc(st["title"])}（ネタバレ注意）</summary>\n' + '\n'.join(det)
                     + f'\n  <p class="note">出典：<a href="{esc(url)}" target="_blank" rel="noopener">{esc(lab)}</a></p>\n</details>')
    else:
        b.append(f'<p>{esc(d["setlist_pending"])}</p>')

    fl = d.get('first_live')
    b.append('<h2 id="prep">🔰 はじめての人へ・予習</h2>')
    if fl and os.path.exists(os.path.join(ROOT, 'scripts/first_live_data', g.replace('_', '-') + '.json')):
        fd = J(f'scripts/first_live_data/{g.replace("_", "-")}.json')
        b.append(f'<p>{fd["setlist"].get("top_label", "直近の大きな3公演すべてで歌われた曲（大手報道のセットリストから）")}：</p>')
        b.append('<ul class="setl-top">' + ''.join(f'<li>{esc(t)}</li>' for t in fd['setlist']['top']) + '</ul>')
        b.append(f'<div class="pf-cta">\n  <p>{esc(gl)}のライブにはじめて行く人へ</p>\n  <span>入場と本人確認・席の種類・ペンライト・撮影・コール・予習の動画・グッズの買い方を、公式の案内からまとめています。</span>\n'
                 f'  <a class="btn" href="/guide/{fl}/">{esc(aka or gl)}のライブ初参戦ガイド（ペンライトの色・コール）</a>\n</div>')
    b.append(f'{{% include album-buy.html group="{g}" %}}')   # CD・円盤（_data/group_album.json にあるグループだけ）
    b.append(f'{{% include live-list.html group="{g}" title="{esc(gl)}のこれからの公演（参戦ガイド）" %}}')
    _src = d.get('source_note') or f'{esc(gl)}公式サイトの発表'   # 公式サイトを読めないグループは「大手報道と公式YouTube」など
    b.append(f'<p class="note">このページは{ckl}に、{_src}で確かめた内容です。会場のポイントは各会場の公式サイトにもとづく会場ガイドから、宿は楽天トラベルの情報です。</p>')
    b.append('</div>')

    for o in old:
        os.remove(o)
    out = os.path.join(ROOT, '_posts', f'{date}-{slug}.md')
    open(out, 'w', encoding='utf-8').write('---\n' + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000) + '---\n' + '\n\n'.join(b) + '\n')
    print(out)


if __name__ == '__main__':
    for n in sys.argv[1:]:
        build(n)
