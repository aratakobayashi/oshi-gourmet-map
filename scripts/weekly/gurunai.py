"""ぐるナイ「ゴチになります」（日本テレビ）: 公式の記事データ /gurunai/articles.js（全回が1つのJSON）から、
放送後の記事の「バトル会場情報」（【店名】【住所】）と「結果発表」（順位＝その回の出演者）を拾う。

- 1記事＝1回の放送。放送日は記事の公開日（ふだんは木曜の夜。金曜に出た記事は前の日の放送）
- 最終戦の記事は年明けに出る年がある。そのときは直前の「ゴチの舞台は…」の記事の日を放送日にする
- 出演者は結果の順位の名前だけ。結果がまだない記事（新メンバーのお披露目の前半など）は見送り、次の回で拾う（lookback_days）
- 候補は group gochi（visit_kind guest_tv）。その日にグループにいた STARTO のメンバー（期間表は hirunan._M）がいれば、そのグループにも
  （gochi の候補を先に渡すので、merge_candidates.py が同じ店にグループを付ける）
- 前の回で登録済みの店が、別の回でまた出たとき（店のデータは前の回のまま）と、放送前の記事に「ゴチの舞台は…」とあるのに
  放送後の会場情報がない回（最終戦など）は、Summary に「手で確認」と出す
- 店名と住所が合うホットペッパーのページがあれば付ける（HOTPEPPER_API_KEY。なければ飛ばす）
- 電話・営業時間・金額は読まない。食べログにはアクセスしない

過去の回との照合: python scripts/weekly/gurunai.py --check <articles.js の控え>（登録済みの店と、読み取った結果の食い違いを出す）
"""
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from common import clean_addr, days_before, fetch_text, genre_of, mk, norm_name, nz, redact, text_of, today  # noqa: E402
from hirunan import GROUP_NAMES, hp_search, starto_in  # noqa: E402

JS = 'https://www.ntv.co.jp/gurunai/articles.js'
SHOW = 'ぐるぐるナインティナイン'
PROGRAM = SHOW + ' ゴチになります'
GROUP = 'gochi'
TMDB_ID = 106412
POSTER = 'https://image.tmdb.org/t/p/w500/3pT7luuMLOrgJ0650hOtZg9iZFM.jpg'
SHOPS = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'data', 'shops.json')


def parse_js(s):
    return json.loads(s[s.index('['):s.rstrip().rstrip(';').rindex(']') + 1])


def broadcast_date(a):
    """記事の公開日。金曜に出た記事は前の日（木曜）の放送"""
    m = re.match(r'\d{4}-\d\d-\d\d', str(a.get('display_date') or (a.get('data') or {}).get('display_date') or ''))
    if not m:
        return ''
    d = datetime.date.fromisoformat(m.group(0))
    return (d - datetime.timedelta(days=1) if d.weekday() == 4 else d).isoformat()


def cast_of(text):
    """結果発表の「1位 名前 （＋300円）2万4700円」の表の名前だけを順位の順に"""
    out = []
    for nm in re.findall(r'(?:\d位|最下位)[^\S\n]*\t\s*([^\n\t（(★☆＊*]+)', text):  # 値段・ピタリ賞・注釈の前まで
        nm = nm.strip()
        if re.search(r'[ぁ-んァ-ヶ一-鿿]', nm):
            nm = re.sub(r'[\s　]+', '', nm)  # 「本田 翼」→ 本田翼
        if nm and nm not in out:
            out.append(nm)
    return out


def address_of(a):
    a = re.sub(r'(\d+)\s*丁目\s*(?=\d)', r'\1-', nz(a))
    a = re.sub(r'(?<=\d)[−‐－ー–](?=\d)', '-', a)
    a = clean_addr(a)
    return re.sub(r'(?<=\d)(?:番地|番)(?=\s|$)', '', a)


