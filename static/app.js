/* 「1위의 임기 — Who Holds #1?」 브라우저 기능 (의존성 없음)
 *
 * - 「내 분야 왕좌 감시」: 561개 분야 검색 · localStorage 저장 · .ics 주간 알림 · 요약 복사 ·
 *   공유 링크(?watch=) · CSV/JSON 내보내기 · 주간 공유 카드.
 * - 「Who Holds Next?」: 두 분야 맞대결 비교(?compare=) · 격차 추세 SVG.
 * - 모바일 하단 바: 현재 페이지 공유.
 *
 * 데이터: 빌드가 만든 /data/index.json (GenRank.com 공개 데이터의 계산 결과). 서버로 아무것도 보내지 않는다.
 */
(function () {
  'use strict';

  var CFG = window.GR_CONFIG || {};
  var SITE = String(CFG.siteUrl || '').replace(/\/+$/, '');
  var WEEK_START = CFG.weekStart || '';
  var WEEK_LABEL = CFG.weekLabel || '';
  var STORAGE_KEY = 'gr.watch.v1';
  var MAX_RESULTS = 8;

  var INDEX = null;
  var indexPromise = null;
  var state = { watch: readWatch(), shared: [], query: '', levelFilter: 'all' };

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function fmtPct(v, digits) { return v == null ? '-' : Number(v).toFixed(digits == null ? 1 : digits) + '%'; }
  function fmtGap(v) { return v == null ? '-' : (Number(v) < 1 ? Number(v).toFixed(2) : Number(v).toFixed(1)) + '%'; }
  function pad2(n) { return String(n).padStart(2, '0'); }
  function ymdCompact(d) { return '' + d.getUTCFullYear() + pad2(d.getUTCMonth() + 1) + pad2(d.getUTCDate()); }

  function setMsg(text, isError) {
    var el = $('#watch-msg');
    if (el) { el.textContent = text || ''; el.style.color = isError ? 'var(--accent)' : ''; }
    var inline = $('#watch-inline-msg');
    if (inline) { inline.textContent = text || ''; inline.style.color = isError ? 'var(--accent)' : ''; }
  }
  function showError(text) {
    var el = $('#watch-error');
    if (el) { el.hidden = !text; el.textContent = text || ''; }
    if (!el) { setMsg(text, true); }
  }
  function toast(text) {
    var t = document.createElement('div');
    t.className = 'toast';
    t.setAttribute('role', 'status');
    t.textContent = text;
    document.body.appendChild(t);
    setTimeout(function () { if (t.parentNode) t.parentNode.removeChild(t); }, 2600);
  }

  /* ---------- 저장소 ---------- */
  function readWatch() {
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      var arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr.filter(function (x) { return typeof x === 'string'; }) : [];
    } catch (e) { return []; }
  }
  function writeWatch(keys) {
    state.watch = keys.slice();
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state.watch));
      return true;
    } catch (e) {
      showError('브라우저 저장소(localStorage)에 저장하지 못했습니다. 시크릿 모드에서는 창을 닫으면 목록이 사라집니다.');
      return false;
    }
  }
  function hasKey(key) { return state.watch.indexOf(key) !== -1; }

  /* ---------- 인덱스 ---------- */
  function loadIndex() {
    if (INDEX) return Promise.resolve(INDEX);
    if (indexPromise) return indexPromise;
    var controller = null, timer = null;
    try {
      if (typeof AbortController !== 'undefined') {
        controller = new AbortController();
        timer = setTimeout(function () { controller.abort(); }, 8000);   // 느린 응답 8초 상한
      }
    } catch (e) { controller = null; }
    indexPromise = fetch(SITE + '/data/index.json', { cache: 'force-cache', signal: controller ? controller.signal : undefined })
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      })
      .then(function (data) {
        if (timer) clearTimeout(timer);
        data.byKey = {};
        data.byName = {};
        data.categories.forEach(function (c) {
          data.byKey[c.key] = c;
          data.byName[c.name] = c;
          data.byName[c.name.toLowerCase()] = c;
        });
        INDEX = data;
        return data;
      })
      .catch(function (err) {
        if (timer) clearTimeout(timer);
        var slow = err && err.name === 'AbortError';
        showError(slow
          ? '분야 목록 응답이 8초 넘게 느립니다. 잠시 후 새로고침하거나, 분야 전체 목록(/categories/)에서 찾아보세요.'
          : '분야 목록을 불러오지 못했습니다(네트워크 오류 또는 응답 실패). 인터넷 연결을 확인한 뒤 새로고침하거나, 분야 전체 목록(/categories/)에서 찾아보세요.');
        throw err;
      });
    return indexPromise;
  }

  function findCategory(text) {
    if (!INDEX || !text) return null;
    var q = String(text).trim();
    if (!q) return null;
    if (INDEX.byKey[q]) return INDEX.byKey[q];
    if (INDEX.byName[q]) return INDEX.byName[q];
    if (INDEX.byName[q.toLowerCase()]) return INDEX.byName[q.toLowerCase()];
    var ql = q.toLowerCase();
    var hits = INDEX.categories.filter(function (c) {
      return c.name.toLowerCase().indexOf(ql) !== -1 || (c.leader && c.leader.toLowerCase().indexOf(ql) !== -1);
    });
    if (hits.length === 1) return hits[0];
    if (hits.length > 1) {
      var exact = hits.filter(function (c) { return c.name.toLowerCase() === ql; });
      if (exact.length === 1) return exact[0];
    }
    return { ambiguous: true, hits: hits.slice(0, 5) };
  }

  function entityUrl(c) {
    if (!c || !c.leader_slug) return '';
    var base = String(c.genrank || '').split('/c/')[0];
    return base + '/e/' + encodeURIComponent(c.leader_slug);
  }
  function shareUrl(param, value) {
    return SITE + '/?' + param + '=' + encodeURIComponent(value);
  }

  /* ---------- 감시 목록 렌더 ---------- */
  function stateLine(c) {
    if (c.changed) {
      return '<span class="swap">이번 주 교체</span> — ' + esc(c.prev || '-') +
        '<small>(' + c.prev_reign + '주 임기)</small> → <strong>' + esc(c.leader) + '</strong>';
    }
    return '<strong>' + esc(c.leader || '-') + '</strong> ' + c.reign + '주째' + (c.open_start ? '+' : '') +
      ' <small>— 방어 · 격차 ' + fmtGap(c.gap) + '</small>';
  }
  function itemHtml(c, opts) {
    opts = opts || {};
    var removable = opts.removable !== false;
    var links = '<a class="genrank-link" href="' + esc(c.genrank) + '" target="_blank" rel="noopener" aria-label="' + esc(c.name) + ' GenRank.com 원문">↗ GenRank</a>' +
      ' <a class="genrank-link" href="' + esc(c.genrank_week) + '" target="_blank" rel="noopener" aria-label="' + esc(c.name) + ' ' + esc(WEEK_LABEL) + ' 주간 에디션">↗ ' + esc(WEEK_LABEL) + '</a>';
    var meta = '<div class="w-meta">신호 <span class="sig sig-' + c.level + '">' + esc(c.label) + '</span> ' +
      '· 흔들림 ' + Math.round(c.pressure) + '/100 · 방어율 ' + fmtPct(c.defense, 0) + ' · 격차 ' + fmtGap(c.gap) + '</div>';
    return '<li class="watch-item" data-key="' + esc(c.key) + '">' +
      '<div class="w-cat"><a href="' + esc(c.url) + '">' + esc(c.name) + '</a>' + links + '</div>' +
      '<div class="w-state">' + stateLine(c) + '</div>' + meta +
      '<div class="w-side">' +
      (opts.showAdd ? '<button type="button" class="btn btn-small" data-watch-add="' + esc(c.key) + '">★ 감시에 저장</button>' : '') +
      (removable ? '<button type="button" class="w-remove" data-watch-remove="' + esc(c.key) + '" aria-label="' + esc(c.name) + ' 감시 해제">해제</button>' : '') +
      '</div></li>';
  }

  function renderWatch() {
    if (!INDEX || !$('#watch-list')) return;
    var list = $('#watch-list');
    var items = state.watch.map(function (k) { return INDEX.byKey[k]; }).filter(Boolean);
    list.innerHTML = items.map(function (c) { return itemHtml(c); }).join('');

    var empty = $('#watch-empty');
    if (empty) empty.hidden = items.length > 0 || state.shared.length > 0;
    var clearBtn = $('#watch-clear');
    if (clearBtn) clearBtn.hidden = items.length === 0;
    var countEl = $('#watch-count');
    if (countEl) countEl.textContent = items.length ? '(' + items.length + '곳)' : '';

    var changed = items.filter(function (c) { return c.changed; });
    var hot = items.filter(function (c) { return c.level === 'hot'; });
    var summary = $('#watch-status-summary');
    if (summary) {
      if (!items.length) {
        summary.textContent = '';
      } else {
        summary.innerHTML = '감시 중 <strong>' + items.length + '곳</strong> · 이번 주 교체 ' +
          '<span class="accent">' + changed.length + '곳</span> · 방어 ' + (items.length - changed.length) + '곳' +
          (hot.length ? ' · 교체 임박 신호 <span class="accent">' + hot.length + '곳</span>' : '') +
          ' <small class="note">(측정 주 ' + esc(WEEK_START) + ' · ' + esc(WEEK_LABEL) + ')</small>';
      }
    }

    var sharedEl = $('#watch-shared');
    if (sharedEl) {
      if (state.shared.length) {
        var sharedItems = state.shared.map(function (k) { return INDEX.byKey[k]; }).filter(Boolean);
        var allSaved = sharedItems.every(function (c) { return hasKey(c.key); });
        sharedEl.hidden = false;
        sharedEl.innerHTML = '<p><strong>공유받은 감시 목록</strong> — ' + sharedItems.length + '곳 · 측정 주 ' + esc(WEEK_START) + ' (' + esc(WEEK_LABEL) + ')</p>' +
          '<ul class="watch-list">' + sharedItems.map(function (c) { return itemHtml(c, { removable: false, showAdd: !hasKey(c.key) }); }).join('') + '</ul>' +
          '<button type="button" class="btn btn-small" id="watch-save-shared"' + (allSaved ? ' disabled' : '') + '>' +
          (allSaved ? '이미 내 감시에 저장됨' : '★ 이 목록 내 감시에 저장') + '</button>';
      } else {
        sharedEl.hidden = true;
        sharedEl.innerHTML = '';
      }
    }
  }

  function addWatch(key) {
    if (!INDEX || !INDEX.byKey[key]) return;
    if (hasKey(key)) { setMsg('이미 감시 중인 분야입니다: ' + INDEX.byKey[key].name); return; }
    if (state.watch.length >= 40) { setMsg('감시 목록은 40곳까지 저장할 수 있습니다. 필요 없는 분야를 해제해 주세요.', true); return; }
    writeWatch(state.watch.concat([key]));
    setMsg(INDEX.byKey[key].name + '을(를) 감시 목록에 저장했습니다. 이 브라우저에만 남습니다.');
    renderWatch();
    if (state.query) renderSearchResults(state.query);
  }
  function removeWatch(key) {
    writeWatch(state.watch.filter(function (k) { return k !== key; }));
    var c = INDEX && INDEX.byKey[key];
    setMsg((c ? c.name : key) + '을(를) 감시 목록에서 해제했습니다.');
    renderWatch();
    if (state.query) renderSearchResults(state.query);
  }

  /* ---------- 검색 ---------- */
  function renderSearchResults(q) {
    state.query = q;
    var box = $('#watch-results');
    if (!box || !INDEX) return;
    var query = String(q || '').trim().toLowerCase();
    if (!query) { box.innerHTML = ''; return; }
    var hits = INDEX.categories.filter(function (c) {
      return c.name.toLowerCase().indexOf(query) !== -1 ||
        (c.leader && c.leader.toLowerCase().indexOf(query) !== -1) ||
        c.key.toLowerCase().indexOf(query) !== -1;
    });
    if (!hits.length) {
      box.innerHTML = '<li class="r-empty">‘' + esc(q) + '’에 맞는 분야가 없습니다. 분야 이름이나 1위 브랜드 이름으로 다시 찾아보세요. 예: 해변, 피부과, 번역 앱, 클라우드 스토리지.</li>';
      return;
    }
    hits = hits.slice(0, MAX_RESULTS);
    box.innerHTML = hits.map(function (c) {
      var saved = hasKey(c.key);
      return '<li>' +
        '<span class="r-name">' + esc(c.name) + '</span>' +
        '<span class="r-meta">' + esc(c.leader || '-') + ' · ' + c.reign + '주째 · 격차 ' + fmtGap(c.gap) +
        ' · <span class="sig sig-' + c.level + '">' + esc(c.label) + '</span>' +
        (c.changed ? ' · <span class="accent">이번 주 교체</span>' : '') + '</span>' +
        '<a class="genrank-link" href="' + esc(c.genrank) + '" target="_blank" rel="noopener">↗ GenRank</a>' +
        '<button type="button" class="btn btn-small" data-watch-add="' + esc(c.key) + '"' + (saved ? ' disabled' : '') + '>' +
        (saved ? '★ 저장됨' : '★ 관심 분야 저장') + '</button>' +
        '</li>';
    }).join('');
  }

  /* ---------- .ics ---------- */
  function icsEscape(s) {
    return String(s == null ? '' : s).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n');
  }
  function foldLine(line) {
    var enc = new TextEncoder();
    var out = '', cur = '', bytes = 0;
    for (var i = 0; i < line.length; i++) {
      var ch = line[i];
      var b = enc.encode(ch).length;
      if (bytes + b > 73) { out += cur + '\r\n '; cur = ''; bytes = 0; }
      cur += ch; bytes += b;
    }
    return out + cur;
  }
  function nextMondayKst() {
    var nowKst = new Date(Date.now() + 9 * 3600 * 1000);
    var day = nowKst.getUTCDay();             // 0=일 … 1=월
    var diff = (1 - day + 7) % 7;
    if (diff === 0) diff = 7;                 // 오늘이 월요일이면 다음 주 월요일
    var d = new Date(Date.UTC(nowKst.getUTCFullYear(), nowKst.getUTCMonth(), nowKst.getUTCDate() + diff));
    return ymdCompact(d);
  }
  function summaryText(items) {
    var lines = ['[1위의 임기 — 내 감시 분야 왕좌 현황 · ' + WEEK_START + ' (' + WEEK_LABEL + ') 주]'];
    items.forEach(function (c, i) {
      var st = c.changed
        ? '이번 주 교체: ' + (c.prev || '-') + '(' + c.prev_reign + '주) → ' + c.leader
        : '방어: ' + (c.leader || '-') + ' ' + c.reign + '주째' + (c.open_start ? '+' : '');
      lines.push((i + 1) + '. ' + c.name + ' — ' + st + ' / 격차 ' + fmtGap(c.gap) +
        ' / 신호 ' + c.label + '(' + Math.round(c.pressure) + ')');
    });
    lines.push('공유 링크: ' + shareUrl('watch', items.map(function (c) { return c.key; }).join(',')));
    lines.push('출처: GenRank.com — AI 추천 순위는 판매량·품질 순위가 아닙니다.');
    return lines.join('\n');
  }
  function buildIcs(items) {
    var mon = nextMondayKst();
    var nowStamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
    var desc = summaryText(items).replace(/공유 링크: /, '확인 링크: ');
    var url = shareUrl('watch', items.map(function (c) { return c.key; }).join(','));
    var title = items.length === 1
      ? items[0].name + ' 왕좌 교체 점검 — 1위의 임기'
      : '내 분야 왕좌 점검 — 1위의 임기 (' + items.length + '곳)';
    var lines = [
      'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//1위의 임기//Who Holds #1?//KO',
      'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
      'BEGIN:VTIMEZONE', 'TZID:Asia/Seoul',
      'BEGIN:STANDARD', 'DTSTART:19700101T000000', 'TZOFFSETFROM:+0900', 'TZOFFSETTO:+0900',
      'TZNAME:KST', 'END:STANDARD', 'END:VTIMEZONE',
      'BEGIN:VEVENT',
      'UID:genrank-watch-' + nowStamp + '-' + items.length + '@onstarstudio.github.io',
      'DTSTAMP:' + nowStamp,
      'DTSTART;TZID=Asia/Seoul:' + mon + 'T090000',
      'DTEND;TZID=Asia/Seoul:' + mon + 'T093000',
      'RRULE:FREQ=WEEKLY;BYDAY=MO',
      'SUMMARY:' + icsEscape(title),
      'DESCRIPTION:' + icsEscape(desc),
      'URL:' + icsEscape(url),
      'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:내 분야 AI 1위 왕좌 점검', 'TRIGGER:-PT15M', 'END:VALARM',
      'END:VEVENT', 'END:VCALENDAR'
    ];
    return lines.map(foldLine).join('\r\n') + '\r\n';
  }
  function downloadFile(name, mime, content) {
    var blob = new Blob([content], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = name; a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(url); if (a.parentNode) a.parentNode.removeChild(a); }, 2000);
  }
  function downloadIcs(items, singleName) {
    if (!items.length) { setMsg('먼저 감시할 분야를 저장해 주세요. 검색하거나 빠른 추가를 누르면 됩니다.', true); return; }
    var ics = buildIcs(items);
    var d = new Date();
    var name = singleName ? ('genrank-reminder-' + singleName + '.ics') : ('genrank-watch-' + ymdCompact(d) + '.ics');
    downloadFile(name, 'text/calendar;charset=utf-8', ics);
    setMsg('캘린더 파일(.ics)을 저장했습니다. 열어서 가져오면 다음 주 월요일 오전 9시(KST)부터 매주 반복 알림이 등록됩니다.');
  }

  /* ---------- 복사 ---------- */
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).then(function () { return true; }).catch(function () { return legacyCopy(text); });
    }
    return Promise.resolve(legacyCopy(text));
  }
  function legacyCopy(text) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.left = '-9999px';
      document.body.appendChild(ta); ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return ok;
    } catch (e) { return false; }
  }

  /* ---------- CSV / JSON ---------- */
  function csvCell(s) { return '"' + String(s == null ? '' : s).replace(/"/g, '""') + '"'; }
  function buildCsv(items) {
    var head = ['분야', '키', '현재 1위', '연속 1위(주)', '왕좌 방어율(%)', '1·2위 격차(%)', '이번 주 교체',
      '이전 1위', '이전 임기(주)', '흔들림 점수', '신호', 'GenRank 원문'];
    var rows = [head.map(csvCell).join(',')];
    items.forEach(function (c) {
      rows.push([c.name, c.key, c.leader || '', c.reign, c.defense == null ? '' : c.defense,
        c.gap == null ? '' : c.gap, c.changed ? '예' : '아니오', c.prev || '', c.changed ? c.prev_reign : '',
        c.pressure, c.label, c.genrank].map(csvCell).join(','));
    });
    return '\uFEFF' + rows.join('\r\n') + '\r\n';
  }

  /* ---------- 맞대결 ---------- */
  function sparkSvg(c) {
    var vals = [];
    (c.series || []).forEach(function (g, i) { if (g != null) vals.push([i, g]); });
    if (vals.length < 2) return '<p class="note">격차 추세를 그릴 만큼 회차가 쌓이지 않았습니다.</p>';
    var W = 280, H = 84, pl = 10, pr = 10, pt = 10, pb = 18;
    var n = (c.series || []).length;
    var pw = W - pl - pr, ph = H - pt - pb;
    var vmax = 0; vals.forEach(function (v) { if (v[1] > vmax) vmax = v[1]; });
    var top = Math.max(vmax * 1.15, 5);
    function x(i) { return pl + (n > 1 ? pw * i / (n - 1) : 0); }
    function y(g) { return pt + ph * (1 - g / top); }
    var pts = vals.map(function (v) { return x(v[0]).toFixed(1) + ',' + y(v[1]).toFixed(1); }).join(' ');
    var out = '<svg class="spark" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(c.name) + ' 최근 ' + n + '주 1·2위 격차 추세">';
    out += '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (W - pr) + '" y2="' + (pt + ph) + '" stroke="#d1c5ad" stroke-width="1"/>';
    (c.changes || []).forEach(function (ch, i) {
      if (ch && i > 0) out += '<line x1="' + x(i).toFixed(1) + '" y1="' + pt + '" x2="' + x(i).toFixed(1) + '" y2="' + (pt + ph) + '" stroke="#8c1c13" stroke-width="0.7" stroke-dasharray="2 3" opacity="0.45"/>';
    });
    out += '<polyline points="' + pts + '" fill="none" stroke="#17130e" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>';
    vals.forEach(function (v) {
      if (v[0] === vals[vals.length - 1][0]) return;
      var isCh = (c.changes || [])[v[0]] === 1;
      out += '<circle cx="' + x(v[0]).toFixed(1) + '" cy="' + y(v[1]).toFixed(1) + '" r="' + (isCh ? 2.6 : 1.9) + '" fill="' + (isCh ? '#8c1c13' : '#17130e') + '"/>';
    });
    var last = vals[vals.length - 1];
    out += '<circle cx="' + x(last[0]).toFixed(1) + '" cy="' + y(last[1]).toFixed(1) + '" r="3.4" fill="#f6f0e3" stroke="#8c1c13" stroke-width="2"/>';
    out += '<text x="' + pl + '" y="' + (H - 4) + '" font-size="9.5" fill="#6b6253">' + esc((c.weeks && c.weeks[0] || '').slice(5)) + '</text>';
    out += '<text x="' + (W - pr) + '" y="' + (H - 4) + '" font-size="9.5" fill="#6b6253" text-anchor="end">' + esc((c.weeks && c.weeks[n - 1] || '').slice(5)) + '</text>';
    out += '<text x="' + pl + '" y="' + (pt + 6) + '" font-size="9.5" fill="#6b6253">최고 ' + vmax.toFixed(2) + '%</text>';
    out += '</svg>';
    return out;
  }
  function changesInLast4(c) {
    var ch = c.changes || [];
    return ch.slice(-4).reduce(function (a, b) { return a + (b ? 1 : 0); }, 0);
  }
  function duelCard(c) {
    var st = c.changed
      ? '이번 주 교체 — ' + esc(c.prev || '-') + ' (' + c.prev_reign + '주) → ' + esc(c.leader)
      : '이번 주 방어 — ' + esc(c.leader || '-') + ' ' + c.reign + '주째' + (c.open_start ? '+' : '');
    return '<div class="duel-card">' +
      '<h4><a href="' + esc(c.url) + '">' + esc(c.name) + '</a> <a class="genrank-link" href="' + esc(c.genrank) + '" target="_blank" rel="noopener">↗ GenRank</a></h4>' +
      '<div class="duel-leader">1위 <a href="' + esc(entityUrl(c)) + '" target="_blank" rel="noopener"><strong>' + esc(c.leader || '-') + '</strong> ↗</a></div>' +
      '<span class="sig sig-' + c.level + '">' + esc(c.label) + '</span> <strong>흔들림 ' + Math.round(c.pressure) + '/100</strong>' +
      '<dl>' +
      '<dt>임기</dt><dd>' + c.reign + '주' + (c.open_start ? '+' : '') + '</dd>' +
      '<dt>왕좌 방어율</dt><dd>' + fmtPct(c.defense, 0) + '</dd>' +
      '<dt>1·2위 격차</dt><dd>' + fmtGap(c.gap) + '</dd>' +
      '<dt>이번 주</dt><dd>' + st + '</dd>' +
      '<dt>최근 4주 교체</dt><dd>' + changesInLast4(c) + '회</dd>' +
      '</dl>' + sparkSvg(c) + '</div>';
  }
  function runDuel() {
    var box = $('#duel-result');
    if (!box || !INDEX) return;
    var aRaw = ($('#duel-a') || {}).value || '';
    var bRaw = ($('#duel-b') || {}).value || '';
    var a = findCategory(aRaw), b = findCategory(bRaw);
    function unresolved(x, raw) {
      if (!raw || !String(raw).trim()) return true;
      if (!x || x.ambiguous) return true;
      return false;
    }
    if (unresolved(a, aRaw) || unresolved(b, bRaw)) {
      var msgs = [];
      [['A', a, aRaw], ['B', b, bRaw]].forEach(function (t) {
        if (!String(t[2]).trim()) msgs.push('분야 ' + t[0] + '을(를) 입력해 주세요.');
        else if (t[1] && t[1].ambiguous) {
          msgs.push('분야 ' + t[0] + ' ‘' + esc(t[2]) + '’ 에 여러 후보가 있습니다: ' +
            t[1].hits.map(function (h) { return '<button type="button" class="chip" data-duel-pick="' + t[0] + '" data-key="' + esc(h.key) + '">' + esc(h.name) + '</button>'; }).join(' '));
        } else msgs.push('분야 ' + t[0] + ' ‘' + esc(t[2]) + '’ 을(를) 찾지 못했습니다. 예: 해변, 피부과, 번역 앱.');
      });
      box.innerHTML = '<p class="empty" role="alert">' + msgs.join('<br>') + '</p>';
      return;
    }
    if (a.key === b.key) {
      box.innerHTML = '<p class="empty" role="alert">같은 분야입니다. 서로 다른 두 분야를 골라 주세요.</p>';
      return;
    }
    var winner = a.pressure < b.pressure ? a : (b.pressure < a.pressure ? b : (a.defense >= b.defense ? a : b));
    var loser = winner === a ? b : a;
    var verdict = '<p><strong>' + esc(winner.name) + '</strong>의 왕좌가 더 단단합니다 — 흔들림 ' +
      Math.round(winner.pressure) + ' vs ' + Math.round(loser.pressure) + ' (' + esc(winner.label) + ' vs ' + esc(loser.label) +
      '). 상대 분야 ' + esc(loser.name) + ' — <strong>' + esc(loser.label) + '</strong> 신호.</p>' +
      '<p class="note">더 단단한 쪽 = 흔들림 점수가 낮은 분야(같으면 방어율이 높은 쪽). 과거 같은 등급의 다음 주 교체율: ' +
      esc(winner.label) + ' ' + (winner.rate == null ? '-' : winner.rate + '%') + ' · ' + esc(loser.label) + ' ' + (loser.rate == null ? '-' : loser.rate + '%') + '.</p>';
    box.innerHTML = '<div class="duel-grid">' + duelCard(a) + duelCard(b) + '</div>' +
      '<div class="duel-verdict">' + verdict +
      '<button type="button" class="btn btn-small" id="duel-share" data-compare="' + esc(a.key + ',' + b.key) + '">이 맞대결 링크 복사</button></div>';
    try {
      var u = new URL(window.location.href);
      u.searchParams.set('compare', a.key + ',' + b.key);
      window.history.replaceState(null, '', u.toString());
    } catch (e) { /* ignore */ }
  }

  /* ---------- 주간 공유 카드 ---------- */
  function shareCardDownload() {
    var a = $('#watch-card-dl');
    if (!a) return;
    setMsg('주간 공유 카드(1200×630 PNG)를 내려받았습니다.');
  }

  /* ---------- 페이지 초기화 ---------- */
  function parseParams() {
    var sp = new URLSearchParams(window.location.search);
    var w = sp.get('watch');
    if (w) {
      state.shared = w.split(',').map(function (s) { return s.trim(); }).filter(Boolean);
    }
    return { compare: sp.get('compare') || '', watch: w || '' };
  }

  function initWatchPanel() {
    var board = $('#watch-board');
    if (!board && !$('#watch-inline')) return;
    loadIndex().then(function () {
      // 공유 목록에서 유효하지 않은 키 제거
      state.shared = state.shared.filter(function (k) { return !!INDEX.byKey[k]; });
      renderWatch();
      bindWatchEvents();
      if (window.location.hash === '#watch') { /* 브라우저 기본 스크롤 */ }
    }).catch(function () { /* showError 는 loadIndex 에서 처리 */ });
  }

  function bindWatchEvents() {
    var input = $('#watch-search-input');
    var btn = $('#watch-search-btn');
    if (input) {
      var timer = null;
      input.addEventListener('input', function () {
        clearTimeout(timer);
        var v = input.value;
        timer = setTimeout(function () { renderSearchResults(v); }, 70);
      });
      input.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          renderSearchResults(input.value);
          var first = $('#watch-results [data-watch-add]');
          if (first) { addWatch(first.getAttribute('data-watch-add')); }
        }
      });
    }
    if (btn) btn.addEventListener('click', function () {
      if (input) { renderSearchResults(input.value); input.focus(); }
    });

    document.addEventListener('click', function (e) {
      var t = e.target.closest ? e.target.closest('[data-watch-add],[data-watch-remove],[data-watch-toggle],[data-watch-ics-single],[data-duel-pick],[data-compare]') : null;
      if (!t) return;
      if (t.hasAttribute('data-watch-add')) { addWatch(t.getAttribute('data-watch-add')); }
      else if (t.hasAttribute('data-watch-remove')) { removeWatch(t.getAttribute('data-watch-remove')); }
      else if (t.hasAttribute('data-watch-toggle')) { toggleCategoryButton(t); }
      else if (t.hasAttribute('data-watch-ics-single')) {
        var c = INDEX && INDEX.byKey[t.getAttribute('data-watch-ics-single')];
        if (c) downloadIcs([c], c.key);
      } else if (t.hasAttribute('data-duel-pick')) {
        var side = t.getAttribute('data-duel-pick');
        var sel = $('#duel-' + side.toLowerCase());
        var cat = INDEX && INDEX.byKey[t.getAttribute('data-key')];
        if (sel && cat) sel.value = cat.name;
        runDuel();
      } else if (t.hasAttribute('data-compare')) {
        var url = shareUrl('compare', t.getAttribute('data-compare'));
        copyText(url).then(function (ok) {
          toast(ok ? '맞대결 링크를 복사했습니다: ' + url : '복사하지 못했습니다: ' + url);
        });
      }
    });

    var clearBtn = $('#watch-clear');
    if (clearBtn) clearBtn.addEventListener('click', function () {
      if (!state.watch.length) return;
      writeWatch([]); setMsg('감시 목록을 모두 해제했습니다.'); renderWatch();
    });

    var sharedEl = $('#watch-shared');
    if (sharedEl) sharedEl.addEventListener('click', function (e) {
      if (e.target && e.target.id === 'watch-save-shared') {
        var merged = state.watch.slice();
        state.shared.forEach(function (k) { if (INDEX.byKey[k] && merged.indexOf(k) === -1) merged.push(k); });
        writeWatch(merged);
        setMsg('공유받은 목록을 내 감시에 저장했습니다.');
        renderWatch();
      }
    });

    var icsBtn = $('#watch-ics');
    if (icsBtn) icsBtn.addEventListener('click', function () {
      var items = state.watch.map(function (k) { return INDEX.byKey[k]; }).filter(Boolean);
      if (!items.length && state.shared.length) items = state.shared.map(function (k) { return INDEX.byKey[k]; }).filter(Boolean);
      downloadIcs(items, null);
    });
    var copyBtn = $('#watch-copy');
    if (copyBtn) copyBtn.addEventListener('click', function () {
      var items = state.watch.map(function (k) { return INDEX.byKey[k]; }).filter(Boolean);
      if (!items.length) { setMsg('복사할 감시 목록이 없습니다. 먼저 분야를 저장해 주세요.', true); return; }
      var text = summaryText(items);
      copyText(text).then(function (ok) {
        setMsg(ok ? '변경 요약을 복사했습니다. 메신저·메일에 붙여넣으세요.' : '복사하지 못했습니다. 브라우저 권한을 확인해 주세요.', !ok);
      });
    });
    var shareBtn = $('#watch-share');
    if (shareBtn) shareBtn.addEventListener('click', function () {
      var items = state.watch.length ? state.watch : state.shared;
      if (!items.length) { setMsg('공유할 감시 목록이 없습니다. 먼저 분야를 저장해 주세요.', true); return; }
      var url = shareUrl('watch', items.join(','));
      copyText(url).then(function (ok) {
        setMsg(ok ? '공유 링크를 복사했습니다: ' + url : '공유 링크: ' + url, !ok);
      });
    });
    var csvBtn = $('#watch-csv');
    if (csvBtn) csvBtn.addEventListener('click', function () {
      var items = state.watch.map(function (k) { return INDEX.byKey[k]; }).filter(Boolean);
      if (!items.length) { setMsg('내보낼 감시 목록이 없습니다.', true); return; }
      downloadFile('genrank-watch-' + ymdCompact(new Date()) + '.csv', 'text/csv;charset=utf-8', buildCsv(items));
      setMsg('감시 목록 CSV를 내려받았습니다.');
    });
    var jsonBtn = $('#watch-json');
    if (jsonBtn) jsonBtn.addEventListener('click', function () {
      var items = state.watch.map(function (k) { return INDEX.byKey[k]; }).filter(Boolean);
      if (!items.length) { setMsg('내보낼 감시 목록이 없습니다.', true); return; }
      var payload = {
        source: 'GenRank.com', generated: new Date().toISOString(), week_start: WEEK_START, week_label: WEEK_LABEL,
        items: items.map(function (c) {
          return { key: c.key, name: c.name, leader: c.leader, reign: c.reign, gap: c.gap, defense: c.defense,
            changed: c.changed, prev: c.prev, prev_reign: c.prev_reign, pressure: c.pressure, signal: c.label,
            genrank: c.genrank, page: c.url };
        })
      };
      downloadFile('genrank-watch-' + ymdCompact(new Date()) + '.json', 'application/json;charset=utf-8', JSON.stringify(payload, null, 1));
      setMsg('감시 목록 JSON을 내려받았습니다.');
    });
    var card = $('#watch-card-dl');
    if (card) card.addEventListener('click', shareCardDownload);

    // 분야 페이지 인라인 버튼
    $$('[data-watch-toggle]').forEach(function (b) { syncCategoryButton(b); });
  }

  function syncCategoryButton(btn) {
    var key = btn.getAttribute('data-watch-toggle');
    var saved = hasKey(key);
    btn.setAttribute('aria-pressed', saved ? 'true' : 'false');
    btn.textContent = saved ? '★ 저장됨 — 관심 분야 해제' : '★ 관심 분야 저장';
  }
  function toggleCategoryButton(btn) {
    var key = btn.getAttribute('data-watch-toggle');
    if (hasKey(key)) { removeWatch(key); } else { addWatch(key); }
    syncCategoryButton(btn);
    if (INDEX && INDEX.byKey[key]) {
      setMsg(hasKey(key) ? INDEX.byKey[key].name + '을(를) 감시 목록에 저장했습니다. 홈의 «내 감시 분야 현황»에서 보입니다.'
        : INDEX.byKey[key].name + '을(를) 감시 목록에서 해제했습니다.');
    }
  }

  function initDuel() {
    if (!$('#duel')) return;
    loadIndex().then(function () {
      var sp = new URLSearchParams(window.location.search);
      var cmp = sp.get('compare');
      if (cmp) {
        var parts = cmp.split(',');
        if (parts.length === 2 && INDEX.byKey[parts[0]] && INDEX.byKey[parts[1]]) {
          $('#duel-a').value = INDEX.byKey[parts[0]].name;
          $('#duel-b').value = INDEX.byKey[parts[1]].name;
          runDuel();
        }
      }
      var go = $('#duel-go');
      if (go) go.addEventListener('click', runDuel);
      ['duel-a', 'duel-b'].forEach(function (id) {
        var el = $('#' + id);
        if (el) el.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); runDuel(); } });
      });
    }).catch(function () {});
  }

  function initNextFilter() {
    var input = $('#next-filter-input');
    var list = $('#next-list');
    if (!list) return;
    var items = $$('#next-list > li');
    var countEl = $('#next-filter-count');
    var emptyEl = $('#next-filter-empty');
    function apply() {
      var q = (input && input.value || '').trim().toLowerCase();
      var lvl = state.levelFilter;
      var shown = 0;
      items.forEach(function (li) {
        var okQ = !q || (li.getAttribute('data-search') || '').toLowerCase().indexOf(q) !== -1;
        var okL = lvl === 'all' || li.getAttribute('data-level') === lvl;
        var ok = okQ && okL;
        li.style.display = ok ? '' : 'none';
        if (ok) shown++;
      });
      if (countEl) countEl.textContent = shown + '개 분야' + (shown !== items.length ? ' / ' + items.length + '곳' : '');
      if (emptyEl) emptyEl.hidden = shown !== 0;
    }
    if (input) input.addEventListener('input', apply);
    $$('[data-next-level]').forEach(function (b) {
      b.addEventListener('click', function () {
        $$('[data-next-level]').forEach(function (x) { x.classList.remove('is-active'); });
        b.classList.add('is-active');
        state.levelFilter = b.getAttribute('data-next-level');
        apply();
      });
    });
    apply();
  }

  function initShareCurrent() {
    $$('[data-share-current]').forEach(function (b) {
      b.addEventListener('click', function () {
        var url = window.location.href;
        if (navigator.share) {
          navigator.share({ title: document.title, url: url }).catch(function (e) {
            if (!e || e.name !== 'AbortError') { copyText(url).then(function (ok) { toast(ok ? '링크를 복사했습니다' : '공유할 수 없습니다'); }); }
          });
          return;
        }
        copyText(url).then(function (ok) { toast(ok ? '현재 페이지 링크를 복사했습니다' : '공유할 수 없습니다'); });
      });
    });
  }

  function boot() {
    parseParams();
    initWatchPanel();
    initDuel();
    initNextFilter();
    initShareCurrent();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
