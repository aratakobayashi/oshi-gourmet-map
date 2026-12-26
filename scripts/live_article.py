"""
live_article.py
グループ×会場の「公演の参戦ガイド」記事（_posts/、article_type: live）を作る。
「イコラブ バンテリンドーム」のように「グループ名＋会場名」で探す人に向けた1公演（同じ会場の連続日）＝1記事。

- 日程・会場・時刻・公演名は scripts/live_data/<slug>.json の公式データだけから書く（終わった公演・未発表は作らない）
- 行き方・座席・持ち込み・当日の準備は会場データ scripts/venue_data/<key>.json と会場ガイドの図（assets/img/guide/<key>/）
- 近くの聖地: そのグループのメンバーが行った店を会場から近い順（3km、少なければ10km）。無ければ同じ都道府県のグループの店、
  それも無ければ会場の近くのほかの推しの店（_data/venue_nearby.json）
- 泊まる（じゃらん・楽天トラベル）を記事の上と「泊まる」の章に
- 値段・チケットの申し込み・セットリスト・体験談は書かない

live_data の形:
{
  "slug": "equal-love-vantelin-dome-nagoya-2026", "group": "equal_love",
  "tour": "公演名", "official_url": "https://…", "checked_at": "2026-10-26",
  "sources": [{"label": "…", "url": "…"}],
  "venue_key": "vantelin-dome-nagoya", "dates": ["2026-12-05"], "times": {"2026-12-05": "開場16:00／開演17:30"},
  "public_note": "（任意）記事に載せる公式の注意。調べたときのメモ（note）は記事に出さない"
}
使い方: python scripts/live_article.py <slug> [<slug> …] / --all（scripts/live_data の全部）
"""
import datetime
import glob
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tour_article as T  # noqa: E402

ROOT = T.ROOT
TODAY = datetime.date.today().isoformat()
NEAR_KM, FAR_KM, MAX_ROWS, MIN_ROWS, PREF_ROWS = 3.0, 10.0, 8, 3, 6
WEEK = '月火水木金土日'
NEWS = ('thetv.jp', 'oricon.co.jp', 'mdpr.jp', 'thefirsttimes.jp', 'realsound.jp', 'natalie.mu', 'modelpress', 'billboard-japan', 'musicman', 'barks.jp', 'daily.co.jp', 'sponichi', 'nikkansports', 'hochi')
# 検索でよく使われる呼び名（題名とタグに足す）
AKA = {'twiine': 'ツイン', 'equal_love': 'イコラブ', 'numberi': 'ナンバーアイ', 'befirst': 'ビーファースト', 'kpop_enhypen': 'エンハイフン', 'daice': 'ダイス', 'notme': 'ノイミー', 'neajoy': 'ニアジョイ', 'kismai': 'キスマイ', 'kingprince': 'キンプリ',
       'sixtones': 'ストーンズ', 'travisjapan': 'トラジャ', 'hihijets': 'ハイハイ',
       'kanjani': 'エイト', 'momoclo': 'ももクロ', 'ebichu': 'エビ中',
       'tokisen': '超とき宣', 'fruitszipper': 'ふるっぱー', 'bokuao': 'ぼくあお',
       'kpop_straykids': 'スキズ', 'kpop_seventeen': 'セブチ', 'kpop_lesserafim': 'ルセラ', 'kpop_andteam': 'エンティーム', 'kpop_txt': 'TXT', 'niziu': 'ニジュー', 'kpop_nctwish': 'エヌシーティーウィッシュ', 'kpop_ateez': 'エイティーズ', 'kpop_zb1': 'ゼベワン', 'kpop_boynextdoor': 'ボネクド', 'candytune': 'きゃんちゅー', 'cutiestreet': 'きゅーすと', 'ilife': 'アイライフ', 'kpop_taeyeon': 'テヨン', 'kpop_bts': 'バンタン', 'kpop_babymonster': 'ベビモン', 'acees': 'エイシーズ', 'imp': 'インプ', 'sweetsteady': 'すいすて', 'ryugujo': 'リュウグウジョウ', 'buddiis': 'バディーズ', 'psychicfever': 'サイキックフィーバー'}


def J(p):
    return json.load(open(os.path.join(ROOT, p), encoding='utf-8'))


def dlabel(ds):
    """2026年12月5日（土）・6日（日） / 年をまたぐときは年を両方に"""
    ds = sorted(ds)
    out = []
    for i, d in enumerate(ds):
        y, m, dd = int(d[:4]), int(d[5:7]), int(d[8:10])
        w = WEEK[datetime.date(y, m, dd).weekday()]
        if i == 0:
            out.append(f'{y}年{m}月{dd}日（{w}）')
        elif d[:7] == ds[i - 1][:7]:
            out.append(f'{dd}日（{w}）')
        elif d[:4] == ds[i - 1][:4]:
            out.append(f'{m}月{dd}日（{w}）')
        else:
            out.append(f'{y}年{m}月{dd}日（{w}）')
    return '・'.join(out)


