/* 推しグルメ巡礼MAP 共通スクリプト（保存・動画・地図・共有）。全ページで defer 読み込み */
(function () {
  'use strict';
  var BASE = window.BASE || '';

  // ---------- 保存（localStorage 'fav_shops' に店舗IDの配列） ----------
  function favs() {
    try { return JSON.parse(localStorage.getItem('fav_shops') || '[]'); } catch (e) { return []; }
  }
  function setFavs(list) {
    try { localStorage.setItem('fav_shops', JSON.stringify(list)); } catch (e) {}
  }
  function paintFav(btn, on) {
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    var t = btn.querySelector('[data-fav-text]') || btn.querySelector('span');
    if (t) t.textContent = on ? (btn.dataset.onText || '保存済') : (btn.dataset.offText || '保存');
  }
  window.paintFavs = function (root) {
    var saved = favs();
    (root || document).querySelectorAll('[data-fav]').forEach(function (b) {
      paintFav(b, saved.indexOf(b.dataset.fav) > -1);
    });
  };
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-fav]');
    if (!b) return;
    e.preventDefault();
    var id = b.dataset.fav, saved = favs(), i = saved.indexOf(id);
    if (i > -1) saved.splice(i, 1); else saved.push(id);
    setFavs(saved);
    document.querySelectorAll('[data-fav="' + id + '"]').forEach(function (x) { paintFav(x, i < 0); });
  });

  // ---------- 店舗の行（_includes/row.html と同じ形。data/explore.json の1件から作る） ----------
  var I = { id: 0, n: 1, u: 2, g: 3, gr: 4, p: 5, c: 6, st: 7, w: 8, la: 9, ln: 10, v: 11, t: 12, r: 13, m: 14, src: 15, d: 16, x: 17, sp: 18, a: 19, pk: 20 };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var GIX = function () { return window.GIX || {}; }, GEN = function () { return window.GENRES || {}; };
  function genreLabel(g) { return GEN()[g] ? GEN()[g].label : g; }
  function thumb(r) {
    var gi = GIX()[r[I.gr][0]] || {};
    if (r[I.v]) return '<div class="thumb"><img src="https://i.ytimg.com/vi_webp/' + r[I.v] + '/mqdefault.webp" alt="" width="320" height="180" loading="lazy" decoding="async"></div>';
    if (r[I.t] && !r[I.sp]) return '<div class="thumb"><img src="' + esc(r[I.t]) + '" alt="" width="300" height="200" loading="lazy" decoding="async"></div>';
    // ジャンルの料理のイラスト（_includes/thumb.html と同じ形）
    var g = r[I.a] || 'others';
    return '<div class="thumb thumb--art" style="--g:' + (gi.c || '#9a8f80') + '"><img src="' + BASE + '/assets/img/genre/' + g + '.svg" alt="" width="160" height="120" loading="lazy" decoding="async"></div>';
  }
  function meta(r) {
    var gi = GIX()[r[I.gr][0]] || {};
    return '<p class="card__meta"><span class="dot"></span>' + esc(gi.l || r[I.gr][0]) + '・' + esc(genreLabel(r[I.g])) + '</p>';
  }
  function row(r) {
    var gi = GIX()[r[I.gr][0]] || {};
    var mem = r[I.m].slice(0, 2).join('・');
    return '<div class="row" style="--g:' + (gi.c || '#9a8f80') + '">' + thumb(r) +
      '<div class="row__body">' + meta(r) +
      '<a class="row__name" href="' + BASE + '/shops/' + (r[I.u] || r[I.id]) + '/">' + esc(r[I.n]) + '</a>' +
      '<p class="card__st">' + esc(r[I.st] || r[I.p]) + (mem ? '・' + esc(mem) : '') + '</p>' +
      '<p class="row__tags">' + (r[I.x] ? '<span class="badge badge--closed">閉店</span>' : '') + (r[I.r] ? '<span class="badge--ok badge">予約可</span>' : '') + (r[I.src] ? '<span class="row__src">' + esc(r[I.src]) + '</span>' : '') + '<span class="row__go">詳しく<span aria-hidden="true"> ›</span></span></p>' +
      '</div><button type="button" class="fav-btn" data-fav="' + esc(r[I.id]) + '" aria-pressed="false" aria-label="' + esc(r[I.n]) + 'を保存"><span>保存</span></button></div>';
  }
  // 並び替え（閉店は最後）。how: pick（写真のある店を先に・新しい順） / new / video / book / name
  function sortRows(rows, how) {
    var cmpNew = function (a, b) { return (b[I.d] > a[I.d]) - (b[I.d] < a[I.d]) || (!!b[I.v]) - (!!a[I.v]); };
    var f = {
      pick: function (a, b) { return (!!a[I.a]) - (!!b[I.a]) || cmpNew(a, b); },
      new: cmpNew,
      video: function (a, b) { return (!!b[I.v]) - (!!a[I.v]) || cmpNew(a, b); },
      book: function (a, b) { return b[I.r] - a[I.r] || cmpNew(a, b); },
      name: function (a, b) { return a[I.n].localeCompare(b[I.n], 'ja'); }
    }[how] || cmpNew;
    return rows.sort(function (a, b) { return a[I.x] - b[I.x] || f(a, b); });
  }
  var dataReady = null;
  function loadData() {
    if (!dataReady) dataReady = fetch(BASE + '/data/explore.json').then(function (r) { return r.json(); });
    return dataReady;
  }
  window.shopUI = { I: I, esc: esc, thumb: thumb, meta: meta, row: row, favs: favs, sort: sortRows, load: loadData };

  // ---------- 使われ方を GA4 に記録（2026-12-16〜。一覧の操作と、どこから店のページを開いたか）。名前は scripts/analytics/report.mjs の UI_EVENTS ----------
  var pageType = (function (p) {
    if (p === '/') return 'top';
    if (p === '/shops/') return 'explore';
    if (/^\/shops\/[^/]+\/$/.test(p)) return 'shop';
    return p.split('/')[1] || 'other';
  })(location.pathname);
  window.track = function (name, params) {
    if (typeof window.gtag !== 'function') return;
    params = params || {};
    params.page_type = pageType;
    window.gtag('event', name, params);
  };
  document.addEventListener('click', function (e) {
    var a = e.target.closest('a[href]');
    if (!a || a.hostname !== location.hostname || !/^\/shops\/[^/]+\/$/.test(a.pathname) || a.pathname === location.pathname) return;
    // どの部品から開いたか（同じ推しのほかの店・行・カード・小さいカード・まとめ記事の行・はじめての3軒・近くの店・地図・そのほか）
    var place = a.closest('#place') ? 'place' : a.closest('.same') ? 'same' : a.closest('.wr') ? 'matome_row' : a.closest('.pick') ? 'pick' : a.closest('.leaflet-container, .map') ? 'map'
      : a.closest('.nearby, [data-nearby]') ? 'nearby' : a.closest('.row') ? 'row' : a.closest('.card') ? 'card'
      : a.closest('.mini') ? 'mini' : 'other';
    window.track('shop_open', { place: place });
  });
  // 会場の近くのホテルのページを開いた入口（cta＝大きな箱・more＝そのあとの公演・slim＝一覧の上の1行・calendar＝公演の日から探す）
  document.addEventListener('click', function (e) {
    var a = e.target.closest('a[data-hopen]');
    if (a) window.track('hotel_open', { place: a.getAttribute('data-hopen') });
  });

  // ---------- 外部の予約・宿・広告リンクのクリックを GA4 に記録（どのページのどのボタンが押されたか） ----------
  document.addEventListener('click', function (e) {
    var a = e.target.closest('a[data-aff], a[rel~="sponsored"]');
    if (!a || typeof window.gtag !== 'function') return;
    var svc = a.getAttribute('data-aff') || (/a8\.net/.test(a.href) ? 'a8' : /moshimo/.test(a.href) ? 'moshimo' : 'other');
    window.gtag('event', 'affiliate_click', {
      aff_service: svc,
      link_text: (a.textContent || '').trim().slice(0, 40),
      link_domain: a.hostname,
      page_type: location.pathname.split('/')[1] || 'top',
      // ページのどの箱で押されたか（宿の一覧・上部の泊まる・本文の泊まる・お店の行・店舗ページの「この店に行くなら」）
      link_place: a.closest('.ssearch') ? 'stay_search' : a.closest('.sdates') ? 'stay_dates' : a.closest('.vhotels') ? 'hotel_list' : a.closest('.stay-in--top') ? 'stay_top'
        : a.closest('.bus') ? 'bus' : a.closest('.car') ? 'car' : a.closest('.pack') ? 'pack' : a.closest('.stay-in, .post-stay') ? 'stay' : a.closest('.wr, .row') ? 'shop_row' : a.closest('.buybox') ? 'buy_box'
        : a.closest('.shop') ? 'shop_page' : 'other'
    });
  });

  // ---------- 日付を選んで空室を探す（_includes/stay-search.html）: 選んだ日・泊数・人数で楽天トラベルの空室検索のリンクを作り直す ----------
  document.querySelectorAll('.ssearch').forEach(function (box) {
    var a = box.querySelector('.ssearch__btn'), di = box.querySelector('[name=d]');
    if (!a || !di) return;
    var pad = function (n) { return ('0' + n).slice(-2); };
    var iso = function (t) { return t.getFullYear() + '-' + pad(t.getMonth() + 1) + '-' + pad(t.getDate()); };
    var now = new Date(), today = iso(now);
    di.min = today;
    if (!di.value || di.value < today) { var t = new Date(now.getTime() + 14 * 864e5); di.value = iso(t); }
    var rid = box.getAttribute('data-rid'), rm = box.getAttribute('data-rm') || '';
    var build = function () {
      var v = di.value || today, n = +box.querySelector('[name=n]').value || 1, p = +box.querySelector('[name=p]').value || 1;
      var c1 = new Date(v + 'T00:00:00'), c2 = new Date(c1.getTime() + n * 864e5 + 36e5);
      var q = 'f_nen1=' + c1.getFullYear() + '&f_tuki1=' + (c1.getMonth() + 1) + '&f_hi1=' + c1.getDate()
        + '&f_nen2=' + c2.getFullYear() + '&f_tuki2=' + (c2.getMonth() + 1) + '&f_hi2=' + c2.getDate()
        + '&f_heya_su=1&f_otona_su=' + p + '&f_s1=0&f_s2=0&f_y1=0&f_y2=0&f_y3=0&f_y4=0&f_no=' + encodeURIComponent(box.getAttribute('data-no'))
        + '&f_image=1&f_hyoji=30&f_dai=japan&f_sort=hotel&f_teikei=';
      var u = 'https://search.travel.rakuten.co.jp/ds/vacant/searchVacant?' + q;
      a.href = rid ? 'https://hb.afl.rakuten.co.jp/hgc/' + rid + '/' + rm + '?pc=' + encodeURIComponent(u) + '&m=' + encodeURIComponent(u) : u;
    };
    box.addEventListener('change', build);
    build();
  });

  // ---------- 公演の参戦ガイド: 公演までの日数（<p class="live-cd" data-d="初日" data-e="最終日">。JSなしでは日程のまま） ----------
  var cd = document.querySelector('.live-cd[data-d]');
  if (cd) {
    var now = new Date();
    var ymd = now.getFullYear() + '-' + ('0' + (now.getMonth() + 1)).slice(-2) + '-' + ('0' + now.getDate()).slice(-2);
    var d0 = cd.getAttribute('data-d'), d1 = cd.getAttribute('data-e') || d0;
    if (ymd < d0) {
      var days = Math.round((new Date(d0 + 'T00:00:00') - new Date(ymd + 'T00:00:00')) / 864e5);
      cd.innerHTML = '<b>公演まで</b>あと<strong>' + days + '</strong>日（' + (+d0.slice(5, 7)) + '月' + (+d0.slice(8, 10)) + '日）';
    } else if (ymd <= d1) {
      cd.innerHTML = '<b>公演期間中</b>' + cd.textContent.replace('公演日', '') + '';
    }
  }

  // ---------- チケットの受付の状態（<li class="tk" data-s data-e>。作ったときの状態を、見る人の時刻で書き直す） ----------
  (function () {
    var now = new Date(), pad = function (n) { return ('0' + n).slice(-2); };
    var t = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate()) + 'T' + pad(now.getHours()) + ':' + pad(now.getMinutes());
    document.querySelectorAll('.tk[data-s][data-e]').forEach(function (li) {
      var s = li.getAttribute('data-s'), e = li.getAttribute('data-e');
      if (!s) return;
      var st = t < s ? ['これから', 'is-soon'] : !e ? ['発売中', 'is-open'] : t <= e ? ['受付中', 'is-open'] : ['終了', 'is-done'];
      li.className = 'tk ' + st[1];
      var lab = li.querySelector('.tk__st'); if (lab) lab.textContent = st[0];
    });
  })();

  // ---------- 持ち物チェック（<ul class="fl-check" data-store="…">。この端末にだけ保存） ----------
  document.querySelectorAll('.fl-check[data-store]').forEach(function (ul) {
    var key = 'chk:' + ul.getAttribute('data-store'), saved = {};
    try { saved = JSON.parse(localStorage.getItem(key) || '{}'); } catch (e) {}
    ul.querySelectorAll('input[data-k]').forEach(function (cb) {
      cb.checked = !!saved[cb.getAttribute('data-k')];
      cb.addEventListener('change', function () {
        saved[cb.getAttribute('data-k')] = cb.checked;
        try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) {}
      });
    });
  });

  // ---------- YouTube（タップしたときに埋め込みを読み込む） ----------
  document.addEventListener('click', function (e) {
    var b = e.target.closest('button.yt[data-yt]');
    if (!b || b.querySelector('iframe')) return;
    var f = document.createElement('iframe');
    f.src = 'https://www.youtube-nocookie.com/embed/' + b.dataset.yt + '?autoplay=1&rel=0';
    f.title = b.getAttribute('aria-label') || 'YouTube';
    f.allow = 'accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture';
    f.allowFullscreen = true;
    b.appendChild(f);
    b.removeAttribute('aria-label');
  });

  // ---------- 地図（ボタンを押したとき / PCは画面に近づいたときに読み込む） ----------
  var leafletReady = null;
  window.loadLeaflet = function () {
    if (window.L) return Promise.resolve();
    if (leafletReady) return leafletReady;
    var dir = BASE + '/assets/vendor/leaflet/';
    leafletReady = new Promise(function (ok) {
      var css = document.createElement('link');
      css.rel = 'stylesheet'; css.href = dir + 'leaflet.css';
      document.head.appendChild(css);
      var js = document.createElement('script');
      js.src = dir + 'leaflet.js'; js.onload = ok;
      document.body.appendChild(js);
    });
    return leafletReady;
  };
  function showMap(box) {
    if (box.dataset.loaded) return;
    box.dataset.loaded = '1';
    window.loadLeaflet().then(function () {
      var lat = +box.dataset.lat, lng = +box.dataset.lng;
      var el = document.createElement('div');
      box.innerHTML = '';
      box.appendChild(el);
      var map = L.map(el, { scrollWheelZoom: false }).setView([lat, lng], 16);
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors', maxZoom: 19
      }).addTo(map);
      L.marker([lat, lng]).addTo(map).bindPopup(box.dataset.name || '');
    });
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-map-load]');
    if (b) showMap(b.closest('[data-map]'));
  });
  var boxes = document.querySelectorAll('[data-map]');
  if (boxes.length && 'IntersectionObserver' in window && matchMedia('(min-width: 1024px)').matches) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (x) { if (x.isIntersecting) { io.unobserve(x.target); showMap(x.target); } });
    }, { rootMargin: '200px' });
    boxes.forEach(function (b) { io.observe(b); });
  }

  // ---------- 共有 ----------
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-share]');
    if (!b) return;
    var data = { title: document.title, url: location.href };
    if (navigator.share) { navigator.share(data).catch(function () {}); return; }
    if (navigator.clipboard) navigator.clipboard.writeText(location.href).then(function () {
      var t = b.textContent; b.textContent = 'URLをコピーしました';
      setTimeout(function () { b.textContent = t; }, 1600);
    });
  });

  // ---------- 目次（記事本文の h2 / h3 から作る。スマホは本文上の開閉式、PCは左の列） ----------
  var heads = [].filter.call(document.querySelectorAll('.prose h2, .prose h3'), function (h) { return !h.closest('.ecard, .faq'); });
  var toc = document.querySelector('[data-toc]'), side = document.querySelector('[data-toc-list]');
  heads.forEach(function (h, i) { if (!h.id) h.id = 'h-' + i; });
  function fill(ol, withH3) {
    heads.forEach(function (h) {
      if (h.tagName === 'H3' && !withH3) return;
      var li = document.createElement('li'), a = document.createElement('a');
      if (h.tagName === 'H3') li.className = 'h3';
      a.href = '#' + h.id; a.textContent = h.textContent.trim();
      li.appendChild(a); ol.appendChild(li);
    });
  }
  if (toc) { fill(toc.querySelector('ol'), true); if (!heads.length) toc.hidden = true; }
  if (side) {
    fill(side, false);
    if (!side.children.length) side.parentNode.hidden = true;
    else if ('IntersectionObserver' in window) {
      var links = {};
      side.querySelectorAll('a').forEach(function (a) { links[a.getAttribute('href').slice(1)] = a; });
      var io2 = new IntersectionObserver(function (es) {
        es.forEach(function (e) {
          if (!e.isIntersecting || !links[e.target.id]) return;
          side.querySelectorAll('a[aria-current]').forEach(function (x) { x.removeAttribute('aria-current'); });
          links[e.target.id].setAttribute('aria-current', 'true');
        });
      }, { rootMargin: '0px 0px -70% 0px' });
      heads.forEach(function (h) { if (h.tagName === 'H2') io2.observe(h); });
    }
  }

  // ---------- 長い記事の「いまの章」バー（2026-12-21〜。スマホ〜1199px。章が5つ以上で画面12枚以上の記事・ガイド） ----------
  // 画面の上に、いま読んでいる章の名前と「目次」を出す。押すと章の一覧が開き、選ぶとその章へ。計測は chapter_bar（place: open / jump）
  window.addEventListener('load', function () {
    var pr = document.querySelector('.prose:not(.prose--lead)'), lead = document.querySelector('.prose--lead');
    var h2s = heads.filter(function (h) { return h.tagName === 'H2'; });
    if (!pr || h2s.length < 5 || window.innerWidth >= 1200 || pr.offsetHeight + (lead ? lead.offsetHeight : 0) < window.innerHeight * 12 || !('IntersectionObserver' in window)) return;
    var bar = el('div', 'chbar'), lab = el('span', 'chbar__t'), btn = el('button', 'chbar__b', '目次');
    btn.type = 'button'; btn.setAttribute('aria-expanded', 'false');
    var no = el('b', 'chbar__n');
    bar.appendChild(no); bar.appendChild(lab); bar.appendChild(btn);
    var list = el('ol', 'chbar__list'); list.hidden = true;
    var cur = -1;
    h2s.forEach(function (h, i) {
      var li = el('li'), a = el('a', '', h.textContent.trim());
      a.href = '#' + h.id; a.setAttribute('data-n', ('0' + (i + 1)).slice(-2));
      li.appendChild(a); list.appendChild(li);
    });
    bar.appendChild(list);
    bar.hidden = true;
    var hd = document.querySelector('.hdr'), barTop = hd ? hd.offsetHeight : 56; bar.style.top = barTop + 'px';
    document.body.appendChild(bar);
    function set(i) {
      if (i === cur) return; cur = i;
      if (i < 0) { bar.hidden = true; return; }
      bar.hidden = false;
      no.textContent = ('0' + (i + 1)).slice(-2);
      lab.textContent = h2s[i].textContent.trim();
      list.querySelectorAll('a[aria-current]').forEach(function (x) { x.removeAttribute('aria-current'); });
      list.children[i].firstChild.setAttribute('aria-current', 'true');
    }
    function update() {
      var y = barTop + 44 + 40, i = -1;
      for (var k = 0; k < h2s.length; k++) { if (h2s[k].getBoundingClientRect().top < y) i = k; else break; }
      if (pr.getBoundingClientRect().bottom < y) i = -1;
      set(i);
    }
    var ticking = false;
    window.addEventListener('scroll', function () { if (ticking) return; ticking = true; requestAnimationFrame(function () { ticking = false; update(); }); }, { passive: true });
    update();
    function close() { list.hidden = true; btn.setAttribute('aria-expanded', 'false'); btn.textContent = '目次'; }
    btn.addEventListener('click', function () {
      if (list.hidden) { list.hidden = false; btn.setAttribute('aria-expanded', 'true'); btn.textContent = '閉じる'; window.track('chapter_bar', { place: 'open' });
        var c = list.querySelector('[aria-current]'); if (c) list.scrollTop = c.parentNode.offsetTop - 40; }
      else close();
    });
    list.addEventListener('click', function (e) { if (e.target.closest('a')) { close(); window.track('chapter_bar', { place: 'jump' }); } });
    document.addEventListener('click', function (e) { if (!list.hidden && !bar.contains(e.target)) close(); });
  });

  // ---------- 店の多い一覧（番組のまとめ記事）: 閉じた <details> に店のデータ（JSON）を入れておき、開いたときに行を作る ----------
  // 行の形は _includes/wr-open.html・wr-close.html（lite）と同じ。データ: [お店のページ, 年.月, 店名, 説明, 食べログ, ホットペッパー]
  function el(tag, cls, txt) { var x = document.createElement(tag); if (cls) x.className = cls; if (txt) x.textContent = txt; return x; }
  function wrRow(r) {
    var li = el('li', 'wr wr--lite'), a = el('a', 'wr__link wr__link--lite'), b = el('span', 'wr__body');
    a.href = r[0];
    if (r[1]) b.appendChild(el('span', 'wr__k', r[1]));
    b.appendChild(el('b', 'wr__name', r[2])); b.appendChild(el('span', 'wr__t', r[3]));
    var go = el('span', 'wr__go', 'お店の詳細を見る'); go.appendChild(el('span', '', ' ›')).setAttribute('aria-hidden', 'true'); b.appendChild(go);
    a.appendChild(b); li.appendChild(a);
    if (r[4] || r[5]) {
      var bs = el('span', 'wr__btns');
      // 食べログは提携先（LinkSwitch がクリック時に変換）なので広告リンク。ホットペッパーは通常リンク
      if (r[5]) { var h = el('a', 'wr__btn wr__btn--book', 'ホットペッパーで予約'); h.href = r[5]; h.target = '_blank'; h.rel = 'noopener'; h.dataset.aff = 'hotpepper'; bs.appendChild(h); }
      if (r[4]) { var tb = el('a', 'wr__btn', '食べログで見る'); tb.href = r[4]; tb.target = '_blank'; tb.rel = 'noopener'; tb.dataset.aff = 'tabelog'; bs.appendChild(tb); }
      li.appendChild(bs);
    }
    return li;
  }
  document.querySelectorAll('details[data-lazy]').forEach(function (d) {
    function open() {
      var sc = d.querySelector('script[type="application/json"]');
      if (!sc) return;
      var ul = el('ul', 'wrs');
      try { JSON.parse(sc.textContent).forEach(function (r) { ul.appendChild(wrRow(r)); }); } catch (e) { return; }
      sc.remove(); d.appendChild(ul);
    }
    if (d.open) open(); else d.addEventListener('toggle', function () { if (d.open) open(); });
  });

  window.paintFavs();
})();
