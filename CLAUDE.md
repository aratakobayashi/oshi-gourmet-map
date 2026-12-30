# 推しグルメ巡礼MAP - プロジェクト定義書

## サイト概要
- **サイト名**: 推しグルメ巡礼MAP
- **URL**: https://gourmet.oshikatsu-guide.com
- **目的**: アイドル・芸人・YouTuberが訪れたグルメスポットを地図で探せる聖地巡礼ガイド
- **対象**: アイドルグループに限らず、お笑い芸人・YouTuberも対象に拡大
- **技術**: Jekyll + GitHub Pages（静的サイト、コストゼロ）
- **リポジトリ**: https://github.com/aratakobayashi/oshi-gourmet-map

## 守るルール（全作業共通・最優先）
- **食べログ**: ページへの自動アクセス・スクレイピングをしない。食べログ由来の情報（点数・画像・座標・住所・営業時間・価格帯・電話番号など）を取得・保存・掲載しない。食べログへのリンクを張るのは可（収益化はバリューコマース経由の公式アフィリエイト）。
- 店舗情報の補完は、ホットペッパーグルメの公式API（規約とクレジット表記に従う）か自前の調査で行う。
- 既存のURLは変えない。変える場合は必ず301リダイレクトを設定する。
- アフィリエイトリンクには `rel="sponsored noopener"` を付け、該当ページにPR表記を入れる（ステマ規制対応）。
- 体験談や口コミを捏造しない。
- APIキーなどの秘密情報をリポジトリに入れない（公開リポジトリ）。キーは環境変数から読み、デフォルト値に実キーを書かない。

## 目的（2026-12-29 決定）
- **推しに会いに行く旅を、だれでも迷わず楽しめるようにする。** お店・ライブ会場・宿の3つをこの一言でつなぐ。新しいページや機能は、この旅の役に立つかで決める
- 守ること: 確かめた事実だけ・体験談や口コミを作らない・広告は広告と書く・お店と地域に迷惑をかけない（/about/ に載せる文と同じ）
- 会社の事業にするかは検討中（未決定。サイトの運営者の表記は「個人運営」のまま）

## ゴール
- ファン向け聖地巡礼ガイドとして認知を獲得
- SEO集客からアフィリエイト収益化
- お店データ **3000件以上** を目指す

---

## データ収集パイプライン

```
① YouTube Data API（Python）
   チャンネルの動画一覧を自動取得
   → youtube_id・タイトル・説明文・投稿日を保存
          ↓
② Gemini API（自動）
   動画リストから飲食店訪問動画を選別
   → 店名・住所・メンバー・ジャンルをJSON抽出
   ※ youtube_idはAPIから取得済みのものを使用（捏造防止）
          ↓
③ Python バリデーション
   - youtube_id: 11文字英数字・ユニークチェック
   - 重複店舗の検出（店名の正規化）
   - 必須フィールドの確認
          ↓
④ Python ジオコーディング
   住所 → 緯度・経度（Nominatim OpenStreetMap、無料）
          ↓
⑤ Python リンク整理（scripts/normalize_links.py）
   tabelog_url / hotpepper_url を正とし affiliate_links の重複を除去
   ※ 食べログの検索・ページ取得はしない（ファンブログ等に載っている食べログURLを使うのは可）
          ↓
⑥ shops.json 自動マージ
          ↓
⑦ ページ生成（必須）
   bash scripts/build_pages.sh --push
   → generate_shop_pages.py + generate_list_pages.py + build_site_data.py を実行
   → _shop_pages/ と _list_pages/、_data/（カード・近くの店・グループ集計）、data/explore.json を再生成・コミット・push
   ※ shops-lite.json は scripts/generate_lite.py で再生成する
   ※ データ追加後は必ずこのスクリプトを実行すること
```

### データ収集ルール
- **youtube_id または thumbnail_url（TMDB等）のどちらかが必須。サムネイルなし店舗は登録しない**
- 1本の動画に複数店舗が登場する場合はそれぞれ別エントリ
- 住所は番地まで取得する（エリア名だけはNG）
- ドラマ・映画ソースの場合は `source_type: drama` / `tmdb_id` / `tmdb_type` を付与し、TMDBエピソードスチール or ポスターを `thumbnail_url` にセット

---

## データスキーマ（shops.json）

```json
{
  "id": "yonino-xxx",
  "name": "店名",
  "genre": "カフェ",
  "prefecture": "東京都",
  "city": "渋谷区",
  "address": "東京都渋谷区...",
  "lat": 35.6812,
  "lng": 139.7671,
  "youtube_id": "XXXXXXXXXXX",
  "source_video_title": "動画タイトル",
  "source_video_url": "https://www.youtube.com/watch?v=XXXXX",
  "visited_date": "2025-01-15",
  "members": ["二宮和也"],
  "groups": ["yonino"],
  "group": "yonino",
  "description": "説明",
  "nearest_station": "渋谷駅",
  "tabelog_url": "https://tabelog.com/...",
  "hotpepper_url": "https://www.hotpepper.jp/...",
  "google_maps_url": "https://maps.google.com/...",
  "tags": ["行列", "朝食"],
  "affiliate_links": [
    {"label": "公式サイト", "url": "https://..."},
    {"label": "一休で予約", "url": "https://restaurant.ikyu.com/..."}
  ],
  "thumbnail_url": "https://image.tmdb.org/t/p/w500/...",
  "source_type": "drama",
  "tmdb_id": 45753,
  "tmdb_type": "tv",
  "ordered_items": ["カフェラテ", "スコーン"],
  "seating_note": "カウンター席あり・テラス席からの眺望が動画のメインシーン"
}
```

### ジャンル一覧
genre は英語コードで保存し、表示名・アイコンは `_data/genres.json` が正（Liquid / JS / Python から参照）。
`shokuji`（食事） `washoku`（和食） `cafe`（カフェ） `ramen`（ラーメン） `sweets`（スイーツ） `izakaya`（居酒屋） `yakiniku`（焼肉） `chuka`（中華） `others`（その他）

### リンク項目のルール
- 食べログは `tabelog_url`、ホットペッパーは `hotpepper_url` だけに入れる（店舗トップURL・追跡パラメータなし）
- `affiliate_links` には公式サイト・一休など、それ以外のリンクだけを入れる
- `tabelog_url_alt` は食い違いの確認用の一時フィールド（確認後に削除）
- アフィリエイト変換は `_includes/affiliate-link.html` が `_config.yml` の `affiliate.valuecommerce` の sid/pid を見て行う。空の間は通常リンク
- `tabelog_score` / `price_range` / `business_hours` / 食べログ画像の `thumbnail_url` は食べログ由来のため持たない

### グループ名
表示名は `_data/groups.json` が正（_group_pages の group_label と同じ）。新グループ追加時はここにも追加する。
新グループを足したら `_data/group_class.json` にも種類（t: idol / kpop / tv / youtube / talent）・アイドルなら小見出し（o: starto / solo / sakamichi / boys / girls）・ふりがな（k）を足す（2026-10-21〜。/shops/ の「推し」の絞り込みと /groups/・トップのグループ欄がこれで並ぶ。無いと「そのほか」に入る）。旧 _data/group_categories.yml は廃止

---

## 対象グループ・チャンネルID

| group ID | グループ名 | チャンネルID | チャンネルURL |
|---------|----------|------------|------------|
| yonino | よにのちゃんねる | UC2alHD2WkakOiTxCxF-uMAg | https://www.youtube.com/@yoninochannel |
| snowman | すの日常（Snow Man） | UCuFPaemAaMR8R5cHzjy23dQ | https://www.youtube.com/@SnowMan.official.9 |
| sixtones | ストチューブ（SixTONES） | UCwjAKjycHHT1QzHrQN5Stww | https://www.youtube.com/@sixtones_official |
| naniwa | なにわ男子 | UCDtVdj7sm41Ysg3XSiSUH3w | https://www.youtube.com/@naniwadanshi_official |
| equal_love | イコラブ（=LOVE） | 未確認 | - |
| nogizaka46 | 乃木坂46（公式MV） | UCUzpZpX2wRYOk3J8QTFGxDg | https://www.youtube.com/@nogizaka46SMEJ |
| nogizaka46 | 乃木坂配信中（乃木坂工事中） | UCfvohDfHt1v5N8l3BzPRsWQ | https://www.youtube.com/@nogizakahaishinchu |
| hinatazaka46 | 日向坂46 | 未確認 | - |
| sakurazaka46 | 櫻坂46 | 未確認 | - |
| ginga | 中丸雄一 銀河チャンネル | - | https://8888-info.hatenablog.com/entry/%E3%83%AD%E3%82%B1%E5%9C%B0%E4%B8%80%E8%A6%A7 |
| shiori | しおりのなんとなく日常 | UCHYa60S50wJ3W-mcTbVQPew | https://www.youtube.com/@nantonakushiori |
| kamaitachi | かまいたち | UCIR2mQ77wHrLMreV45nYhgw | https://www.youtube.com/@kamaitachi |
| kodoku_no_gurume | 孤独のグルメ | - | goro-tablog.com（ファンサイト）/ TMDB ID:45753 |
| heysayjump | Hey! Say! JUMP（いただきハイジャンプ） | UCZgJwFN1PeR8hZZ8A7huuTQ（ファン） | TMDB ID:197002 / e-nini08.hatenadiary.jp |
| kingprince | King & Prince（当たり前レストラン） | - | tsuzuki-fam.com（ファンブログ）8エピソード（2022-08〜2023-05） |

### グループカラー（_group_pages の group_color が正。build_site_data.py が _data/group_ix.json に写す。下は参考）
```javascript
shiori:       '#ec4899'  // ピンク
yonino:       '#e8537a'  // ピンク
snowman:      '#3b82f6'  // ブルー
sixtones:     '#7c3aed'  // パープル
naniwa:       '#f97316'  // オレンジ
equal_love:   '#f43f5e'  // レッド
sakurazaka46: '#e11d48'  // 深紅
nogizaka46:   '#0ea5e9'  // 水色
hinatazaka46: '#f59e0b'  // アンバー
kamenashi:         '#059669'  // グリーン
kingprince:        '#f472b6'  // ピンク
kodoku_no_gurume:  '#92400e'  // ブラウン
heysayjump:        '#ef4444'  // レッド
```

---

## アフィリエイト戦略

### 対象サービス
| サービス | 報酬形態 | 備考 |
|---------|---------|------|
| 食べログ | クリック報酬 | ASP経由 |
| ホットペッパーグルメ | 予約報酬 | リクルートAP |
| Googleマップ | なし | UX向上目的 |

### 実装方針
- 各店舗に `tabelog_url` `hotpepper_url` を付与
- モーダル内に「予約する」「食べログで見る」ボタンを表示
- アフィリエイトタグはPythonで自動付与

---

## スクリプト一覧（scripts/）