def drange(ds):
    """題名用: 2026年12月5日 / 2026年11月26日〜29日 / 2026年12月31日〜2027年1月1日"""
    a, z = sorted(ds)[0], sorted(ds)[-1]
    f = lambda d: f'{int(d[5:7])}月{int(d[8:10])}日'
    if a == z:
        return f'{a[:4]}年{f(a)}'
    if a[:4] != z[:4]:
        return f'{a[:4]}年{f(a)}〜{z[:4]}年{f(z)}'
    if a[:7] == z[:7]:
        return f'{a[:4]}年{f(a)}〜{int(z[8:10])}日' if len(ds) > 2 else f'{a[:4]}年{f(a)}・{int(z[8:10])}日'
    return f'{a[:4]}年{f(a)}〜{f(z)}' if len(ds) > 2 else f'{a[:4]}年{f(a)}・{f(z)}'


def dshort(ds):
    ds = sorted(ds)
    return '・'.join(f'{int(d[5:7])}/{int(d[8:10])}' for d in ds)


def svg_size(p):
    t = open(os.path.join(ROOT, p), encoding='utf-8').read(600)
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', t)
    return (int(float(m.group(1))), int(float(m.group(2)))) if m else (600, 600)


def nobr(s):
    return re.sub(r'<br\s*/?>', '', s or '')


def guide_sources(key):
    """会場ガイドの front matter の sources（会場の公式ページ）"""
    p = os.path.join(ROOT, '_guides', f'{key}.html')
    if not os.path.exists(p):
        return []
    import yaml
    fm = yaml.safe_load(open(p, encoding='utf-8').read().split('---')[1])
    return [{'label': x['label'], 'url': x['url']} for x in (fm.get('sources') or [])]


def old_date(slug):
    """作り直すときは最初の公開日をそのまま使う（URLを変えない）"""
    old = sorted(glob.glob(os.path.join(ROOT, '_posts', f'*-{slug}.md')))
    return os.path.basename(old[0])[:10] if old else None


def ev(name, d, t, key, url, vn=''):
    """構造化データ MusicEvent 用（_includes/event-ld.html）。t は「開場16:00／開演18:00」の形"""
    t = t or ''
    door = re.search(r'開場\s*(\d{1,2}:\d{2})', t)
    start = re.search(r'開演\s*(\d{1,2}:\d{2})', t)
    z = lambda m: m.group(1).zfill(5) if m else ''
    e = {'name': name, 'date': d, 'start': z(start), 'door': z(door), 'venue_key': key, 'url': url}
    if vn:
        e['venue_name'] = vn
    return e


def evs(name, d, t, key, url, vn=''):
    """1日の公演の構造化データ。2回公演（「1回目 開場10:30／開演12:30、2回目 開場17:00／開演19:00」）は2つにする"""
    parts = [x for x in re.split(r'[、,]', t or '') if '開演' in x] or [t]
    return [ev(name, d, x, key, url, vn) for x in parts]