def read(a):
    """記事 → {date, url, title, text, shops:[(店名, 住所)], cast}"""
    d = a.get('data') or {}
    title, text = (d.get('title') or '').strip(), text_of(d.get('body') or '')
    names = re.findall(r'【店名】\s*([^\n【]+)', text)
    addrs = re.findall(r'【住所】\s*([^\n【]+)', text)
    date = broadcast_date(a)
    m = re.search(r'【ゴチになります\s*(\d+)[\s　]*([^】]*)】', nz(text).replace('　', ' '))
    t = re.sub(r'^(「ぐるナイ」|ぐるナイ(?!×))\s*', '', title).replace('　', ' ').strip()
    if m:
        no = (re.search(r'第\d+戦', re.sub(r'\s', '', m.group(2))) or [''])[0]
        t = re.sub(r'^' + re.escape(no) + r'\s*', '', t) if no else t
        src = f'{PROGRAM}{m.group(1)} {no} {t}'
    else:
        src = f'{PROGRAM} {t}'
    return dict(date=date, title=title, text=text, cast=cast_of(text),
                url='https://www.ntv.co.jp/gurunai/articles/%s%s.html' % (a['content_id'], a['item_id']),
                shops=[(nz(n).strip(), address_of(x)) for n, x in zip(names, addrs)],
                source=re.sub(r'\s+', ' ', src).strip() + f'（{date} 日本テレビ）')


def _nums(a):
    a = re.sub(r'丁目|番地|番|号|[−‐－ー–―]', '-', nz(a))
    m = re.search(r'\d+(?:\s*-\s*\d+)*', a)
    return re.findall(r'\d+', m.group(0)) if m else []


def _town(a):
    """番地の前まで（都道府県・市区町村・町名）"""
    return re.split(r'\d', re.sub(r'\s|大字', '', nz(a)))[0]


def hotpepper(name, r, log):
    """店名が含まれ、町名と番地が同じ店が1軒だけのとき (URL, 写真)"""
    if not os.environ.get('HOTPEPPER_API_KEY') or not r.get('city'):
        return '', ''
    inner = re.search(r'「([^」]+)」', name)
    words = [re.sub(r'[「」（）()]', ' ', name).strip()] + ([inner.group(1)] if inner else [])
    try:
        hits = {}
        for w in words:
            for s in hp_search(f"{w} {r['city']}"):
                a = s.get('address') or ''
                x, y = norm_name(s.get('name')), [norm_name(v) for v in words]
                if _town(a) == _town(r['address']) and _nums(a) == _nums(r['address']) and any(v and (v in x or x in v) for v in y):
                    hits[s['id']] = s
        if len(hits) == 1:
            s = next(iter(hits.values()))
            photo = ((s.get('photo') or {}).get('pc') or {}).get('l') or ''
            return f"https://www.hotpepper.jp/str{s['id']}/", photo
    except Exception as e:  # ホットペッパーが使えなくても、店は足す
        log('  ホットペッパー:', redact(str(e)))
    return '', ''


