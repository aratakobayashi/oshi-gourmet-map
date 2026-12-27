"""
first_live_thumb.py
「はじめてのライブ」（_guides/<group>-first-live.html）の見出し画像。グループの画像（assets/images/groups/<group>.jpg。
トップやグループのカードと同じもの）を、ペンライトの光の中に大きく置き、題と公演の札を載せる。メンバーの写真は使わない。

- 中身は scripts/guide_thumbs.json の <slug>（label・title・sub・chips・color）と group（グループID）。lights にペンライトの色（任意）
- 出力: assets/img/guide/<slug>.webp（1200x675）と <slug>_600.webp。out を書くとその場所（ツアーまとめは assets/img/posts/<slug>/thumb）
- Chromium（Playwright）で描く。NODE_PATH に playwright、PW_CHROME に実行ファイル（なければ既定）
使い方: python scripts/first_live_thumb.py <slug> …
"""
import base64
import html
import json
import os
import random
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

JS = r'''
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(process.env.PW_CHROME ? { executablePath: process.env.PW_CHROME } : {});
  const p = await b.newPage({ viewport: { width: 1200, height: 675 } });
  await p.goto('file://' + process.argv[2]); await p.waitForTimeout(300);
  await (await p.$('#t')).screenshot({ path: process.argv[3] });
  await b.close();
})();
'''


def page(d, img_b64):
    e = html.escape
    color = d.get('color', '#f43f5e')
    rnd = random.Random(d['title'])
    lights = d.get('lights') or [color, '#ffffff', '#ffd1e0']
    dots = ''.join(
        f'<i style="left:{rnd.uniform(0, 1200):.0f}px;top:{rnd.uniform(380, 700):.0f}px;'
        f'width:{(w := rnd.uniform(5, 12)):.0f}px;height:{w * 3.2:.0f}px;background:{rnd.choice(lights)};'
        f'transform:rotate({rnd.uniform(-35, 35):.0f}deg);opacity:{rnd.uniform(.45, .95):.2f}"></i>' for _ in range(150))
    chips = ''.join(f'<span>{e(c)}</span>' for c in d.get('chips', []))
    t = d['title']
    # グループの画像がないときは、円の中にグループ名の文字（logo_text）
    # いちばん長い語が円に入る大きさにする（STARGLOW・STREET など。84px で入るときはそのまま）
    lw = max(sum(1 if ord(c) > 255 else .74 for c in w) for w in d.get('logo_text', t).split() or [t])
    lsz = f' style="font-size:{min(84, int(360 / lw))}px;text-align:center;line-height:1.1"' if lw * 84 > 420 or ' ' in d.get('logo_text', t) or chr(10) in d.get('logo_text', t) else ''
    logo = (f'<div class="logo"><img src="data:image/jpeg;base64,{img_b64}" alt=""></div>' if img_b64 else
            f'<div class="logo logo--txt"><b{lsz}>{e(d.get("logo_text", t))}</b><small>{e(d.get("logo_sub", ""))}</small></div>')
    bg = d.get('bg', ['#2a0f22', '#3b0f2c', '#16091a'])
    tw = sum(1 if ord(c) > 255 else .6 for c in t)  # 全角1・半角0.6で幅を見積もる
    size = d.get('title_size') or (150 if tw <= 4 else (116 if tw <= 5.6 else 92))   # 幅の広い字（MAZZEL など）でロゴに当たるときは title_size
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0}}
#t{{position:relative;width:1200px;height:675px;overflow:hidden;font-family:"IPAPGothic","IPAGothic","Hiragino Sans","Noto Sans JP",sans-serif;
  background:radial-gradient(circle at 78% 30%, {color}cc 0, {color}55 26%, transparent 52%),
             radial-gradient(circle at 20% 110%, #ff9ec466 0, transparent 45%),
             linear-gradient(160deg,{bg[0]} 0%,{bg[1]} 45%,{bg[2]} 100%)}}
