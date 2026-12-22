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
  function indexErrorHtml(slow) {
    if (slow) {
      return '<strong>응답이 늦어지고 있어요</strong> — 분야 목록 응답이 8초 안에 오지 않아 요청을 중단했습니다. ' +
        '다시 시도하거나, 아래 정적 목록(분야 전체 561곳)에서 찾아보세요. ' +
        '<button type="button" class="btn btn-small" data-watch-retry>다시 시도</button>';
    }
    return '<strong>분야 목록을 불러오지 못했습니다</strong> — 네트워크 오류 또는 응답 실패(HTTP 오류)입니다. ' +
      '인터넷 연결을 확인한 뒤 다시 시도하거나, 아래 정적 목록에서 찾아보세요. ' +
      '<button type="button" class="btn btn-small" data-watch-retry>다시 시도</button>';
  }
  function showIndexError(slow) {
    var html = indexErrorHtml(slow);
    ['#watch-error', '#pred-error'].forEach(function (sel) {
      var el = $(sel);
      if (el) { el.innerHTML = html; el.hidden = false; }
    });
    var fb = $('#watch-fallback');
    if (fb) fb.hidden = false;
  }
  function hideIndexError() {
    ['#watch-error', '#pred-error'].forEach(function (sel) {
      var el = $(sel);
      if (el) { el.hidden = true; el.innerHTML = ''; }
    });
    var fb = $('#watch-fallback');
    if (fb) fb.hidden = true;
  }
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
        hideIndexError();
        return data;
      })
      .catch(function (err) {
        if (timer) clearTimeout(timer);
        indexPromise = null;                      // ‘다시 시도’ 버튼이 새 요청을 보낼 수 있게
        showIndexError(err && err.name === 'AbortError');
        throw err;
      });
    return indexPromise;
  }
  function onIndexReady() {
    state.shared = state.shared.filter(function (k) { return !!INDEX.byKey[k]; });
    if ($('#watch-board') || $('#watch-inline')) { renderWatch(); }
    if (state.query) renderSearchResults(state.query);
    if ($('#duel')) applyDuelCompare();
    if ($('#predict-board')) { syncAllPredSlots(); renderPredHistory(); renderSharedPred(); }
  }
  function retryIndex() {
    if (INDEX) { hideIndexError(); return Promise.resolve(INDEX); }
    hideIndexError();
    setMsg('분야 목록을 다시 불러오는 중…');
    return loadIndex().then(function () {
      onIndexReady();
      setMsg('분야 목록을 불러왔습니다.');
      return INDEX;
    }).catch(function () { /* showIndexError 가 표시 */ });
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
    var inline = $('#watch-inline');
    if (!board && !inline) return;
    bindWatchEvents();
    loadIndex().then(function () {
      // 공유 목록에서 유효하지 않은 키 제거 + 감시목록·분야 버튼 렌더 (onIndexReady)
      onIndexReady();
      if (window.location.hash === '#watch') { /* 브라우저 기본 스크롤 */ }
    }).catch(function () { /* showIndexError 가 처리 */ });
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
    var go = $('#duel-go');
    if (go) go.addEventListener('click', runDuel);
    ['duel-a', 'duel-b'].forEach(function (id) {
      var el = $('#' + id);
      if (el) el.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); runDuel(); } });
    });
    loadIndex().then(applyDuelCompare).catch(function () {});
  }

  function applyDuelCompare() {
    if (!INDEX || !$('#duel-a') || !$('#duel-b')) return;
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

  /* ---------- 왕좌 예측단 (localStorage · ?pred= 공유 · 다음 주 자동 채점) ---------- */
  var PRED_KEY = 'gr.pred.v1';
  var PRED_SLOTS = 3;
  var PRED_NEXT_WEEK = CFG.nextWeek || '';
  var pred = {
    picks: [{ key: '', pick: '' }, { key: '', pick: '' }, { key: '', pick: '' }],
    shared: null
  };

  function readPreds() {
    try {
      var raw = window.localStorage.getItem(PRED_KEY);
      var o = raw ? JSON.parse(raw) : {};
      return (o && typeof o === 'object' && !Array.isArray(o)) ? o : {};
    } catch (e) { return {}; }
  }
  function writePreds(o) {
    try { window.localStorage.setItem(PRED_KEY, JSON.stringify(o)); return true; }
    catch (e) { return false; }
  }
  function pickWord(p) { return p === 'change' ? '바뀐다' : (p === 'hold' ? '지킨다' : '—'); }
  function setPredMsg(text, isError) {
    var el = $('#pred-msg');
    if (el) { el.textContent = text || ''; el.style.color = isError ? 'var(--accent)' : ''; }
  }
  function wellFormed(picks) {
    if (!picks || picks.length !== PRED_SLOTS) return false;
    var seen = {};
    for (var i = 0; i < picks.length; i++) {
      if (!picks[i] || !picks[i].key || !picks[i].pick) return false;
      if (seen[picks[i].key]) return false;
      seen[picks[i].key] = true;
    }
    return true;
  }
  function validPicks(picks) {
    if (!wellFormed(picks) || !INDEX) return false;
    for (var i = 0; i < picks.length; i++) { if (!INDEX.byKey[picks[i].key]) return false; }
    return true;
  }
  function predShareUrl(week, picks) {
    var s = week + ':' + picks.map(function (p) { return p.key + '=' + p.pick; }).join(',');
    return SITE + '/predict/?pred=' + encodeURIComponent(s);
  }

  function predMetaHtml(c) {
    if (!c) return '';
    return '<strong>' + esc(c.leader || '-') + '</strong> ' + c.reign + '주째' + (c.open_start ? '+' : '') +
      ' · 방어율 ' + fmtPct(c.defense, 0) + ' · 격차 ' + fmtGap(c.gap) +
      ' · <span class="sig sig-' + c.level + '">' + esc(c.label) + '</span> 흔들림 ' + Math.round(c.pressure) + '/100' +
      (c.changed ? ' · <span class="accent">이번 주 교체</span>' : '');
  }
  function syncPredSlot(i) {
    var sel = $('#pred-cat-' + i);
    var meta = $('#pred-meta-' + i);
    if (meta) {
      if (sel && sel.value) meta.innerHTML = predMetaHtml(INDEX && INDEX.byKey[sel.value]);
      else meta.textContent = '분야를 고르면 현재 1위·임기·격차·흔들림 점수가 표시됩니다.';
    }
    $$('.pred-choice[data-slot="' + i + '"]').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-pick') === pred.picks[i].pick ? 'true' : 'false');
    });
  }
  function syncAllPredSlots() {
    for (var i = 0; i < PRED_SLOTS; i++) {
      var sel = $('#pred-cat-' + i);
      if (sel) { pred.picks[i].key = sel.value; }
      syncPredSlot(i);
    }
  }
  function setPredSlotKey(i, key) {
    var sel = $('#pred-cat-' + i);
    if (!sel) return;
    for (var j = 0; j < PRED_SLOTS; j++) {
      if (j !== i && pred.picks[j].key === key && key) {
        pred.picks[j].key = '';
        var other = $('#pred-cat-' + j);
        if (other) other.value = '';
        syncPredSlot(j);
      }
    }
    sel.value = key || '';
    pred.picks[i].key = sel.value;
    syncPredSlot(i);
  }
  function fillSlotFromQuick(key) {
    if (!key || !INDEX || !INDEX.byKey[key]) return;
    var target = -1;
    for (var i = 0; i < PRED_SLOTS; i++) { if (!pred.picks[i].key) { target = i; break; } }
    if (target === -1) { setPredMsg('3곳이 이미 채워졌습니다. 바꾸려면 칸에서 분야를 바꿔 주세요.', true); return; }
    setPredSlotKey(target, key);
    setPredMsg(INDEX.byKey[key].name + '을(를) 예측 ' + (target + 1) + '번 칸에 넣었습니다. ‘바뀐다 / 지킨다’를 골라 주세요.');
  }
  function currentSlotPicks() {
    var out = [];
    for (var i = 0; i < PRED_SLOTS; i++) {
      var sel = $('#pred-cat-' + i);
      out.push({ key: sel ? sel.value : pred.picks[i].key, pick: pred.picks[i].pick });
    }
    return out;
  }
  function savePred() {
    if (!INDEX) { setPredMsg('분야 목록을 불러오는 중입니다. 잠시 후 다시 눌러 주세요.', true); return; }
    var picks = currentSlotPicks();
    if (!validPicks(picks)) {
      setPredMsg('3곳 모두 서로 다른 분야를 고르고, 각 칸에서 ‘바뀐다’ 또는 ‘지킨다’를 골라 주세요.', true);
      return;
    }
    var all = readPreds();
    all[WEEK_START] = picks.map(function (p) { return { key: p.key, pick: p.pick }; });
    if (!writePreds(all)) {
      setPredMsg('브라우저 저장소(localStorage)에 저장하지 못했습니다. 시크릿 모드에서는 창을 닫으면 기록이 사라집니다.', true);
      return;
    }
    setPredMsg('이번 주(' + WEEK_START + ') 예측을 저장했습니다. 다음 주(' + (PRED_NEXT_WEEK || '다음 회차') +
      ') 데이터가 갱신되면 자동으로 채점됩니다.');
    renderPredHistory();
  }
  function shareCurrentPred() {
    var saved = readPreds()[WEEK_START];
    var slots = currentSlotPicks();
    var picks = validPicks(slots) ? slots : (wellFormed(saved) ? saved : null);
    if (!picks) { setPredMsg('공유할 예측이 없습니다. 먼저 3곳을 고르고 ‘바뀐다 / 지킨다’를 선택해 주세요.', true); return; }
    var url = predShareUrl(WEEK_START, picks);
    copyText(url).then(function (ok) {
      setPredMsg(ok ? '공유 링크를 복사했습니다: ' + url : '공유 링크: ' + url, !ok);
    });
  }
  function topHot(n) {
    if (!INDEX) return [];
    return INDEX.categories.filter(function (c) { return c.level === 'hot'; })
      .sort(function (a, b) {
        return (b.pressure - a.pressure) ||
          ((a.gap == null ? 999 : a.gap) - (b.gap == null ? 999 : b.gap)) ||
          a.name.localeCompare(b.name);
      }).slice(0, n);
  }
  function modelFill() {
    if (!INDEX) { setPredMsg('분야 목록을 불러오는 중입니다. 잠시 후 다시 눌러 주세요.', true); return; }
    var tops = topHot(PRED_SLOTS);
    if (!tops.length) { setPredMsg('교체 임박 등급 분야가 없습니다.', true); return; }
    for (var i = 0; i < PRED_SLOTS; i++) {
      var c = tops[i];
      if (c) { setPredSlotKey(i, c.key); pred.picks[i].pick = 'change'; syncPredSlot(i); }
    }
    setPredMsg('모델 추천 — 흔들림 점수 상위 ' + tops.length + '곳을 채우고 ‘바뀐다’에 표를 놓았습니다. 그대로 저장하거나 바꿔도 됩니다.');
  }

  /* 채점: 예측한 주의 ‘다음 회차’가 스냅샷에 있으면 실제 교체 여부(changes)와 비교 */
  function gradePick(week, p) {
    var c = INDEX && INDEX.byKey[p.key];
    if (!c || !p || !p.pick) return { status: 'missing' };
    var wk = c.weeks || [];
    var idx = wk.indexOf(week);
    if (idx < 0) return { status: 'missing' };
    if (idx + 1 >= wk.length) return { status: 'pending' };
    var actual = (c.changes || [])[idx + 1] === 1;
    return { status: 'graded', actual: actual, correct: (p.pick === 'change') === actual, to: wk[idx + 1] };
  }
  function modelRowFor(week) {
    var rows = (INDEX && INDEX.model_history) || [];
    for (var i = 0; i < rows.length; i++) { if (rows[i].from === week) return rows[i]; }
    return null;
  }
  function pickRowHtml(week, p) {
    var c = INDEX && INDEX.byKey[p.key];
    var g = gradePick(week, p);
    var name = c
      ? '<a href="' + esc(c.url) + '">' + esc(c.name) + '</a> <a class="genrank-link" href="' + esc(c.genrank) + '" target="_blank" rel="noopener">↗ GenRank</a>'
      : '<span>' + esc(p.key) + (g.status === 'missing' ? ' (스냅샷에 없는 분야)' : '') + '</span>';
    var result;
    if (g.status === 'pending') {
      result = '<span class="ph-pick-result pending">채점 대기 — 다음 주(' + esc(PRED_NEXT_WEEK || '다음 회차') + ') 갱신 시</span>';
    } else if (g.status === 'graded') {
      result = '<span class="ph-pick-result ' + (g.correct ? 'hit' : 'miss') + '">' +
        (g.correct ? '적중' : '빗나감') + ' — 실제 ' + (g.actual ? '교체' : '방어') + ' (' + esc(g.to) + ' 주)</span>';
    } else {
      result = '<span class="ph-pick-result miss">채점 불가 — 기록 없음</span>';
    }
    return '<li><span class="ph-pick-name">' + name + '</span>' +
      '<span class="ph-pick-call">내 예측 <strong>' + pickWord(p.pick) + '</strong></span>' + result + '</li>';
  }
  function weekCardHtml(week, picks) {
    var graded = [], pending = 0;
    picks.forEach(function (p) {
      var g = gradePick(week, p);
      if (g.status === 'graded') graded.push(g);
      if (g.status === 'pending') pending++;
    });
    var correct = graded.filter(function (g) { return g.correct; }).length;
    var score = graded.length
      ? '<span class="ph-score"><strong>' + correct + ' / ' + graded.length + '</strong> 적중' + (pending ? ' · ' + pending + '곳 채점 대기' : '') + '</span>'
      : '<span class="ph-score">' + (pending ? '채점 대기 — 다음 주(' + esc(PRED_NEXT_WEEK || '다음 회차') + ') 데이터 갱신 시 자동 채점' : '채점 대기') + '</span>';
    var m = modelRowFor(week);
    var model = m
      ? '<p class="note">같은 주 모델 성적 — 교체 임박 ' + m.levels.hot.n + '곳 중 ' + m.levels.hot.flips + '곳 실제 교체(' + m.levels.hot.rate + '%) · 전체 교체율 ' + m.rate + '%</p>'
      : '';
    var url = predShareUrl(week, picks);
    return '<article class="ph-week" data-week="' + esc(week) + '">' +
      '<div class="ph-head"><p class="ph-title">측정 주 ' + esc(week) +
      (week === WEEK_START ? ' <small>(' + esc(WEEK_LABEL) + ' 주간 · 이번 주)</small>' : '') + '</p>' + score + '</div>' +
      '<ul class="ph-picks">' + picks.map(function (p) { return pickRowHtml(week, p); }).join('') + '</ul>' + model +
      '<p class="more"><button type="button" class="btn btn-small" data-pred-share-url="' + esc(url) + '">이 예측 공유 링크 복사</button></p>' +
      '</article>';
  }
  function renderPredHistory() {
    var box = $('#pred-history-list');
    if (!box || !INDEX) return;
    var all = readPreds();
    var weeks = Object.keys(all).filter(function (w) { return Array.isArray(all[w]) && all[w].length; }).sort().reverse();
    var totalG = 0, totalC = 0;
    weeks.forEach(function (w) {
      all[w].forEach(function (p) {
        var g = gradePick(w, p);
        if (g.status === 'graded') { totalG++; if (g.correct) totalC++; }
      });
    });
    var sumEl = $('#pred-record-summary');
    if (sumEl) {
      sumEl.textContent = weeks.length
        ? '(' + weeks.length + '주 저장 · 채점된 ' + totalG + '곳 중 ' + totalC + '곳 적중' + (totalG ? ' · ' + Math.round(totalC / totalG * 100) + '%' : '') + ')'
        : '';
    }
    box.innerHTML = weeks.map(function (w) { return weekCardHtml(w, all[w]); }).join('');
    var empty = $('#pred-history-empty');
    if (empty) empty.hidden = weeks.length > 0;
  }

  /* ?pred= 공유 링크 */
  function parsePredParam(val) {
    var parts = String(val || '').split(':');
    if (parts.length !== 2) return null;
    var week = parts[0].trim();
    if (!/^\d{4}-\d{2}-\d{2}$/.test(week)) return null;
    var picks = parts[1].split(',').map(function (s) {
      var t = s.split('=');
      var pick = t[1] === 'change' ? 'change' : (t[1] === 'hold' ? 'hold' : '');
      return { key: (t[0] || '').trim(), pick: pick };
    }).filter(function (p) { return p.key && p.pick; });
    if (!picks.length || picks.length > PRED_SLOTS) return null;
    return { week: week, picks: picks };
  }
  function renderSharedPred() {
    var el = $('#pred-shared');
    if (!el) return;
    var sp = pred.shared;
    if (!sp) { el.hidden = true; el.innerHTML = ''; return; }
    if (!INDEX) { el.hidden = false; el.innerHTML = '<p><strong>공유받은 예측</strong> — 분야 목록을 불러오는 중…</p>'; return; }
    var saved = readPreds()[sp.week];
    var already = false;
    if (saved && saved.length === sp.picks.length) {
      already = sp.picks.every(function (p, i) { return saved[i] && saved[i].key === p.key && saved[i].pick === p.pick; });
    }
    el.hidden = false;
    el.innerHTML = '<h4>공유받은 예측 — 측정 주 ' + esc(sp.week) + ' (' + sp.picks.length + '곳)</h4>' +
      '<ul>' + sp.picks.map(function (p) { return pickRowHtml(sp.week, p); }).join('') + '</ul>' +
      '<p class="note">' + (sp.week === WEEK_START
        ? '이번 주 예측입니다. 다음 주(' + esc(PRED_NEXT_WEEK || '다음 회차') + ') 데이터가 갱신되면 자동으로 채점됩니다.'
        : '지난주 예측입니다 — 위 결과는 실제 다음 주 회차와 비교한 채점입니다.') + '</p>' +
      '<button type="button" class="btn btn-solid" id="pred-save-shared"' + (already ? ' disabled' : '') + '>' +
      (already ? '이미 내 기록에 저장됨' : '이 예측을 내 기록에 저장') + '</button>' +
      (sp.week === WEEK_START ? ' <button type="button" class="btn" id="pred-copy-shared">이 예측으로 내 칸 채우기</button>' : '') +
      ' <button type="button" class="btn" data-pred-share-url="' + esc(predShareUrl(sp.week, sp.picks)) + '">공유 링크 복사</button>';
  }
  function saveSharedPred() {
    var sp = pred.shared;
    if (!sp) return;
    var all = readPreds();
    all[sp.week] = sp.picks.map(function (p) { return { key: p.key, pick: p.pick }; });
    if (!writePreds(all)) { setPredMsg('브라우저 저장소(localStorage)에 저장하지 못했습니다.', true); return; }
    setPredMsg('공유받은 예측(' + sp.week + ')을 내 기록에 저장했습니다.');
    renderPredHistory();
    renderSharedPred();
  }
  function copySharedToSlots() {
    var sp = pred.shared;
    if (!sp || !INDEX) return;
    for (var i = 0; i < PRED_SLOTS; i++) {
      var p = sp.picks[i];
      if (!p) continue;
      setPredSlotKey(i, p.key);
      pred.picks[i].pick = p.pick;
      syncPredSlot(i);
    }
    setPredMsg('공유받은 예측을 위 칸에 채웠습니다. 그대로 저장하거나 바꿔도 됩니다.');
    var board = $('#predict-board');
    if (board && board.scrollIntoView) board.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function bindPredictEvents() {
    $$('.pred-cat').forEach(function (sel) {
      sel.addEventListener('change', function () {
        setPredSlotKey(parseInt(sel.getAttribute('data-slot'), 10), sel.value);
      });
    });
    $$('.pred-choice').forEach(function (b) {
      b.addEventListener('click', function () {
        var i = parseInt(b.getAttribute('data-slot'), 10);
        var pick = b.getAttribute('data-pick');
        pred.picks[i].pick = (pred.picks[i].pick === pick) ? '' : pick;
        syncPredSlot(i);
      });
    });
    $$('[data-pred-quick]').forEach(function (b) {
      b.addEventListener('click', function () { fillSlotFromQuick(b.getAttribute('data-pred-quick')); });
    });
    var save = $('#pred-save'); if (save) save.addEventListener('click', savePred);
    var fill = $('#pred-model-fill'); if (fill) fill.addEventListener('click', modelFill);
    var share = $('#pred-share'); if (share) share.addEventListener('click', shareCurrentPred);

    document.addEventListener('click', function (e) {
      if (!e.target.closest) return;
      var t = e.target.closest('[data-pred-share-url],#pred-save-shared,#pred-copy-shared');
      if (!t) return;
      if (t.id === 'pred-save-shared') { saveSharedPred(); return; }
      if (t.id === 'pred-copy-shared') { copySharedToSlots(); return; }
      var url = t.getAttribute('data-pred-share-url');
      if (url) copyText(url).then(function (ok) { setPredMsg(ok ? '공유 링크를 복사했습니다: ' + url : '공유 링크: ' + url, !ok); });
    });
  }

  function initPredict() {
    if (!$('#predict-board')) return;
    var raw = new URLSearchParams(window.location.search).get('pred');
    if (raw) pred.shared = parsePredParam(raw);
    bindPredictEvents();
    for (var i = 0; i < PRED_SLOTS; i++) { pred.picks[i].key = ''; pred.picks[i].pick = ''; syncPredSlot(i); }
    if (pred.shared) renderSharedPred();
    loadIndex().then(function () {
      syncAllPredSlots();
      renderSharedPred();
      renderPredHistory();
    }).catch(function () { /* showIndexError 처리 */ });
  }

  function boot() {
    parseParams();
    initWatchPanel();
    initDuel();
    initNextFilter();
    initShareCurrent();
    initPredict();
    document.addEventListener('click', function (e) {
      if (e.target.closest && e.target.closest('[data-watch-retry]')) { e.preventDefault(); retryIndex(); }
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
