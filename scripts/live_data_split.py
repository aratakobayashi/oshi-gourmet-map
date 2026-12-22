"""
live_data_split.py
公演の公式データ（ツアー単位: scripts/tour_data/<slug>.json の形、またはその配列のJSON）を、
会場ごとの scripts/live_data/<slug>.json（live_article.py の入力）に分ける。

- 会場名は _data/venues.json の会場に当てはめる（旧名・表記ゆれは ALIAS）。当てはまらない会場は「会場ガイドなし」として一覧に出すだけ
- 終わった公演（最後の日が今日より前）は作らない
- slug は <グループ>-<会場キー>-<最初の公演の年>-<月>（例 equal-love-vantelin-dome-nagoya-2026-12）
使い方: python scripts/live_data_split.py <ツアーJSON> [...]   （--dry-run で書かない）
"""
import datetime
import json
import os
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()
ALIAS = {
    'yoyogi-2nd-gymnasium': ["国立代々木競技場 第二体育館", "代々木第二体育館", "国立代々木競技場第二体育館", "代々木競技場第二体育館", "代々木第2体育館"],
    'utsunomiya-bunka-kaikan': ["宇都宮市文化会館", "宇都宮市文化会館 大ホール", "宇都宮市文化会館大ホール", "宇都宮文化会館", "宇都宮市文化会館（大ホール）"],
    'ueno-gakuen-hall': ["上野学園ホール（広島県立文化芸術ホール）", "上野学園ホール", "広島上野学園ホール", "広島県立文化芸術ホール", "広島郵便貯金ホール", "メルパルクホール広島", "郵便貯金会館"],
    'spotify-o-east': ["Spotify O-EAST", "O-EAST", "TSUTAYA O-EAST", "渋谷O-EAST", "SHIBUYA O-EAST", "Spotify O-EAST（渋谷）", "オーイースト"],
    'sendai-gigs': ["SENDAI GIGS（仙台GIGS）", "SENDAI GIGS", "仙台GIGS", "仙台ギグス", "センダイギグス", "GIGS"],
    'saga-arena': ["SAGAアリーナ", "SAGA アリーナ", "サガアリーナ", "佐賀アリーナ", "SAGAサンライズパーク SAGAアリーナ"],
    'rexxam-hall': ["レクザムホール（香川県県民ホール）大ホール", "レクザムホール", "香川県県民ホール", "県民ホール", "レクザムホール 大ホール", "香川県県民ホール 大ホール"],
    'nishihara-shokai-arena': ["西原商会アリーナ（鹿児島アリーナ）", "鹿児島アリーナ", "西原商会アリーナ"],
    'namba-hatch': ["なんばHatch", "なんばハッチ", "なんばHATCH", "Namba Hatch", "NAMBA HATCH"],
    'liquidroom': ["LIQUIDROOM", "リキッドルーム", "恵比寿LIQUIDROOM", "LIQUIDROOM ebisu", "恵比寿リキッドルーム", "EBISU LIQUIDROOM"],
    'link-station-hall-aomori': ["リンクステーションホール青森（青森市文化会館）", "青森市文化会館", "リンクステーションホール青森", "リンクステーションホール青森 大ホール"],
    'kenshin-koriyama': ["けんしん郡山文化センター（郡山市民文化センター）", "郡山市民文化センター", "けんしん郡山文化センター", "けんしん郡山文化センター 大ホール", "郡山市民文化センター 大ホール"],
    'iichiko-grand-theatre': ["iichikoグランシアタ（iichiko総合文化センター）", "iichiko総合文化センター", "iichikoグランシアタ", "iichiko総合文化センター iichikoグランシアタ", "大分県立総合文化センター", "iichiko総合文化センター・iichikoグランシアタ"],
    'hbg-hall': ["広島文化学園HBGホール（広島市文化交流会館）", "広島文化学園HBGホール", "HBGホール", "広島市文化交流会館", "広島市文化交流会館ホール"],
    'happiness-arena': ["HAPPINESS ARENA（ハピネスアリーナ）", "ハピネスアリーナ", "長崎スタジアムシティ HAPPINESS ARENA", "長崎スタジアムシティ ハピネスアリーナ", "HAPPINESS ARENA"],
    'hamamatsu-arena': ["浜松アリーナ", "浜松アリーナ メインアリーナ"],
    'granship': ["グランシップ（静岡県コンベンションアーツセンター） 大ホール・海", "グランシップ", "静岡県コンベンションアーツセンター", "グランシップ 大ホール・海", "グランシップ大ホール", "GRANSHIP"],
    'ebisu-garden-hall': ["ザ・ガーデンホール", "恵比寿ザ・ガーデンホール", "恵比寿 ザ・ガーデンホール", "The Garden Hall", "恵比寿ガーデンホール", "YEBISU GARDEN PLACE The Garden Hall", "恵比寿The Garden Hall"],
    'diamond-hall': ["DIAMOND HALL（ダイアモンドホール）", "ダイアモンドホール", "名古屋ダイアモンドホール", "DIAMOND HALL", "ダイヤモンドホール", "名古屋DIAMOND HALL"],
    'chiba-port-arena': ["ちばぎんアリーナ（千葉ポートアリーナ）", "千葉ポートアリーナ", "ちばぎんアリーナ", "CHIBAGIN ARENA", "ポートアリーナ"],
    'yokohama-stadium': ["ハマスタ", "横浜スタジアム", "Yokohama Stadium", "YOKOHAMA STADIUM"],
    'matsuyama-shimin-kaikan': ["松山市民会館 大ホール", "松山市民会館大ホール", "松山市民会館", "市民会館 松山", "まつやま市民会館"],
    'hiroshima-sunplaza-hall': ["広島サンプラザ", "広島サンプラザ ホール"],
    'ykk-ap-arena': ["YKK APアリーナ", "YKK AP アリーナ", "富山市総合体育館", "富山市まちなかアリーナ"],
    'asty-tokushima': ["アスティ徳島", "アスティとくしま 多目的ホール"],
    'kurashiki-shimin-kaikan': ["倉敷 市民会館", "倉敷市民会館 ホール"],
    'morioka-takaya-arena': ["盛岡市総合アリーナ", "盛岡タカヤアリーナ（盛岡市総合アリーナ）", "タカヤアリーナ", "盛岡総合アリーナ"],
    'kitakyushu-messe': ["西日本総合展示場新館", "北九州メッセ（旧西日本総合展示場新館）", "北九州国際展示場", "西日本総合展示場 新館", "北九州メッセ ABC展示場"],
    'niigata-kenmin-kaikan': ["新潟県民会館", "県民会館 大ホール", "新潟県民会館大ホール", "新潟 県民会館"],
    'tachikawa-stage-garden': ["TACHIKAWA STAGE GARDEN", "TSG", "立川ステージ", "ステージガーデン立川", "グリーンスプリングス ホール"],
    'okayama-zip-arena': ["ジップアリーナ岡山", "ジップアリーナ", "シゲトーアリーナ", "シゲトーアリーナ 岡山", "岡山県総合グラウンド体育館", "総合グラウンド体育館", "桃太郎アリーナ"],
    'kumamoto-jo-hall': ["熊本城ホール メインホール", "熊本城ホールメインホール", "Kumamoto-Jo Hall", "くまもとじょうホール"],
    'rohm-theatre-kyoto': ["ロームシアター京都", "ロームシアター", "ロームシアター京都メインホール", "ROHM Theatre Kyoto", "京都会館"],
    'kanamoto-hall': ["カナモトホール（札幌市民ホール）", "札幌市民ホール", "カナモト ホール", "kanamoto hall", "札幌カナモトホール"],
    'grandcube-osaka': ["グランキューブ大阪 メインホール", "大阪国際会議場", "大阪府立国際会議場", "大阪国際会議場 メインホール", "グランキューブ", "Grand Cube Osaka", "GCO"],
    'yokohama-buntai': ["横浜BUNTAI", "横浜ブンタイ", "横浜文体", "BUNTAI", "横浜文化体育館"],
    'orix-theater': ["オリックス劇場", "ORIX THEATER", "オリックスシアター", "オリ劇", "旧大阪厚生年金会館", "大阪厚生年金会館", "大阪厚生年金会館大ホール"],
    'omiya-sonic-city': ["ソニックシティ", "大宮ソニックシティ", "ソニックシティホール", "ソニックシティ 大ホール", "大宮ソニック", "大宮ソニックシティホール"],
    'national-stadium': ["国立競技場", "MUFGスタジアム", "MUFG STADIUM", "MUFG国立", "国立", "新国立競技場", "JAPAN NATIONAL STADIUM", "ジャパンナショナルスタジアム"],
    'fukuoka-sunpalace': ["福岡サンパレス", "サンパレス", "福岡サンパレスホール", "福岡サンパレス コンサートホール", "福岡サンパレス ホテル&ホール"],
    'zozo-marine': ["ZOZOマリン", "ゾゾマリン", "ゾゾマリンスタジアム", "千葉マリンスタジアム", "QVCマリンフィールド", "マリンスタジアム", "千葉マリン"],
    'yanmar-nagai': ["ヤンマースタジアム長居", "ヤンマースタジアム", "長居スタジアム", "長居陸上競技場", "大阪長居スタジアム", "YANMAR STADIUM NAGAI", "ヤンマー長居"],
    'makomanai-ice-arena': ["真駒内アイスアリーナ", "真駒内セキスイハイム アイスアリーナ", "真駒内屋内競技場", "北海道立真駒内公園屋内競技場", "セキスイハイムアイスアリーナ", "真駒内アリーナ"],
    'es-con-field': ["エスコンフィールド", "エスコンフィールド北海道", "エスコン", "ES CON FIELD HOKKAIDO", "北海道ボールパークFビレッジ", "Fビレッジ", "HOKKAIDO BALLPARK F VILLAGE"],
    'zepp-shinjuku': ["Zepp Shinjuku", "Zepp Shinjuku (TOKYO)", "Zepp Shinjuku TOKYO", "zepp shinjuku", "Zepp新宿", "ゼップ新宿", "ゼップシンジュク", "Zepp 新宿"],
    'zepp-namba': ["Zepp Namba(OSAKA)", "Zepp Namba (OSAKA)", "Zepp Namba", "Zeppなんば", "Zeppなんば大阪", "ゼップなんば", "ゼップ難波", "Zepp難波"],
    'toyosu-pit': ["豊洲PIT", "豊洲ピット", "Toyosu PIT", "TOYOSU PIT", "とよすピット"],
    'kt-zepp-yokohama': ["KT Zepp Yokohama", "KT ZEPP YOKOHAMA", "Zepp Yokohama", "KT Zepp横浜", "Zepp横浜", "KTゼップ横浜", "ゼップ横浜", "ケーティーゼップ横浜", "KTゼップヨコハマ"],
    'okinawa-arena': ["沖縄アリーナ", "沖縄サントリーアリーナ", "OKINAWA ARENA", "OKINAWA SUNTORY ARENA", "サントリーアリーナ"],
    'zepp-sapporo': ["Zepp Sapporo", "zepp sapporo", "Zepp札幌", "ゼップ札幌", "ゼップサッポロ", "zepp 札幌"],
    'zepp-nagoya': ["Zepp Nagoya", "zepp nagoya", "Zepp名古屋", "ゼップ名古屋", "ゼップナゴヤ", "ZEPP NAGOYA"],
    'zepp-fukuoka': ["Zepp Fukuoka", "Zepp福岡", "ゼップ福岡", "ゼップフクオカ", "Zeppフクオカ"],
    'tokyo-international-forum': ["東京国際フォーラム", "国際フォーラム", "フォーラム", "東京国際フォーラムホールA", "国際フォーラムホールA", "国際フォーラムA", "フォーラムA", "Tokyo International Forum"],
    'pacifico-yokohama': ["パシフィコ横浜", "パシフィコ", "国立大ホール", "パシフィコ横浜国立大ホール", "国立横浜国際会議場"],
    'zepp-osaka-bayside': ["Zepp Osaka Bayside", "Zepp OsakaBayside", "Zepp大阪ベイサイド", "ゼップ大阪ベイサイド", "Zeppベイサイド"],
    'zepp-haneda': ["Zepp Haneda", "Zepp Haneda TOKYO", "zepp haneda", "Zepp羽田", "ゼップ羽田", "ゼップハネダ", "Zepp Haneda (TOKYO)"],
    'zepp-divercity': ["Zepp DiverCity(TOKYO)", "Zepp DiverCity (TOKYO)", "Zepp DiverCity Tokyo", "Zepp DiverCity", "Zepp Divercity", "Zeppダイバーシティ", "Zeppダイバーシティ東京", "ゼップダイバーシティ", "ゼップダイバーシティ東京", "ダイバーシティ東京 Zepp"],
    'toki-messe': ["朱鷺メッセ", "朱鷺メッセ 新潟コンベンションセンター", "朱鷺メッセ新潟コンベンションセンター", "新潟コンベンションセンター", "朱鷺メッセ 展示ホール", "朱鷺メッセ展示ホール", "ウェーブマーケット", "トキメッセ", "Toki Messe", "TOKI MESSE"],
    'anabuki-arena-kagawa': ['あなぶきアリーナ', '香川県立アリーナ', 'anabukiarena'],
    'sekisui-heim-super-arena': ['セキスイハイムスーパーアリーナ', 'グランディ', '宮城県総合運動公園総合体育館'],
    'ig-arena': ['igアリーナ', 'igarena', '愛知国際アリーナ'],
    'toyota-arena-tokyo': ['トヨタアリーナ東京', 'toyotaarenatokyo', 'トヨタアリーナ'],
    'glion-arena-kobe': ['ジーライオンアリーナ', 'glionarena', 'glionarenakobe'],
    'sapporo-dome': ['札幌ドーム', 'プレミストドーム'],
    'vantelin-dome-nagoya': ['ナゴヤドーム', 'バンテリンドーム'],
    'mizuho-paypay-dome': ['paypayドーム', 'ペイペイドーム', '福岡ドーム'],
    'kyocera-dome-osaka': ['京セラドーム'],
    'saitama-super-arena': ['さいたまスーパーアリーナ', 'gmoアリーナさいたま'],
    'nippon-gaishi-hall': ['日本ガイシホール', 'ガイシホール', 'クロコくんホール'],
    'musashino-forest-sport-plaza': ['武蔵野の森総合スポーツプラザ', '京王アリーナtokyo', '京王アリーナ'],
    'kobe-world-kinen-hall': ['神戸ワールド記念ホール', 'ワールド記念ホール'],
    'marine-messe-fukuoka': ['マリンメッセ福岡'],
    'yoyogi-national-gymnasium': ['代々木競技場第一体育館', '代々木第一体育館', '国立代々木競技場'],
    'makuhari-messe': ['幕張メッセ'],
    'pia-arena-mm': ['ぴあアリーナmm'],
    'hokkai-kitaeru': ['北海きたえーる', '北海道立総合体育センター'],
    'qa-stadium-miyagi': ['キューアンドエースタジアムみやぎ', 'ひとめぼれスタジアム宮城', '宮城スタジアム'],
    'xebio-arena-sendai': ['ゼビオアリーナ仙台'],
    'shizuoka-ecopa-arena': ['エコパアリーナ'],
    'asue-arena-osaka': ['asueアリーナ大阪', '丸善インテックアリーナ大阪', '大阪市中央体育館'],
    'lala-arena-tokyo-bay': ['lalaarenatokyo-bay', 'ららアリーナ'],
    'tokyo-garden-theater': ['東京ガーデンシアター'],
    'k-arena-yokohama': ['kアリーナ横浜'],
    'nissan-stadium': ['日産スタジアム'],
    'belluna-dome': ['ベルーナドーム'],
    'aichi-sky-expo': ['aichiskyexpo'],
}