| ファイル | 役割 |
|---------|------|
| `fetch_channel_videos.py` | YouTubeチャンネルの動画一覧取得 |
| `merge_shops.py` | 新規JSONをshops.jsonにマージ（バリデーション含む） |
| `geocode_shops.py` | 座標なし店舗のジオコーディング（Nominatim） |
| `geocode_kamenashi.py` | 住所なし店舗向け強化版ジオコーディング（Overpass API併用） |
| `match_videos.py` | 訪問日付からyoutube_idを紐付け |
| `scrape_naniwa.py` | なにわ男子ロケ地スクレイピング（illmnt.com / hatenablog） |
| `scrape_snowman.py` | Snow Manロケ地スクレイピング（snowman-information.com / hatenablog） |
| `scrape_kamenashi.py` | 亀梨和也ロケ地スクレイピング |
| `scrape_nogizaka.py` | 乃木坂46スクレイピング（senublog.com まとめ + 個別ページ両対応） |
| `scrape_tabelog_matome.py` | 食べログまとめページから乃木坂46店舗取得（tabelog JSON-LDで正確座標取得） |
| `scrape_ginga.py` | 中丸雄一銀河チャンネルスクレイピング（8888-info.hatenablog.com） |
| `scrape_hinatazaka.py` | 日向坂46スクレイピング（せっかくグルメ銚子回ほか） |
| `scrape_kamaitachi.py` | かまいたち動画説明文パース（ロケで行った飲食店まとめ） |
| `scrape_kodoku.py` | 孤独のグルメ スクレイピング（goro-tablog.com）+ TMDB APIでエピソードスチール取得 |
| `build_heysayjump.py` | Hey! Say! JUMP（いただきハイジャンプ）ファンブログ抽出済みデータからJSON生成 |
| `scrape_shiori.py` | しおりのなんとなく日常 YouTubeチャンネル動画取得＋概要欄パース（「店名\nhttps://tabelog...」形式対応） |
| `geocode_shiori.py` | しおり専用ジオコーダー（tabelog JSON-LD優先 + 丁目形式フォールバック） |
| `extract_shiori_hashtags.py` | ハッシュタグから店名候補を抽出（#店名パターン・汎用タグ除外・連結タグ分割対応） |
| `scrape_kinpri.py` | King & Prince「当たり前レストラン」スクレイピング（tsuzuki-fam.com / ValueCommerce経由tabelog URL対応） |
| `fetch_program_thumbnails.py` | 画像なし店舗に、出典のテレビ番組・ドラマのTMDB画像を補完（番組名→TMDB IDの対応表 PROGRAMS。回が特定できればエピソード画像、なければポスター）。新しい番組はPROGRAMSに追加 |
| `fetch_hotpepper_photos.py` | hotpepper_url のある店にホットペッパーAPIの店舗写真を hotpepper_photo として付ける（HOTPEPPER_API_KEY）。表示は 動画 → hotpepper_photo → thumbnail_url の順。写真を出すページとフッターに「Powered by ホットペッパー Webサービス」 |
| `match_youtube_videos.py` | youtube_id のない店のうち、公式YouTube企画（すのちゅーぶ・Aぇちゅ〜ぶ・乃木坂配信中など）が出典の店をチャンネルの動画一覧と照合して youtube_id を付ける（YOUTUBE_API_KEY）。自信のないものは scripts/youtube_match_review.json に候補を出し、確認後 --apply-review |
| `normalize_links.py` | 外部リンクの正規化（重複削除・食べログURLの店舗トップ化・ホットペッパーの追跡パラメータ除去）。何度実行しても同じ結果 |
| `generate_lite.py` | shops.json から shops-lite.json / shops-lite/*.json を生成（リニューアル後の画面では未使用） |
| `build_site_data.py` | 画面用データを生成: _data/shop_cards・group_meta・group_ix・group_detail・nearby・venue_nearby・site_stats と data/explore.json（/shops/ の絞り込み用） |
| `geocode_gsi.py` | 住所から座標を取り直す（国土地理院アドレス検索API・キー不要）。番地まで一致したとき等だけ更新。既定は試算のみ、--write で書き込み |
| `clean_orphan_pages.py` | shops.json にない店舗の _shop_pages（孤立ページ）から指定フィールドを除去（URLは残す） |
| `check_articles.py` | 特集記事（_posts/）の shop_ids と本文の inline-shop-card/grid のIDを shops.json と照合。--fix で、IDの付け替え（REMAP）・ないIDの削除・shop_ids を本文の店と一致させる。build_pages.sh で確認だけ実行 |
| `merge_candidates.py` | 調べた店の候補JSON（{"new":[...],"attach":[...]}）を確かめて shops.json に足す。採用は confidence high/mid・店に行った回・住所が国土地理院で番地まで一致・youtube_id 11文字だけ（地方の大字までの high は location_unverified）。attach は既存店に動画を付ける。group に - で候補ごとの group |
| `weekly/run.py` | 週1回の自動更新（情報源ごとのアダプタ→merge_candidates.py）。GitHub Actions の weekly-update.yml が実行。`--dry-run` で書き込みなし |
| `add_group.py` | 新しいグループを足す（_data/groups.json と _group_pages/<id>.md）。`python scripts/add_group.py <id> <表示名> <色>` |
| `refresh_group_titles.py` | グループページのタイトル・説明・店数を店のデータから書き直す（build_pages.sh で実行） |
| `migrate_guidebook.py` | 旧 推し活ガイドブック（oshikatsu-guide.com）の記事を _guides/ へ移行。301用の対応表を redirects/ に出力 |
| `tour_article.py` | ツアー×聖地巡礼の記事を作る（`python scripts/tour_article.py <slug>`。公式の日程・会場は scripts/tour_data/<slug>.json に手で書く。会場は _data/venues.json のキーか scripts/tour_data/venues_extra.json の座標。会場から3km（少なければ10km）以内のグループの店を近い順に並べ、会場ガイド・地図・泊まるボタンを付ける。図 assets/img/posts/<slug>/tour.svg） |
| `member_article.py` | メンバー別のまとめ記事を作る（`python scripts/member_article.py <メンバー名> <group[,group]> <slug>` → そのあと `post_figures.py <slug> --color … --only-genre`。出典の種類ごとの店の行・はじめての3軒・エリアで巡る・FAQ。studio_only は分けて載せる） |
| `venue_hotels_page.py` | 会場のホテルのページ（/guide/<会場>/hotels/）を _data/venue_hotels.json から作る。`python scripts/venue_hotels_page.py <会場>` / `--all`（見出し画像も）。fetch_venue_hotels.py のあとに実行 |
| `first_live_article.py` | グループ別「はじめてのライブ」を scripts/first_live_data/<group>.json から作る（`python scripts/first_live_article.py equal-love`） |
| `tour_hub.py` | ツアーまとめ（日程・会場ごとの宿と聖地・セトリ）を scripts/tour_hub_data/<name>.json から作る（`python scripts/tour_hub.py equal-love-dome-2027`） |
| `first_live_thumb.py` | 「はじめてのライブ」の見出し画像（グループの画像＋ペンライトの光＋題と公演の札）。`python scripts/first_live_thumb.py <slug>`（scripts/guide_thumbs.json に group・lights） |
| `live_thumbs.py` | 公演の参戦ガイドの見出し画像（会場のイラスト＋グループ名・会場名＋公演・日程・中身の札）。`python scripts/live_thumbs.py --all`。新しい公演を足したら live_article.py の前に実行 |
| `group_matome.py` | グループのまとめ記事（巡礼帳）を店のデータから作る（`python scripts/group_matome.py <group> [slug]`。出典ごとの章・はじめての3軒・半日コース（同じ市区町村で近い3軒→course_stops.py）・ジャンルと場所の図・東京23区の地図・FAQ・表紙。何度実行しても同じ） |

**食べログにアクセスするため使用禁止のスクリプト**（削除予定）: `fetch_tabelog_thumbnails.py` `retry_arashi_thumbnails.py` `scrape_tabelog_details.py` `check_closed_shops.py` `scrape_tabelog_matome.py` `geocode_missing.py` `geocode_shiori.py`。`scrape_arashi.py` `scrape_kinpri.py` `pipeline_naniwa.py` `pipeline_timelesz.py` の食べログ取得関数は無効化済み。

---

## 推し活ガイド（/guide/）
- 旧 推し活ガイドブック（WordPress）の記事41本を `_guides/` コレクションに移行（2026-10）。レイアウトは `_layouts/guide.html`
- カテゴリ: `_data/guide_categories.json`（venue / travel / basics / profile）
- 会場ガイドの「会場周辺の聖地グルメ」は `_data/venues.json` の座標から build_site_data.py が近い順に計算（_data/venue_nearby.json）し、ページ生成時に表示。3km以内が3軒未満の会場は10kmまで広げる（r に半径）
- 旧URL→新URLの対応表: `redirects/guidebook_redirects.csv`（旧サイト側で301を設定する）
- 会場ガイドの新しい型（2026-10 東京ドームから）: 冒頭の要点 → 基本情報 → アクセス → ゲートと座席 → 持ち込み・ルール → お金・荷物・当日 → 泊まる → 周辺の聖地グルメ（自動）→ よくある質問。公式サイトで確かめた事実だけを書き、体験談風の内容（参戦ファッション・撮影スポットなど）は書かない。front matter: `summary`（要点）・`checked_at`（確認日）・`sources`（label/url の出典）・`faq`（FAQPage の構造化データにもなる）・`thumbnail_note`（画像の注記）。新しい会場は `_data/venues.json` に名前と座標を足す
- 会場ガイドの見出し画像（サムネイル）は写真を使わず、SVG で描いた写真風のイラストに、会場名・「ライブ参戦ガイド」・記事の中身（最寄り駅・座席・持ち込み・周辺グルメ○軒など）を大きく載せて、一覧でひと目で見たくなるものにする（元データ `assets/img/guide/src/`、1200px と 600px の webp）。画像の下に「イラスト」と注記する
- 会場ガイドの本文には図を3枚以上入れる（駅との位置関係・座席のつくり・持ち込めないもの・当日の準備など）。図とサムネイルは会場データ `scripts/venue_data/<slug>.json`（駅・座席・持ち込み禁止・当日の準備・サムネイルの札。形は tokyo-dome.json を参照）から `python scripts/venue_guide_images.py <slug>` で作る（`assets/img/guide/<slug>/*.svg` と `<slug>.webp`。Chromium が要る: 環境変数 PW_CHROME と NODE_PATH、scripts/render_png.js）。記事の図の width/height も自動で合わせる。会場を足すときは `_data/venues.json` にも名前と座標を入れて build_site_data.py を先に実行（サムネイルの「周辺の聖地グルメ○軒」に使う）。`<figure class="fig">` で載せ、alt に図の中身を文章で書く。図の内容も公式情報で確かめた事実だけにし、出典をキャプションに書く
- 会場の type は dome / arena / hall / budokan / messe / stadium（屋根なし）。2026-10-10 に旧型の会場ガイド18本も新しい型に書き直した（URLはそのまま）。名称変更: 日本ガイシホール→クロコくんホール、さいたまスーパーアリーナ→GMOアリーナさいたま、武蔵野の森総合スポーツプラザ→京王アリーナTOKYO、札幌ドーム→大和ハウス プレミストドーム、マリンメッセ福岡→マリンメッセ福岡A館、神戸ワールド記念ホール→ワールド記念ホール（_data/venues.json の name も新しい名前。slug は旧名のまま）
- 回遊: build_site_data.py が _data/article_rel.json（キー `p:<記事slug>` / `g:<ガイドslug>` → posts・guides のサムネイル付きカード）を作り、`_includes/rel-cards.html` で記事・ガイドの末尾に出す（特集→近くの会場のガイド・あわせて読みたい／会場ガイド→近くの会場・会場の近くの店が載っている特集）。会場ガイドの周辺グルメは card.html に会場からの距離（`from`/`m`）を出し、推しごとのチップと「地図で近くのお店を見る」は /shops/?near=緯度,経度&nl=会場名（explore.js が近い順に並べ、地図をその場所に寄せる）
- 会場ガイド以外のガイド（メンバー紹介など）も、書き直すときは同じく checked_at・sources・summary・faq を付け、公式か大手報道で確かめた事実だけを書く（ファンの声・SNSの埋め込み・噂・年齢は書かない。生年月日だけ）。見出し画像は写真を使わず `python scripts/guide_text_thumbs.py <slug>`（文字だけのサムネイル。中身は scripts/guide_thumbs.json）。2026-10-10 にメンバー・グループ・番組紹介9本とtimeleszツアー記事を書き直し（猪俣周杜は2026-09-30付でSTARTOとの契約解除、timeleszは10月から7人。少年忍者は2025-11-30に活動終了）
- 紹介ページを検索の言葉に合わせる（2026-12-04。Search Console で「キテレツ メンバー」が28日で4.6万回表示・7.9位、ACEes・B&ZAI・少年忍者も7〜10位だったため）: 題名の頭を「呼び名（グループ名）メンバー○人のメンバーカラー・読み方・…」に、本文の最初に答えの箱 `.pf-answer`（メンバー全員の名前・読み・メンバーカラー・グループ名の読み・デビューの有無）、FAQ は検索で使われる呼び名（キテレツ・バンザイ・エーシーズ/エイシーズ）で。KEY TO LIT は2026-12-09 にシングル『KEY TERUYA2 ～キテルヤツ～』でCDデビュー（Billboard JAPAN）。オリコンは2026-12 時点で ClaudeBot のアクセスに 403 を返すので、オリコンだけの事実は前に確かめた分のまま
- メンバー個人の紹介ページ（2026-12-12〜）: KEY TO LIT の5人（/guide/iwasaki-taisho/・inoue-mizuki・nakamura-reia・igari-soya・sasaki-taiko）。寺西拓人の型（答えの箱・ひと目でわかる・歩みの年表・本人の言葉・出演作・公式動画・「食」と訪れたお店・地図へ）。地図のボタンは、メンバーの店が入っている全グループを g= と m=<group>:<名前> に並べる（HiHi Jets・7 MEN 侍の時代の店も出すため）。グループの紹介ページの表と本文から各メンバーへリンク。引用は出典が確かなものだけ、URLが確かめられない媒体（デイリー・BAILA など）は名前だけ書く。2026-12-12 timelesz の4人（/guide/sato-shori/・kikuchi-fuma・matsushima-so・hara-yoshitaka。寺西・橋本・篠塚と合わせて7人全員）。2026-12-12 ACEes の5人（/guide/ukisho-hidaka/・nasu-yuto・sato-ryuga・sakuma-ryuto・fukada-ryusei）。2026-12-13 B&ZAI の8人（/guide/hashimoto-ryo/・yabana-rei・konno-taiki・sugeta-rinne・motodaka-katsuki・suzuki-yujin・kawasaki-hoshiki・inaba-michiharu。食の発言が報道に無いメンバーは「見つからなかった」と書く）
- 新規ページの第1弾（2026-12-22。抜け漏れ調査で約100本の候補を出した: 大手グループの紹介25・メンバー20・会場20・ライブアイドルなど25）: SWEET STEADY（/guide/sweetsteady-profile/。公式 sweetsteady.asobisystem.com・asobisystem.com は読める）・龍宮城（/guide/ryugujo-profile/。プロデューサーは女王蜂のアヴちゃん。公式の中身を出す mapi.ryugujo-official.com は robots.txt が403なのでスターダストのページで）・BUDDiiS（/guide/buddiis-profile/。2026-11-01 YUMA 卒業で8人。buddiis.com は403、ebidan.jp・sogotokyo.com は読める）・PSYCHIC FEVER（/guide/psychicfever-profile/。ldh-liveschedule.jp の公演ページ）の紹介ページと参戦ガイド6本。4組とも live_only_groups.json（お店はまだない）。解散・解散予定で作らない: #ババババンビ・AMEFURASSHI・ukka・わーすた・WACKの5組・KAT-TUN
- 新規ページの第2弾（2026-12-22）: 大手グループの紹介ページ24本（/guide/<group>-profile/。Snow Man・SixTONES・なにわ男子・King & Prince・Number_i・M!LK・CUTIE STREET・CANDY TUNE・FRUITS ZIPPER・BE:FIRST・JO1・INI・=LOVE・乃木坂46・日向坂46・櫻坂46・Hey! Say! JUMP・Travis Japan・Aぇ! group・HANA・三代目 J SOUL BROTHERS・THE RAMPAGE・超特急・Stray Kids）。`python scripts/group_profile.py <slug>|--all` がデータ scripts/group_profile_data/<slug>.json（事実と出典だけ。形は既存のファイル）から作る。お店の章（写真のある新しい8軒・地図・まとめ記事）・メンバー別記事へのリンク・はじめてのライブ・ライブまとめへの入口はサイトのデータから自動。見出し画像は guide_text_thumbs.py。WEST. は2026-09-30にグループ活動を終えた（Real Sound）ので作らない（skip のファイルだけ）。坂道は人数が変わるので、日付つきの報道で確かめた分だけ（乃木坂はチーム分けの31人、日向坂・櫻坂は一覧なし）。HANA・三代目・THE RAMPAGE は live_only_groups.json。櫻坂46のキャプテンは山﨑天（﨑＝たつさき）
- 新規ページの第3弾（2026-12-22）: 会場ガイド20本と、そのうち19会場のホテルのページ（全国91会場に）。国立代々木競技場 第二体育館（yoyogi-2nd-gymnasium）・Spotify O-EAST・恵比寿ザ・ガーデンホール・LIQUIDROOM・宇都宮市文化会館・ちばぎんアリーナ（chiba-port-arena。2026-10-01 から千葉ポートアリーナの愛称）・浜松アリーナ・グランシップ・DIAMOND HALL・HAPPINESS ARENA（長崎スタジアムシティ）・なんばHatch・上野学園ホール（＝広島県立文化芸術ホール）・広島文化学園HBGホール（＝広島市文化交流会館。上野学園ホールとは別）・レクザムホール（2027-10〜2029-09 大ホール棟休館）・SENDAI GIGS・SAGAアリーナ・西原商会アリーナ（2026-07〜2028-09 改修で休館。ホテルのページは作らない）・iichikoグランシアタ・リンクステーションホール青森（公式サイトのお知らせが2019年で止まっている）・けんしん郡山文化センター。手順は調査の元ファイル（venue_data・_guides・会場の座標と別名）→ _data/venues.json・venue_regions.json・live_data_split.py の ALIAS → fetch_venue_hotels.py → venue_guide_images.py → venue_hotels_page.py。宿が少ない SENDAI GIGS・浜松アリーナは scripts/hotel_hubs.json に仙台駅・浜松駅。宿の検索語（stay_kw）は楽天トラベルのキーワード検索APIで宿が出ることを確かめた。持ち込み禁止の一覧を出している会場はなかった（rules なし）。代々木第一体育館のガイドの駐車場の台数は2026-12-22 に公式の有料駐車場のページで164台に直した
- 新規ページの第4弾（2026-12-22）: メンバー個人の紹介ページ20本（目黒蓮 meguro-ren・ラウール raul・向井康二 mukai-koji・渡辺翔太 watanabe-shota・阿部亮平 abe-ryohei・佐久間大介 sakuma-daisuke・宮舘涼太 miyadate-ryota・松村北斗 matsumura-hokuto・京本大我 kyomoto-taiga・ジェシー jesse・道枝駿佑 michieda-shunsuke・大西流星 onishi-ryusei・高橋恭平 takahashi-kyohei・西畑大吾 nishihata-daigo・永瀬廉 nagase-ren・平野紫耀 hirano-sho・神宮寺勇太 jinguji-yuta・岸優太 kishi-yuta・山田涼介 yamada-ryosuke・二宮和也 ninomiya-kazunari（group は yonino））。型は寺西拓人・佐藤勝利と同じ（profile_figures.py）。メンバーカラーは THE FIRST TIMES・モデルプレス・デイリースポーツ（オリコンは読まない）。Number_i は公式のメンバーカラーがなく、King & Prince 時代の色は本文だけ。地図のボタンの g= は、メンバーの店がそのグループで初めて増えるグループだけ（ほかのグループにも入っている同じ店だけのグループは並べない。「AKB48：松村北斗」のような絞り込みが出るため）。group_profile.py はメンバーの名前から個人の紹介ページ（scripts/profile_data の member）へリンクする。なにわ男子の紹介ページの道枝駿佑の言葉（45公演…）は出典の記事に見つからず外した
- 新規ページの第7弾（2026-12-22）: メンバー個人の紹介ページ18本（profile_figures.py）。SixTONES 髙地優吾 kochi-yugo・森本慎太郎 morimoto-shintaro・田中樹 tanaka-juri（これで6人全員）／King & Prince 髙橋海人 takahashi-kaito（メンバーカラーは2018年の報道）／=LOVE 大谷映美里 otani-emiri（equal-love.jp は robots.txt で読める。メンバーカラーは確かめられず）／Snow Man 深澤辰哉 fukazawa-tatsuya・岩本照 iwamoto-hikaru（これで9人全員）／亀梨和也 kamenashi-kazuya（2025-03 に独立。kazuya-kamenashi.com は読まない）／Aぇ! group 末澤誠也 suezawa-seiya・小島健 kojima-ken・佐野晶哉 sano-masaya・正門良規 masakado-yoshinori／Hey! Say! JUMP 有岡大貴 arioka-daiki・伊野尾慧 inoo-kei・八乙女光 yaotome-hikaru・髙木雄也 takaki-yuya・薮宏太 yabu-kota・知念侑李 chinen-yuri（中島裕翔は2025-08 に卒業。7人全員）。walkerplus.com は ClaudeBot に Crawl-delay 3
- 新規ページの第8弾（2026-12-22）: メンバー個人の紹介ページ21本（profile_figures.py）。なにわ男子 長尾謙杜 nagao-kento・大橋和也 ohashi-kazuya・藤原丈一郎 fujiwara-joichiro（これで7人全員）／中丸雄一 nakamaru-yuichi（group は yonino。KAT-TUN は2025-03-31 解散）／SUPER EIGHT 横山裕 yokoyama-yu／=LOVE 諸橋沙夏 morohashi-sana・瀧脇笙古 takiwaki-shoko・佐々木舞香 sasaki-maika・山本杏奈 yamamoto-anna・野口衣織 noguchi-iori・音嶋莉沙 otoshima-risa／DOMOTO 堂本剛 domoto-tsuyoshi・堂本光一 domoto-koichi／JO1 河野純喜 kono-junki・佐藤景瑚 sato-keigo・木全翔也 kimata-shoya（JO1 のメンバーカラーは報道で確かめられず）／乃木坂46 遠藤さくら endo-sakura／ももクロ 高城れに takagi-reni・玉井詩織 tamai-shiori・佐々木彩夏 sasaki-ayaka／Travis Japan 松倉海斗 matsukura-kaito。梅澤美波は2026-05-21 に卒業していたので作らない。WEST. のメンバーはグループの活動が終わったので見送り
- 新規ページの第9弾（2026-12-23）: メンバー個人の紹介ページ23本（profile_figures.py）。Travis Japan 宮近海斗 miyachika-kaito・七五三掛龍也 shimekake-ryuya・松田元太 matsuda-genta・川島如恵留 kawashima-noeru・吉澤閑也 yoshizawa-shizuya・中村海人 nakamura-kaito（松倉海斗と合わせて7人全員）／INI 佐野雄大 sano-yudai（2026-09-18 から療養で休止。公式の文のとおり）・田島将吾 tajima-shogo・後藤威尊 goto-takeru・髙塚大夢 takatsuka-hiromu・尾崎匠海 ozaki-takumi・木村柾哉 kimura-masaya（メンバーカラーは THE FIRST TIMES 2024-06。ini-official.com は読める）／JO1 白岩瑠姫 shiroiwa-ruki／BTS ジョングク jungkook・ジミン jimin・V bts-v・J-HOPE j-hope（メンバーカラーなし。bts-official.jp は robots.txt なし）／木村拓哉 kimura-takuya（g=kimura,smap）／=LOVE 髙松瞳 takamatsu-hitomi・齋藤樹愛羅 saito-kiara・大場花菜 oba-hana（10人全員）／MAZZEL NAOYA mazzel-naoya（モデルプレスの「NAOYA（草川直弥）」は ONE N' ONLY の別人）・RAN mazzel-ran（mazzel.tokyo は読める）。白のメンバーカラーはページの色を #94a3b8 にする。グループの紹介ページのメンバー表の名前（Jimin・Jung Kook など）が個人ページの member と違うときは、profile_data に aliases（別の書き方の名前の配列）を書くと group_profile.py がリンクする
- 新規ページの第10弾（2026-12-23）: メンバー個人の紹介ページ21本（profile_figures.py）。≠ME 鈴木瞳美 suzuki-hitomi・冨田菜々風 tomita-nanaka・河口夏音 kawaguchi-natsune・蟹沢萌子 kanisawa-moeko・谷崎早耶 tanizaki-saya（not-equal-me.jp は読める。メンバーカラーは確かめられず）／≒JOY 大信田美月 oshida-mitsuki（読みは「おおしだ」）・江角怜音 esumi-renon・村山結香 murayama-yuka・山野愛月 yamano-arisu・小澤愛実 ozawa-aimi・市原愛弓 ichihara-ayumi（nearly-equal-joy.jp は読める）／ME:I 高見文寧 takami-ayane・櫻井美羽 sakurai-miu・清水恵子 shimizu-keiko・山本すず yamamoto-suzu（me-i.jp は読める。石井蘭は2025-12-31 で活動を終えたので作らない）／櫻坂46 的野美青 matono-mio・山下瞳月 yamashita-shizuki／日向坂46 金村美玖 kanemura-miku／乃木坂46 筒井あやめ tsutsui-ayame／NiziU MAKO niziu-mako・MIIHI niziu-miihi。メンバー表のないグループの紹介ページ（櫻坂・日向坂）は、group_profile.py が個人ページを「メンバー個人の紹介ページ：」に並べる。デイリースポーツ（daily.co.jp）は2026-12-22 から robots.txt で ClaudeBot をほぼ全体で断っているので読まない（既存ページの出典リンクはそのまま）。kodansha.co.jp も ClaudeBot を断っている
- 新規ページの第11弾（2026-12-23）: メンバー個人の紹介ページ26本（profile_figures.py）。&TEAM TAKI andteam-taki・NICHOLAS andteam-nicholas・K andteam-k・FUMA andteam-fuma・JO andteam-jo・HARUA andteam-harua・MAKI andteam-maki（andteam-official.jp は読める。メンバーカラーは見つからず）／Stray Kids ヒョンジン skz-hyunjin・スンミン skz-seungmin・フィリックス skz-felix／BLACKPINK ジェニ blackpink-jennie（ページの表記はジェニー）・ロゼ blackpink-rose・リサ blackpink-lisa／BTS Jin bts-jin・RM bts-rm・SUGA bts-suga（これで7人全員）／ENHYPEN ジェイク enhypen-jake・ソンフン enhypen-sunghoon／INI 池﨑理人 ikezaki-rihito・西洸人 nishi-hiroto／JO1 川西拓実 kawanishi-takumi・金城碧海 kinjo-sukai・與那城奨 yonashiro-sho／Kis-My-Ft2 藤ヶ谷太輔 fujigaya-taisuke／SUPER EIGHT 安田章大 yasuda-shota・丸山隆平 maruyama-ryuhei（メンバーカラーはザテレビジョンの人物ページ）。K-POP の member は shops.json の書き方、英字は aliases
- 新規ページの第12弾（2026-12-24）: メンバー個人の紹介ページ25本（profile_figures.py）。乃木坂46 田村真佑 tamura-mayu・池田瑛紗 ikeda-teresa・岩本蓮加 iwamoto-renka・賀喜遥香 kaki-haruka・菅原咲月 sugawara-satsuki（4代目キャプテン）・一ノ瀬美空 ichinose-miku（在籍はモデルプレス 2026-12-19 の15周年ライブのチーム分け）／HKT48 山内祐奈 yamauchi-yuna・栗原紗英 kurihara-sae（2027年春に卒業予定）・豊永阿紀 toyonaga-aki（2027年夏に卒業予定）・井澤美優 izawa-miyu・田中伊桜莉 tanaka-iori（メンバー表がないので紹介ページは「メンバー個人の紹介ページ：」の行）／日向坂46 渡辺莉奈 watanabe-rina／≠ME 尾木波菜 ogi-hana（読みは「おぎ」）・櫻井もも sakurai-momo／NMB48 坂田心咲 sakata-misaki・桜田彩叶 sakurada-ayaka／SKE48 坂本真凛 sakamoto-marin（2027-02-28 に卒業予定。メンバーカラーは公式の青・水色）／≒JOY 天野香乃愛 amano-konoa・髙橋舞 takahashi-mai／IVE ウォニョン ive-wonyoung・ガウル ive-gaeul／RIIZE ショウタロウ riize-shotaro（g=kpop_riize,kpop_nct）／IMP. 佐藤新 sato-arata・基俊介 motoi-shunsuke／Da-iCE 花村想太 hanamura-sota。卒業済みで作らない: 石橋颯（HKT48・2026-11-03）・佐々木美玲（日向坂46）・武元唯衣・井上梨名（櫻坂46）。HiHi Jets の2024年6月の店から佐藤新・基俊介と imp を外した（当時は TOBE）
- 新規ページの第13弾（2026-12-25）: 個人の紹介ページ30本（profile_figures.py）。NEWS 増田貴久 masuda-takahisa・加藤シゲアキ kato-shigeaki（2026-12-11 に活動休止を発表。再開したら直す）・小山慶一郎 koyama-keiichiro／SUPER EIGHT 村上信五 murakami-shingo・大倉忠義 okura-tadayoshi（5人全員）／元 嵐 相葉雅紀 aiba-masaki・櫻井翔 sakurai-sho・松本潤 matsumoto-jun・大野智 ohno-satoshi（色は「嵐での」と過去の形。お店はほとんどが『嵐にしやがれ』のスタジオの店なので分けて書く）／Kis-My-Ft2 横尾渉 yokoo-wataru・玉森裕太 tamamori-yuta・宮田俊哉 miyata-toshiya・千賀健永 senga-kento・二階堂高嗣 nikaido-takashi（藤ヶ谷太輔と合わせて全員）／M!LK 佐野勇斗 sano-hayato・吉田仁人 yoshida-jinto・山中柔太朗 yamanaka-jutaro・塩﨑太智 shiozaki-daichi・曽野舜太 sono-shunta（全員。「紅白に出場します」「12月30日に放送される予定」は放送後に過去形へ）／超特急 ユーキ・シューヤ・タカシ・リョウガ chotokkyu-<名前>／MAZZEL KAIRYU mazzel-kairyu・EIKI mazzel-eiki／AKB48 小栗有以 oguri-yui・ももクロ 百田夏菜子 momota-kanako（4人全員）・JO1 豆原一成 mamehara-issei・INI 松田迅 matsuda-jin・BLACKPINK ジス blackpink-jisoo（4人全員）。グループの紹介ページは ALPHA DRIVE ONE（kpop-alphadriveone-profile。2027-01-27 日本デビュー）・Baby DONT Cry（kpop-babydontcry-profile。2027-01-20）で、どちらも live_only_groups.json。松田里奈（櫻坂46）は卒業済みで作らない。あわせて直したこと: 「訪れたお店○軒」の図と見出し画像は studio_only と閉店を数えない（3軒未満なら札を出さない。既存の26ページも作り直した）・スマホの .pf-card__color は名前の下（長い色の名前がグループ名に重なっていた）・album_extra.json の og（2つめのボタンの分類）
- 新規ページの第14弾（2026-12-27）: 次のツアーがあるのに紹介ページ・はじめてのライブがなかったグループ18ページ。紹介ページ9本（group_profile.py。すべて live_only_groups.json）: TXT kpop-txt・XG xg・ATEEZ kpop-ateez・NCT WISH kpop-nctwish・BOYNEXTDOOR kpop-boynextdoor（boynextdoor-official.jp は無断リンク禁止なのでリンクしない）・ZEROBASEONE kpop-zb1（5人）・BIGBANG kpop-bigbang（3人）・BABYMONSTER kpop-babymonster（RAMI は休止中）・iLiFE! ilife（2027-01-11 メジャーデビュー。過ぎたら過去形に）。はじめてのライブ8本: BTS・NCT WISH・STARGLOW・BUDDiiS・IMP.・乃木坂46・CUTIE STREET・CANDY TUNE。参戦ガイド: ATEEZ 東京ドーム（2027-05-12・13 の追加公演。時刻・チケットは未発表）。直したもの: きゅるりんってしてみては3人（2026-12-27 島村嬉唄の脱退を発表・モデルプレス）。IMP. は楽天ブックスに作品がないので first_live_data の album に no_box: true（CDの箱を出さない）。first_live_thumb.py は円の中の長い名前を自動で小さくする。`group_profile.py --all` を時々実行すると、店が増えたグループの紹介ページの軒数が新しくなる（中身が変わらず last_modified_at だけ変わったファイルは git checkout で戻し、_data/lastmod.json と scripts/lastmod_state.json も戻してから sitemap_lastmod.py を実行）
- 新規ページの第15弾（2026-12-29）: 参戦ガイドがあるのに「はじめてのライブ」・ツアーまとめがなかったグループ23ページ。はじめてのライブ10本: ACEes・ATEEZ・ZEROBASEONE・BOYNEXTDOOR・BABYMONSTER・TAEYEON・iLiFE!・SWEET STEADY・龍宮城・PSYCHIC FEVER。ツアー・日程まとめ8本: nogizaka46-live-2027（15周年ライブ＋夏ツアー。「乃木坂 ライブ 日程 2027」で探されていたため）・kingprince-live-tour-2027（FUSION）・acees-arena-tour-2027・imp-live-tour-2027-period・buddiis-hall-tour-2027・kpop-bts-japan-2027・kpop-straykids-japan-2027・ilife-japanlife-2027。iLiFE! 全国ツアーの参戦ガイド5本（仙台・IGアリーナ・Zepp Sapporo・HBGホール・Zepp Fukuoka。日程の出典は BARKS だけで、時刻・チケットは未発表。8月の発表の神戸公演は日程表にない）。TWiiNE は決まり・ペンライト・曲・公式YouTubeが見つからず見送り。tour_hub.py に足したもの: n_shows（時刻が未発表で昼夜2回公演を数えられないとき）・setlists_prev（載せているセトリが全部前回の公演のもの）・長い説明文は「会場 初日〜」の短い形・報道で確かめたツアーは「発表」（「公式発表」と書かない）。ATEEZ・ZB1・BOYNEXTDOOR の決まりは前回の公演の案内をそう書いて載せている。iLiFE! のメジャーデビュー（1/11）後は「出る予定」を過去形に。PSYCHIC FEVER のフラッグライトは2027-01-02 発売予定
- 日付が来たら書き換える文（2026-12-29〜。`scripts/timed_text.py`・データ scripts/timed_text.json）: 「出場します」「発売予定」のように日が過ぎると古くなる文を、期日・確かめること・差し替えの組で持つ。確かめてから `python scripts/timed_text.py --apply <id>`（結果で文が変わるものは `<id>=<選択肢>`）。生成元の JSON とページを同時に書き換える。`--check` で差し替え前の文が残っているか確かめる。週1回の更新の Summary（live_freshness.py）に、近い期日の分と「冒頭の次の公演が終わったままのページ」が出る。新しく「〜します」と書いたときは、過ぎても正しい書き方（「2027年1月13日発売です」）にするか、ここに足す。年末年始の分: recotai・milk-tv・winter-fes（12/31〜）、kouhaku・countdown・nye-tv・morningmusume27（1/1〜。モー娘。は JSON を書き換えてから then のコマンドで作り直す）、jump-tokyo・new-year-tv（1/2〜3）、babymonster-ticket・babydontcry-debut・alphadriveone-debut（1月）
- 新規ページの第5弾（2026-12-22）: グループの紹介ページ24本（group_profile.py）。新しいグループ10組（live_only_groups.json）: きゅるりんってしてみて kyururin・原因は自分にある。genjibu・高嶺のなでしこ takanenonadeshiko・ONE N' ONLY onenonly（one-n-only.jp は403）・MORE STAR morestar・BEYOOOOONDS beyooooonds・つばきファクトリー tsubaki（メンバーカラーはハロー！プロジェクト公式）・STU48 stu48・いぎなり東北産 iginari（madeintohoku.com は403）・IS:SUE issue。お店のあるグループ14組: AKB48（ペンライトカラーは公式のメンバーページ）・NMB48・≠ME（2026-12-09 に3人加入で14人）・≒JOY・SEVENTEEN・TWICE・LE SSERAFIM・&TEAM・NiziU（RIO は2026-07から休止）・Kis-My-Ft2・ももクロ・IMP.・MAZZEL・ME:I（2026年から7人）。超ときめき♡宣伝部は2027年春に活動を終えるので作らない（skip）。lp.p.pia.jp は robots.txt で読めない（「lp.p.pia.jp/article/ は可」は誤り）。hochi.news も ClaudeBot を断っている
- 新規ページの第6弾（2026-12-22）: お店があるのに紹介ページがなかったグループ17本（group_profile.py）: NEWS・DOMOTO（kinkikids。2025-07-22 に KinKi Kids から改名。domoto-el.com は robots.txt で ClaudeBot を断っている）・SUPER EIGHT（kanjani。2024-02-04 に関ジャニ∞から改名）・HKT48（日付つきの全員の一覧が報道になくメンバー表なし）・SKE48・僕が見たかった青空・Da-iCE・BTS・ENHYPEN・BLACKPINK・RIIZE・IVE（ive-official.jp は403）・aespa・モーニング娘。'26（2027-01-01 から '27。題名を直す）・アンジュルム・Juice=Juice・私立恵比寿中学。作らない（skip）: 嵐（2026-05-31 に活動終了）・HiHi Jets・美 少年・7 MEN 侍（2025-02-16 の再編で解体）・Lil かんさい（2025-04-01 解散）・NewJeans（メンバーが日付つきの報道で確かめられない）
- デビュー前後の新人の紹介ページ（2026-12-21）: STARGLOW（/guide/starglow-profile/。group: starglow で次のツアーが出る）・KO1KEYZ（/guide/ko1keyz-profile/。読み・誕生日・出身は ko1keyz.com/feature/<名前>、本名・順位は Billboard JAPAN と THE FIRST TIMES。メンバーカラーは全員を報道で確かめられず載せない）・Howzit（/guide/howzit-profile/。読み・生年月日はザテレビジョンの人物ページ）。ko1keyz.jp（別サイト）は ClaudeBot を断っている。次は ALPHA DRIVE ONE・Baby DONT Cry（2027年1月の日本デビュー前）
- ライブ・ツアーまとめ（2026-12-04〜。guide_category: lives）: 次のツアーが未発表のグループのために、年を入れないURL（例 /guide/key-to-lit-live/）で先に置くページ。`python scripts/group_live_article.py <slug>`（データ scripts/group_live_data/<slug>.json）。これまでのツアー（会場・日程は大手報道で確かめた分だけ。ないものは「—」）・報道のセトリ（閉じた details）・ライブで歌われたオリジナル曲・公式YouTubeのライブ映像・回った会場のガイドとホテルのページ・次の公演（live-list。参戦ガイドができたら自動で出る）。未発表の公演を推測で書かない。グループページ（group.html）は、終わっていないツアーまとめがないときにこのページへの入口を出す。見出し画像は first_live_thumb.py（グループの画像がなければ logo_text）。2026-12-04 KEY TO LIT・ACEes・B&ZAI。会場名・日程は各会場の公式サイトのイベント情報でも確かめる（チケットサイトの会場名は使わない。KEY TO LIT の新潟「朱鷺メッセ」は会場の予定表に無かった）。章: 数字で見る・ツアーの道のり（fl-flow）・どんなライブ？（highlights）・ライブの楽しみ方（enjoy: 色見本・コール）・セトリ・オリジナル曲・ライブ映像
- メンバー紹介の新しい型（2026-10 寺西拓人で試作）: 本人の言葉（公式インタビュー・会見の短い引用＋出典リンク。`.pf-quote`）・ひと目でわかるカード（`.pf-card`）・数字で見る（`.pf-nums`）・歩みの年表図・出演作（`.pf-works`）・はじめて見るなら（公式チャンネルの動画。`.pf-videos`）・推しと「食」（食の発言＋訪れたお店のジャンル図＋inline-shop-grid＋地図へのボタン `.pf-cta` → /shops/?g=<group>&m=<group>:<名前>）。本文を `<div class="pf" style="--pc:<メンバーカラー>">` で囲む。図と見出し画像は `python scripts/profile_figures.py <slug>`（データ scripts/profile_data/<slug>.json）。ファンの声は作らない。編集部の意見は編集部の意見として書く
- お役立ちガイド（遠征準備・推し活の基本）の新しい型（2026-10 遠征準備3本・推し活の基本10本）: 本文を `.pf` で囲み、ひと目でわかるまとめ（.pf-card/.pf-nums）・図4〜5枚（記事ごとに手で描いたSVG、幅420・背景 #F7F3EC・12px未満の文字なし。assets/img/guide/<slug>/）・編集部のメモ（.pf-quote、事実にもとづく助言。架空の体験談は書かない）・会場ガイドやお店探しへの .pf-cta。値段は書かず公式へ。見出し画像は `python scripts/howto_thumbs.py <slug>`（データ scripts/howto_data/<slug>.json。アイコンのイラスト）。A8リンクは行き先と表示名が一致するものだけ（旧記事は表示名と行き先が食い違うものが多かった）
- 遠征と宿泊の動線（2026-10-19）: /ensei/（ensei.html。_data/venue_regions.json の地方ごとに28会場: 近くの聖地の数と3軒・会場ガイド・地図・じゃらん/楽天トラベル）。店舗ページは会場から2.5km以内の店に「🎤ライブ会場の近くのお店」（shop_cards の vv＝[会場キー, 名前, m]。会場ガイド＋会場周辺に泊まる）。会場ガイドの「泊まる」の章に {% include venue-stay.html %}（scripts/venue_stay_insert.py が入れる）。フッターと /guide/ から /ensei/ へ
- 「近くの店」（会場ガイド・店舗ページ）には、住所が番地まであり座標がほかの店と重なっていない店だけを出す（区役所あたりの座標になっている店を除くため）。場所が怪しい店は shops.json で `location_unverified: true` を付けると除外される

## グループ・一覧ページの数字とFAQ（2026-12-11〜。SEO・AI検索向け）
- freelance-job.com（件数・平均単価・時点を題名と説明に入れ、一覧の下にデータの解説とFAQを置く作り）を参考にした
- `python scripts/page_facts.py`（build_pages.sh で refresh_group_titles.py のあと）: 店のデータから _data/page_facts.json（"<group>" と "<group>|<genre>" → 時点・要点・FAQ）を作り、_group_pages・_list_pages の title・description を「…グルメ128軒【2026年12月】｜東京64軒ほか」「【2026年12月時点】…多いのは東京都…」に書き直す
- `_includes/page-facts.html`: 「数字で見る○○の聖地」とよくある質問（FAQPage の構造化データ）。group.html はお店の一覧のあと・冒頭の文に要点の1つめ、list.html は一覧のあと。h1・パンくず・リンクの文字は題名の【…】より前だけ
- 書くのは数えられる事実だけ（件数・都道府県と23区・ジャンル・出典の内訳（visit_kind が8割以上ある時だけ）・メンバー（テレビ番組は出演者）・いちばん新しい回（そのグループが主の店だけ））。言い回し: 人・グループ＝が行った、テレビ番組＝に出てきた、ドラマ＝に登場した（_data/group_class.json の t と source_type）
- グループ×エリアの一覧（2026-12-11〜）: `python scripts/area_pages.py`（build_pages.sh で page_facts.py のあと）が `_area_pages/` に作る。URL は /groups/<グループ>/<エリアのローマ字>/（例 /groups/snowman/shibuya/）。エリア＝国内の都道府県と東京23区で、店が3軒以上の組み合わせだけ（都道府県がグループの店の9割以上なら作らない）。題名「Snow Manの渋谷区の聖地巡礼・ロケ地グルメ9軒【2026年12月】」。数字とFAQは page_facts.json のキー "<group>@<エリア>"（駅・市区町村・ジャンル・メンバー・いちばん新しい回）。一度作ったページは消さない（0軒になったらグループページへの転送）。入口は _data/area_ix.json（グループページの「よく行くエリア」・一覧ページの「エリアで探す」）。レイアウト _layouts/area.html（ほかのエリア・同じエリアのほかの推し）。/shops/ に区の絞り込み ?city=渋谷区 を足した
- 店のページの「関連」に、主グループの区・都道府県のページ（_data/area_lk.json）へのリンク（2026-12-11）
- サイトマップ（2026-12-11〜）: sitemap.xml は目次（Search Console に登録済みのURLのまま）で、種類ごとに sitemaps/{pages,groups,areas,lists,articles,guides,shops}.xml（Liquid で作る。jekyll-sitemap は同じ名前のファイルがあると書かない）。更新日は `python scripts/sitemap_lastmod.py`（build_pages.sh で実行）が、元ファイルの中身のハッシュ（scripts/lastmod_state.json）が変わったものだけ今日の日付にして _data/lastmod.json に書く。記事・ガイドは last_modified_at か date。sitemap: false と転送ページは載せない（/favorites/ も外した）
- llms.txt（2026-12-11〜。AI検索向けのサイト案内。Liquid で店数・グループ・まとめ記事・会場ガイド・はじめてのライブを並べる。データの決まりも書く）
- ルートにあったほかのサイトのページの控え（s_enini_*.html など5本）は _config.yml の exclude で公開をやめた
- エリアの入口（2026-12-11〜）: /area/<エリア>/（例 /area/shibuya/。都道府県と東京23区で店が5軒以上の70ページ）。area_pages.py の build_hubs が _area_pages/area-<エリア>.md（layout: area_hub）を作る。推し・番組のチップ（グループ×エリアのページがあればそこへ、なければ /shops/ の絞り込み）・東京は23区・新しい店24軒・地図・数字とFAQ（page_facts.json のキー "@<エリア>"）。一覧 /area/（area/index.html。フッター・llms.txt から）。_data/area_hubs.json（エリア → URL）でグループ×エリアのページと店のページの「関連」からつなぐ
- 店のページの動画の構造化データ（2026-12-11〜）: VideoObject（題名・公開日・長さ・チャンネル名は `python scripts/fetch_video_meta.py` が YouTube Data API から取った _data/yt_meta.json。build_pages.sh で新しい動画だけ読む。キーがなければ飛ばす）。取れた動画だけ出す。説明は「「店名」（場所）が出てくる動画。」だけ
- 題名に場所の名前（2026-12-15。Search Console で県のページが「せっかくグルメ 金沢」「せっかくグルメ 軽井沢」「メシドラ 川越」「snowman 横浜」のように市町村の名前で探されていたため）: area_pages.py の title_places が、都道府県のページは店の多い市区町村（東京は区。「北佐久郡軽井沢町」→軽井沢・「横浜市中区」→横浜）、東京の区のページは店の多い駅を、2軒以上のものから2つまで（なければ1つ）題名の（）に入れる（「Snow Manの神奈川（三浦・川崎）の…」）。県のページの説明も「○○・○○など」。あわせて shops.json の市区町村の誤り（「山市」→郡山市・「四日市」→四日市市など）と、ありえない最寄り駅（本堂駅・寺務所駅）を直した
- ホテルのページの地図（2026-12-17〜）: fetch_venue_hotels.py が宿の座標（all の la・lo）も保存し、venue_hotels_page.py が assets/img/guide/<会場>/hotels-map.svg（会場中心の距離の円・会場データの駅・近い15軒の番号。宿の一覧の番号と同じ）を作って「最寄り駅で選ぶ」の前に置く。題名は会場名から始め、旧名は最後（｜旧 …）と説明文の頭・FAQ。FAQ に「歩いて行けるホテル」（1km以内）。Search Console で「クロコくんホール 近くのホテル」が約10位だったため
- キテレツの紹介ページ（2026-12-17）: デビューシングルのオリコン週間1位・初週106.9万枚（THE FIRST TIMES）・「ジャニーズですか？」のFAQ（デイリースポーツ）・MusicGroup の構造化データ（ページ本文の最後に inline）・顔の動画サムネイルの alt。「キテレツ メンバー」が8.6位・クリック率0.52%だったため。2026-12-18 にエーシーズ（題名を「エーシーズ（ACEes）…｜正しくは「エイシーズ」…」に）・バンザイ（題名の後ろを「デビュー前に約31年ぶりの日本武道館」に・「デビューはいつ？」のFAQ）も同じ型で直した。2026-12-18 少年忍者（題名「少年忍者のメンバー16人の名前・読み方と現在｜…・何人・結成日」・答えの箱に16人の読みと元メンバーの現在・表の「現在（2026年12月時点）」を名前の右に（.pf-now で折り返す）・入所順・「解散したの？」「ジャニーズ？」のFAQ・MusicGroup に dissolutionDate。元メンバーの現在は ORICON NEWS・モデルプレス・ぴあ・ザテレビジョンの本文で確かめた分だけ。山井飛翔・長瀬結星・豊田陸人は見つからず「―」。豊田陸人は同名の別人（劇団の主宰）がいるので注意）
- 会場ガイドの駐車場（2026-12-18。「日本ガイシホール 駐車場」66位・「代々木第一体育館 駐車場」34位など、事実は本文にあるのに見出しとFAQに無かったため）: 47本の会場ガイドで、駐車場の段落の見出しに「（駐車場）」と id="parking"（車の見出しが無ければ <h3 id="parking">駐車場</h3>）、FAQ に「<会場>に駐車場はありますか？」（本文の公式の案内の文だけ）。日本ガイシホール・代々木第一体育館は題名に「駐車場」、新潟県民会館は「専用駐車場なし」。期間が終わった休止・工事の文は過去形に直すか消す
- エリアのページの題名に呼び名（2026-12-18）: area_pages.py の NICK（キテレツ・イコラブ・ストーンズ・キスマイ・キンプリ・トラジャ・ニアジョイ・ノイミー・エイシーズ・バンザイ）は題名と説明の頭を「キテレツ（KEY TO LIT）の渋谷区（原宿）の…」に。呼び名で探されるグループを足すときは NICK に
- 同じ店のページ（2026-12-18 公開）: 同じ店名・住所で別のページがある店（約150店・330ページ）は、ほとんどが別の推し・番組・回の記録なので消さない。build_site_data.py が _data/same_place.json（店ID → [[ほかの回の店ID, 「グループ名・年.月」]]）を作り、店のページに「この店に来たほかの推し・番組」（#place。計測の place は place）。同じ放送の重複（ヒルナンデス！の関ジャニ∞側2件）は1つにまとめ、groups に kanjani を足して古いURLは転送。店のページの題名は generate_shop_pages.py が _data/groups.json の表示名で作る（古い対応表のままで約8,800ページが店名だけだった）。テレビ番組（group_class の t: tv）は「『番組』に出てきた「店」（市区町村）」
- 次の候補: Search Console でエリアのページの表示・順位を見て、題名の言葉（「渋谷 ロケ地」「渋谷区 聖地巡礼」など）を合わせる

- 紹介ページへの内部リンクとPR表記（2026-12-24）: グループ・一覧・お店のページから紹介ページへのリンクが0本だったため、build_site_data.py が _data/profile_ix.json（g＝グループ→紹介ページとメンバー・p＝「主グループ|名前」→メンバーのページ・x＝お店の記録がないグループの紹介ページ）を作り、`_includes/know-group.html group=…`（「○○を知る」）を group / area / list / post / guide のレイアウトに、店のページのメンバー名をリンクにした。カナ・英字だけの名前（V・K など）は店のグループと本人のグループが同じときだけ。紹介ページを足したら build_site_data.py を実行。公演の日の空室ボタン（stay-dates）の箱だけがあるページで上部のPR表記が抜けていた（102ページ）ので、guide / post / shop / group は箱を先に capture し、中に class="sdates があれば必ず上部にPR表記を出す（広告の箱を足すときも同じ形で）

- 紹介ページのCDの箱を広げた（2026-12-24）: 広告が1つもない紹介ページ103本のうち、楽天ブックスで本人たちの作品が出るグループを scripts/album_extra.json に足した（g＝CD/DVDに絞る・o＝改名前の名前のボタン・front matter の album_key＝グループと違う名前で探すページ）。新しいグループの紹介ページを作ったら、ここに足せるか確かめる。グループが同じメンバー別記事・参戦ガイド・ツアーまとめにも出る

- timelesz のグループ紹介ページ（2026-12-24。/guide/timelesz-profile/）: メンバー7人の個人ページをまとめる。次のツアーが発表されたら scripts/group_profile_data/timelesz-profile.json の live_html・faq と、/guide/timelesz-arena-tour-guide/ を直す。カウントダウンコンサートの出演見送り・紅白の出場歌手に名前がないことはページに書いていない

- ゴチの店（2026-12-25）: 番組公式の https://www.ntv.co.jp/gurunai/articles.js に全回の【店名】【住所】と結果（出演者）がある。最終戦（2026-12-24・カフェ カリフォルニア）まで足した。前の取り込みでは、同じ店がほかのグループにあった回（日比谷パレス・揚州飯店など）と10月以降が抜けていた。グループは gochi と news（増田貴久は2020-02〜2026-12-24 のレギュラー。次の「ゴチ28」からは news を付けない）＋ゲストのアイドルのグループ。NEWS のまとめの行は `python scripts/program_matome_rows.py news-gourmet-matome news --prefix 'ぐるぐるナインティナイン '`。THE APOLLO 銀座は2026-10-31 で営業終了（公式）
- ゴチの自動更新（2026-12-25〜。`scripts/weekly/gurunai.py`・sources.json の gurunai）: 週1回の更新で放送後の記事（【店名】【住所】＋結果の順位＝出演者）を読み、gochi と、出演した STARTO のメンバーのグループに足す（増田貴久が出ない回に news は付かない）。Summary の「手で確認」に出るもの: 登録済みの店が別の回でまた出た・会場情報の記事がない回（最終戦は当日の記事に店名だけ、詳しい記事は年明けの年がある）・1つの記事に店が2軒。STARTO 以外のアイドルのゲストのグループは付かないので手で足す。NEWS のまとめ記事の軒数・行は自動では変わらない（増えたら上の program_matome_rows.py）。過去の回との照合は `python scripts/weekly/gurunai.py --check <articles.js の控え>`。ホットペッパーは 店名＋町名＋番地 が合う1軒だけ
- 週1回の更新で読めなかった情報源（2026-12-25）: GitHub の secrets `HOTPEPPER_API_KEY`・`YOUTUBE_API_KEY` が空のまま、2026-10-18 からヒルナンデス！・メシドラ・YouTube の新しい店が0軒なのに Summary では「OK」になっていた。sources.json の `needs_env` にキーの名前を書いた情報源は、キーがなければ読まずに「失敗」と出し、state も進めない。読めなかった情報源があると weekly-update.yml の check だけが赤くなる（店の追加・公開は止まらない）
- 抜けた店の拾い直し（2026-12-25）: 10〜12月のヒルナンデス！（STARTO・=LOVE・MAZZEL・超特急・NiziU の出たコーナー）とメシドラの店を約90軒足した。ホットペッパーにない店が多く、住所は店・商業施設・観光協会・市町村の公式ページで確かめた。住所の根拠が見つからない店（神谷食堂・二代目 いもフライ岡本・POLKA・地中海の風・クレイン・とろもつ大正屋・再音・Woody Cafe・錦龍・居酒屋らぷん・山路・STANDUCT など）は載せていない。ヒルナンデス！の自動更新が見るのは STARTO だけなので、ほかのグループ（超特急・MAZZEL・=LOVE・NiziU など）の回は手で足す。メシドラのまとめ記事の軒数・行は `python scripts/program_matome_rows.py meshidora-gourmet-matome meshidora --prefix 'メシドラ '`（本文の数字は手で）
- まとめ記事へ増えた店を足す（2026-12-25）: Hey! Say! JUMP 134・SUPER EIGHT 58・なにわ男子 140・SixTONES 110・ACEes 27・超特急 23軒（グループのページの軒数は閉店を含むので少し多い）。ACEes のように group_matome.py で作った記事は実行し直すだけ（公開日・はじめての3軒・表紙は前の記事から引き継ぐ。メンバーは紹介ページのデータとヒルナンデス！の期間表の名前だけを数え、共演者を入れない）。ほかは手で書いた記事なので、行・shop_ids・出典の軒数（.cnav）・要点・FAQ・エリア・年表の図を手で直し、post_figures.py --only-genre と ward_tilemap.py を実行する。ほかのグループの回の行は、判子の年月を enrich_rows.py が行の日付に合わせる（wr-open.html の ym）。道順（<!-- stops:1 -->）が空のままの記事が6本あったので course_stops.py で直した（空でないか確かめる）
- kstyle.com・mantan-web.jp・article.auone.jp は robots.txt で ClaudeBot を断っているので読まない（2026-12-25 確認）
- 元WEST. の7人と TWiiNE（2026-12-24〜）: WEST. は2026-09-30 で活動終了、7人とも事務所に残った。個人の紹介ページ（/guide/shigeoka-daiki/・kiriyama-akito・nakama-junta・kamiyama-tomohiro・fujii-ryusei・hamada-takahiro・kotaki-nozomu。group は west、色は「WEST. でのメンバーカラー」と過去の形）。藤井流星と小瀧望は 2026-12-24 に新ユニット TWiiNE（ツイン）を結成＝group twiine（live_only_groups.json）。紹介ページ /guide/twiine-profile/（group_profile.py に videos_text・food_shops を足した: 公式チャンネルやグループの店がまだないとき用）と、横浜アリーナ「ViViD」（2027-03-30・31）の参戦ガイド。開場・開演の時刻、チケット、公式YouTubeが出たら twiine-profile.json と scripts/live_data/twiine-yokohama-arena-2027-03.json を直す

## 特集記事（/articles/）の新しい型（2026-10 全42本）
- お手本 `_posts/2026-04-01-yonino-gourmet-matome-2025-2026.md`。本文はHTMLで `.pf` に包み、ひと目でわかるカード・数字で見る・年表図／ジャンルと場所の図（`python scripts/post_figures.py <slug> --color '<色>' --title '<…の年表>'`。assets/img/posts/<slug>/）・テーマ別の .pf-works（回・動画タイトル・注文したもの）＋inline-shop-grid・公式動画・エリアで巡る・地図への .pf-cta
- 事実の土台は店舗データと公式（YouTube oEmbed・TMDB・番組公式）。data/shops.json の description の評判（行列・名店・ミシュランなど）は書き写さない
- 動画タイトルが空の店は `python scripts/fill_video_titles.py --write`（YouTube oEmbed。source_video_title と source_video_channel）
- 食べログボタンは、`tabelog_verified: true` を付けた店だけ店のページへ。ほかは「店名＋市区町村」の食べログ検索（集めた tabelog_url に別の店が多かったため）。ホットペッパーは `scripts/add_hotpepper_urls.py`（名前が完全一致なら1.5km以内、部分一致なら300m以内だけ採用。迷うものは scripts/hotpepper_match_review.json）

## デザイン（2026-10 リニューアル「1a 巡礼帳」）
- 画面を変えるときの進め方（2026-12-16 決定）: 先に手元で作り、本番の今の画面と直した画面を同じ場所で撮って左右に並べた比較ページ（Artifact）を見せる。運営者が見て決めてから公開する。比較には「変えないこと」と「公開したら見る数字」も書く。点検メモ（2026-12-16）: お店のページ（直帰率56%）と /shops/（67%）が弱い。直す順番 1 お店のページに同じ推しのほかのお店 → 2 看板の絵を番組カードに → 3 /shops/ とトップの新着を推し中心に → 4 グループのページの下を短く
- 店のページの「○○がほかに行ったお店」（2026-12-16〜）: build_site_data.py が _data/same_group.json（店ID → [[店ID, この店と同じメンバー], …] 最大6件。主グループの閉店していない店から、同じメンバーが多い → 写真がある → 同じ市区町村 → 近い → 新しい回 の順）を作り、shop.html が動画・注文したメニューのすぐ下にカード（card.html の label に ジャンル・同じメンバー）で出す。スマホの下の固定ボタンは、予約できない店では「ほかのお店」（#same）。食べログのボタンは白（強調しない）。計測の shop_open の place は same
- 「おすすめ順」（2026-12-16〜。/shops/ の初めの並び・トップの新着）: build_site_data.py が順位を決めて explore.json の21番目（pk）に入れ、site_stats.latest（先頭20軒）・latest_video と同じ順にする。種類の順 アイドル・K-POP → YouTuber・芸人 → テレビ番組、それぞれ新しい回から。先頭100軒は20軒ごとに1グループ2軒まで・20軒の中は動画か店の写真がある店を先に・studio_only は入れない。「新着順」（?sort=new）は残す
- 写真のある店を先に（2026-12-17〜。写真も動画もなくイラストになる店が約5,800軒・56%）: /shops/ のおすすめ順は101軒目から 種類の順 → 写真あり → 新しい順。グループ・ジャンル・グループ×エリアの一覧の初めの並びは「おすすめ順（写真のある店を先に）」＝app.js の sortRows の pick（その中は新しい順）。新着順・名前順はそのまま選べる。店は消さない
- グループのページの下（2026-12-16〜）: 「ほかの推しを見る」は同じなかま（group_meta の type と org が同じ）を店の多い順に12組＋/groups/ へのリンク（番組は「ほかの番組を見る」）。「特集・まとめ」は記事だけ4本（matome → member → tourhub → ほか → live の順）。ジャンル別の一覧は上の「よく行くジャンル」から
- CSS は `assets/css/app.css` の1ファイル（色・文字・余白はファイル先頭の変数）。JS は `assets/js/app.js`（全ページ共通: 保存・動画・地図・共有・目次・店舗の行の組み立て）と `assets/js/explore.js`（/shops/ の絞り込み・地図）だけ。どちらも素のJS
- 店舗カードの部品: `_includes/card.html`（グリッド）・`row.html`（行）・`mini.html`（小）・`thumb.html`。中身は `_data/shop_cards.json` から引く。JSで作る行は app.js の shopUI.row（row.html と同じ形に保つ）
- include の中で使う変数は `_c` `_gi` のように _ を付ける（Jekyll の include は変数を呼び出し元と共有するため、付けないとページ側の値を上書きする）
- 長い記事の「いまの章」バー（2026-12-21〜）: 章（h2）が5つ以上でスマホの画面12枚以上の記事・ガイドは、最初の章から本文の終わりまで、ヘッダーの下に いまの章の番号と名前＋「目次」（押すと章の一覧・いまの章に色）を出す（app.js の .chbar。1200px以上は左の目次があるので出さない）。計測は chapter_bar（place: open / jump）。お店の行の日付は1行（「2024.1.29」。<br> で割らない）
- 写真のない店はジャンルの料理のイラスト（2026-12-16〜。`assets/img/genre/<ジャンル>[-2|-3].svg` を、グループ色の壁と卓の上に置き、左上に「イラスト」。枚数は `_data/genres.json` の art。どの絵かは build_site_data.py が店IDで決めて shop_cards の a・explore.json の20番目に入れる。thumb.html と app.js の thumb() が使う）。旧: 暖簾に店名
- 一覧は `.rows`（スマホは行）に `.rows--grid` を付けるとPC（1024px以上）で写真カードのグリッドになる（`.rows--4` で4列）。グループ・一覧ページの並び替え・メンバー絞り込み・もっと見るは `assets/js/listpage.js`
- PCの記事・ガイドは1200px以上で「目次｜本文｜サイド」の3列。/shops/ は body_class: page-wide で画面いっぱいに広げる
- レイアウトの front matter の body_class は default.html が layout.body_class として読む
- スマホの下部ナビは「ホーム・探す・特集（/articles/）・ガイド（/guide/）・保存」。ランキングはトップの「人気のお店ランキングを見る」とフッターのサイト内リンクから
- ヘッダーのメニューは1024px以上（それ未満は下部ナビ）。ヘッダーの検索欄は1180px以上（1024〜1179pxは虫めがねボタン）
- /shops/ のスマホの「一覧／地図」切り替えは画面下に浮かぶボタン（#fab）
- /shops/ のPC（1024px以上）は、一覧の店を押すと地図の上に詳細パネルを開く（explore.js。店舗ページを fetch して .shop を差し込む。URLは ?shop=<slug>、戻る・Escで閉じる）。スマホや ?shop= 付きURLをスマホで開いたときは店舗ページへ移る
- 店舗ページのルート案内・Googleマップは「店名＋住所」で検索（座標が地域の中心になっている店があるため）。住所がない店だけ座標
- 存在しないURLは 404.html（検索欄と主要ページへの導線）
- トップ（index.html）だけはリニューアル前のデザイン（写真コラージュ・マスキングテープ・ピンク）。CSSは `_includes/top.css`（旧 style.css からトップで使うルールだけを `.lp` の中に閉じ込めたもの）を head に埋め込む（front matter の inline_css）。「推し活ガイド」の黒いブロックだけ新デザインのまま残している。新着は site_stats.latest / latest_video からページ生成時に書き出す
- トップのコラージュ・カードのグループ写真は assets/images/groups/<id>_480.webp / _120.webp（元の800px JPEGから作成）
- 店舗ページの「この店に行くなら」はリンクがある行だけ出す。「予約する」はホットペッパー・一休など予約できるリンクがあるときだけ（食べログは「食べログで見る」）。PR表記は提携IDが入っているリンクがあるときに自動で出る
- 「泊まる」リンクは じゃらん（検索語は Shift_JIS。build_site_data.py でエンコード）と楽天トラベル。提携後に `_config.yml` の affiliate.valuecommerce.jalan_pid / affiliate.rakuten.id を入れると変換される
- URL は Jekyll が :name を変換したもの（`_` → `-`、`--` → `-`）。リンクは `_data/group_ix.json` の u や shop_cards の u を使い、自分で組み立てない

## 表示速度のルール（PageSpeed Insights スマホ90点以上を維持）
- Webフォントは読み込まない（端末標準フォント。見出しは明朝、本文はゴシック。app.css の --serif / --sans）
- AdSense は使わない（2026-10 に削除。地図・一覧に広告が重なり操作を妨げていたため）
- Leaflet は地図を表示するときに app.js が読み込む（店舗ページは「地図を表示」を押したとき・PCは画面に近づいたとき。/shops/ は地図表示またはPC）
- 一覧はページ生成時に最初の20件を書き出す。/shops/ の絞り込み用データ data/explore.json（約160KB圧縮後）は表示が落ち着いてから読む。shops-lite.json は画面では使っていない
- 特集記事の店数は shop_ids から出す（front matter に shop_count を書かない）。本文に「全○店」などグループ全体の店数を書かない（データが増えると食い違うため）。グループ全体の数が要るときは `{{ site.data.group_ix.<group>.n }}` を使う。グループの記事には、グループ全体の店数と記事の店数を並べた案内（post.html の .livecount）が自動で出る
- 特集記事に値段・営業時間・電話番号を書かない（変わりやすく出典が残らないため）
- 複数グループを扱う記事（ジャンル横断のまとめ）には group を付けない
- 記事内の店舗カードは `{% include inline-shop-card.html shop_id="..." %}` / `{% include inline-shop-grid.html ids="a,b" %}` でページ生成時に描画する
- Google アナリティクスはページ表示完了の1.5秒後に読み込む（head.html）
- ガイドの見出し画像は 600px 版（*_600.webp）を用意して srcset で出し分ける。新しいガイドを追加したら 600px 版も作る
- 描画前にレイアウト計算をさせない（offsetTop / offsetHeight などの読み取りは load 後に）

## 環境変数
```bash
export YOUTUBE_API_KEY="..."   # YouTube Data API v3
export GEMINI_API_KEY="..."    # Gemini API（未取得）
export TMDB_API_KEY="..."      # TMDB API（ドラマ・映画サムネイル取得）登録: https://www.themoviedb.org/settings/api
export HOTPEPPER_API_KEY="..." # ホットペッパーグルメ Webサービス 登録: https://webservice.recruit.co.jp/
export RAKUTEN_APP_ID="..."    # 楽天ウェブサービスのアプリID（楽天トラベルの宿検索。scripts/fetch_venue_hotels.py）登録: https://webservice.rakuten.co.jp/
export RAKUTEN_ACCESS_KEY="..." # 楽天ウェブサービスのアクセスキー（発行されていれば）
```

---

## 現在の状況（2026-10-07時点）
- 総店舗数: 2,328件（42グループ）。店舗ページ 2,360（うち孤立ページ32）・一覧ページ111・グループページ42
- 推し活ガイド50本（/guide/。2026-10-10 に旧型の会場ガイド18本を新しい型へ書き直し。2026-10-09 に新しい型の会場ガイド10本: 東京ドーム・京セラドーム大阪・バンテリンドーム ナゴヤ・みずほPayPayドーム福岡・日本武道館・Kアリーナ横浜・東京ガーデンシアター・ベルーナドーム・幕張メッセ・LaLa arena TOKYO-BAY）・特集記事42本（/articles/）
- 運営者情報 /about/・お問い合わせ /contact/・プライバシーポリシー /privacy/・広告表記 /disclosure/ あり
- 食べログ由来データ（点数・画像・価格帯・営業時間）は削除済み。画像なし店舗 465件（2026-10-09 に fetch_program_thumbnails.py で番組・ドラマのTMDB画像を976件補完。「なにわ男子のどっち派」「なにわ男子のなんでやねん」はめざましテレビ内のコーナー。残りはYouTube企画（match_youtube_videos.py の対象）・MV・SNS投稿などTMDBにない出典）。2026-10-09 に match_youtube_videos.py で43件に youtube_id（残りの確認待ち74件は scripts/youtube_match_review.json）、fetch_hotpepper_photos.py で94件に hotpepper_photo を付与し、画像なし店舗は 421件
- TMDB_API_KEY は v4 の読み取りトークン（eyJ...）。Authorization: Bearer で送る（fetch_program_thumbnails.py は両対応）。TMDBのクレジットは /about/ に記載
- アフィリエイト（2026-10-12〜）: バリューコマースのサイトID 3784026。LinkSwitch（_config.yml の affiliate.valuecommerce.linkswitch_pid）で、食べログ・じゃらん・ホットペッパー・一休へのリンクをクリック時に自動変換。提携済み: 一休.comレストラン・じゃらん（2026-10-12 に変換を確認）。食べログ（飲食店ネット予約プログラム）は2026-11-01にプログラム終了（リンクは通常リンク・rel="noopener" で残し、広告・PR表記の対象から外した。食べログを目立たせる作りもやめた）。ホットペッパーは2026-10-17に提携を断られた（リンクは通常リンク・rel="noopener" で残す。予約ボタンは利用者のため残す）。楽天アフィリエイト（楽天トラベルの「泊まる」）は affiliate.rakuten.id で変換。A8は未設定
- PR表記: 広告リンクのあるページはタイトルのすぐ下に「#アフィリエイト広告 本ページはプロモーションを含みます」（.pr-note--top。ホットペッパー・じゃらんの規約で、ページ上部に分かる大きさで出す）
- 記事の収益動線: 特集記事の front matter に `stay_area: "鎌倉"`（＋`stay_note`）を書くと本文の後に「○○周辺に泊まる」（じゃらん・楽天トラベル）が出る。まとめ記事は `stay_inline: true` を付け、本文の「半日で巡るなら」のあとに `{% include stay-inline.html %}` を置く（コースの出発地の近くの街。stay_note はコースと路線の事実だけ）（じゃらんの Shift_JIS は build_site_data.py が _data/stay_kw.json に作る）。ガイドの商品は `{% include buy-box.html title=… note=… kw="検索語,…" %}`（楽天市場の検索）や `links="表示名|URL;…"`。使った感想・おすすめ順位・値段は書かない。広告リンクを足したガイドは front matter に `pr: true`
- 食べログの報酬（ネット予約）は2026-11-01にバリューコマースのプログラムが終了。tabelog_verified は利用者のための確認として続ける（収益にはならない）

## データ追加の方針（2026-10-12 決定）
- 次にデータを集める順: SixTONESの抜けている回 → WEST.・乃木坂配信中 → 亀梨・しおりの続き → ジュニアCHANNEL。Search Console では「グループ名＋聖地巡礼／ロケ地＋東京／ご飯」で探されている
- timelesz は Sexy Zone 時代（2024年3月以前）の回は載せない。番組のスタジオで料理が出ただけの店は残し、記事では訪問と分けて書く
- 出典が確かめられない店・どの店舗か分からない店（差し入れ・インスタの写真だけ等）は載せない
- グループを広げる範囲（2026-10-12 決定）: アイドルを優先しつつ、芸人・タレントが出るグルメ番組（酒場放浪記・町中華で飲ろうぜ・オモウマい店・せっかくグルメ など。番組ごとに1グループ）も足す。食べ歩き系YouTuber（SUSURU TV. など）は後回し。目標はグループ数・店数とも今の2倍以上

## 数字の取り出し（2026-12-04〜。.github/workflows/analytics-report.yml）
- 毎週月曜 日本時間6:23（手動は Actions → Analytics report → Run workflow）に `scripts/analytics/report.mjs` が GA4（Data API）と Search Console（Search Analytics API）から直近28日と前の28日の数字を取り出し、成果物（artifact「analytics」・90日）に JSON と summary.md を残す。bonsai-catalog と同じ仕組み（外部ライブラリなし・サービスアカウントの JWT）
- 必要: Secrets の `GOOGLE_SA_KEY`（読み取り専用のサービスアカウントの鍵の JSON。GA4 のプロパティに「閲覧者」、Search Console に「制限付き」ユーザーとして招待）。Variables の GA4_PROPERTY_ID・GSC_SITE は任意（空なら探す）
- 公開リポジトリなので、実行ページの Summary とログには数字を出さない（取れたかどうかとファイル名だけ）。成果物は GitHub にログインした人なら見られる点に注意
- 取り出すもの: GA4＝合計・日別・ページ・流入元・ランディングページ・イベント・端末・affiliate_click のページ別／リンク先ドメイン別（楽天・じゃらん・一休＝収益あり、食べログ・ホットペッパー＝なし）／ドメイン×ページ・ホテルのページへの流入・カスタム定義 link_place・aff_service（登録されていれば）。Search Console＝検索語・ページ・検索語×ページ・日別・端末と、summary に「ホテル・宿」を含む検索語・伸びしろ・8〜20位
- 使われ方（2026-12-16〜。UI/UX の改善の前後を比べるため）: ga4-landing-quality.json（入口のページごとのエンゲージメント率・直帰率・平均セッション・1回のページ数）・ga4-scroll-pages.json（90%まで読んだ scroll）・ga4-ui-events.json（一覧の操作 list_more・list_sort・list_member・list_filter・list_search と、店のページを開いた shop_open。assets/js/app.js の window.track。place に「どの部品から／何で絞ったか」）・ga4-page-types.json（ページの種類ごとにまとめたもの。summary.md にも表）。日別×ページの種類（ga4-page-types-daily.json：直近35日の入口のセッション・直帰率など／ga4-ui-events-daily.json：一覧の操作と shop_open の日別。2026-12-18〜）で、直しの前後を日付で分けて比べる。place の内訳はGA4 のカスタム定義「place」（イベント。2026-12-18 に登録済み。それ以降の分だけ）が ga4-ui-place.json に出る
- ホテルのページ（2026-12-20〜）: ga4-hotels-landing.json（入口×参照元。GA4 の landingPage・pagePath は最後の / がないことがあるので正規表現 /guide/[^/]+/hotels/? で当てる。それまでは0件だった）・ga4-hotels-pages.json（ページごとの表示）と、summary.md の「ホテルのページ」（表示・入口の参照元・楽天へのクリック）と「ホテルのページの検索」（表示で重みをつけた平均順位。目標8位以内）
- Claude が読むとき: `gh api repos/aratakobayashi/oshi-gourmet-map/actions/artifacts` で最新の analytics を探し、archive_download_url を取って scratchpad に展開して読む

## 週1回の自動更新（2026-10-13〜。.github/workflows/weekly-update.yml）
- 毎週月曜 日本時間5:50ごろ（手動は Actions → Weekly update → Run workflow。dry_run にチェックで書き込みなし）。`scripts/weekly/run.py` が情報源ごとに新しい回の店を候補にし、`scripts/merge_candidates.py`（国土地理院で番地まで一致・同じグループの重複なし・画像あり）を通った店だけ data/shops.json に足す → `build_pages.sh --no-commit` → `check_articles.py --strict`（エラーなら commit しない）→ main に commit・push → 同じワークフローでサイトを作って公開（GITHUB_TOKEN の push では deploy-site.yml が動かないため）。足した店が0件なら commit しない
- YouTube の channels に 裏なんばちゃん【NMB48公式】（name_address。概要欄の「店名：」「場所：〒…」「出演：」。2026-10-20）。場所が地図リンクだけの回は見送り（Summary に「住所が地図のリンクだけ」）
- 情報源は `scripts/weekly/sources.json`（1情報源＝`scripts/weekly/<adapter>.py`。`collect(cfg, state, log)` が `{"new":[候補], "skipped":[(理由, 名前)], "state":{...}}` を返す）。今あるもの: 町中華で飲ろうぜ（公式XML）・吉田類の酒場放浪記（店ページ番号の続き。未放送ページで止まる）・ぶらり途中下車の旅（articles.js）・食彩の王国（api/shop.json。ジャンルは公式の見出し優先）・オモウマい店（feed/onair-1.json。紹介メニューは ordered_items にしない）・YouTube（乃木坂配信中の「撮影協力」をホットペッパーAPIで1軒に決める）。どこまで読んだかは `scripts/weekly/state.json`（`--init-state` で今の shops.json の最新回から作り直せる）。lookback_days 分は読み直す（足し済みは merge_candidates が重複として外す）
- このサイトの robots.txt（2026-10-19）: 検索エンジンと AI 検索（OAI-SearchBot・ChatGPT-User・Claude-SearchBot・Claude-User・PerplexityBot など）は許可、AI の学習用クローラー（GPTBot・ClaudeBot・anthropic-ai・Google-Extended・Applebot-Extended・CCBot など）は断る
- robots.txt で ClaudeBot・anthropic-ai を拒否しているサイト（8888-info.hatenablog.com・aumo.jp / gourmet.aumo.jp など）は、まとめて読む調査に使わない（2026-10-19 に、ここから取った食べログの確認・注文を取り消した）。読む前にそのサイトの robots.txt で AI のクローラーの扱いも確かめる
- 情報源を足すとき: 店名と住所が決まった形で載る公式ページだけ。robots.txt を守り1.2秒以上あける（common.fetch）。食べログ・テレビ東京系・名古屋テレビにはアクセスしない。飲食店でないもの（物販・施設・工房）は外す。YouTube の食べ歩きチャンネルは sources.json の youtube の channels に足す（format: name_address＝説明文に「店名：」「住所：」がある／credit_hotpepper。group は先に add_group.py で作る）。手元で `python scripts/weekly/run.py --dry-run [--only <id>]` で確かめる
- secrets（Settings → Secrets and variables → Actions）: `YOUTUBE_API_KEY`・`HOTPEPPER_API_KEY`（TMDB_API_KEY は今は使わない）。キーはログに出さない（common.redact）
- Summary の見方: 表の「候補」＝新しい回で拾った店、「足した」＝shops.json に入った店、「見送り（確認で）」＝merge_candidates が外した店（住所が国土地理院と食い違う・番地まで確かめられない など。理由別の件数と一覧）、「見送り（読んだ段階）」＝飲食店でない・閉店・ホットペッパーで1軒に決まらない など。「登録済みで外した」は前回までに足した店（正常）。状態が「失敗」の情報源はサイトの形が変わった可能性があるので、アダプタを直す

## 載せる店の決まり（2026-10-13 決定）
- 有名人（グループ・番組の出演者）と結びつかない店は載せない。情報番組の特集・リポーターだけの紹介・ナレーションだけの番組（食彩の王国・せやねん！・news every.・よんチャンTV・オモウマい店・あさパラS）は外した（URLは転送ページ）。スイッチ！・シューイチ・news おかえり は出演者の記録がある店だけ
- 食べ歩き系YouTuberは登録者1万人以上
- グループの店は1軒ずつ確かめる（5グループ済み: SixTONES・King & Prince・WEST.・Snow Man・なにわ男子）。外すもの: 差し入れ・ケータリング・取り寄せだけ／他人の話／メンバーが出ていない場面のロケ地／推測だけ／飲食店でない／重複。members は実際に行った・出たメンバーだけ
- 店の種類 `visit_kind`: youtube / own_tv（冠番組）/ guest_tv（出演番組）/ drama（出演ドラマのロケ地）/ magazine / other。`program` に番組・作品名、`with` に一緒にいた人。スタジオに料理が出ただけの店は `studio_only: true`（残すが「行った」とは書かない）。確かめきれない点は `qa_note`。ドラマのロケ地・スタジオの店はページの題名が変わる（generate_shop_pages.py）

## グループのまとめ記事の型（2026-10-13〜）
- 「<グループ>の聖地巡礼・ロケ地まとめ｜<主な出典>で行った東京のご飯ほか<N>軒」。そのグループの店（閉店を除く）を全部 shop_ids に入れる
- 章は 公式YouTube → 冠番組 → 出演した番組 → ドラマのロケ地 → スタジオに料理が出た店 の順。そのあと 年表・ジャンルと場所の図 → はじめて見るなら → エリアで巡る（東京の聖地マップ）→ 地図へ
- お店は「お店の行」（`<ul class="wrs"><li class="wr">{% include wr-open.html id="…" %}<span class="wr__k">年.月</span><b class="wr__name">店名</b><span class="wr__t">回／メンバー／食べた物（場所）</span>{% include wr-close.html id="…" %}</li></ul>`）。写真・押すとお店のページ・「お店の詳細を見る」・予約／食べログのボタン（hotpepper_url と tabelog_verified の店だけ。front matter に pr: true）。同じ店を文字とカードで2回並べない
- 冒頭（ひと目でわかるの前）に「出典で選ぶ」（.cnav。章へのリンクとアイコン {% include chico.html kind="yt|tv|guest|drama|studio|other" %}）と {% include matome-members.html group="…" %}（メンバー別に /shops/ の絞り込みへ）
- 書いた記事は `python scripts/matome_rows.py <slug> --color '<色>'` で上の形にそろう（.pf-works＋grid → .wrs、章の id とアイコン、冒頭の案内、図の章の移動、東京23区のタイル地図 `scripts/ward_tilemap.py`（2026-10-18 に山手線の地図 post_map.py から切り替え）、ジャンルの図 `post_figures.py --only-genre`。何度実行しても同じ）
- グループページの上部に、そのグループのまとめ記事（article_type: matome。URLに gourmet-matome を含むものを優先）へのリンクが出る
- 巡礼帳の見た目（2026-10-13 SixTONES で試作）: front matter `techo: true` と `cover_ids`（写真3枚の店ID）・`cover_title`・`cover_sub` で、表紙（写真をテープで留めたコラージュ＋題の札 `_includes/techo-cover.html`）。本文は `<div class="pf pf--techo">`（見出しにマスキングテープ・付箋の編集部メモ・紙の行）。「ひと目でわかる」の箱と数字の箱は使わず、「はじめての3軒」（`{% include pick.html id=… no="其の一" why="選んだ理由（回・頼んだ物など事実だけ）" %}` を `.picks` に）と「半日で巡るなら」（front matter `courses` → `python scripts/course_stops.py <slug>` で道順のリスト `<ol class="stops">`（番号・店名・場所／メンバー・次への移動と直線距離）。場所は市区町村＋町名まで（丁目のない町があるので丁目・番地は書かない）。移動は確かな事実だけ。2026-10-18 に手描き風のコース図 post_course.py から切り替え）。店の行の写真には訪れた年月の判子（.hanko）。掲載時点・確認元の注記は本文のあと。データの出どころの言い回し（「推しグルメ巡礼MAPのデータより」など）は本文に何度も書かない
- 済み（店の見直し＋全店のまとめ記事＋巡礼帳）: SixTONES・Snow Man・King & Prince・WEST.・なにわ男子・よにの・Hey! Say! JUMP・timelesz・乃木坂46・=LOVE・嵐（新規）・亀梨和也・かまいたち・中丸銀河ちゃんねる・櫻坂46（新規）・日向坂46・KinKi Kids（新規）・Aぇ! group（新規）・≠ME・≒JOY（2026-10-15）。番組: 町中華で飲ろうぜ（2026-10-17）・吉田類の酒場放浪記（2026-10-18。寺・折り紙会館の2件を外した）・人生最高レストラン（2026-10-18。ゲストがトークで紹介した店。`--talk` で行は「#回／○○が紹介」、冒頭に「ゲストで選ぶ」）・ぶらり途中下車の旅（2026-10-18。`--people 旅人` で「旅人で選ぶ」。横尾渉・塚田僚一・伊野尾慧などアイドルの旅人の回あり）。アイドル9グループ（2026-10-18）: HiHi Jets・超特急・Number_i・Travis Japan・Kis-My-Ft2（横尾渉の『ぶらり』23軒ほかをグループにも足した）・関ジャニ∞・BTS・Stray Kids の見直し＋まとめ記事（SMAP は在籍中の店が1軒だけなので記事なし。Number_i の King & Prince 在籍中の放送の店は kingprince へ）。番組の店をアイドルのグループにも足すときは、その日にそのグループのメンバーだったかを確かめる（build_site_data.py の「メンバーで選ぶ」は、グループが主の店に出てくる人だけを数える）。次は 店の少ないグループ（10軒未満）と、番組・YouTuber のグループ
- STARTOの店を増やす（2026-10-18）: 公式YouTubeの説明文には店名がほとんど載らない（超特急・乃木坂配信中は例外）。番組公式で店名と出演者が読めるのは日テレの articles.js（ゴチ・ヒルナンデス！・メシドラ・沸騰ワード10）。TBS・フジ・テレ朝の番組公式は店名が載らないか過去回が残っていない。ゴチの増田貴久で NEWS（news）を作った。ヒルナンデス！は `scripts/weekly/hirunan.py`（コーナーの出演者にSTARTOメンバーがいるコーナーだけ。放送日にグループにいたか期間表で確かめる。住所がないのでホットペッパーAPIで地域の中の1軒に決める。週1回の更新は名前が完全一致（high）だけ。過去分は --backfill で出し、一部一致（mid）は1軒ずつ見直してから merge_candidates）。同じ名前・住所の店がほかのグループにあれば、新しい店にせずグループを付ける
- 2026-10-19: STARTO公式YouTube18チャンネル（約1万5千本）の説明文を全部読んだが、「撮影協力」は施設・観光局だけで飲食店は0軒（この方法は使わない）。木村拓哉の店は公式YouTube「木村さ〜〜ん！」の公開日と登録日が一致したので youtube_id を付けた（【過去回】は撮影がそれより前）。K-POP 10組（kpop-idol-gourmet-matome）・STARTOのジュニア・ユニット（starto-juniors-gourmet-matome）は複数グループの記事（group なし）。V6 は店0軒になったので /groups/v6/ は 20th Century へ転送
- 食べログURLの確認（2026-10-19）: アイドルの店の出典ページ（ファンブログ）で、その店の見出しの区画の中・店名の後にある最初の食べログリンク（ValueCommerce の vc_url などはデコード。食べログ・包んだURLにはアクセスしない）が登録URLと同じなら tabelog_verified（tabelog_source に出典ページ）。564軒中 270軒一致・22軒は1つ前の店のURLを付けていたずれを直した・4軒は別の店のURLだったので外した。食べログのリンクを貼らないサイト（chiicrane・fananablog・jwest など）と、出典ページの記録がない731軒は確かめられない。同じページから、メンバーが頼んだ物（162軒・304品）と座った席（20軒の seating_note）を、本文に書いてあるものだけ足した（ブロガー自身の注文・番組の紹介メニュー・推測は入れない）
- 出典ページの記録がなかったアイドルの店731軒（2026-10-19）: 店ごとにファンのロケ地ブログ・番組公式を探して source_url を付けた（703軒）。同じ方法で食べログURLを照合し338軒一致・34軒を出典ページのURLに直した（支店違いの疑いは直さない）。乃木坂など食べログにリンクしないブログの店は確かめられない（乃木坂の tabelog_url は禁止スクリプトの食べログまとめ由来なので確認済みにしない）。スタジオ試食（嵐にしやがれのデスマッチ・当たり前レストラン）の品は ordered_items に入れない。嵐の取り寄せだけの6軒を外した。アイドルの店 1,890軒中 確認済み食べログ 664・頼んだ物 714・席 62
- まとめ記事のお店の行には `scripts/enrich_rows.py` が「🍴頼んだ物（行の文にない品を最大3つ）」「🪑席」（.wr__more）を書き足す（build_pages.sh で毎回実行。studio_only の店・ほかのグループが主の店には足さない）。食べログのボタンは shop_cards の tb（tabelog_verified の店）から wr-close.html が自動で出す
- 複数グループに入っている店の見直し（scratchpad の apply_qa）では、主グループでないグループの判定で members・説明を上書きしない（メンバーを足すだけ）。店のデータの visited_date・回は主グループのもの（ほかのグループの回の日付は記事・年表で手で書く）
- 見直しの手順: 店ごとの判定を JSON にまとめてから data/shops.json に反映する（RULES.md 相当: 残す・外す・members・visit_kind・program・with・description・qa_note・studio_only）。外す店はURLを転送ページに。ほかのグループにも入っている店は、そのグループから外すだけにして店は消さない
- アフィリエイト動線のQA（2026-10-16）: 食べログ店ページ・じゃらん・一休は LinkSwitch で変換されることを本番で確認。ホットペッパーは提携を断られた（2026-10-17。広告扱いをやめた）。ホットペッパーAPIでのリンクは2026-10-16に1,311軒へ。まとめ記事の食べログボタンは tabelog_verified の店だけなのでほぼ無い（アイドルの店の未確認URL 1,593軒が課題）
- 番組グループのまとめ記事（2026-10-17 町中華で飲ろうぜ から）: 出典が1つなので章は地域ごと（東京23区を4つに分けて区ごと → 東京の市部 → 神奈川・埼玉・千葉 → そのほか）。冒頭の「エリアで選ぶ」・行・shop_ids は `python scripts/program_matome_rows.py <slug> <group> --prefix '<番組名>'` が作る（本文の <!-- nav:start/end --> と <!-- rows:start/end --> を書き換え。何度実行しても同じ）。23区の外の「そのほか」が60軒を超えると地方→都道府県ごとに分け、全店で出演者が同じ（吉田類など）なら行に出演者を書かない。放送回の「店名」は行から外す。店が数百軒あるので、区・地域ごとに閉じた <details data-lazy> に店のデータ（JSON）を入れ、開いたときに app.js が写真なしの行（.wr__link--lite）を作る。店名だけは本文に並べる（.wrd__names）。はじめての3軒・半日コース・編集部メモ・FAQ は手で書く（番組公式のデータにある事実だけ）。場所の図は山手線の地図ではなく東京23区のタイル地図（`python scripts/ward_tilemap.py <slug> --color … --title …` → wards.svg。1区＝1マス＋23区の外の棒）。半日コースは手描き風の図ではなく `<ol class="stops">`（番号・店名・場所／出演者・次までの直線距離）。表紙・はじめての3軒は店の写真（hotpepper_photo など）がある店から選ぶ（番組ポスターしかない店は看板風になる）
- 店の多い記事でも速さを保つため、.hscroll と .pf-works は content-visibility: auto（画面に近づいてから描く）

## ツアー記事・メンバー別記事（2026-10-19〜）
- ツアー記事（article_type: tour）: 公式サイト（starto.jp の公演ページ・各グループ公式）で確かめた今後の公演だけ。終わった公演・未発表の公演は載せない。会場の近くにグループの店が1軒もないツアーは作らない（=LOVE名古屋・櫻坂46・上方フェス・なにわ男子ららアリーナは見送り）。2026-10-19 に7本: Snow Man・SixTONES・Hey! Say! JUMP・Kis-My-Ft2・Number_i・超特急・日向坂46。日程が変わったら scripts/tour_data の JSON を直して tour_article.py を実行
- メンバー別記事（article_type: member）: 行った店（studio_only を除く）が30軒前後以上のメンバー30人（Snow Man 9人・SixTONES 6人・King & Prince 2人・WEST. 4人・Hey! Say! JUMP 3人・よにの3人（山田涼介・菊池風磨・二宮和也は複数グループ）・=LOVE 大谷映美里・HiHi Jets 2人）。店が増えたら member_article.py で作り直せる

## 宿への入口（2026-12-05）
- GA4（11/4〜12/1）で楽天のクリック377回のうち8割がホテルのページから。楽天トラベルの予約は11/1〜12/5で5件（報酬は宿代の約1%）。そのため人の多いページからホテルのページへの入口を増やす
- `_includes/next-live.html group=…`: グループの次の公演（参戦ガイド＋会場のホテルのページ＋はじめてのライブ）。次の公演がなければライブ・ツアーまとめ（guide_category: lives）への入口。紹介ページ（guide_category: profile。front matter に group を付ける）・まとめ記事（matome）・メンバー別記事（member）の冒頭に出る。グループページは次の公演の会場の hotels-link
- 店のページ（2026-12-05）: 会場から2.5km以内の店は、事実の表のすぐ下に「○○から直線で約○m」と会場のホテルのページへの入口（右の欄の同じ入口は外した）。本文の後に主グループの次のライブの箱（閉店の店は出さない）。next-live.html は _data/group_lives.json（build_site_data.py が作る。店のページ1万で site.posts を回さないため）を読むので、参戦ガイド・はじめてのライブ・ライブまとめを足したら build_site_data.py を実行する
- 参戦ガイドへのリンクの文字には呼び名と会場名を入れる（「=LOVE（イコラブ） バンテリンドーム ナゴヤ公演 参戦ガイド」）。2026-12-05 時点で「イコラブ バンテリンドーム」の検索にツアーまとめが出て、参戦ガイドが出ていなかったため
- GA4 のカスタム定義 link_place は2026-12-05に登録済み（それ以降のクリックだけ場所が分かる）
- 2026-12-10: ホテルのページは「公演の日に空いている宿を探す」（stay-dates）を冒頭の文のすぐ後に（venue_hotels_page.py）。参戦ガイドの上部は 公演の日の空室検索＋近い宿3軒（venue-hotels top）→ 宿の予約サイトの検索 の順（live_article.py）。エリアの入口（/area/<エリア>/）に「○○に泊まって聖地を巡る」（じゃらん・楽天トラベル。front matter の stay_kw・stay_hj を area_pages.py が書く。PR表記つき）
- 公演の日の空室検索（2026-12-07）: `_includes/stay-dates.html`（会場の近くの宿＝_data/venue_hotels.json の近い順30軒の宿番号と、公演の日のチェックイン・翌日チェックアウトで楽天トラベルの空室検索 search.travel.rakuten.co.jp/ds/vacant/searchVacant を開く。1部屋1人）。日付は build_site_data.py が参戦ガイド（article_type: live）の live_dates から _data/venue_dates.json に作る。venue-hotels.html の上（グループのページでは、そのグループの公演の日だけ）とホテルのページ（いちばん近い宿5軒のあと）に出る。link_place は stay_dates。楽天トラベルの /ds/vacant/ は robots.txt で禁止なので読みに行かない（リンクだけ）。週1回の集計に楽天へのクリックを1回ずつ（ga4-rakuten-clicks.json：日時・ページ・リンクの文字）出すので、楽天の予約の時刻と突き合わせられる

- 空室ボタンを広げる（2026-12-20。市場の調査で、楽天トラベルは「予約日から翌々月末日までに泊まり終えた予約」だけが成果になり、日付を入れずに飛べる空室検索がほかにない強みと分かったため）: stay-dates.html に compact=true（小さな箱・日付のボタン2列・そのグループの公演の日だけ）を足し、next-live.html（紹介・まとめ・メンバー別・店のページ）・group.html（次の公演の会場）・はじめてのライブの会場の章（first_live_article.py）に置いた。約1,130ページ

- 日付を選んで空室を探す（2026-12-20）: `_includes/stay-search.html key=<会場>`（泊まる日・泊数1〜3・人数1〜4を選ぶと、app.js が楽天トラベルの空室検索（近くの宿＝_data/venue_nos.json。build_site_data.py が作る）のリンクを作り直す。JSなしは2週間後の1泊1人）。ホテルのページ71本の公演の日のボタンの下（venue_hotels_page.py）。公演の日のボタンが出ない27会場のため。link_place は stay_search。楽天だけの箱

- グループ×エリアの一覧に宿の箱（2026-12-21）: 入口のセッションが28日で3,233回あるのに宿・予約のリンクがなかったため、`_includes/area-stay.html`（「○○に泊まって聖地を巡る」じゃらん・楽天トラベルの検索。エリアの入口と共通）をお店の一覧の下に置いた。検索語は area_pages.py の stay_kw_of（front matter の stay_kw・stay_hj）。PR表記は自動。link_place は stay

- ホテルのページの駅の区分（2026-12-20）: 会場の公式の案内にある駅（scripts/venue_data の stations）は、宿が1〜2軒でも区分を分けて先頭に出す（見出しに「会場まで徒歩○分」。京王アリーナでいちばん近い2軒が「そのほか」に入っていた・21会場）。要点に「会場の公式の案内にある駅が最寄りの宿は…」、FAQ に「○○の最寄り駅の近くに泊まれる宿はありますか？」（65ページ）。題名は変えない

## ライブ・宿の計画（2026-11-06 決定。一つずつ進める）
- 目的: ライブに行くファンが「グループ名＋会場」「会場＋ホテル」などで探したときに来てもらい、宿の予約（楽天トラベル・じゃらん）につなぐ。見る数字は Search Console（参戦ガイド・会場ガイドの表示・クリック・順位）・GA4 の affiliate_click（link_place で どの箱か: hotel_list / stay_top / stay / shop_row / shop_page）・楽天とバリューコマースの報酬
- 方針: 事実だけ（宿名・距離・最寄り駅・公式の公演情報）。料金・空室・口コミ点数・体験談・おすすめ順位は書かない。1ページ＝1つの検索の意図。公演の1〜2か月前までに出す。既存URLは変えない
- ページの4種類（互いにリンク）: ①会場のホテル（`/guide/<会場>/hotels/` の予定。「東京ドーム ホテル」。28会場）②公演の参戦ガイド（グループ×会場。今ある）③ツアーまとめ（日程・会場ごとの宿・セトリ。「○○ ツアー セトリ／ホテル」）④グループ別「はじめてのライブ」（決まり・ペンライトの色・コール・定番曲・グッズの買い方・次の公演・聖地。「イコラブ ライブ 初めて」「イコラブ コール」）
- 検索で1位を狙う決まり（2026-11-23）: 1ページ＝1つの検索の意図で、同じグループの3種類は狙う言葉を分ける（参戦ガイド＝「イコラブ 東京ドーム」・座席・アクセス・ホテル／ツアーまとめ＝「イコラブ ドーム公演2027」・日程・時刻・セトリ／はじめてのライブ＝「イコラブ ライブ 初めて」・ペンライトの色・コール）。題名は検索結果で見える前の30字ほどに グループ（呼び名）・会場か公演名・年・ページの種類 を入れ、日付は説明文と本文へ。互いのリンクは狙う言葉を含む文字で（例「イコラブのライブ初参戦ガイド（ペンライトの色・コール…）」）。公演のページには構造化データ MusicEvent（`_includes/event-ld.html`。front matter `events`＝[{name, date, start, door, venue_key, url}] を live_article.py・tour_hub.py が書く。会場の住所は _data/venues.json の address・zip（2026-11-23 に28会場を各会場の公式サイトで確認）。値段・空席は持たないので offers は書かない）。グループページ（group.html）にツアーまとめと「はじめてのライブ」の入口（.glive）
- チケット（2026-11-23 に決まりを変更）: 公式のお知らせにある 受付の種類（FC最速先行・FC先行・一般先行・提携先の抽選など）・期間・対象（FC会員か など）・券種の名前 だけを載せ、リンクは公式のお知らせのページへ。値段は書かない（変わりやすい）。転売サイトへはリンクしない。データは scripts/live_data/<slug>.json の `tickets`＝[{name, start, end（"2026-11-21T19:30"・日本時間。未発表なら空）, who, what, url, note}] と `tickets_note`。live_article.py の tickets_html が参戦ガイドの「チケットの受付」とツアーまとめの「チケットの受付」に出す。状態（受付中・これから・終了・未発表）は作ったとき（日本時間）に入れ、app.js が見る人の時刻で書き直す（.tk[data-s][data-e]）。FAQ に「受付中」は書かない（古くなるため）。新しい受付が発表されたら tickets に足して live_article.py・tour_hub.py を実行
- セトリ（2026-11-06 に決まりを変更）: 大手報道（オリコン・モデルプレス・THE FIRST TIMES など）のライブレポートに載ったセトリだけ、公演日と出典リンクを付けて、ネタバレ注意の閉じた <details> で載せる。ファンのSNS・ブログのセトリは使わない。報道に無いツアーはセトリなし。置き場所は③と、終わった公演の②の「公演のあと」の章
- コール: 歌詞を含むコール表は載せない（歌詞の著作権）。ファンの作ったコール表も転載しない。コールの一般的な説明・公式のコール動画やコール表の紹介・公式のライブ映像での予習・声出しの可否（公式の注意事項）で答える
- 楽天ウェブサービスの規約（2026-11-06 に英語の参考訳で確認。正は日本語の原文）: クレジットは公式のHTML `<a href="https://developers.rakuten.com/" target="_blank">Supported by Rakuten Developers</a>` を改変せずに使う／APIの値（宿名など）は改変しない（第10条。宿名はAPIのまま保存し、見た目は CSS の hwid）／APIのデータを出す部分には楽天以外へのリンクを置かない（第8条。宿の一覧はじゃらんのボタンと別の箱）／報酬は楽天アフィリエイトだけ／アプリIDとアクセスキーは公開しない。第10条「不特定多数と共有できる場所への保存」について楽天に問い合わせ、2026-11-06 に許可が出た（運営者が問い合わせ。今の形＝_data/venue_hotels.json に保存して静的ページに出す）
- 順番: 0 下ごしらえ（済み）→ 1 今ある会場ガイド28本・参戦ガイド49本の改善（2026-11-07 済み: 上部の泊まるの箱のすぐ下に近い宿3軒 `{% include venue-hotels.html key=… limit=3 top=true %}`（会場ガイドは guide.html、参戦ガイドは live_article.py）・宿の行は行全体がリンクで右に「楽天トラベル ›」・参戦ガイドの見出し画像をグループ名＋会場＋日付に（`python scripts/live_thumbs.py --all` → assets/img/posts/<slug>/thumb.webp。live_article.py が thumbnail にする）・冒頭の「公演まであと○日」（.live-cd。app.js が data-d から書き換える）と章のボタン（.live-jump）。ついでに .btn-row のボタンの名前を折り返すようにした（長い名前で画面が横にはみ出していた））→ 2 =LOVE で一式を試作（2026-11-07 済み: ① /guide/tokyo-dome/hotels/（`python scripts/venue_hotels_page.py <会場>|--all`。_guides/<会場>-hotels.html・guide_category: hotels・venue_key・permalink。宿は _data/venue_hotels.json の all＝近い順30軒と宿のアクセスの文。最寄り駅ごとの箱・要点とFAQは作ったときのデータから。宿を取り直したら実行し直す。5軒未満の会場は作らない）・④ _guides/equal-love-first-live.html（2026-11-08 から「型」: `python scripts/first_live_article.py <group>` がデータ scripts/first_live_data/<group>.json（equal-love.json が見本）から作る。ほかのグループはデータを書くだけ。章: ヒーロー（次の公演・ほかの公演）→まず押さえる3つ→当日の流れ・持ち物チェック→席の種類（.fl-seats）→決まり→ペンライトの色→メンバー→コールと動画→定番曲→グッズ→会場のポイント（会場ガイドの summary）・これからの公演→泊まる（会場ごと）→聖地→公式のリンク（.fl-links）。guide_category: firstlive。2026-11-07 に見た目を作り直し: 冒頭のヒーロー（次の公演・日付・開場開演・あと○日）・まず押さえる3つ（.fl-three）・当日の流れ（.fl-flow）・持ち物チェック（.fl-check。app.js がこの端末に保存）・決まりの ✕/◯ カード（.fl-rules）・公式ペンライトの11色（.fl-colors。色の見本はイメージ）・メンバー（.fl-members）・定番曲の曲目（.fl-tracks）・グッズ（.fl-goods）。見出し画像は `python scripts/first_live_thumb.py <slug>`（グループの画像 assets/images/groups/<group>.jpg をペンライトの光の中に。中身は scripts/guide_thumbs.json の group・sub・chips・lights。メンバーの写真は使わない）。公式の注意事項・公式ペンライト・カメコタイム・公式YouTubeの【LIVE full】・モデルプレスのセトリ3公演で定番曲。メンバーカラーは公式に一覧がないので報道で確かめた分だけ）・② 東京ドーム公演の参戦ガイドから両方へ（hotels-link.html。live_article.py は _guides/<group>-first-live.html があれば案内を出す））→ 3 ① を残り27会場へ（2026-11-07 済み: 26会場。宿が5軒未満のエコパアリーナ・キューアンドエースタジアムみやぎは作らない）→ 4 ③ を試作して広げる（2026-11-08 =LOVE で試作: `python scripts/tour_hub.py <name>`（データ scripts/tour_hub_data/<name>.json。lives＝scripts/live_data の公演 slug・times＝公式の時刻・setlists＝公演後の大手報道のセトリ）→ _posts/<日付>-<slug>.md・article_type: tourhub。ヒーロー（あと○日）・日程の一覧（.tl-sched。各公演の参戦ガイドへ）・会場ごと（会場ガイドの要点・近い宿3軒・宿の検索・近くの聖地の数）・セトリ（公演後）・予習（はじめてのライブへ）・FAQ。公式が「ツアー」と呼んでいないものはツアーと書かない（=LOVE は「ドーム公演「全ては＝LOVE」」）。見出し画像は first_live_thumb.py（guide_thumbs.json の out）。チケットの受付（種類・期間・対象）は書いてよい。値段は書かない。上の「チケット」の決まり）。2026-11-23 Number_i（numberi-live-tour-no3-2026。旧ツアー記事 tour_article と同じURLのままツアーまとめに。scripts/tour_data の Number_i は削除。時刻は live_data の times の文字列でもよく、1日2回公演は「1回目 開場…／開演…、2回目 …」→構造化データは2つ。一般発売の先着は tickets の end を空・note に「予定枚数に達し次第終了」で「発売中」。グループの画像がなければ見出し画像は文字のロゴ（guide_thumbs.json の logo_text・logo_sub・bg）。tobe-official.jp は robots.txt がなく読める）→ 5 ④ をほかのグループへ（公演の多い Snow Man・Number_i・坂道から）（2026-11-23 Number_i: _guides/numberi-first-live.html。データ scripts/first_live_data/numberi.json。時刻の出典が公式でないときは shows に src_label。公式YouTubeのコール練習動画「Call Lecture」・ツアーの無線ペンライトの座席登録・TOBE ID と MOALA の入場・本人確認書類（ticket.tobe-official.jp は curl で読める）。メンバーカラーは公式になし。2026-11-23 BE:FIRST: ツアーまとめ befirst-dome-tour-2027・_guides/befirst-first-live.html。befirst.tokyo・bmsg.shop は読める。チケットは AnyPASS。ペンライトの色の一覧が公式にないときは penlight の colors を空にして modes（光り方）と heading。2026-11-23 ENHYPEN: ツアーまとめ kpop-enhypen-blood-saga-in-japan-2026・_guides/kpop-enhypen-first-live.html（データ kpop-enhypen.json）。hybejapan-concert.com・enhypen-jp.weverse.io・shop.weverse.io は読める。公式の応援方法ページと応援法の動画は紹介だけ（歌詞は載せない）。全曲のセトリが無いときは setlist の top_label で「報道に出てくる曲」。日によって時刻が違う会場は shows に time_note）。2026-11-23 ブラッシュアップ: ①`python scripts/live_freshness.py`（これから14日の受付・未発表の受付・公演30日以内の未発表・終わった公演のセトリ待ち・21日以上前の確認）を週1回の自動更新の Summary に出す→見て公式を確かめ、データを直して作り直す ②ツアーまとめの会場ごとに、近くのグループの店3軒の行（宿の前。ライブの前にご飯→泊まる）③参戦ガイドは公演が終わっても記事があれば作り直し、上に「公演のあと」の章（live_data の setlist＝[{title, parts, src}]・after＝[[題, 文, URL]]・次の公演）。setlist があれば題名を「…公演<年> セトリ・参戦ガイド｜…」に ④はじめてのライブの会場の章は、会場ごとに参戦ガイド・会場のホテル・会場ガイドへの入口と宿の検索だけ（近い宿の一覧・会場のポイントは繰り返さない）。2026-11-23 ももクロ: ツアーまとめ momoclo-arena-tour-2027-vogue-and-romance・_guides/momoclo-first-live.html。momoclo.net は読める・momocloticket.jp（FCチケット）は ClaudeBot を断っているので読まない。メンバーカラーはオリコン。終演予定が公式にあるときは shows に end_note、ペンライトの見出しは penlight の heading。2026-11-25 Da-iCE: ドーム公演まとめ daice-dome-phase-2027（公式は「単独ドーム公演」と呼ぶのでツアーと書かない）・_guides/daice-first-live.html。da-ice.jp は Crawl-delay 30。チケットは AnyPASS。公式に決まり・ペンライト・コールの案内がないときは、ないと書く。2026-11-25 &TEAM: アリーナ公演まとめ kpop-andteam-mark-on-you-arena-2027（ツアーは42公演だが会場ガイドのある2会場だけ。ほかの会場は注記）・_guides/kpop-andteam-first-live.html。andteam-official.jp は読める。紙チケット・本人確認3点・ライトスティックは電源を入れるだけ。会場データと別の建物（マリンメッセ福岡 B館など）は live_data・first_live_data の shows に venue_name（題名・本文・MusicEvent に使う）。2026-11-26 キスマイ: 旧ツアー記事 kismai-dome-tour-2026-2027 を同じURLのままツアーまとめに（scripts/tour_data の kismai は削除）・_guides/kismai-first-live.html。starto.jp は読めないので大手報道だけ（開演の時刻・メンバーカラー（オリコン）・セトリ・公式YouTube）。入場・チケット・決まりは「公式の案内で」と書く。開場が未発表のときヒーローは開演だけ。2026-11-26 はじめてのライブの型に足した: past（前回のライブはこんなライブ＝[題, 文, 出典名, URL]。大手報道の事実だけ）・album（予習するならこのアルバム＝title・text・tracks・live_songs・note）・members.birth（生年月日）・聖地の章に会場ごとの近い店3軒（自動）2026-11-26 Snow Man: 旧ツアー記事 snowman-dome-tour-2026-2027-all-suite を同じURLのままツアーまとめに（scripts/tour_data の snowman は削除）・_guides/snowman-first-live.html。starto.jp は読めないので大手報道だけ（開演の時刻・メンバーカラー（オリコン）・生年月日（THE FIRST TIMES）・アルバム『AMENITY』の曲目（Real Sound）・前回の ON／Snow World のセトリ（モデルプレス）の両方で歌われた11曲・公式YouTubeのライブ映像）。ALL SUITE のセトリ・開場・チケット・決まり・ペンライトは報道になく「公式の案内で」。黒のペンライトの見本は暗い背景で見えるよう #52525b 2026-12-04 ホテルのページの強化（GA4 で楽天のクリックの上位がすべて /hotels/ のページだったため）: ①入口 `_includes/hotels-link.html` を目立つ箱（.hotels-cta「○○の近くのホテル○軒を見る」）にし、会場ガイド・参戦ガイド・ツアーまとめ・はじめてのライブの会場の章・店舗ページの「ライブ会場の近くのお店」・/ensei/ に置いた ②会場のまわりの宿が少ない10会場は `scripts/hotel_hubs.json`（大きな駅の名前・座標・会場ガイドにある公式の行き方）から、fetch_venue_hotels.py が駅から1km以内の宿12軒も読み（_data/venue_hotels.json の hubs・n）、ホテルのページに「○○駅の近くに泊まる」の章を足す。これでエコパ・キューアンドエー・セキスイも含め全33会場にホテルのページ ③名前が変わった会場は題名に旧名（venue_hotels_page.py の OLD_NAMES。「日本ガイシホール ホテル」で探されるため） ④宿のデータは2026-12-04に全会場を取り直し（月1回取り直す） ⑥2026-12-14: クロコくんホールに金山駅の章（scripts/hotel_hubs.json に2つめの駅。上位の旅行サイトが名古屋駅・金山駅の両方を載せていたため）。楽天の最寄り駅の「三ノ宮」（JR）と「三宮」のように「ノ」だけ違う駅名は1つの区分にまとめ、題名・要点では短いほう（三宮）で呼ぶ（GLION ARENA KOBE）。公式の駅からの徒歩分も「ノ」を無視して当てる ⑦2026-12-15: 楽天のクリックが国立競技場・盛岡タカヤアリーナのホテルのページに集まっていたので強化。国立競技場に新宿駅の章（hotel_hubs.json。駅の並びは路線の駅の順・徒歩は公式。hub の src で出典の文を書き分ける。会場のまわりに宿が30軒あって遠くない会場では「宿が取れないときは」の言い回し）。宿の多い駅から歩けない会場は venue_hotels_page.py の ROUTES（公式の行き方）で題名・冒頭の箱 .hub-route・FAQ に出す（盛岡駅からバス約11分）。大人専用（18禁）の宿は fetch_venue_hotels.py で外す（13会場で取り直し） ⑤検索で上位を狙う作り（2026-12-04。Search Console で「○○ 近くのホテル」「○○ 周辺ホテル」が9〜14位だったため）: 題名の頭を「会場名 近くのホテル・周辺の宿○軒」に・呼び名（venue_hotels_page.py の ALIASES。武道館・代々木第一体育館・京王アリーナ など）を説明と本文に・冒頭に「会場からいちばん近い宿5軒」・最寄り駅の章ごとに会場データの駅からの徒歩分（公式の案内） → 6 参戦ガイドを増やす（会場ガイドの追加: TOYOTA ARENA TOKYO・パシフィコ横浜・Zepp など／新しい公演を月1回）→ 7 保守（宿データの月1回の取り直し。自動にするなら Actions の secrets に RAKUTEN_APP_ID・RAKUTEN_ACCESS_KEY／終わった公演の②に「公演のあと」の章＝次の公演・①・セトリ）
 2026-12-08 M!LK（milk-arena-tour-2026-2027。2つのツアー「シャカリキレボリューション」と「DX」を1本に）・超とき宣（tokisen-live-2027。横浜スタジアムの最後のワンマン＋ツアー2027＋クリスマスパーティー）のツアーまとめと「はじめてのライブ」。どちらも公式サイトが 403 なので大手報道と公式YouTubeだけ。データに source_note（出典の注記）を書くと、ページ末の「公式サイトの発表で確かめた」が書き換わり、ツアーまとめは「公式発表」→「発表」・上部の箱は「公式発表と大手報道」（src_kind）になる（キスマイ・Snow Man にも付けた）。title_venues で題名の会場の並びを短くできる。同じ会場に2回来るツアーも id が重ならない 2026-12-08 「はじめてのライブ」を Travis Japan・櫻坂46・aespa・XG にも（ツアーまとめの first_live もつないだ）。Travis Japan・櫻坂46 は報道だけ（櫻坂46 の開場・開演は会場の公式サイト。メンバーの一覧は日付つきの報道がなく載せない＝members.list が空なら見出しは「メンバー」だけ）。aespa は aespa-official.jp（チケットの受付も）、XG は xgalx.com（Crawl-delay 30。開場・開演の時刻）が読める 2026-12-08 NiziU（ツアーまとめ niziu-live-with-u-2026-2027。niziu.com は読まないが、九州の主催 BEA の公演ページと会場の予定表で時刻。RIO は活動休止でツアー不参加）と、公演が1つだけのグループの「はじめてのライブ」（Stray Kids・King & Prince・AKB48・FRUITS ZIPPER・エビ中。straykidsjapan.com・akb48.co.jp・fruitszipper.asobisystem.com・shiritsuebichu.jp は読める）。ツアーまとめがないときは tour_page を参戦ガイドへのリンクにし、tour_page_label で案内の文を変える（既定「全会場の日程・時刻・セトリは：」）。Stray Kids 日産スタジアム公演の参戦ガイドも 2026-12-10 発表済みの公演の棚卸し: 超特急 FCアリーナツアー2027（全体9会場27公演のうち会場ガイドのある3会場。ツアーまとめ chotokkyu-fc-arena-tour-2027 は tour_hub_data の total で全体の数を出す・はじめてのライブ。bullettrain.jp は読める）・NCT WISH（nct-jp.net は Crawl-delay 30）・ATEEZ（ateez-official.jp は 403）のツアーまとめ、単独公演の参戦ガイド ZEROBASEONE・BOYNEXTDOOR・CANDY TUNE・NMB48・CUTIE STREET・iLiFE!・TAEYEON（お店がまだないグループは live_only_groups.json）。参戦ガイドは official_url が報道なら「公式発表」と書かず「発表」、時刻が見つからないときも「まだ発表されていない」と書かない
## 公演ごとの参戦ガイド（2026-10-26〜。article_type: live）
- 会場から近い宿（2026-11〜）: `python scripts/fetch_venue_hotels.py` が楽天トラベルの公式API（SimpleHotelSearch）で会場から3km以内の宿を近い順に6軒、_data/venue_hotels.json に書く。`_includes/venue-hotels.html` が会場ガイドの「泊まる」の章と公演参戦ガイドの「泊まる」に出す（名前・距離・最寄り駅・画像・楽天トラベルへのリンク。料金・空室・口コミは載せない。クレジット Supported by Rakuten Developers）。APIは距離順に並ばないので半径1→2→3kmで全ページ読んで近い順にする。UUID形式のアプリIDは新ドメイン openapi.rakuten.co.jp/engine/api でだけ通る（既定）。2026-11-06 に28会場分を取得（宿が少ない: エコパアリーナ1軒・キューアンドエースタジアムみやぎ3軒）。宿は時々入れ替わるので数か月ごとに取り直す
- 「イコラブ バンテリンドーム」のような「グループ名＋会場名」の検索向けに、グループ×会場（同じ会場の連続日）＝1記事。題名「<グループ>（<呼び名>） <会場>公演 参戦ガイド（<日付>）｜行き方・座席・持ち込み・泊まる・近くの聖地」
- 作り方: 公演の公式データ（ツアー単位。scripts/tour_data と同じ形の配列）→ `python scripts/live_data_split.py <json>`（会場名を _data/venues.json に当てはめて scripts/live_data/<slug>.json に分ける。会場ガイド（scripts/venue_data）がない会場は一覧に出すだけ）→ `python scripts/live_article.py --all`（何度実行しても同じ。公開日は最初のまま）
- 中身: 日程（時刻は公式にあるときだけ）・行き方/座席/持ち込み/当日の準備（会場データと会場ガイドの図）・上部と「泊まる」の章に宿のボタン・近くのグループの店（3km→10km→同じ都道府県）とほかの推しの店。チケットの受付（種類・期間・対象・申し込み先の公式のお知らせ）は書いてよい（上の「チケット」の決まり）。値段・体験談は書かない。セトリは公演前は書かず、公演後に大手報道のものだけ（上の「ライブ・宿の計画」）。調べたときのメモ（note）は記事に出さない（public_note だけ出す）
- お店がまだないグループ（2026-12-05 TXT・XG・BIGBANG・M!LK）: _data/groups.json に表示名、_data/live_only_groups.json に色だけを入れる（_group_pages は作らない＝0軒のグループページを出さない）。live_article.py・tour_hub.py・live_thumbs.py は group_ix に無ければここから引き、聖地の章は「会場の近くの推しの聖地」（ほかのグループの店）になる。お店を足したら add_group.py でページを作り、live_only_groups.json から外す
- 載せない: 終わった公演・未発表・海外・フェスや合同公演・メンバーのソロ/生誕祭・ユニットだけの公演・ラジオの番組イベント
- 一覧: `_includes/live-list.html`（会場ガイドの上部「この会場でこれからある公演」・グループページ・/ensei/）。終わった公演は自動で消える（live_end）。記事には公演後「この公演は終わりました」が出る
- 公式サイトの robots.txt で ClaudeBot を断っているところは読まない: starto.jp・jr-official.starto.jp・j-storm・mentrecording.jp・jehp.jp・坂道3グループの公式・hkt48.jp・niziu.com・sonymusic.co.jp・livehaku.jp など。そのときは大手報道（オリコン・モデルプレス・THE FIRST TIMES・デイリースポーツ等）で確かめ、記事のリンクは「発表を伝える記事」になる（live_article.py の NEWS）
- 会場ガイドがなくて作れなかった会場（2026-10-26）: Zepp各地・ZOZOマリンスタジアム・ヤンマースタジアム長居・パシフィコ横浜・大宮ソニックシティ・各地の市民ホールなど。会場ガイドを足せば記事にできる
- 会場を全国56に（2026-12-07〜08）: Zepp 9館（羽田・DiverCity・新宿・横浜（KT Zepp）・札幌・名古屋・なんば・大阪ベイサイド・福岡）・豊洲PIT・パシフィコ横浜・朱鷺メッセ・東京国際フォーラム（ホールA）・沖縄アリーナ（沖縄サントリーアリーナ）・ZOZOマリンスタジアム・ヤンマースタジアム長居・エスコンフィールドHOKKAIDO・真駒内セキスイハイムアイスアリーナ・横浜BUNTAI・オリックス劇場・大宮ソニックシティ・福岡サンパレス・国立競技場（MUFGスタジアム）。すべて会場の公式サイトで確かめた事実だけ（持ち込み禁止の一覧がない会場は rules なし）。全会場にホテルのページ（宿が30軒未満の会場もそのまま作る: エスコン6軒・真駒内10軒・ZOZOマリン14軒）
- 会場を全国67に（2026-12-08 追加分）: グランキューブ大阪・カナモトホール・ロームシアター京都・熊本城ホール・立川ステージガーデン・シゲトーアリーナ岡山（key okayama-zip-arena。2025-10 にジップアリーナ岡山から改称）・新潟県民会館・北九州メッセ（旧 西日本総合展示場新館。本館は2026-12から利用停止）・盛岡タカヤアリーナ・松山市民会館・倉敷市民会館。横浜スタジアム（yokohama-stadium。呼び名ハマスタ）は公式サイトが JS で作られ本文をページのスクリプトから読むため一度保留したが、2026-12-08 に運営者の判断で公開。超とき宣の最後のワンマン（2027-04-24・25）の参戦ガイドも
- STARGLOW（BMSG。2026-12-21）: 1st Arena Tour 2027「Aurora – The Dawn -」の参戦ガイド6本とツアーまとめ starglow-arena-tour-2027-aurora。starglow.tokyo は robots.txt で読める（お知らせの一覧は JS。/news/live/ を Playwright で）。広島グリーンアリーナは会場ガイドがないので除外。お店はまだないので live_only_groups.json。live-list.html は events の venue_name（マリンメッセ福岡 B館 など）を会場名に使う
- MAZZEL（BMSG。2026-12-25）: 初のドームツアー「FINAL MISSION: MAZZEL DOME TOUR 2027」（バンテリンドーム・東京ドーム・京セラドーム）の参戦ガイド3本・ツアーまとめ mazzel-dome-tour-2027・はじめてのライブ mazzel-first-live（データ mazzel.json）。mazzel.tokyo・bmsg.shop は読める。2026-12-25 時点で開場・開演の時刻・注意事項・グッズは未発表、最速先行は2027年1月中旬から。発表されたら scripts/live_data の3つ・tour_hub_data・first_live_data の shows（open・start）・rules・entry を直して作り直す（決まりは2026年秋のファンミーティングのものを、そう書いて載せている。公式ページの非表示の部分にある「声出し解禁」は使わない）。見出し画像の題がロゴに当たるときは guide_thumbs.json の title_size
- 紹介ページの題名と冒頭の直し（2026-12-26。キテレツ・ACEes・B&ZAI）: 名前や読みだけの検索は検索画面の説明文で済んでクリックが少なく（「キテレツ メンバー」0.7%）、「顔」「プロフィール」「紹介」で探す人は2〜3%押していた。題名を「…メンバー○人の顔と名前・プロフィール｜…リーダーは？」に、説明文は名前の羅列と色から「顔がわかる公式動画・読み方・生年月日…で一人ずつ紹介」に。答えの箱は、色・名前・読みの一覧（.pf-who。押すと個人ページ）＋「顔を公式動画で見る」（#faces）にして、次のライブの箱より上へ（本文を `<div class="pf">答え</div><!--answer-end--><div class="pf">残り</div>` に分けると guide.html が 答え→次のライブ→目次→本文 の順に出す）。B&ZAI に顔の章を足した。効果は1月中旬に Search Console のクリック率で見て、良ければほかの紹介ページへ
- ホテルのページの順位を上げる作り（2026-12-26。90ページ・平均12.7位だったため）: 上位のページは「徒歩圏」「どのエリアに泊まるか」を先に見せていた。①歩く道のりの徒歩時間（`python scripts/fetch_venue_walk.py --all` が FOSSGIS の経路サービス routing.openstreetmap.de を会場ごとに1回読み _data/venue_walk.json に。1秒1回まで・OpenStreetMap の出典表示が要る。直線350m以内で大きくずれるものは直線×1.3で計算）を宿の行・要点・FAQ・題名（「会場まで徒歩○分から」）に ②冒頭の文で「歩いて15分以内の宿は○軒・いちばん近いのは…」と先に答える ③「どこに泊まる？」目的別の早見（.hpick）④近くの推しの聖地4軒 ⑤題名・見出しは短い会場名（venue_hotels_page.py の SHORT。括弧の中の別名は ALIASES へ。「国立競技場（MUFGスタジアム） 近くのホテル」は検索語と離れるため）。宿を取り直したら fetch_venue_walk.py → venue_hotels_page.py --all --no-thumb の順。Liquid 4.0 では site.data.x[_y[0]] のように [ ] を入れ子にすると値が空になる（隣の会場の名前と会場ガイドの「推しごと」のボタンがずっと出ていなかった）ので、先に変数へ入れる。効果は2〜4週間後に「ホテルのページの検索」の平均順位（12.7位→8位以内が目標）で見る
- 新しい会場の参戦ガイド（2026-12-08）: M!LK ARENA TOUR 2027・&TEAM のホール公演・超とき宣 TOUR 2027・FRUITS ZIPPER 国立競技場・Stray Kids 長居・NiziU 北九州メッセ・Travis Japan 真駒内・AKB48 代々木。アンダーライブ・期別ライブは載せない（ユニットだけの公演と同じ扱い）
- 会場を全国70に（2026-12-10）: 広島サンプラザホール（hiroshima-sunplaza-hall。公式は広島サンプラザのサイトでホテル・式場と同じ。新井口駅からの徒歩は案内に10分と5分の両方があるので「5〜10分」。宿が7軒なので scripts/hotel_hubs.json に広島駅）・YKK AP ARENA（ykk-ap-arena。2026-10-01 に富山市総合体育館から「富山市まちなかアリーナ」愛称 YKK APアリーナへ。公式 toyama-arena.co.jp。toyama-sports.jp は別施設の2000年体育館）・アスティとくしま（asty-tokushima。type messe）。超特急 FCアリーナツアー2027 のこの3会場の参戦ガイドを足し、ツアーまとめ・はじめてのライブは6会場に。福岡国際センター・SGCホール有明は公式サイトに接続できず作れなかった
- 公式サイトが ClaudeBot に 403 を返す（＝読まない）ので作れなかった会場: LINE CUBE SHIBUYA・広島グリーンアリーナ（h-jigyoudan.or.jp）・東京体育館（tef.or.jp）・両国国技館（kokugikan.co.jp。sumo.or.jp も会場のページは開けない）・フェスティバルホール（festivalhall.jp）・Niterra日本特殊陶業市民会館（nagoya-shimin.hall-info.jp）・味の素スタジアム（ajinomotostadium.com）・仙台サンプラザ（sendai-sunplaza.com）・名古屋国際会議場（nagoya-congress-center.jp）・神戸国際会館（kih.co.jp）・ポートメッセなごや（portmesse.com）・札幌文化芸術劇場 hitaru（sapporo-community-plaza.jp）・東京エレクトロンホール宮城（miyagi-hall.jp）・沖縄コンベンションセンター（oki-conven.jp）。ノエビアスタジアム神戸（noevir-stadium.jp）・本多の森 北電ホール（hondanomori-hall.com）は接続できなかった。NHKホール（nhk-fdn.or.jp）は接続できず、nhk.or.jp は robots.txt で ClaudeBot を断っている。東京ドームシティホールは tokyo-dome.co.jp なので作らない。kazuya-kamenashi.com は robots.txt で ClaudeBot を断っている
- 会場の公式の予定表（Zepp の /hall/<館>/schedule/?_y=&_m=・jns-e.com/calendar/・t-i-forum.co.jp/visitors/event/・toyosu.pia-pit.jp/schedule-list/・yokohama-buntai.jp/event/・sonic-city.or.jp/media/tag/eventYYYYMM）でグループの公演を探せる（2026-12-07 時点で新しい会場にこれからのグループの単独公演はなかった。パシフィコ横浜の予定表はブラウザで読み込む形で取れない）
- ホテルのページの強化（2026-12-07）: 題名に【年月】・1km以内の宿の数（要点とFAQ）・近い宿3軒の「○○から会場まで」のFAQ（宿名＋会場の検索が7〜10位だったため）。全国の一覧 /guide/hotels/（guide/hotels/index.html。地方ごと・次の公演の日）をフッターと /guide/ から。ホテルのページのパンくずは ホーム › 会場の近くのホテル › 会場。30km以内のほかの会場のホテルのページへ（`_includes/hotels-near.html`。build_site_data.py が _data/venue_neighbors.json を作る）。_data/venue_regions.json に「甲信越・北陸」chubu-hokuriku
- 会場ガイドの追加（2026-11-26）: TOYOTA ARENA TOKYO（toyota-arena-tokyo）・IGアリーナ（ig-arena）・GLION ARENA KOBE（glion-arena-kobe）。3つとも公式サイトに robots.txt がない／全許可で読める（toyota-arena-tokyo.jp・ig-arena.jp・totteikobe.jp）。手順: scripts/venue_data/<key>.json → _data/venues.json（座標は公式サイトの地図の位置）・_data/venue_regions.json・live_data_split.py の ALIAS → `python scripts/fetch_venue_hotels.py <key>` → _guides/<key>.html を手で書く → build_site_data.py → venue_guide_images.py <key>（PW_CHROME なしで動く）→ venue_hotels_page.py <key>。持ち込み禁止の一覧を公式が出していない会場（TOYOTA・GLION）は rules を作らず「一覧は載っていない」と書く。3つとも館内はキャッシュレス。2026-11-26 2回目: あなぶきアリーナ香川（anabuki-arena-kagawa。kagawa-arena.com は /wp-admin/ だけ禁止。_data/venue_regions.json に「中国・四国」chushikoku を足した）・セキスイハイムスーパーアリーナ（sekisui-heim-super-arena。公式は mspf.jp/grande21/。upload_attached_file.php は robots.txt で禁止なので読まない。座標は OpenStreetMap。近い宿が4軒なのでホテルのページは作らない）。&TEAM のアリーナ6会場（神戸・名古屋・横浜・香川・福岡・宮城）の参戦ガイドとツアーまとめ（時刻は hybejapan-concert.com の公演ページ。日付の後に会場名が並ぶ形）。2026-11-27 Travis Japan「Travis Japan Concert Tour 2027 Jewelry Basket」のセキスイハイムスーパーアリーナ公演（1/16は2回公演）の参戦ガイド。日程・開演は会場の公式サイトのイベント情報（mspf.jp/grande21 の event_show_detail）で、official_url もそこ。ツアー全体の日程は大手報道に出ておらず（チケットサイト・ファンブログの「8都市30公演」は使わない）、ほかの会場は載せていない。会場の公式サイトのイベント情報は、starto.jp が読めないときの公式の出どころとして使える

## 新しいグループの追加（2026-10-20）
- 人気グループ60組の棚卸し: STARTO はほぼ網羅、女性アイドルは坂道・指原系だけだった。JO1・INI・FRUITS ZIPPER・ももいろクローバーZ・AKB48・NMB48 を追加（まとめ記事は group_matome.py で作成。FRUITS ZIPPER は番組で食べた記録がほぼ無く2軒・AKB48 は17軒で記事なし）
- 集まり方: NMB48 は公式YouTube「裏なんばちゃん」の概要欄に店名・場所・出演者が必ず載る（週1回の更新の情報源に足せる）。AKB48 は公式サブch「AKBの素を出すちゃんねる」の【撮影協力】。INI・JO1 は番組（よるのブランチ・めざまし・ヒルナンデス！・ラヴィット！）とファンブログ（powakitchen.site・globalpop-trend.com・oshitotabi.com）。ももクロは日テレ articles.js・テレ朝POST・ファンの聖地マップ（momoclomap.com）
- 住所が市区町村までの候補は、店の公式サイト・商業施設の公式ページ・ホットペッパーAPI（名前が完全一致、または座標300m以内で一致）で番地を補う。ホットペッパーの写真（hotpepper_photo）は画像として認める（merge_candidates.py）。残り: JO1 43軒・NMB48 31軒が住所不明、画像なし（サスティな！・かまいまち など TMDB にない番組）ももクロ20・INI 16
- 2回目（2026-10-20）: HKT48 25軒（福岡県公式YouTube「HKT48の福岡撮影中。」の概要欄。まとめ記事あり）・SKE48 11（公式YouTubeの【動画で伺ったお店】。東海ウォーカーの連載23軒は画像がなく見送り）・MAZZEL 11（ヒルナンデス！・めざまし）・ME:I 10（いくらかわかる金 沼津港）・Da-iCE 5（群馬誌 motto の連載18軒は画像がなく見送り）・IMP. 4（戸越銀座の6軒は番地なし）・Juice=Juice 3・アンジュルム 2・モーニング娘。1（ハロプロは HBC『キタに恋した！』が主で TMDB に無く画像なし）。雑誌連載・TMDBに無い番組の店は、ホットペッパーに載っていないと画像が付かない。2026-10-20 に「画像がない店は載せない」決まりを続けると決めた（候補は scratchpad の cands/*.json に残している）
- STARTOのジュニア（2026-10-20）: ACEes 23軒（ヒルナンデス！の地方ロケが中心。住所は観光協会・店の公式で補完。まとめ記事あり）・美 少年 14・Lil かんさい 10（よるのブランチ・関西ジュニア ノーフィルター・Lilちゅーぶ）・B&ZAI 3（土曜はナニする!? 沖縄）・HiHi Jets 26。Go!Go!kids は番組・ブログともに店の記録が無く0軒（枠は作らない）。ジュニアCHANNEL の説明文には店名が無い
- 3回目（2026-10-20）: &TEAM 17軒（公式YouTubeの Vlog。店はファンの推しMAP oshito.online で同定）・超ときめき♡宣伝部 9（ヒルナンデス！の吉川ひより・ZIP! の小泉遥香）・NiziU 7（ヒルナンデス！戸越銀座・新大久保）・私立恵比寿中学 2（公式YouTubeの撮影協力）。A.B.C-Z（主な出典がテレ東『ABChanZOO』）と新しい学校のリーダーズ（番組がスタジオ中心）は店が見つからず枠を作らない
- まだ無い人気グループ: A.B.C-Z・CUTIE STREET・CANDY TUNE・新しい学校のリーダーズ・iLiFE!・TXT

## 過去の状況（2026-05-26時点）
- 総店舗数: 820件（kodoku_no_gurume:176 / equal_love:117 / yonino:97 / nogizaka46:79 / snowman:59 / sixtones:49 / heysayjump:48 / notme:39 / kingprince:22 / kamenashi:32 / shiori:29 / neajoy:25 / ginga:12 / naniwa:10 / kamaitachi:10 / hinatazaka46:7 / timelesz:6 / sakurazaka46:3）
- youtube_idあり: ~372件（50%）
- thumbnail_urlあり: 0件（孤独のグルメ追加後に増える予定）
- サムネイルなし: 42件（nogizaka46:12 / sixtones:6 / hinatazaka46:6 / naniwa:5 / ginga:4 / sakurazaka46:3 / snowman:2 / yonino:2 / equal_love:2）← ファンブログ由来で動画特定困難
- QA実施済み（2026-05-25）: description全件あり / 重複なし / 海外店舗6件（意図的）
- デプロイ: GitHub Pages + 独自ドメイン済み（gourmet.oshikatsu-guide.com）
- GA4: 設定済み（G-PFYMG6S0Q1）
- Search Console: 設定済み
- 記事: 9件（よにのちゃんねる中心、浅草クロスグループ記事含む）

## データ収集パイプライン（実績）
- よにのちゃんねる: YouTube API → Gemini抽出 → ジオコーディング → マージ
- Snow Man / なにわ男子: ファンブログスクレイピング → ジオコーディング → マージ
- 亀梨和也: ファンブログスクレイピング → 強化ジオコーディング → マージ
- 乃木坂46: Senu Blog（senublog.com）スクレイピング → 30件 + tabelog matome（matome/3277/ + matome/7804/）+ senublog個別ページ → 計79件
  - tabelog matomeはscrape_tabelog_matome.pyで取得（tabelog JSON-LDから座標取得）
  - senublog個別ページはscrape_nogizaka.py（scrape_senublog_individual関数）で対応
- 中丸雄一銀河チャンネル: hatenablog（8888-info.hatenablog.com）スクレイピング → 12件
- Snow Man（追加）: mom-eat.com スクレイピング（scrape_mom_eat.py）→ +9件（計59件）。29件既存店補完（seating_note/ordered_items付与）
- かまいたち: 動画説明文パース（ロケで行った飲食店まとめ 関西・関東編） + rascalブログ → 10件
- =LOVE / ≠ME / ≒JOY: miruwz7.blog.jp スクレイピング（scrape_miruwz.py） → 181件（equal_love:66 / notme:26 / neajoy:12 + 食品フィルタ補完分77件）
- 孤独のグルメ: goro-tablog.com スクレイピング（scrape_kodoku.py）+ TMDB APIエピソードスチール → 176件
- しおり（なんとなく日常）: 概要欄パース（tabelog URL形式）→ 9件 + ハッシュタグ抽出（extract_shiori_hashtags.py）→ 20件 = 計29件
- **重要**: しおりは概要欄にtabelog URLを入れる動画が少ない。ハッシュタグ抽出（#店名パターン）が主軸。新着動画でも継続抽出可能。
- **重要**: Gemini APIはYouTubeタイトルからの飲食店抽出に向かない。ファンブログスクレイピングが主軸。
- **重要**: miruwz7.blog.jpはJS描画のため CSS セレクタ不可。regex で記事URLを収集すること。
- **重要**: サムネイルなし店舗は登録しない。youtube_id または TMDB等のthumbnail_urlが必須。
- **重要**: ginga（銀河チャンネル）のvisited_dateはファンブログ日付をそのまま使用。scrape_ginga.pyで--year 2025を使うと実際は2024年動画にずれる。日付はチャンネル動画一覧で確認すること（channelId: UCYTrZoOfDgoQo7Bdbttv9qw）。
- King & Prince（当たり前レストラン）: tsuzuki-fam.comスクレイピング。リンクがValueCommerce経由（vc_urlパラメータをdecodeするとtabelog URL取得可能）。住所なし店舗はtabelog JSON-LDで補完。8エピソード（2022-08-13〜2023-05-20）から22件。0903分（4件）はリンクも住所もなく取得不可。

## ロードマップ
1. ✅ MVP作成・デプロイ
2. ✅ 独自ドメイン設定（gourmet.oshikatsu-guide.com）
3. ✅ データ収集パイプライン構築（スクレイピング中心）
4. ✅ GA4 + Google Search Console設定
5. ✅ 対象をアイドルから芸人・YouTuberに拡大（ginga・kamaitachi追加）
6. ✅ ランキングページ新設（/ranking/）
7. 🔄 データ拡充（目標3000件）
8. ✅ ドラマ・映画ソース対応（thumbnail_url / source_type / tmdb_id フィールド追加）
9. 🔄 孤独のグルメ データ収集（scrape_kodoku.py 完成・TMDB_API_KEY取得待ち）
10. ⬜ アフィリエイトリンク整備（食べログ直URL・ホットペッパー）
11. ⬜ 乃木坂46 / 日向坂46 追加ファンブログ発掘
12. ⬜ データ3000件達成
- 新幹線・飛行機＋宿（2026-12-18）: `_includes/travel-pack.html key=<会場>`（楽天トラベル /package/jr/。じゃらんパックの JR＋宿 はバリューコマースの成果の対象外（じゃらんnet・じゃらんパックのどちらのプログラムでも。2026-12-18 確認）なので出さない。じゃらんパックのプログラム（ID 2127356・2026-12-18 提携・LinkSwitch 対応）は飛行機＋宿だけが対象なので、飛行機の会場にだけ「じゃらんパック（飛行機＋宿）」（/dp/?vos=afjadpvczzzzx00000001）。OZmall プレミアム予約（ID 2026062）も2026-12-18 提携（レストラン1件315円・LinkSwitch 対応）。OZmall は2026-12-11 から不正アクセスでサービス停止中なので、再開までリンクは足さない。北海道・四国・九州は ANA楽パック・JAL楽パック、沖縄は飛行機だけ）をホテルのページ（venue_hotels_page.py）と会場ガイドの「泊まる」（venue-stay.html）に。link_place は pack。CD・円盤（2026-12-18）: はじめてのライブのアルバムの章とキテレツの紹介ページに楽天ブックスの検索（buy-box。link_place は buy_box）
- 参戦ガイド・ツアーまとめにも新幹線・飛行機＋宿（2026-12-19）: live_article.py は「泊まる」の章の宿の一覧のあと、tour_hub.py は会場ごとの近い宿のあとに `{% include travel-pack.html key=… %}`。CD・円盤の箱 `_includes/album-buy.html group=…`（楽天ブックスの検索。データ _data/group_album.json＝build_site_data.py が scripts/first_live_data の album と scripts/album_extra.json から作る。作品名を確かめていないグループは「<名前>のCD・Blu-ray・DVDを探す」）を参戦ガイドの「あわせて読みたい」のあと・ツアーまとめの「予習」・紹介ページ（profile）とメンバー別記事（member）の本文の最後（layout が出し、PR表記も自動。本文に箱があるページは出さない）に。CDを出していないグループ（ACEes・B&ZAI）と名前が変わったグループ（関ジャニ∞・KinKi Kids）は album_extra.json に入れない
- リンクの点検（2026-12-20）: 外へのリンクを全部確かめた（内部リンク・PR表記・楽天ID・じゃらんの文字コード・YouTube・ホットペッパー・公式サイト）。直したもの: ①宿の検索（じゃらん・楽天トラベル）で宿が0件になる検索語が136語あった（会場名の「ホールA」「Zepp Shinjuku(TOKYO)」・小さな駅名など）。会場は _data/venues.json の `stay_kw`（実際に宿が出る言葉。例 Zepp Shinjuku→歌舞伎町・東京国際フォーラム ホールA→東京国際フォーラム・代々木第一体育館→原宿）、店は scripts/stay_kw_zero.json の語を飛ばして 駅→市区町村（郡を外した形）→政令市→都道府県。東京の区は「東京都中央区」の形（「中央区」「港」「北」だけだと全国の宿が出る・「大田」は島根県大田市）。表示は「中央区周辺に泊まる」のまま ②「動画を見る」が消えた動画を指していた36軒（source_video_url を youtube_id に合わせた）③ホットペッパーの掲載が終わっていた22軒のリンクと写真を外し、写真のURLが変わっていた17軒を API で取り直した ④公式サイトの移転（日本武道館のコンサートの案内・ヒルナンデス！・ananweb・代々木の設備一覧・SixTONES の公式YouTube @sixtones_official）。新しい店・会場を足したら、宿の検索語が0件にならないか確かめる（じゃらんは「見つかりませんでした」、楽天は「該当する宿泊施設が見つか」）。arsk.jp（倉敷市民会館）は中身があるのに 404 を返すサイトなのでそのまま

- 楽天・バリューコマースの管理画面の確認（2026-12-20、Claude in Chrome）: 楽天は11/20〜12/19で30件・報酬約1万円（未確定。前の28日は7件）、ほとんどが楽天トラベルの宿泊。楽天ブックス・パックはまだ0件。バリューコマースはじゃらんnet 1件だけ。楽天トラベルの JR楽パック（新幹線＋宿）は成果の対象外（ANA楽パック・JAL楽パックは対象、利用金額の1%）と分かったので、travel-pack.html は飛行機で行く会場（北海道・四国・九州・沖縄）にだけ出し、新幹線＋宿のボタンは外した。楽天の数字はアカウント全体（bonsai-collection が3%ほど混ざる）
- 楽天リンクの計測ID（2026-12-26 準備中）: _config.yml の affiliate.rakuten.mid（hotel＝会場のホテルのページ・venue＝会場ガイド・live＝参戦ガイド・ツアーまとめ・はじめてのライブ・shop＝お店・グループ・エリア・read＝そのほか）に名前を入れると、_layouts/default.html がページ全体の楽天リンクに付ける（日付を選ぶ箱は app.js の data-rm）。空なら付かない。2026-12-27 に楽天側で5つ作成（gourmet-hotel=_RTLink172961・venue=2・live=3・shop=4・read=5。値はコードのほうを入れる）。楽天の画面が作るリンクは先頭のコードがサイトの affiliate.rakuten.id と違うので、まず venue だけに付け、楽天のレポートで gourmet-venue にクリックが出るのを確かめてからほかにも付ける。短縮URL（a.r10.to）には計測IDが付かない。計測IDは楽天の「リンク作成」の画面で作ったものを使い、URLの形も楽天が作ったリンクに合わせる。楽天の「注文明細」で計測IDごとの成果が見られる（bonsai-collection と分けるため）
- 楽天トラベルの国内宿泊は、予約の翌々月末日までにチェックアウトした分だけが成果。遠い公演の日の予約は成果にならないことがある
- 近い公演の宿を先に（2026-12-27）: 楽天の成果は翌々月末までに泊まる予約だけなので、近い公演の会場のホテルのページへの入口を増やした。①`_includes/live-more.html`（次のライブの箱とグループのページに「そのあとの公演の宿を探す」3公演）②グループ×エリア・ジャンル別の一覧に、上の1行 `live-slim.html` と、お店の一覧の下に next-live.html（上部のPR表記は自動）③/guide/hotels/ に「公演の日から探す」（_data/live_calendar.json。これから75日の公演）。group_lives.json の l に [5] 宿の数・[6] 表示用の日付。遠い公演のボタンは残す。計測は hotel_open（place: cta / more / slim / calendar。ga4-ui-events.json）
- 足せる商品の調査（2026-12-29）: 楽天トラベルの高速バス（1%）・レンタカー（2%。専用リンク）は今の提携のまま成果になる。JR楽パック赤い風船は楽天アフィリエイトでは対象外だが、リンクシェア（MID 53000）なら1%（旅行の完了後）で対象＝提携できたら travel-pack.html に新幹線＋宿を戻せる。バリューコマースの即時提携（審査なし。2026年6月の公式ページ）: JTB国内旅行・るるぶトラベル 1.9%、アソビュー！・じゃらん遊び体験 3%（JTB の「JR＋宿」が対象かは未確認）。お店の予約（ぐるなび100円・一休1%）は単価が低いので後回し。置き場所: 交通・宿はライブのページ（参戦ガイド・会場ガイド・ホテル）、配信・音楽はグループ・お店のページ。申し込みは運営者がする
- 高速バスの箱（2026-12-30）: `_includes/travel-bus.html key=<会場>`（travel-pack.html の最後から呼ぶ。参戦ガイド・会場ガイド・ホテルのページ。ツアーまとめは会場の数だけ並ぶので出さない）。会場の都道府県に着く／出る路線の一覧（楽天トラベル /bus/a_route_list/a_<県>/・/bus/d_route_list/d_<県>/。成果は利用金額の1%）。県→URLは _data/bus_pref.json（空＝出さない: 沖縄・鹿児島は路線0、北海道は道内だけ）。link_place は bus。レンタカーは「専用のリンク」経由だけが成果（今のリンクの形で数えられるか未確認）なので、楽天の画面で作った専用リンクをもらうまで足さない
- レンタカーの箱と計測ID（2026-12-30）: `_includes/travel-car.html key=<会場>`（travel-pack.html の最後・高速バスのあと。地方の21道県の会場だけ。ツアーまとめには出さない）。レンタカーは専用リンクのコード（_config.yml の affiliate.rakuten.car）で作り、ふつうの affiliate.rakuten.id では作らない。飛び先は /cars/ のまま。link_place は car。楽天のレポートでは計測IDごとのクリック数は見られず、「注文明細」の成果にだけ計測IDが出る。そのため mid は5種類とも入れて、注文明細で確かめる。リンクの確かめ方: hb.afl → pt.afl の転送を追い、アフィリエイトIDの前半が間違っていると楽天のトップに飛ぶ（計測IDは存在しないものでもそのまま開くので、開くことは正しさの証拠にならない）。成果が急に止まったら mid を空に戻す
