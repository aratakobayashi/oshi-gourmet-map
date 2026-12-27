// GA4 と Search Console の数字を取り出して、analytics-out/ に JSON と要約（summary.md）を書く。
// GitHub Actions（.github/workflows/analytics-report.yml）から毎週動かす。結果は Actions の成果物（artifact）として残る。
// 認証：Google Cloud のサービスアカウントの鍵（JSON）を、環境変数 GOOGLE_SA_KEY で受け取る（閲覧だけの権限）
// 外部のライブラリは使わない（Node の crypto で署名して、Google の公式 API を直接呼ぶ）
import { createSign } from 'node:crypto'
import { mkdirSync, writeFileSync } from 'node:fs'

const OUT = 'analytics-out'
const SITE_HOST = 'gourmet.oshikatsu-guide.com'
const MEASUREMENT_ID = 'G-PFYMG6S0Q1'

const key = JSON.parse(process.env.GOOGLE_SA_KEY || '{}')
if (!key.client_email || !key.private_key) {
  console.error('GOOGLE_SA_KEY が登録されていないか、形が正しくありません（サービスアカウントの鍵の JSON をそのまま登録してください）')
  process.exit(1)
}
console.log(`サービスアカウント：${key.client_email}`)

const b64url = s => Buffer.from(s).toString('base64url')

async function accessToken() {
  const now = Math.floor(Date.now() / 1000)
  const header = b64url(JSON.stringify({ alg: 'RS256', typ: 'JWT' }))
  const claim = b64url(JSON.stringify({
    iss: key.client_email,
    scope: 'https://www.googleapis.com/auth/analytics.readonly https://www.googleapis.com/auth/webmasters.readonly',
    aud: 'https://oauth2.googleapis.com/token',
    iat: now,
    exp: now + 3600,
  }))
  const signer = createSign('RSA-SHA256')
  signer.update(`${header}.${claim}`)
  const jwt = `${header}.${claim}.${signer.sign(key.private_key).toString('base64url')}`
  const res = await fetch('https://oauth2.googleapis.com/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer', assertion: jwt }),
  })
  const data = await res.json()
  if (!res.ok) throw new Error(`Google の認証に失敗しました：${JSON.stringify(data)}`)
  return data.access_token
}