def process(arts, since, until, registered, log):
    """→ (候補, 見送り, いちばん新しい放送日)。registered は登録済みのゴチの店 [(店名の鍵, 番地, 出典URL, 放送日)]"""
    new, skipped, newest, done, stage = [], [], '', set(), []
    for a in sorted(arts, key=lambda x: broadcast_date(x)):
        date = broadcast_date(a)
        if not date or date <= since or date > until:
            continue
        r = read(a)
        if not r['shops']:
            if re.search(r'ゴチの(舞台|バトル会場)は', r['text']):
                stage.append((date, r['title']))
            continue
        if '最終戦' in r['title'] and date[5:7] == '01':  # 年末の最終戦の会場情報は、年明けに記事になる年がある
            day = max((d for d, _ in stage if d >= days_before(date, 14)), default='')
            if not day:
                skipped.append(('年明けに出た最終戦の記事（放送日を手で確認）', r['title']))
                continue
            r['source'] = r['source'].replace(date, day)
            date = day
        done.add(date)
        newest = max(newest, date)
        label = f"{r['shops'][0][0]}（{date}）"
        if len(r['shops']) > 1:
            skipped.append(('1つの記事に店が2軒以上（手で確認）', '・'.join(n for n, _ in r['shops']) + f'（{date}）'))
            continue
        if not r['cast']:
            skipped.append(('結果（出演者）がまだない回', label))
            continue
        name, addr = r['shops'][0]
        old = [x for x in registered if x[0] == norm_name(name) and x[1][:2] == _nums(addr)[:2]]
        if old:
            if not any(x[2] == r['url'] or x[3] == date for x in old):
                skipped.append((f'登録済みの店が別の回でまた出た（手で確認。出演者: {"・".join(r["cast"])}）', label))
            continue
        # 記事の題と店の名前からジャンルの見当（分からなければ食事）
        about = re.search(r'【お店紹介】\s*(.+?)(?:\n結果発表|$)', r['text'], re.S)
        base = dict(name=name, address=addr, genre='shokuji' if 'フレンチ' in name else genre_of(name, about.group(1)[:150] if about else ''), visited_date=date,
                    program=PROGRAM, source_video_title=r['source'], source_url=r['url'], thumbnail_url=POSTER, tmdb_id=TMDB_ID,
                    tmdb_type='tv', visit_kind='guest_tv')
        c = mk(**base, members=r['cast'], group=GROUP,
               description=f"{'・'.join(r['cast'])}が『{SHOW}（ゴチになります）』で訪れたお店。")
        c['hotpepper_url'], c['hotpepper_photo'] = hotpepper(name, c, log)
        new.append(c)
        hit, _ = starto_in('／'.join(r['cast']), date)
        groups = {}
        for nm, g in hit:
            if g in GROUP_NAMES:
                groups.setdefault(g, []).append(nm)
        for g, ms in groups.items():
            new.append(mk(**base, members=[m for m in r['cast'] if any(norm_name(m) == norm_name(x) for x in ms)], group=g))
    for date, title in stage:
        if date not in done | {x[3] for x in registered} and date <= days_before(until, 3):  # 放送後の記事は当日の夜〜翌日に出る
            skipped.append(('会場情報の記事がない回（手で確認）', f'{title}（{date}）'))
    return new, skipped, newest


def registered_shops():
    out = []
    for s in json.load(open(SHOPS, encoding='utf-8')):
        if GROUP in (s.get('groups') or [s.get('group')]):
            out.append((norm_name(s['name']), _nums(address_of(s.get('address') or '')), s.get('source_url') or '', s.get('visited_date') or ''))
    return out


def collect(cfg, state, log):
    last = state.get('last_date', today())
    s = fetch_text(JS)
    if not s:
        raise RuntimeError('articles.js が取れない')
    new, skipped, newest = process(parse_js(s), days_before(last, cfg.get('lookback_days', 21)), today(), registered_shops(), log)
    return {'new': new, 'skipped': skipped, 'state': {'last_date': max(newest, last)}}


def check(path):
    by = {s.get('source_url'): s for s in json.load(open(SHOPS, encoding='utf-8')) if GROUP in (s.get('groups') or [])}
    n = 0
    for a in parse_js(open(path, encoding='utf-8').read()):
        r = read(a)
        s = by.get(r['url'])
        if not s or not r['shops']:
            continue
        n += 1
        name, addr = r['shops'][0]
        for k, x, y in (('店名', norm_name(name), norm_name(s['name'])), ('番地', _nums(addr), _nums(address_of(s['address']))),
                        ('放送日', r['date'], s['visited_date']),
                        ('出演者', sorted(map(norm_name, r['cast'])), sorted(map(norm_name, s['members']))),
                        ('回', r['source'], s['source_video_title'])):
            if x != y:
                print(k, s['id'], '|', x, '|', y)
    print('照合した回', n)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--check':
        check(sys.argv[2])
    else:
        print(__doc__)
