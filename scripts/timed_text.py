#!/usr/bin/env python3
"""日付が来たら古くなる文（「出場します」「発売予定」など）を、まとめて書き換える。

使い方:
  python scripts/timed_text.py                     # 一覧（期日・確かめること・まだ当てていないもの）
  python scripts/timed_text.py --check             # 差し替える前の文が今のファイルにあるか確かめる
  python scripts/timed_text.py --apply <id> [...]  # 確かめたものだけ書き換える（期日前は止まる）
  python scripts/timed_text.py --apply <id>=<選択肢>  # 結果で文が変わるもの（choices）

データは scripts/timed_text.json。check（確かめること）を大手報道か公式で確かめてから --apply する。
生成元の JSON とできあがったページの両方を同じ文で書き換えるので、ページを作り直しても戻らない。
"""
import datetime, glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'scripts/timed_text.json')
JST = datetime.timezone(datetime.timedelta(hours=9))


def files_of(slug):
    """ページの slug から、生成元のデータ・ページ・年表の図を集める"""
    s = slug[:-len('-first-live')] if slug.endswith('-first-live') else slug
    pats = [f'_guides/{slug}.html', f'_posts/*-{slug}.md', f'assets/img/guide/{slug}/*.svg', f'assets/img/posts/{slug}/*.svg']
    if s != slug:
        pats.append(f'scripts/first_live_data/{s}.json')
    else:
        pats += [f'scripts/{d}/{slug}.json' for d in ('group_profile_data', 'group_live_data', 'tour_hub_data', 'live_data', 'profile_data')]
    return sorted({f for p in pats for f in glob.glob(os.path.join(ROOT, p))})


def edits(e, choice=None):
    for it in e['edits']:
        fs = [f for s in it['pages'] if s for f in files_of(s)] + [os.path.join(ROOT, f) for f in it.get('also', [])]
        for old, new in it['text']:
            if isinstance(new, dict):
                new = new.get(choice) if choice else None
            yield it['pages'], fs, old, new


def main():
    a = sys.argv[1:]
    today = datetime.datetime.now(JST).date().isoformat()
    D = json.load(open(DATA))
    if '--apply' not in a:
        bad = 0
        for e in sorted(D, key=lambda x: x['due']):
            st = f'済み {e["done"]}' if e.get('done') else ('期日が来た' if e['due'] <= today else 'これから')
            print(f'[{st}] {e["due"]} {e["id"]}: {e["check"]}' + (f'（選択肢: {"/".join(e["choices"])}）' if e.get('choices') else ''))
            if '--check' in a and not e.get('done') and not e.get('then'):
                for pages, fs, old, _ in edits(e):
                    n = sum(open(f).read().count(old) for f in fs)
                    page = not any(pages) or any(old in open(f).read() for f in fs if '/_' in f)
                    if (not n or not page) and not any(old in x[1] for it in e['edits'] for x in it['text'] if isinstance(x[1], str) and x[0] != old):
                        bad += 1
                        print(f'   ✕ 見つからない: {"・".join(pages)} 「{old}」（{n}）')
        if '--check' in a:
            print(f'見つからない文: {bad}')
            sys.exit(1 if bad else 0)
        return
    for arg in a[a.index('--apply') + 1:]:
        i, _, choice = arg.partition('=')
        e = next((x for x in D if x['id'] == i), None)
        if not e:
            sys.exit(f'{i}: ない id')
        if e.get('done'):
            print(f'{i}: 済み'); continue
        if e['due'] > today:
            sys.exit(f'{i}: 期日（{e["due"]}）の前')
        if e.get('choices') and choice not in e['choices']:
            sys.exit(f'{i}: --apply {i}=<{"/".join(e["choices"])}> と選ぶ')
        touched, miss = set(), []
        for pages, fs, old, new in edits(e, choice):
            hit = False
            for f in fs:
                t = open(f).read()
                if old in t:
                    open(f, 'w').write(t.replace(old, new)); touched.add(f); hit = True
            if not hit:
                miss.append(f'{"・".join(pages)} 「{old}」')
        for f in touched:   # 直したページの更新日・確認日
            if '/_' in f:
                t = open(f).read()
                open(f, 'w').write(re.sub(r"(?m)^last_modified_at: .*$", f"last_modified_at: '{today}'", t, count=1))
        e['done'] = today
        if e.get('then'):
            print(f'   続けて実行: {e["then"]}')
        print(f'{i}: {len(touched)}ファイルを書き換えた' + ''.join(f'\n   ✕ 見つからない: {m}' for m in miss))
    json.dump(D, open(DATA, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