.beam{{position:absolute;top:-80px;width:220px;height:900px;background:linear-gradient(180deg,rgba(255,255,255,.28),rgba(255,255,255,0) 75%);filter:blur(6px);transform-origin:top center}}
.dots i{{position:absolute;border-radius:6px;filter:blur(.6px);box-shadow:0 0 14px currentColor}}
.logo{{position:absolute;right:70px;top:70px;width:440px;height:440px;border-radius:50%;background:#fff;
  box-shadow:0 0 0 10px rgba(255,255,255,.18),0 0 90px {color};transform:rotate(-6deg);overflow:hidden}}
.logo img{{width:100%;height:100%;object-fit:cover}}
.logo--txt{{display:flex;flex-direction:column;align-items:center;justify-content:center;background:#0b0b0f;border:6px solid {color};color:#fff}}
.logo--txt b{{font-size:84px;letter-spacing:.02em;-webkit-text-stroke:2px #fff;font-family:"Helvetica Neue",Arial,sans-serif}}
.logo--txt small{{margin-top:14px;font-size:40px;color:{color};font-weight:700;letter-spacing:.12em}}
.badge{{position:absolute;left:80px;top:62px;background:#fff;color:{color};font-size:34px;font-weight:700;padding:8px 26px;border-radius:999px;letter-spacing:.06em}}
.t1{{position:absolute;left:74px;top:126px;color:#fff;font-size:{size}px;font-weight:700;-webkit-text-stroke:3px #fff;text-shadow:0 8px 30px rgba(0,0,0,.45);white-space:nowrap}}
.t2{{position:absolute;left:80px;top:{126 + size + 30}px;width:640px;color:#FFE08A;font-size:46px;font-weight:700;line-height:1.3;-webkit-text-stroke:1px #FFE08A;text-shadow:0 4px 18px rgba(0,0,0,.5)}}
.chips{{position:absolute;left:80px;bottom:66px;width:1040px;display:flex;flex-wrap:wrap;gap:12px}}
.chips span{{background:rgba(255,255,255,.95);color:#2a0f22;font-size:30px;font-weight:700;padding:7px 20px;border-radius:12px;-webkit-text-stroke:.6px #2a0f22}}
.chips span:first-child{{background:{color};color:#fff;-webkit-text-stroke:.6px #fff}}
.site{{position:absolute;right:56px;top:22px;color:rgba(255,255,255,.8);font-size:22px}}
</style></head><body><div id="t">
<div class="beam" style="left:640px;transform:rotate(18deg)"></div><div class="beam" style="left:900px;transform:rotate(-14deg)"></div><div class="beam" style="left:300px;transform:rotate(10deg);opacity:.6"></div>
<div class="dots">{dots}</div>
{logo}
<div class="badge">{e(d.get('label', 'はじめてのライブ'))}</div>
<div class="t1">{e(t)}</div>
<div class="t2">{e(d.get('sub', '')).replace(chr(10), '<br>')}</div>
<div class="chips">{chips}</div>
<div class="site">推しグルメ巡礼MAP</div>
</div></body></html>'''


def main():
    data = json.load(open(os.path.join(ROOT, 'scripts/guide_thumbs.json'), encoding='utf-8'))
    from PIL import Image
    for slug in sys.argv[1:]:
        d = data[slug]
        src = os.path.join(ROOT, 'assets/images/groups', d['group'] + '.jpg')
        img = base64.b64encode(open(src, 'rb').read()).decode() if os.path.exists(src) else ''   # なければ文字のロゴ
        with tempfile.TemporaryDirectory() as tmp:
            hp, js, png = os.path.join(tmp, 't.html'), os.path.join(tmp, 'r.js'), os.path.join(tmp, 't.png')
            open(hp, 'w', encoding='utf-8').write(page(d, img))
            open(js, 'w').write(JS)
            subprocess.run(['node', js, hp, png], check=True, cwd=ROOT)
            im = Image.open(png).convert('RGB')
            out = os.path.join(ROOT, d['out']) if d.get('out') else os.path.join(ROOT, 'assets/img/guide', slug)   # out: 例 assets/img/posts/<slug>/thumb
            os.makedirs(os.path.dirname(out), exist_ok=True)
            im.save(out + '.webp', 'WEBP', quality=84, method=6)
            im.resize((600, 338), Image.LANCZOS).save(out + '_600.webp', 'WEBP', quality=84, method=6)
            print(slug, '→', out + '.webp')


if __name__ == '__main__':
    main()