def tickets_html(tk, note='', today=None):
    """チケットの受付（公式のお知らせにある 種類・期間・対象・券種だけ。値段は書かない）。
    tk: [{name, start, end（"2026-11-21T19:30"・未発表なら空）, who, what, url（公式のお知らせ）, note}]。
    状態（受付中・これから・終了）は作ったときの日付で入れ、app.js が見る人の時刻で書き直す（.tk[data-s][data-e]）"""
    now = (today or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%dT%H:%M'))   # 日本時間
    wd = '月火水木金土日'

    def jp(x):
        d = datetime.datetime.fromisoformat(x)
        return f'{d.month}月{d.day}日（{wd[d.weekday()]}）' + (d.strftime("%H:%M") if 'T' in x else '')   # 時刻が未発表なら日付だけ
    rows, done = [], []
    for t in tk:
        s, e = t.get('start') or '', t.get('end') or ''
        # 終わりのない受付（一般発売の先着など。end が空で start だけ）は「発売中」
        st = (('受付中' if s <= now <= e else 'これから' if now < s else '終了') if e else ('発売中' if s <= now else 'これから')) if s else '未発表'
        cls = {'受付中': 'is-open', '発売中': 'is-open', 'これから': 'is-soon', '終了': 'is-done', '未発表': 'is-tba'}[st]
        period = (f'{jp(s)}〜{jp(e)}' if e else f'{jp(s)}〜' + (f'（{t["note"]}）' if t.get('note') else '')) if s else (t.get('note') or '日程は未発表')
        sub = '・'.join(x for x in (t.get('who'), t.get('what')) if x)
        (done if st == '終了' else rows).append((['受付中', '発売中', 'これから', '未発表', '終了'].index(st), s or '9999', f'  <li class="tk {cls}" data-s="{s}" data-e="{e}"><span class="tk__st">{st}</span><b class="tk__n">{T.esc(t["name"])}</b>'
                    f'<span class="tk__p">{T.esc(period)}</span>' + (f'<span class="tk__w">{T.esc(sub)}</span>' if sub else '')
                    + f'<a class="tk__go" href="{T.esc(t["url"])}" target="_blank" rel="noopener">公式のお知らせ</a></li>'))
    # 受付中 → これから → 未発表 の順に。終わった受付は閉じた <details> に
    out = '<ol class="tk-list">\n' + '\n'.join(x[2] for x in sorted(rows)) + '\n</ol>' if rows else ''
    if done:
        out += (f'\n<details class="tk-done"><summary>終わった受付（{len(done)}）</summary>\n<ol class="tk-list">\n'
                + '\n'.join(x[2] for x in sorted(done, key=lambda x: x[1])) + '\n</ol>\n</details>')
    out += ('\n<p class="note">' + (T.esc(note) + ' ' if note else '') + '値段や席ごとの条件は公式のお知らせで確かめてください。'
            'チケットは公式の受付（公式のリセールがあればそれ）で買い、転売サイトでは買わないようにしましょう。</p>')
    return out


def stay_box(name, hk, hj, top=False):
    return (f'<div class="stay-in{" stay-in--top" if top else ""}">\n  <p class="stay-in__h"><span aria-hidden="true">🛏</span> {T.esc(name)}周辺に泊まる<small class="stay-in__pr">PR</small>'
            + ('<a class="stay-in__more" href="#stay">宿の選び方 ↓</a>' if top else '') + '</p>\n  <div class="btn-row">\n'
            f'    {{% include affiliate-link.html url="https://www.jalan.net/uw/uwp2011/uww2011init.do?keyword={hj}" label="じゃらんで探す" class="btn btn--accent" service="jalan" %}}\n'
            f'    {{% include affiliate-link.html url="https://kw.travel.rakuten.co.jp/keyword/Search.do?charset=utf-8&f_query={urllib.parse.quote(hk)}" label="楽天トラベルで探す" class="btn" service="rakuten" %}}\n'
            '  </div>\n</div>')


def build(slug, ctx):
    spec = J(f'scripts/live_data/{slug}.json')
    S, cards, gix, venues, vnear = ctx['S'], ctx['cards'], ctx['gix'], ctx['venues'], ctx['vnear']
    g = spec['group']
    for _k, _c in json.load(open(os.path.join(ROOT, '_data/live_only_groups.json'), encoding='utf-8')).items():   # お店がまだないグループ（ライブのページだけ）
        gix.setdefault(_k, {'l': json.load(open(os.path.join(ROOT, '_data/groups.json'), encoding='utf-8'))[_k], 'c': _c, 'n': 0, 'u': ''})
    gl, color = gix[g]['l'], gix[g]['c']
    key = spec['venue_key']
    v = venues[key]
    vd = J(f'scripts/venue_data/{key}.json')
    vname = spec.get('venue_name') or v['name']   # 同じ会場データの別の建物（マリンメッセ福岡 B館など）は live_data の venue_name
    lat, lng = v['lat'], v['lng']
    dates = sorted(spec['dates'])
    ended = dates[-1] < TODAY
    if ended and not old_date(slug):
        print(slug, '終わった公演なので作らない')
        return None   # 終わった公演でも、記事がすでにあれば「公演のあと」の章（セトリ・次の公演）を足して作り直す
    setls = spec.get('setlist') or []
    if isinstance(setls, dict):
        setls = [setls]
    times = spec.get('times') or {}
    dl = dlabel(dates)
    ck = spec['checked_at']
    ckl = f'{ck[:4]}年{int(ck[5:7])}月{int(ck[8:10])}日'
    tour = spec['tour']
    # 公式ページが読めず報道で確かめた公演は、リンクの文言を「発表を伝える記事」に
    news = any(x in spec['official_url'] for x in NEWS)
    olink = '発表を伝える記事' if news else '公式の公演情報'
    ofc = '発表' if news else '公式発表'
    hk, hj = vnear[key]['hk'], vnear[key]['hj']
    has_guide = os.path.exists(os.path.join(ROOT, '_guides', f'{key}.html'))
    first_live = g.replace('_', '-') + '-first-live'   # グループの「はじめてのライブ」（_guides。あればリンク）
    has_first = os.path.exists(os.path.join(ROOT, '_guides', f'{first_live}.html'))
    # この公演を含むツアーまとめ（scripts/tour_hub_data。あればリンク）
    hub = None
    for hp in glob.glob(os.path.join(ROOT, 'scripts/tour_hub_data/*.json')):
        hd = json.load(open(hp, encoding='utf-8'))
        if slug in hd.get('lives', []):
            hub = hd
    aka_or = AKA.get(g, gl)
    has_hotels = bool((J('_data/venue_hotels.json').get(key) or {}).get('hotels')) if os.path.exists(os.path.join(ROOT, '_data/venue_hotels.json')) else False
    vpref = spec.get('pref') or ''

    # 近くの聖地
    own = [s for s in S if g in (s.get('groups') or [s.get('group')]) and not s.get('closed')
           and s.get('lat') and s.get('lng') and s['id'] in cards and not s.get('location_unverified')]
    near = sorted(((T.km((lat, lng), (s['lat'], s['lng'])), s) for s in own), key=lambda x: x[0])
    rows = [(d, s) for d, s in near if d <= NEAR_KM]
    r = NEAR_KM
    if len(rows) < MIN_ROWS:
        rows = [(d, s) for d, s in near if d <= FAR_KM]
        r = FAR_KM
    rows = rows[:MAX_ROWS]
    if not vpref:
        vpref = next((x.get('pref') for x in [spec] if x.get('pref')), '') or vd.get('pref', '')
    pref_rows = []
    if not rows and vpref:
        pref_rows = [(d, s) for d, s in near if s.get('prefecture') == vpref][:PREF_ROWS]
    others = [x for x in vnear[key]['ids'] if x['id'] in cards and x['id'] not in {s['id'] for _, s in rows}][:4]
    ids = [s['id'] for _, s in rows + pref_rows]

    # 図（会場ガイドのもの）
    figs = {}
    for f in ('access', 'seats', 'rules', 'prepare'):
        p = f'assets/img/guide/{key}/{f}.svg'
        if os.path.exists(os.path.join(ROOT, p)):
            figs[f] = (p, *svg_size(p))

    st = vd.get('stations') or []
    st0 = st[0] if st else None
    rules = [nobr(x['label']) for x in (vd.get('rules') or {}).get('items', [])]
    prep = (vd.get('prepare') or {}).get('items', [])
    tiers = (vd.get('seats') or {}).get('tiers', [])

    gl_t = f'{gl}（{AKA[g]}）' if g in AKA else gl
    # 題名は検索結果で見える前の30字ほどに「グループ・会場・年・参戦ガイド」を入れる（日付は説明文と本文に）
    title = f'{gl_t} {vname}公演{dates[0][:4]} 参戦ガイド｜座席・アクセス・持ち込み・近くのホテル・聖地'
    if ended and setls:   # 公演のあとは「セトリ」で探す人が多いので、題名の前の方にセトリを
        title = f'{gl_t} {vname}公演{dates[0][:4]} セトリ・参戦ガイド｜座席・アクセス・近くのホテル・聖地'
    tname = f'『{tour}』' if tour.startswith(gl) else f'{gl}『{tour}』'
    shrine = (f'会場から{r:.0f}km以内に{gl}のメンバーが行ったお店が{len(rows)}軒' if rows else
              (f'{vpref}にある{gl}の聖地{len(pref_rows)}軒' if pref_rows else '会場の近くのほかの推しの聖地'))
    desc = (f'{tname}の{vname}公演（{dl}）に行く人へ。最寄り駅と行き方、座席のつくり、持ち込めないもの、当日の準備、'
            f'会場の近くに泊まる宿の探し方、{shrine}をまとめました。日程は{ckl}時点の{ofc}です。')
    summary = [f'{tname}の{vname}公演は{dl}（{ckl}時点の{ofc}）']
    if st0:
        summary.append(f'最寄り駅は{st0["name"]}（{st0["exit"]}）' + (f'。{st[1]["name"]}からは{st[1]["exit"]}' if len(st) > 1 else ''))
    if rules:
        summary.append('会場のルールで持ち込めないもの: ' + '、'.join(rules[:4]) + '（公演ごとの案内も確かめる）')
    summary.append(shrine + ('。会場からの近さ順に載せています' if rows else ''))

    faq = [{'q': f'{gl}の{vname}公演はいつですか？',
            'a': f'{dl}です（{tour}）。' + ''.join(f'{int(d[5:7])}月{int(d[8:10])}日は{times[d]}。' for d in dates if times.get(d)) +
                 f'{ckl}時点の{ofc}で、変わることがあります。最新は{gl}の公式サイトで確かめてください。'}]
    if st0:
        faq.append({'q': f'{vname}の最寄り駅はどこですか？',
                    'a': f'{st0["name"]}です（{st0["exit"]}）。' + ''.join(f'{x["name"]}からは{x["exit"]}。' for x in st[1:3])})
    if rules:
        faq.append({'q': f'{vname}に持ち込めないものは？',
                    'a': '会場のルールで、' + '、'.join(rules) + 'は持ち込めません。うちわ・ペンライト・双眼鏡などの扱いは公演ごとに主催者が決めるので、' + gl + 'の公式の案内で確かめてください。'})
    if rows:
        faq.append({'q': f'{vname}の近くに{gl}の聖地はありますか？',
                    'a': f'会場から{r:.0f}km以内に{len(rows)}軒あります。' + '、'.join(f'{s["name"]}（約{d:.1f}km）' for d, s in rows[:3]) + 'などです。距離は直線距離です。'})
    elif pref_rows:
        faq.append({'q': f'{vname}の近くに{gl}の聖地はありますか？',
                    'a': f'{re.sub(r"\d+日$", "", ckl)}時点で会場から{FAR_KM:.0f}km以内にはありませんが、{vpref}には' + '、'.join(s['name'] for _, s in pref_rows[:3]) + 'などがあります。'})
    if spec.get('tickets'):
        tk = [t for t in spec['tickets'] if t.get('start')]
        faq.append({'q': f'{gl}の{vname}公演のチケットの受付は？',
                    'a': '、'.join(f'{t["name"]}（{int(t["start"][5:7])}月{int(t["start"][8:10])}日〜' + (f'{int(t["end"][5:7])}月{int(t["end"][8:10])}日）' if t.get('end') else (f'。{t["note"]}）' if t.get('note') else '）')) for t in tk)
                         + (f'があります（{ckl}時点の{ofc}）。' if tk else f'期間が決まった受付は、{ckl}時点ではまだ発表されていません。') + ''.join(f'{t["name"]}は{t["note"]}。' for t in spec['tickets'] if not t.get('start') and t.get('note'))
                         + 'くわしい条件と値段は公式のお知らせで確かめてください。'})
    faq.append({'q': '会場の近くに泊まる宿はどう探せばいいですか？',
                'a': (f'この記事の「会場から近い宿」に、{vname}から近い順に宿を載せています（楽天トラベル）。「{vname}周辺に泊まる」から、じゃらん・楽天トラベルで検索もできます。' if has_hotels else f'この記事の「{vname}周辺に泊まる」から、じゃらん・楽天トラベルで会場の近くの宿を検索できます。') + f'終演後の駅は混み合うので、移動の少ない宿を早めに探しておくと安心です。'})

    fm = {
        'layout': 'post', 'title': title, 'date': spec.get('date') or old_date(slug) or TODAY, 'last_modified_at': TODAY,
        'checked_at': ck, 'checked_label': '公演の日程と会場のルール', 'description': desc, 'group': g,
        'genre': 'ライブ', 'article_type': 'live', 'venue_key': key, 'live_dates': dates, 'live_end': dates[-1],
        'tags': [gl] + ([AKA[g]] if g in AKA else []) + [tour, vname, 'ライブ', '参戦', 'アクセス', '遠征', '聖地巡礼'],
        'sources': spec['sources'] + guide_sources(key)[:3],
        'shop_ids': ids, 'faq': faq, 'pr': True, 'summary': summary,
        'events': [e for d in dates for e in evs(tour, d, times.get(d), key, spec['official_url'], spec.get('venue_name', ''))],
    }
    if news:  # 日程の出典が報道のときは「公式サイトで確かめた」と書かない（会場のルールは会場の公式サイト）
        fm['src_kind'] = '公式サイトと大手報道'
    if os.path.exists(os.path.join(ROOT, 'assets/img/posts', slug, 'thumb.webp')):
        fm['thumbnail'] = f'/assets/img/posts/{slug}/thumb.webp'   # グループ名・会場・日程入り（scripts/live_thumbs.py）
    elif has_guide:
        fm['thumbnail'] = f'/assets/img/guide/{key}.webp'
    import yaml
    fm_txt = yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000)

    b = [f'<div class="pf" style="--pc:{color}">', '']
    b.append(f'{{% assign _today = site.time | date: "%Y-%m-%d" %}}{{% if _today > page.live_end %}}<p class="notice">この公演は終わりました。{gl}のこれからの公演は'
             f'<a href="{T.esc(spec["official_url"])}" target="_blank" rel="noopener">公式サイト</a>で確かめてください。</p>{{% endif %}}')
    # 公演のあと（終わった日のあとに作り直したページと、作ったあとに公演が終わったページの両方で出る）
    aft = [f'{{% if _today > page.live_end %}}<section class="after-show" id="after">', f'<h2>🎵 公演のあと（セトリ・次の公演）</h2>']
    if setls:
        for sl_ in setls:
            lab, url = sl_['src']
            aft.append(f'<details class="setl">\n  <summary>{T.esc(sl_["title"])}のセットリスト（ネタバレ注意）</summary>\n'
                       + '\n'.join(f'  <p><b>{T.esc(k)}</b>：{T.esc(v)}</p>' for k, v in sl_['parts'])
                       + f'\n  <p class="note">出典：<a href="{T.esc(url)}" target="_blank" rel="noopener">{T.esc(lab)}</a></p>\n</details>')
    else:
        aft.append('<p>セットリストは、大手報道のライブレポートに載ったら、出典つき・ネタバレ注意の閉じた形でここに載せます。</p>')
    for t_, x_, u_ in spec.get('after') or []:
        _al = '伝える記事' if any(x in u_ for x in NEWS) else '公式のお知らせ'
        aft.append(f'<p><b>{T.esc(t_)}</b>：{T.esc(x_)}（<a href="{T.esc(u_)}" target="_blank" rel="noopener">{_al}</a>）</p>')
    if hub:
        aft.append(f'<p class="first-live">ほかの会場の日程・セトリは：<a href="{{% for p in site.posts %}}{{% if p.slug == \'{hub["slug"]}\' %}}{{{{ p.url }}}}{{% endif %}}{{% endfor %}}">{aka_or} {hub["title_core"]}まとめ</a></p>')
    aft.append(f'{{% include live-list.html group="{g}" title="{T.esc(gl)}のこれからの公演" %}}')
    aft.append('</section>{% endif %}')
    b.append('\n'.join(aft))
    b.append(f'<p><strong>{gl}</strong>『{T.esc(tour)}』の<strong>{T.esc(vname)}</strong>公演は、<strong>{dl}</strong>です'
             f'（<a href="{T.esc(spec["official_url"])}" target="_blank" rel="noopener">{olink}</a>・{ckl}時点）。'
             f'この記事では、{T.esc(vname)}への行き方・座席のつくり・持ち込めないもの・当日の準備と、会場の近くに泊まる宿の探し方、'
             + (f'{gl}のメンバーが番組やYouTubeで訪れたお店をまとめました。</p>' if gix[g].get('u') else '会場の近くにある推しの聖地をまとめました。</p>'))
    # 公演までの日数（app.js が data-d から書き換える。JSが動かなくても日程が読める）と、章へのボタン
    b.append(f'<p class="live-cd" data-d="{dates[0]}" data-e="{dates[-1]}"><b>公演日</b>{dl}</p>')
    jumps = ([('after', 'セトリ' if spec.get('setlist') else '公演のあと')] if ended else []) + [('date', '日程')] + ([('tickets', 'チケット')] if spec.get('tickets') else []) + [('access', '行き方')] + ([('seats', '座席')] if tiers else []) \
        + ([('rules', '持ち込み')] if (rules or prep) else []) + [('stay', '泊まる'), ('seichi', '近くの聖地')]
    b.append('<nav class="live-jump" aria-label="この記事の章">' + ''.join(f'<a class="chip chip--area" href="#{i}">{t}</a>' for i, t in jumps) + '</nav>')
    # 公演の日の空室検索と近い宿3軒（楽天）を先に、宿の予約サイトでの検索をそのあとに
    b.append(f'{{% include venue-hotels.html key="{key}" limit=3 top=true %}}{{% include hotels-link.html key="{key}" %}}')
    b.append(stay_box(vname, hk, hj, top=True))

    if has_first:
        b.append(f'<p class="first-live">はじめて{gl}のライブに行くなら：<a href="/guide/{first_live}/">{aka_or}のライブ初参戦ガイド（ペンライトの色・コール・定番曲・入場）</a></p>')
    if hub:
        b.append(f'<p class="first-live">ほかの会場の日程・時刻・セトリは：<a href="{{% for p in site.posts %}}{{% if p.slug == \'{hub["slug"]}\' %}}{{{{ p.url }}}}{{% endif %}}{{% endfor %}}">{aka_or} {hub["title_core"]}まとめ</a></p>')
    b.append('<h2 id="date">公演の日程</h2>')
    b.append('<ul class="live-dates">\n' + ''.join(
        f'  <li><b>{dlabel([d])}</b>{"<span>" + T.esc(times[d]) + "</span>" if times.get(d) else ""}</li>\n' for d in dates) + '</ul>')
    b.append(f'<p>会場：<strong>{T.esc(vname)}</strong>（{T.esc(vpref)}）。公演名：{T.esc(tour)}。</p>')
    if not any(times.get(d) for d in dates):
        b.append(f'<p class="note">開場・開演の時刻は、{ckl}時点で確かめた発表には載っていません。{gl}の公式の案内で確かめてください。</p>' if news else f'<p class="note">開場・開演の時刻は、{ckl}時点ではまだ発表されていません。</p>')
    if spec.get('public_note'):
        b.append(f'<p class="note">{T.esc(spec["public_note"])}</p>')
    b.append(f'<p class="note">日程・時刻は{ckl}時点の<a href="{T.esc(spec["official_url"])}" target="_blank" rel="noopener">{"発表" if news else "公式発表"}</a>です。変わることがあるので、行く前に公式サイトで確かめてください。' + ('チケットの値段はこの記事では扱いません（受付の日程は「チケットの受付」に）。' if spec.get('tickets') else 'チケットの申し込みや値段はこの記事では扱いません。') + '</p>')

    if spec.get('tickets'):
        b.append('<h2 id="tickets">チケットの受付</h2>')
        b.append(f'<p>{T.esc(vname)}公演のチケットの受付です（{ckl}時点の{ofc}）。</p>')
        b.append(tickets_html(spec['tickets'], spec.get('tickets_note', '')))
    b.append('<h2 id="access">会場への行き方</h2>')
    if st:
        b.append('<ul>\n' + ''.join(f'  <li><strong>{T.esc(x["name"])}</strong>：{T.esc(x["exit"])}</li>\n' for x in st) + '</ul>')
    if 'access' in figs:
        p, w, h = figs['access']
        b.append(f'<figure class="fig"><img src="/{p}" alt="{T.esc(vname)}と最寄り駅の位置関係の図。' + '、'.join(f'{x["name"]}（{x["exit"]}）' for x in st) +
                 f'" width="{w}" height="{h}" loading="lazy" decoding="async"><figcaption>{T.esc(vname)}公式サイトのアクセス案内をもとに作図</figcaption></figure>')
    for n in vd.get('access_note') or []:
        b.append(f'<p class="note">{T.esc(n)}</p>')

    if tiers:
        b.append('<h2 id="seats">座席のつくり</h2>')
        if 'seats' in figs:
            p, w, h = figs['seats']
            b.append(f'<figure class="fig"><img src="/{p}" alt="{T.esc(vname)}の座席のつくりの図。' + '、'.join(x['label'] for x in tiers) +
                     f'" width="{w}" height="{h}" loading="lazy" decoding="async"><figcaption>会場の公式情報をもとに作図。ステージの位置や客席の並びは公演ごとに変わります</figcaption></figure>')
        b.append('<ul>\n' + ''.join(f'  <li><strong>{T.esc(x["label"])}</strong>：{T.esc(x.get("desc", ""))}</li>\n' for x in tiers) + '</ul>')
        b.append(f'<p class="note">{T.esc((vd.get("seats") or {}).get("note") or "席の並びは公演ごとに主催者が決めます")}。{gl}の公演の席は、チケットに書かれたゲート・席番号で確かめてください。</p>')

    if rules or prep:
        b.append('<h2 id="rules">持ち込めないもの・当日の準備</h2>')
        if rules:
            if 'rules' in figs:
                p, w, h = figs['rules']
                b.append(f'<figure class="fig"><img src="/{p}" alt="{T.esc(vname)}に持ち込めないものの図。' + '、'.join(rules) +
                         f'" width="{w}" height="{h}" loading="lazy" decoding="async"><figcaption>会場の公式サイトの案内より</figcaption></figure>')
            b.append('<p>会場のルールで持ち込めないもの：' + '、'.join(T.esc(x) for x in rules) + f'。グッズの扱い・撮影・うちわやペンライトの決まりは公演ごとに違うので、{gl}の公式の注意事項で確かめてください。</p>')
        if prep:
            b.append('<ul>\n' + ''.join(f'  <li><strong>{T.esc(x["title"])}</strong>：{T.esc("。".join(x.get("lines", [])))}</li>\n' for x in prep) + '</ul>')
            if (vd.get('prepare') or {}).get('source'):
                b.append(f'<p class="note">{T.esc(vd["prepare"]["source"])}</p>')
    if has_guide:
        b.append(f'<div class="btn-row"><a class="btn" href="/guide/{key}/">{T.esc(vname)}のライブ参戦ガイドをくわしく</a></div>')

    has_shops = bool(gix[g].get('u'))   # お店がまだないグループ（_data/live_only_groups.json）はライブのページだけ
    ym = re.sub(r'\d+日$', '', ckl)
    own = has_shops and bool(rows or pref_rows)   # グループの店が会場の県にもないときは「推しの聖地」
    b.append(f'<h2 id="seichi">会場の近くの{gl}の聖地</h2>' if own else '<h2 id="seichi">会場の近くの推しの聖地（ほかのグループのお店）</h2>')
    if not has_shops:
        b.append(f'<p>{ym}時点で、このサイトには{gl}のメンバーが行ったお店はまだ載っていません。会場の近くにある、ほかの推しの聖地です。開演前のご飯や、翌日の寄り道に。</p>')
        lst = []
    elif rows:
        b.append(f'<p>会場から{r:.0f}km以内にある、{gl}のメンバーが行ったお店を近い順に{len(rows)}軒。開演前や翌日に寄れる距離か、直線距離で確かめられます。</p>')
        lst = rows
    elif pref_rows:
        b.append(f'<p>{ym}時点で、会場から{FAR_KM:.0f}km以内に{gl}のメンバーが行ったお店は登録されていません。'
                 f'遠征のついでに寄れる、{T.esc(vpref)}の{gl}の聖地を会場から近い順に載せます。</p>')
        lst = pref_rows
    else:
        b.append(f'<p>{ym}時点で、{(T.esc(vpref) + "に") if vpref else "会場の近くに"}{gl}のメンバーが行ったお店は登録されていません。会場の近くにある、ほかのグループや番組の聖地を近い順に載せます。開演前のご飯や、翌日の寄り道に。</p>')
        lst = []
    if lst:
        b.append('<ul class="wrs">')
        for d, s in lst:
            b.append(f'  <li class="wr">{{% include wr-open.html id="{s["id"]}" %}}<span class="wr__k">{T.ym(s.get("visited_date"))}</span><b class="wr__name">{T.esc(s["name"])}</b>'
                     f'<span class="wr__t">{T.esc(T.row_text(s, d, g))}</span>{{% include wr-close.html id="{s["id"]}" %}}</li>')
        b.append('</ul>')
    if others:
        if lst:
            b.append(f'<p>会場の近くにある、ほかの推しの聖地も。</p>')
        b.append('<div class="ensei__shops">' + ''.join(f'{{% include mini.html id="{x["id"]}" m={x["m"]} from="会場から" %}}' for x in others) + '</div>')
    b.append(f'<div class="btn-row"><a class="btn" href="/shops/?near={lat},{lng}&amp;nl={urllib.parse.quote(vname)}">地図で会場の近くのお店</a>'
             + (f'<a class="btn" href="/shops/?g={g}&amp;view=map">地図で{gl}のお店を見る</a>' if has_shops else '') + '</div>')

    b.append('<h2 id="stay">泊まる</h2>')
    b.append(f'<p>終演後は最寄り駅が混み合います。{"夜の公演のあと" if any("17" in t or "18" in t for t in times.values()) else "公演のあと"}に遠くまで移動しなくていいように、'
             f'会場の近くや乗り換えの少ない駅の近くの宿を早めに探しておくと安心です。</p>')
    b.append(stay_box(vname, hk, hj))
    b.append(f'{{% include venue-hotels.html key="{key}" %}}{{% include hotels-link.html key="{key}" %}}{{% include travel-pack.html key="{key}" %}}')
    b.append('<ul>\n  <li><a href="/guide/live-ensei-checklist/">ライブ遠征の準備チェックリスト</a>：持ち物・宿・当日の動き方</li>\n'
             '  <li><a href="/guide/live-ensei-transport/">ライブ遠征の交通手段ガイド</a>：新幹線・飛行機・高速バスの使い分け</li>\n'
             '  <li><a href="/ensei/">ライブ遠征×聖地巡礼</a>：全国の会場の近くの聖地と宿</li>\n</ul>')

    b.append('<h2 id="more">あわせて読みたい</h2>')
    more = []
    if has_guide:
        more.append(f'<li><a href="/guide/{key}/">{T.esc(vname)} ライブ参戦ガイド</a>（基本情報・ゲート・お金と荷物）</li>')
    if has_first:
        more.append(f'<li><a href="/guide/{first_live}/">{aka_or}のライブ初参戦ガイド</a>（ペンライトの色・コール・定番曲・入場・グッズ）</li>')
    if hub:
        more.append(f'<li><a href="{{% for p in site.posts %}}{{% if p.slug == \'{hub["slug"]}\' %}}{{{{ p.url }}}}{{% endif %}}{{% endfor %}}">{aka_or} {hub["title_core"]}まとめ</a>（全会場の日程・時刻・セトリ）</li>')
    if has_shops:
        more.append(f'<li><a href="{{{{ site.data.group_ix.{g}.u }}}}">{gl}のお店一覧</a>（グループのページ）</li>')
    b.append('<ul>\n' + '\n'.join('  ' + x for x in more) + '\n</ul>')
    b.append(f'{{% include album-buy.html group="{g}" %}}')   # CD・円盤（_data/group_album.json にあるグループだけ）
    b.append(f'<p class="note">お店の情報は、各お店の出典（番組・YouTube・ファンのロケ地ブログ）をもとにしています。会場からの距離は直線距離で、歩く距離とは違います。'
             f'会場の情報は{T.esc(vname)}の公式サイトにもとづきます。</p>')
    b.append('</div>')

    for old in glob.glob(os.path.join(ROOT, '_posts', f'*-{slug}.md')):
        os.remove(old)
    out = os.path.join(ROOT, '_posts', f'{fm["date"]}-{slug}.md')
    open(out, 'w', encoding='utf-8').write('---\n' + fm_txt + '---\n' + '\n\n'.join(b) + '\n')
    print(out, f'近く{len(rows)} 県内{len(pref_rows)} ほか{len(others)}')
    return out


def main():
    args = sys.argv[1:]
    if args == ['--all']:
        args = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(ROOT, 'scripts/live_data/*.json')))
    ctx = dict(S=J('data/shops.json'), cards=J('_data/shop_cards.json'), gix=J('_data/group_ix.json'),
               venues=J('_data/venues.json'), vnear=J('_data/venue_nearby.json'))
    for slug in args:
        build(slug, ctx)


if __name__ == '__main__':
    main()
