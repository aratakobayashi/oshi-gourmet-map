"""
group_live_article.py
グループの「ライブ・ツアーまとめ」（_guides/<slug>.html・guide_category: lives）を、データ scripts/group_live_data/<slug>.json から作る。

次のツアーがまだ発表されていないグループのために、URL に年を入れないページを先に置いておく（2026-12-04 決定）。
中身は事実だけ：これまでのツアー（会場・日程・動員）・大手報道のセトリ（ネタバレ注意の閉じた <details>）・
定番曲・ライブ映像（公式YouTube）・回った会場のガイドとホテルのページへの入口・次の公演（live-list。参戦ガイドができたら自動で出る）。
ツアーが発表されたら、データの next に書き、live_data に公演を足して live_article.py を実行すれば、このページからつながる。

使い方: python scripts/group_live_article.py key-to-lit-live
"""
import datetime
import html
import json
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()


def J(p):
    return json.load(open(os.path.join(ROOT, p), encoding='utf-8'))


def esc(s):
    return html.escape(str(s), quote=True)


def ext(url, label):
    return f'<a href="{esc(url)}" target="_blank" rel="noopener">{label}</a>'


def build(slug):
    d = J(f'scripts/group_live_data/{slug}.json')
    name, g, color = d['name'], d['group'], d['color']
    venues = J('_data/venues.json')
    ck = d['checked_at']
    ckl = f'{ck[:4]}年{int(ck[5:7])}月{int(ck[8:])}日'
    b = [f'<div class="pf" style="--pc:{color}">']
    b.append(f'<div class="pf-answer">{d["answer"]}</div>')
    jumps = [('next', '📅 次の公演'), ('tours', '🏟 これまでのツアー'), ('setlist', '🎵 セトリ'), ('songs', '🎶 定番曲'),
             ('videos', '🎬 ライブ映像'), ('venues', '🏨 会場と宿'), ('seichi', '🍽 聖地')]
    jumps = [j for j in jumps if not (j[0] == 'videos' and not d.get('videos')) and not (j[0] == 'songs' and not d.get('songs'))]
    b.append('<nav class="live-jump" aria-label="この記事の章">' + ''.join(f'<a class="chip chip--area" href="#{i}">{t}</a>' for i, t in jumps) + '</nav>')
    b.append(f'<p>{d["intro"]}</p>')

    # 次の公演（参戦ガイドがあれば live-list が出す。なければ「未発表」の文）
    b.append('<h2 id="next">📅 次の公演</h2>')
    b.append(f'<p>{d["next_text"]}</p>')
    b.append(f'{{% include live-list.html group="{g}" title="{esc(name)}のこれからの公演（参戦ガイド）" %}}')

    # これまでのツアー
    b.append(f'<h2 id="tours">🏟 これまでのツアー</h2>')
    for t in d['tours']:
        b.append(f'<h3 class="fl-h3">{esc(t["name"])}</h3>')
        b.append(f'<p>{t["text"]}（{ext(t["src"][1], esc(t["src"][0]))}）</p>')
        rows = []
        for s in t['stops']:
            vk = s.get('venue_key')
            vn = esc(s['venue'])
            if vk and os.path.exists(os.path.join(ROOT, '_guides', f'{vk}.html')):
                vn = f'<a href="/guide/{vk}/">{vn}</a>'
            rows.append(f'<tr><td>{esc(s.get("city", ""))}</td><td>{vn}</td><td>{esc(s["dates"])}</td></tr>')
        b.append('<table>\n  <thead><tr><th>都市</th><th>会場</th><th>日程</th></tr></thead>\n  <tbody>\n    '
                 + '\n    '.join(rows) + '\n  </tbody>\n</table>')
        if t.get('note'):
            b.append(f'<p class="note">{t["note"]}</p>')
    for t, x, lab, u in d.get('other_lives') or []:
        b.append(f'<h3 class="fl-h3">{esc(t)}</h3>')
        b.append(f'<p>{x}（{ext(u, esc(lab))}）</p>')

    # セトリ（大手報道に載ったものだけ）
    b.append('<h2 id="setlist">🎵 セットリスト（報道に載った公演）</h2>')
    if d.get('setlists'):
        b.append('<p>大手報道のライブレポートに載ったセットリストです。ネタバレになるので、開いて見てください。</p>')
        for st in d['setlists']:
            det = [f'  <p><b>{esc(k)}</b>：{esc(v)}</p>' for k, v in st['parts']]
            b.append(f'<details class="setl">\n  <summary>{esc(st["title"])}（ネタバレ注意）</summary>\n' + '\n'.join(det)
                     + f'\n  <p class="note">出典：{ext(st["src"][1], esc(st["src"][0]))}</p>\n</details>')
    else:
        b.append(f'<p>{esc(d.get("setlist_pending") or "全曲のセットリストは、大手報道には載っていません。")}</p>')

    if d.get('songs'):
        sg = d['songs']
        b.append(f'<h2 id="songs">🎶 {esc(sg["heading"])}</h2>')
        b.append(f'<p>{sg["text"]}</p>')
        b.append('<ol class="fl-tracks">\n' + ''.join(f'  <li><b>{esc(x)}</b></li>\n' for x in sg['list']) + '</ol>')
        if sg.get('note'):
            b.append(f'<p class="note">{sg["note"]}</p>')

    if d.get('videos'):
        b.append('<h2 id="videos">🎬 公式のライブ映像で予習</h2>')
        b.append(f'<p>{d.get("videos_text") or "公式YouTubeのライブ映像です。曲の流れや客席の雰囲気がわかります。"}</p>')
        b.append('<div class="pf-videos">\n' + ''.join(
            f'  <figure><button type="button" class="yt" data-yt="{v}" aria-label="「{esc(t)}」を再生"><img src="https://i.ytimg.com/vi_webp/{v}/hqdefault.webp" alt="" width="480" height="360" loading="lazy" decoding="async"><span class="play"></span></button>'
            f'<figcaption><b>{esc(t)}</b>{esc(c)}</figcaption></figure>\n' for v, t, c in d['videos']) + '</div>')

    # 回った会場のガイドとホテルのページ
    keys = []
    for t in d['tours']:
        for s in t['stops']:
            vk = s.get('venue_key')
            if vk and vk in venues and vk not in keys and os.path.exists(os.path.join(ROOT, '_guides', f'{vk}.html')):
                keys.append(vk)
    b.append('<h2 id="venues">🏨 これまでの会場と、近くの宿</h2>')
    b.append(f'<p>{esc(name)}がこれまでのツアーで回った会場のうち、このサイトに会場ガイドがある会場です。次のツアーで同じ会場に来ることもあるので、行き方や近くの宿を先に見ておけます。</p>')
    for vk in keys:
        b.append(f'<div class="fl-venue">\n  <p class="fl-venue__h"><b>{esc(venues[vk]["name"])}</b></p>\n'
                 f'  {{% include hotels-link.html key="{vk}" %}}\n'
                 f'  <div class="btn-row"><a class="btn" href="/guide/{vk}/">{esc(venues[vk]["name"])} ライブ参戦ガイド</a></div>\n</div>')

    b.append(f'<h2 id="seichi">🍽 メンバーが行ったお店</h2>')
    b.append(f'<p>{esc(name)}のメンバーが番組やYouTubeで訪れたお店を、このサイトで{{{{ site.data.group_ix.{g}.n }}}}軒載せています。ライブの前後に寄ってみてください。</p>')
    b.append(f'<div class="pf-cta">\n  <p>{esc(name)}の聖地を探す</p>\n  <span>メンバーが行ったお店を、地図やまとめ記事で。</span>\n'
             + (f'  <a class="btn" href="{d["matome_url"]}">{esc(name)}の聖地巡礼まとめ</a>\n' if d.get('matome_url') else '')
             + (f'  <a class="btn" href="{d["profile_url"]}">{esc(name)}のメンバーとメンバーカラー</a>\n' if d.get('profile_url') else '')
             + f'  <a class="btn" href="/shops/?g={g}&amp;view=map">地図で{esc(name)}のお店を見る</a>\n</div>')
    b.append(f'<p class="note">このページは{ckl}時点で、大手報道と公式YouTubeで確かめた内容です。次のツアーが発表されたら、日程と各会場の参戦ガイドを足します。</p>')
    b.append('</div>')
    body = '\n\n'.join(b) + '\n'

    out = os.path.join(ROOT, '_guides', f'{slug}.html')
    old_date = ck
    if os.path.exists(out):
        import re
        mm = re.search(r'^date: (\S+)', open(out, encoding='utf-8').read(), re.M)
        old_date = mm.group(1).strip("'\"") if mm else ck
    fm = {'title': d['title'], 'description': d['description'], 'date': old_date, 'last_modified_at': TODAY,
          'guide_category': 'lives', 'group': g, 'thumbnail': f'/assets/img/guide/{slug}.webp', 'checked_at': ck, 'pr': True,
          'sources': [{'label': l, 'url': u} for l, u in d['sources']],
          'summary': d['summary'], 'faq': [{'q': q, 'a': a} for q, a in d['faq']]}
    open(out, 'w', encoding='utf-8').write('---\n' + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False, width=1000) + '---\n' + body)
    print(out)


if __name__ == '__main__':
    for s in sys.argv[1:]:
        build(s)