def norm(s):
    return unicodedata.normalize('NFKC', s or '').replace(' ', '').replace('　', '').lower()


def venue_key(name, venues):
    n = norm(name)
    for k, v in venues.items():
        if norm(v['name']) in n:
            return k
    for k, al in ALIAS.items():
        if any(norm(a) in n for a in al):
            return k
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    venues = json.load(open(os.path.join(ROOT, '_data/venues.json'), encoding='utf-8'))
    os.makedirs(os.path.join(ROOT, 'scripts/live_data'), exist_ok=True)
    made, noguide = [], []
    for a in args:
        d = json.load(open(a, encoding='utf-8'))
        for t in (d if isinstance(d, list) else [d]):
            if t.get('none') or not t.get('stops'):
                continue
            for st in t['stops']:
                dates = sorted(x for x in st.get('dates') or [] if x)
                if not dates or dates[-1] < TODAY:
                    continue
                key = st.get('key') or venue_key(st['venue'], venues)
                if not key or not os.path.exists(os.path.join(ROOT, f'scripts/venue_data/{key}.json')):
                    noguide.append((t['group'], st['venue'], dates[0]))
                    continue
                slug = f'{t["group"].replace("_", "-")}-{key}-{dates[0][:4]}-{dates[0][5:7]}'
                out = {'slug': slug, 'group': t['group'], 'tour': t['tour'], 'official_url': t['official_url'],
                       'checked_at': t['checked_at'], 'sources': t['sources'], 'venue_key': key,
                       'venue_official': st['venue'], 'pref': st.get('pref', ''), 'dates': dates}
                if st.get('times'):
                    out['times'] = {k: v for k, v in st['times'].items() if k in dates}
                if t.get('note'):
                    out['note'] = t['note']
                made.append(slug)
                if not dry:
                    json.dump(out, open(os.path.join(ROOT, 'scripts/live_data', slug + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('会場ごとのデータ', len(made))
    for s in made:
        print(' ', s)
    print('会場ガイドのない会場', len(noguide))
    for x in noguide:
        print(' ', *x)


if __name__ == '__main__':
    main()