const token = await accessToken()
async function api(url, body) {
  const res = await fetch(url, {
    method: body ? 'POST' : 'GET',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(`${res.status} ${url.replace(/\?.*$/, '')}：${data.error?.message ?? JSON.stringify(data).slice(0, 300)}`)
  return data
}

const ymd = d => d.toISOString().slice(0, 10)
const daysAgo = n => ymd(new Date(Date.now() + 9 * 3600e3 - n * 86400e3))
mkdirSync(OUT, { recursive: true })
const save = (name, data) => writeFileSync(`${OUT}/${name}`, JSON.stringify(data, null, 1))
const problems = []
const summary = [`# 推しグルメ巡礼MAPの数字（${daysAgo(0)} 取得）`, '']

// ── GA4 ─────────────────────────────────────────────
async function ga4PropertyId() {
  if (process.env.GA4_PROPERTY_ID) return process.env.GA4_PROPERTY_ID.replace(/\D/g, '')
  // 閲覧できるプロパティから、このサイトの測定IDを持つものを探す
  const sums = await api('https://analyticsadmin.googleapis.com/v1beta/accountSummaries?pageSize=200')
  const props = (sums.accountSummaries ?? []).flatMap(a => a.propertySummaries ?? []).map(p => p.property.split('/')[1])
  for (const id of props) {
    const streams = await api(`https://analyticsadmin.googleapis.com/v1beta/properties/${id}/dataStreams`).catch(() => ({}))
    if ((streams.dataStreams ?? []).some(s => s.webStreamData?.measurementId === MEASUREMENT_ID)) return id
  }
  if (props.length === 1) return props[0]
  throw new Error(`GA4 のプロパティが見つかりません（閲覧できるプロパティ：${props.join(', ') || 'なし'}）。GA4 にサービスアカウントを招待したか確かめてください`)
}

function rows(report) {
  const dims = (report.dimensionHeaders ?? []).map(h => h.name)
  const mets = (report.metricHeaders ?? []).map(h => h.name)
  return (report.rows ?? []).map(r => Object.fromEntries([
    ...dims.map((d, i) => [d, r.dimensionValues[i].value]),
    ...mets.map((m, i) => [m, Number(r.metricValues[i].value)]),
  ]))
}

try {
  const pid = await ga4PropertyId()
  console.log(`GA4 プロパティ：${pid}`)
  const run = body => api(`https://analyticsdata.googleapis.com/v1beta/properties/${pid}:runReport`, body).then(rows)
  const cur = { startDate: '28daysAgo', endDate: 'yesterday' }
  const prev = { startDate: '56daysAgo', endDate: '29daysAgo' }

  const totals = await run({ dateRanges: [cur, prev], metrics: [{ name: 'activeUsers' }, { name: 'sessions' }, { name: 'screenPageViews' }, { name: 'engagementRate' }] })
  save('ga4-totals.json', totals)
  const daily = await run({ dateRanges: [{ startDate: '90daysAgo', endDate: 'yesterday' }], dimensions: [{ name: 'date' }], metrics: [{ name: 'activeUsers' }, { name: 'sessions' }], orderBys: [{ dimension: { dimensionName: 'date' } }], limit: 100 })
  save('ga4-daily.json', daily)
  const pages = await run({ dateRanges: [cur], dimensions: [{ name: 'pagePath' }], metrics: [{ name: 'screenPageViews' }, { name: 'activeUsers' }, { name: 'userEngagementDuration' }], orderBys: [{ metric: { metricName: 'screenPageViews' }, desc: true }], limit: 300 })
  save('ga4-pages.json', pages)
  const channels = await run({ dateRanges: [cur, prev], dimensions: [{ name: 'sessionDefaultChannelGroup' }], metrics: [{ name: 'sessions' }], orderBys: [{ metric: { metricName: 'sessions' }, desc: true }] })
  save('ga4-channels.json', channels)
  const landing = await run({ dateRanges: [cur], dimensions: [{ name: 'landingPage' }, { name: 'sessionDefaultChannelGroup' }], metrics: [{ name: 'sessions' }], orderBys: [{ metric: { metricName: 'sessions' }, desc: true }], limit: 300 })
  save('ga4-landing.json', landing)
  const events = await run({ dateRanges: [cur, prev], dimensions: [{ name: 'eventName' }], metrics: [{ name: 'eventCount' }], orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 100 })
  save('ga4-events.json', events)
  const devices = await run({ dateRanges: [cur], dimensions: [{ name: 'deviceCategory' }], metrics: [{ name: 'sessions' }] })
  save('ga4-devices.json', devices)
  // 広告リンクのクリック：どのページから（click_place などはカスタム定義が登録されていれば取れる）
  const affPages = await run({ dateRanges: [cur], dimensions: [{ name: 'pagePath' }], metrics: [{ name: 'eventCount' }], dimensionFilter: { filter: { fieldName: 'eventName', stringFilter: { value: 'affiliate_click' } } }, orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 200 })
  save('ga4-affiliate-pages.json', affPages)
  // 宿・予約のリンクのクリック：リンク先のドメイン別（楽天・じゃらん・一休は収益あり。食べログ・ホットペッパーは収益なし）。linkDomain は GA4 にもともとある項目
  const affDomain = await run({ dateRanges: [cur, prev], dimensions: [{ name: 'linkDomain' }], metrics: [{ name: 'eventCount' }, { name: 'totalUsers' }], dimensionFilter: { filter: { fieldName: 'eventName', stringFilter: { value: 'affiliate_click' } } }, orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 50 })
  save('ga4-affiliate-domain.json', affDomain)
  const affDomainPage = await run({ dateRanges: [cur], dimensions: [{ name: 'linkDomain' }, { name: 'pagePath' }], metrics: [{ name: 'eventCount' }, { name: 'totalUsers' }], dimensionFilter: { filter: { fieldName: 'eventName', stringFilter: { value: 'affiliate_click' } } }, orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 500 })
  save('ga4-affiliate-domain-page.json', affDomainPage)
  // 楽天トラベルへのクリックを1回ずつ（日時・ページ・リンクの文字＝宿の名前）。楽天の管理画面の予約日時と突き合わせて、どの会場の宿かの見当をつける
  try {
    const rakutenClicks = await run({ dateRanges: [{ startDate: '35daysAgo', endDate: 'today' }], dimensions: [{ name: 'dateHourMinute' }, { name: 'pagePath' }, { name: 'linkText' }], metrics: [{ name: 'eventCount' }], dimensionFilter: { andGroup: { expressions: [{ filter: { fieldName: 'eventName', stringFilter: { value: 'affiliate_click' } } }, { filter: { fieldName: 'linkDomain', stringFilter: { matchType: 'CONTAINS', value: 'rakuten' } } }] } }, orderBys: [{ dimension: { dimensionName: 'dateHourMinute' } }], limit: 5000 })
    save('ga4-rakuten-clicks.json', rakutenClicks)
  } catch (e) {
    problems.push('楽天へのクリックの日時の一覧は取れませんでした')
  }
  // ホテルのページ（/guide/<会場>/hotels/）に、どこから来たか
  // GA4 の landingPage・pagePath は最後の / がないことがある（/guide/tokyo-dome/hotels）ので、/ はあってもなくても当てる
  const hotelFilter = field => ({ filter: { fieldName: field, stringFilter: { matchType: 'FULL_REGEXP', value: '/guide/[^/]+/hotels/?' } } })
  const hotelLanding = await run({ dateRanges: [cur], dimensions: [{ name: 'landingPage' }, { name: 'sessionSourceMedium' }], metrics: [{ name: 'sessions' }], dimensionFilter: hotelFilter('landingPage'), orderBys: [{ metric: { metricName: 'sessions' }, desc: true }], limit: 500 })
  save('ga4-hotels-landing.json', hotelLanding)
  // ホテルのページごとの表示（ga4-pages.json は上位300ページだけなので、ホテルのページは別に取る）
  const hotelPages = await run({ dateRanges: [cur, prev], dimensions: [{ name: 'pagePath' }], metrics: [{ name: 'screenPageViews' }, { name: 'totalUsers' }], dimensionFilter: hotelFilter('pagePath'), orderBys: [{ metric: { metricName: 'screenPageViews' }, desc: true }], limit: 500 })
  save('ga4-hotels-pages.json', hotelPages)
  // ── 使われ方（2026-12-16〜。UI/UX の改善の前後を比べるため） ──
  // ページの種類（URL から）。店のページは /shops/<店>/、/shops/ は探す
  const kindOf = p => {
    p = (p || '/').replace(/\?.*$/, '')
    if (!p.endsWith('/')) p += '/'
    if (p === '/') return 'top'
    if (p === '/shops/') return 'explore'
    if (/^\/shops\/[^/]+\/$/.test(p)) return 'shop'
    if (/^\/groups\/[^/]+\/[^/]+\/$/.test(p) || p.startsWith('/area/')) return 'area'
    if (p.startsWith('/groups/')) return 'group'
    if (p.startsWith('/list/')) return 'list'
    if (p.endsWith('/hotels/')) return 'hotels'
    if (p.startsWith('/guide/')) return 'guide'
    if (p.startsWith('/articles/')) return 'article'
    return 'other'
  }
  // 入口のページごとの直帰率・エンゲージメント率・平均のセッション時間・1回に見たページ数
  const landingQ = await run({ dateRanges: [cur], dimensions: [{ name: 'landingPage' }], metrics: [{ name: 'sessions' }, { name: 'engagementRate' }, { name: 'bounceRate' }, { name: 'averageSessionDuration' }, { name: 'screenPageViewsPerSession' }], orderBys: [{ metric: { metricName: 'sessions' }, desc: true }], limit: 2000 })
  save('ga4-landing-quality.json', landingQ)
  // 最後まで読まれたか（GA4 の拡張計測の scroll＝ページの90%まで）。ページの表示回数と比べる
  const scrolls = await run({ dateRanges: [cur], dimensions: [{ name: 'pagePath' }], metrics: [{ name: 'eventCount' }], dimensionFilter: { filter: { fieldName: 'eventName', stringFilter: { value: 'scroll' } } }, orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 2000 })
  save('ga4-scroll-pages.json', scrolls)
  const allPages = await run({ dateRanges: [cur], dimensions: [{ name: 'pagePath' }], metrics: [{ name: 'screenPageViews' }, { name: 'activeUsers' }, { name: 'userEngagementDuration' }], orderBys: [{ metric: { metricName: 'screenPageViews' }, desc: true }], limit: 20000 })
  // 一覧の操作と、どこから店のページを開いたか（assets/js/app.js の track。2026-12-16〜）
  const UI_EVENTS = ['list_more', 'list_sort', 'list_member', 'list_filter', 'list_search', 'shop_open', 'chapter_bar', 'hotel_open']
  const uiEvents = await run({ dateRanges: [cur], dimensions: [{ name: 'eventName' }, { name: 'pagePath' }], metrics: [{ name: 'eventCount' }, { name: 'totalUsers' }], dimensionFilter: { filter: { fieldName: 'eventName', inListFilter: { values: UI_EVENTS } } }, orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 2000 })
  save('ga4-ui-events.json', uiEvents)
  try {
    const r = await run({ dateRanges: [cur], dimensions: [{ name: 'eventName' }, { name: 'customEvent:place' }], metrics: [{ name: 'eventCount' }], dimensionFilter: { filter: { fieldName: 'eventName', inListFilter: { values: UI_EVENTS } } }, orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 200 })
    save('ga4-ui-place.json', r)
  } catch (e) {
    problems.push('GA4 のカスタム定義「place」が未登録のため、一覧の操作・店を開いた場所の内訳は取れませんでした（イベントの数はページ別に取れています）')
  }
  // 種類ごとにまとめる
  const types = {}
  const T = k => (types[k] ??= { landingSessions: 0, engaged: 0, bounced: 0, durSum: 0, pvSum: 0, views: 0, users: 0, engagementSec: 0, scrolls: 0, uiEvents: {} })
  for (const r of landingQ) {
    const t = T(kindOf(r.landingPage))
    t.landingSessions += r.sessions; t.engaged += r.engagementRate * r.sessions; t.bounced += r.bounceRate * r.sessions
    t.durSum += r.averageSessionDuration * r.sessions; t.pvSum += r.screenPageViewsPerSession * r.sessions
  }
  for (const r of allPages) { const t = T(kindOf(r.pagePath)); t.views += r.screenPageViews; t.users += r.activeUsers; t.engagementSec += r.userEngagementDuration }
  for (const r of scrolls) T(kindOf(r.pagePath)).scrolls += r.eventCount
  for (const r of uiEvents) { const u = T(kindOf(r.pagePath)).uiEvents; u[r.eventName] = (u[r.eventName] ?? 0) + r.eventCount }
  const typeRows = Object.entries(types).map(([k, t]) => ({
    type: k, landingSessions: t.landingSessions,
    engagementRate: t.landingSessions ? +(t.engaged / t.landingSessions).toFixed(3) : null,
    bounceRate: t.landingSessions ? +(t.bounced / t.landingSessions).toFixed(3) : null,
    avgSessionSec: t.landingSessions ? Math.round(t.durSum / t.landingSessions) : null,
    pagesPerSession: t.landingSessions ? +(t.pvSum / t.landingSessions).toFixed(2) : null,
    views: t.views, engagementSecPerUser: t.users ? Math.round(t.engagementSec / t.users) : null,
    scrollRate: t.views ? +(t.scrolls / t.views).toFixed(3) : null, uiEvents: t.uiEvents,
  })).sort((a, b) => b.views - a.views)
  save('ga4-page-types.json', typeRows)
  // 日別×ページの種類（画面の直しの前後を日付で分けて比べるため。2026-12-18〜）
  try {
    const dq = await run({ dateRanges: [{ startDate: '35daysAgo', endDate: 'yesterday' }], dimensions: [{ name: 'date' }, { name: 'landingPage' }], metrics: [{ name: 'sessions' }, { name: 'engagementRate' }, { name: 'bounceRate' }, { name: 'averageSessionDuration' }, { name: 'screenPageViewsPerSession' }], limit: 50000 })
    const dd = {}
    for (const r of dq) {
      const k = `${r.date}|${kindOf(r.landingPage)}`
      const t = (dd[k] ??= { s: 0, e: 0, b: 0, d: 0, p: 0 })
      t.s += r.sessions; t.e += r.engagementRate * r.sessions; t.b += r.bounceRate * r.sessions
      t.d += r.averageSessionDuration * r.sessions; t.p += r.screenPageViewsPerSession * r.sessions
    }
    save('ga4-page-types-daily.json', Object.entries(dd).map(([k, t]) => {
      const [date, type] = k.split('|')
      return { date, type, landingSessions: t.s, engagementRate: +(t.e / t.s).toFixed(3), bounceRate: +(t.b / t.s).toFixed(3),
        avgSessionSec: Math.round(t.d / t.s), pagesPerSession: +(t.p / t.s).toFixed(2) }
    }).sort((a, b) => a.date.localeCompare(b.date) || a.type.localeCompare(b.type)))
    const de = await run({ dateRanges: [{ startDate: '35daysAgo', endDate: 'yesterday' }], dimensions: [{ name: 'date' }, { name: 'eventName' }, { name: 'pagePath' }], metrics: [{ name: 'eventCount' }], dimensionFilter: { filter: { fieldName: 'eventName', inListFilter: { values: UI_EVENTS } } }, limit: 50000 })
    const ed = {}
    for (const r of de) { const k = `${r.date}|${kindOf(r.pagePath)}|${r.eventName}`; ed[k] = (ed[k] ?? 0) + r.eventCount }
    save('ga4-ui-events-daily.json', Object.entries(ed).map(([k, n]) => { const [date, type, event] = k.split('|'); return { date, type, event, count: n } }))
  } catch (e) {
    problems.push('日別×ページの種類の数字は取れませんでした')
  }

  const sources = await run({ dateRanges: [cur], dimensions: [{ name: 'sessionSourceMedium' }], metrics: [{ name: 'sessions' }, { name: 'activeUsers' }], orderBys: [{ metric: { metricName: 'sessions' }, desc: true }], limit: 50 })
  save('ga4-sources.json', sources)
  // どの箱で押されたか（link_place）・どのサービスか（aff_service）。GA4 のカスタム定義に登録されていれば取れる
  for (const dim of ['link_place', 'aff_service']) {
    try {
      const r = await run({ dateRanges: [cur], dimensions: [{ name: `customEvent:${dim}` }], metrics: [{ name: 'eventCount' }], dimensionFilter: { filter: { fieldName: 'eventName', stringFilter: { value: 'affiliate_click' } } }, orderBys: [{ metric: { metricName: 'eventCount' }, desc: true }], limit: 100 })
      save(`ga4-affiliate-${dim}.json`, r)
    } catch (e) {
      problems.push(`GA4 のカスタム定義「${dim}」が未登録のため、広告クリックの内訳（${dim}）は取れませんでした`)
    }
  }

  summary.push('## GA4（直近28日）', '')
  if (totals.length) {
    const c = totals.find(r => r.dateRange === 'date_range_0') ?? totals[0]
    const p = totals.find(r => r.dateRange === 'date_range_1')
    const pct = (a, b) => (b ? `${a >= b ? '+' : ''}${Math.round(((a - b) / b) * 100)}%` : '—')
    summary.push(`- ユーザー：${c.activeUsers.toLocaleString()}（前の28日 ${p ? pct(c.activeUsers, p.activeUsers) : '—'}）`)
    summary.push(`- セッション：${c.sessions.toLocaleString()}（${p ? pct(c.sessions, p.sessions) : '—'}）`)
    summary.push(`- 表示回数：${c.screenPageViews.toLocaleString()}（${p ? pct(c.screenPageViews, p.screenPageViews) : '—'}）`)
  }
  summary.push('', '### よく見られたページ（上位15）', '')
  pages.slice(0, 15).forEach(r => summary.push(`- ${r.pagePath}：${r.screenPageViews.toLocaleString()}`))
  summary.push('', '### ページの種類ごとの使われ方', '', '| 種類 | 入口のセッション | エンゲージメント率 | 直帰率 | 平均セッション | 1回のページ数 | 1人あたりの滞在 | 最後まで（90%） |', '|---|---|---|---|---|---|---|---|')
  const P = x => (x == null ? '—' : `${Math.round(x * 100)}%`)
  typeRows.forEach(r => summary.push(`| ${r.type} | ${r.landingSessions.toLocaleString()} | ${P(r.engagementRate)} | ${P(r.bounceRate)} | ${r.avgSessionSec ?? '—'}秒 | ${r.pagesPerSession ?? '—'} | ${r.engagementSecPerUser ?? '—'}秒 | ${P(r.scrollRate)} |`))
  const uiTotal = {}
  uiEvents.forEach(r => { uiTotal[r.eventName] = (uiTotal[r.eventName] ?? 0) + r.eventCount })
  summary.push('', '### 一覧の操作・店を開いた回数', '')
  Object.keys(uiTotal).length ? Object.entries(uiTotal).forEach(([k, v]) => summary.push(`- ${k}：${v.toLocaleString()}`)) : summary.push('- まだ記録がありません（2026-12-16 から記録）')
  summary.push('', '### 流入元（セッション）', '')
  channels.filter(r => (r.dateRange ?? 'date_range_0') === 'date_range_0').forEach(r => summary.push(`- ${r.sessionDefaultChannelGroup}：${r.sessions.toLocaleString()}`))
  summary.push('', '### 宿・予約のリンクのクリック（リンク先のドメイン別・直近28日）', '')
  affDomain.filter(r => (r.dateRange ?? 'date_range_0') === 'date_range_0').slice(0, 10).forEach(r => summary.push(`- ${r.linkDomain || '(不明)'}：${r.eventCount}回・${r.totalUsers}人`))
  summary.push('', '### 広告リンクのクリックが多いページ（上位10）', '')
  affPages.slice(0, 10).forEach(r => summary.push(`- ${r.pagePath}：${r.eventCount}`))
  // ホテルのページ：表示・入口の参照元・楽天へのクリック
  const cur0 = r => (r.dateRange ?? 'date_range_0') === 'date_range_0'
  const hv = hotelPages.filter(cur0), hvp = hotelPages.filter(r => r.dateRange === 'date_range_1')
  const tot = (a, k) => a.reduce((x, r) => x + (r[k] || 0), 0)
  const src = {}
  hotelLanding.forEach(r => { src[r.sessionSourceMedium] = (src[r.sessionSourceMedium] || 0) + r.sessions })
  const isHotel = p => /^\/guide\/[^/]+\/hotels\/?$/.test((p || '').replace(/\?.*$/, ''))
  const hotelAff = affDomainPage.filter(r => isHotel(r.pagePath))
  summary.push('', '### ホテルのページ（/guide/<会場>/hotels/）', '')
  summary.push(`- 表示：${tot(hv, 'screenPageViews').toLocaleString()}（前の28日 ${tot(hvp, 'screenPageViews').toLocaleString()}）・${hv.length}ページ`)
  summary.push(`- 入口のセッション：${tot(hotelLanding, 'sessions').toLocaleString()}`)
  summary.push(`- 楽天へのクリック：${tot(hotelAff.filter(r => /rakuten/.test(r.linkDomain || '')), 'eventCount').toLocaleString()}（宿・予約のリンク全体 ${tot(hotelAff, 'eventCount').toLocaleString()}）`)
  summary.push('', '入口の参照元（上位8）：', '')
  Object.entries(src).sort((a, b) => b[1] - a[1]).slice(0, 8).forEach(([k, v]) => summary.push(`- ${k}：${v}`))
  summary.push('', '表示の多いホテルのページ（上位10）：', '')
  hv.slice(0, 10).forEach(r => summary.push(`- ${r.pagePath}：${r.screenPageViews}`))
  summary.push('')
} catch (e) {
  problems.push(`GA4：${e.message}`)
}

// ── Search Console ─────────────────────────────────────
try {
  const sites = (await api('https://www.googleapis.com/webmasters/v3/sites')).siteEntry ?? []
  const site = (process.env.GSC_SITE || '').trim()
    || sites.find(s => s.siteUrl === `sc-domain:${SITE_HOST}`)?.siteUrl
    || sites.find(s => s.siteUrl.includes(SITE_HOST))?.siteUrl
  if (!site) throw new Error(`Search Console のプロパティが見つかりません（閲覧できるもの：${sites.map(s => s.siteUrl).join(', ') || 'なし'}）。Search Console にサービスアカウントを招待したか確かめてください`)
  console.log(`Search Console：${site}`)
  const q = body => api(`https://www.googleapis.com/webmasters/v3/sites/${encodeURIComponent(site)}/searchAnalytics/query`, body).then(d => d.rows ?? [])
  // Search Console は2〜3日遅れて数字が入るため、3日前までの28日間
  const cur = { startDate: daysAgo(30), endDate: daysAgo(3) }
  const prev = { startDate: daysAgo(58), endDate: daysAgo(31) }
  const flat = (list, dims) => list.map(r => ({ ...Object.fromEntries(dims.map((d, i) => [d, r.keys[i]])), clicks: r.clicks, impressions: r.impressions, ctr: Math.round(r.ctr * 10000) / 100, position: Math.round(r.position * 10) / 10 }))

  const queries = flat(await q({ ...cur, dimensions: ['query'], rowLimit: 5000 }), ['query'])
  save('gsc-queries.json', queries)
  const pages = flat(await q({ ...cur, dimensions: ['page'], rowLimit: 5000 }), ['page'])
  save('gsc-pages.json', pages)
  const pagesPrev = flat(await q({ ...prev, dimensions: ['page'], rowLimit: 1000 }), ['page'])
  save('gsc-pages-prev.json', pagesPrev)
  const queryPage = flat(await q({ ...cur, dimensions: ['query', 'page'], rowLimit: 25000 }), ['query', 'page'])
  save('gsc-query-page.json', queryPage)
  const daily = flat(await q({ startDate: daysAgo(93), endDate: daysAgo(3), dimensions: ['date'], rowLimit: 100 }), ['date'])
  save('gsc-daily.json', daily)
  const devices = flat(await q({ ...cur, dimensions: ['device'] }), ['device'])
  save('gsc-devices.json', devices)

  const sum = list => list.reduce((a, r) => ({ clicks: a.clicks + r.clicks, impressions: a.impressions + r.impressions }), { clicks: 0, impressions: 0 })
  const c = sum(pages), p = sum(pagesPrev)
  summary.push(`## Search Console（${cur.startDate}〜${cur.endDate}）`, '')
  summary.push(`- クリック：${c.clicks.toLocaleString()}（前の28日 ${p.clicks.toLocaleString()}）`)
  summary.push(`- 表示回数：${c.impressions.toLocaleString()}（前の28日 ${p.impressions.toLocaleString()}）`)
  summary.push('', '### クリックの多い検索語（上位20）', '')
  queries.slice(0, 20).forEach(r => summary.push(`- ${r.query}：クリック ${r.clicks}・表示 ${r.impressions}・順位 ${r.position}`))
  summary.push('', '### 「ホテル・宿」を含む検索語（上位20）', '')
  queries.filter(r => /ホテル|宿泊|泊ま|hotel/i.test(r.query)).slice(0, 20).forEach(r => summary.push(`- ${r.query}：クリック ${r.clicks}・表示 ${r.impressions}・順位 ${r.position}`))
  // ホテルのページの検索での位置（目標：平均順位を8位以内に）
  const hp = pages.filter(r => /\/guide\/[^/]+\/hotels\/?$/.test(r.page))
  const hpImp = hp.reduce((a, r) => a + r.impressions, 0)
  const hpPos = hpImp ? Math.round(hp.reduce((a, r) => a + r.position * r.impressions, 0) / hpImp * 10) / 10 : '—'
  summary.push('', '### ホテルのページの検索（表示で重みをつけた平均順位）', '')
  summary.push(`- ${hp.length}ページ：クリック ${hp.reduce((a, r) => a + r.clicks, 0)}・表示 ${hpImp.toLocaleString()}・平均順位 ${hpPos}`)
  hp.sort((a, b) => b.impressions - a.impressions).slice(0, 15).forEach(r => summary.push(`- ${r.page.replace(/^https?:\/\/[^/]+/, '')}：表示 ${r.impressions}・クリック ${r.clicks}・順位 ${r.position}`))
  summary.push('', '### 表示は多いのにクリックが少ない検索語（伸びしろ）', '')
  queries.filter(r => r.impressions >= 100 && r.ctr < 2).sort((a, b) => b.impressions - a.impressions).slice(0, 20)
    .forEach(r => summary.push(`- ${r.query}：表示 ${r.impressions}・クリック率 ${r.ctr}%・順位 ${r.position}`))
  summary.push('', '### 順位 8〜20位（もう少しで上位）', '')
  queries.filter(r => r.position >= 8 && r.position <= 20 && r.impressions >= 30).sort((a, b) => b.impressions - a.impressions).slice(0, 20)
    .forEach(r => summary.push(`- ${r.query}：順位 ${r.position}・表示 ${r.impressions}`))
  summary.push('')
} catch (e) {
  problems.push(`Search Console：${e.message}`)
}

if (problems.length) summary.push('## 取れなかったもの', '', ...problems.map(p => `- ${p}`), '')
writeFileSync(`${OUT}/summary.md`, summary.join('\n'))
console.log(summary.join('\n'))
// 両方とも取れなかったときだけ失敗にする
if (problems.some(p => p.startsWith('GA4：')) && problems.some(p => p.startsWith('Search Console：'))) process.exit(1)
