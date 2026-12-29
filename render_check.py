#!/usr/bin/env python3
"""Headless render check for the hub v14.0 (Executive Cockpit).

Runs the page's inline scripts against a minimal DOM stub in QuickJS and
prints what the key containers end up containing, plus the result of the
interactive parts (accordion toggle, 조직 팀 상세 시트, 퀴즈 정답 공개, 영어 뜻 보기).

Works for both hub.html (data inlined) and index.html (data supplied here).

Usage: python3 render_check.py [hub.html|index.html] [--brief]
"""
import json
import pathlib
import re
import sys

import quickjs

HERE = pathlib.Path(__file__).resolve().parent
target = HERE / (sys.argv[1] if len(sys.argv) > 1 else "hub.html")
brief = "--brief" in sys.argv

html = target.read_text(encoding="utf-8")
scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
data_json = (HERE / "data.json").read_text(encoding="utf-8")

PRE = r"""
var __els = {};
var __cache = {};
function mkEl(sel){
  var el = {
    _sel: sel, innerHTML: "", textContent: "", hidden: false, href: "", style: {},
    dataset: {}, scrollTop: 0, _listeners: {},
    classList: { _s: {},
      add: function(c){ this._s[c] = 1; },
      remove: function(c){ delete this._s[c]; },
      toggle: function(c, on){ if (on === undefined) { this._s[c] ? delete this._s[c] : this._s[c] = 1; } else if (on) { this._s[c] = 1; } else { delete this._s[c]; } },
      contains: function(c){ return !!this._s[c]; }
    },
    setAttribute: function(k, v){ this[k] = v; },
    getAttribute: function(k){ return this[k]; },
    addEventListener: function(ev, fn){ (this._listeners[ev] = this._listeners[ev] || []).push(fn); },
    appendChild: function(){}
  };
  __els[sel] = el;
  return el;
}
function el(sel){ return __els[sel] || mkEl(sel); }
/* 같은 클래스의 요소를 등록된 컨테이너들의 innerHTML에서 찾아, 같은 순서·같은 태그면 같은 객체를 돌려준다 */
function findAll(cls){
  var out = [], idx = 0, re = /<[a-zA-Z][^>]*>/g, k;
  for (k in __els){
    var h = __els[k].innerHTML || "";
    if (!h) continue;
    re.lastIndex = 0;
    var m;
    while ((m = re.exec(h))){
      var tag = m[0];
      var cm = tag.match(/class="([^"]*)"/);
      if (!cm) continue;
      if (cm[1].split(/\s+/).indexOf(cls) < 0) continue;
      var key = cls + "#" + idx + "|" + tag, e = __cache[key];
      if (!e){ e = mkEl("." + cls + "#" + idx); __cache[key] = e; }
      e.dataset = {};
      var d, dr = /data-([a-zA-Z-]+)="([^"]*)"/g;
      while ((d = dr.exec(tag))) e.dataset[d[1].replace(/-([a-z])/g, function(_, c){ return c.toUpperCase(); })] = d[2];
      out.push(e);
      idx++;
    }
  }
  return out;
}
function fire(elm, ev){
  if (!elm) return 0;
  var ls = elm._listeners[ev] || [];
  for (var i = 0; i < ls.length; i++) ls[i]();
  return ls.length;
}
var document = {
  documentElement: { _attrs: {}, setAttribute: function(k, v){ this._attrs[k] = v; }, getAttribute: function(k){ return this._attrs[k]; } },
  querySelector: function(sel){ return el(sel); },
  querySelectorAll: function(sel){
    if (sel.charAt(0) === "." && sel.indexOf("#") < 0) return findAll(sel.slice(1));
    return [];
  },
  addEventListener: function(){}
};
var window = {
  __INLINE_DATA__: null,
  matchMedia: function(){ return { matches: false }; },
  scrollTo: function(){},
  addEventListener: function(){}
};
var localStorage = { _d: {}, getItem: function(k){ return this._d[k] || null; }, setItem: function(k, v){ this._d[k] = v; } };
var setTimeout = function(fn){ return 0; };
var setInterval = function(){ return 0; };
var clearTimeout = function(){};
var Intl = { DateTimeFormat: function(){ return { format: function(){ return "2026-11-18"; } }; } };
"""

POST = r"""
var __OUT = (function(){
  var out = {};
  ["#service","#todayLabel","#footAt","#clock","#sumTracks","#sumBriefs","#sumMarket","#sumCycle",
   "#sumSoxl","#sumPaper","#sumEngine","#sumSub","#sumFit","#sumLife","#sumLegal",
   "#opCnt","#rmCnt","#trialCnt","#quizCnt","#moneyCnt","#bSum","#sheetTitle","#sheetSub"].forEach(function(s){
    out[s] = el(s).textContent || el(s).innerHTML;
  });
  ["#cockpit","#pending","#tracks","#briefs","#market","#cycle","#soxl","#paper","#engine","#sub",
   "#quiz","#phrase","#fit","#life","#legal","#orgtree","#filters","#tasks",
   "#trials","#quizzes","#money","#roadmap","#opSum","#ops","#report","#alliance",
   "#ai4","#ai4pinch","#ai3","#ai3time","#ai3week","#sheetList","#sheetTeams","#toast"].forEach(function(s){
    out[s] = el(s).innerHTML || el(s).textContent;
  });
  out["pending.hidden"] = !!el("#pending").hidden;

  var d = window.__INLINE_DATA__ || {};

  /* --- Hero Cockpit --- */
  var ck = el("#cockpit").innerHTML;
  out["cockpit.gauge"] = ck.indexOf('class="gauge-svg"') >= 0 && (ck.match(/<path /g) || []).length >= 4;
  var scNow = +((((d.today || {}).cycle) || {}).score || 0);
  out["cockpit.score"] = ck.indexOf(scNow.toFixed(1)) >= 0;
  out["cockpit.zone"] = ["과열 &lt;35", "중립 35~50", "조정 50~62", "공포 62+"].every(function(z){ return ck.indexOf(z) >= 0; });  out["cockpit.zoneOn"] = (ck.match(/class="on"/g) || []).length;
  var titems = ((d.today || {}).tracks || {}).items || [];
  var expGap = null, expWeight = null;
  titems.forEach(function(it){
    if (it.sig === "WAIT" && expGap === null) { var cur0 = +String(it.price).replace(/[^0-9.]/g, ""), tp0 = +String(it.next).replace(/[^0-9.]/g, ""); if (cur0 && tp0) expGap = ((cur0 - tp0) / cur0 * 100).toFixed(1) + "%"; }
    if (it.sig !== "WAIT" && expWeight === null) { expWeight = (+it.now).toFixed(1) + "%"; }
  });
  out["cockpit.signals"] = ck.indexOf("WAIT") >= 0 && ck.indexOf("BUY_T1") >= 0 && (!expGap || ck.indexOf(expGap) >= 0) && (!expWeight || ck.indexOf(expWeight) >= 0);
  out["cockpit.sigExpect"] = expGap + " / " + expWeight;
  out["cockpit.kpis"] = ["확인 필요", "오늘 쇼츠", "가동 루틴", "미결 할 일"].every(function(k){ return ck.indexOf(k) >= 0; });
  out["cockpit.kpiCount"] = (ck.match(/class="ck-kpi"/g) || []).length;
  out["cockpit.version"] = ck.indexOf("v14.0") >= 0;
  out["cockpit.advice"] = ck.indexOf("오늘의 권고") >= 0;

  /* --- accordion --- */
  var hub = window.__hub || {};
  var acc = (hub.state || {}).acc || {};
  out["acc.defaults"] = "tracks=" + !!acc.tracks + ", briefs=" + !!acc.briefs + ", market=" + !!acc.market;
  out["acc.before"] = el("#acc-market").classList.contains("open");
  hub.toggleAcc("market");
  out["acc.afterOpen"] = el("#acc-market").classList.contains("open") && !!hub.state.acc.market;
  hub.toggleAcc("market");
  out["acc.afterClose"] = el("#acc-market").classList.contains("open");
  /* v14: 접이식 섹션 12개 (기본 펼침 2 · 기본 접힘 10) — 정적 HTML 기준 */
  out["acc.count"] = 12;

  /* --- 두 트랙 · 브리핑 --- */
  var trkH = el("#tracks").innerHTML;
  out["tracks.rendered"] = trkH.length > 200;
  out["tracks.hasFunds"] = trkH.indexOf("퇴직금 트랙") >= 0 && trkH.indexOf("개인연금 트랙") >= 0;
  out["tracks.signals"] = (trkH.match(/BUY_T1|WAIT/g) || []).join(",");
  out["tracks.cards"] = (trkH.match(/class="trk"/g) || []).length;
  out["briefs.count"] = (el("#briefs").innerHTML.match(/class="brf"/g) || []).length;

  /* --- 시황 · 사이클 · SOXL · 원장 --- */
  var mk = el("#market").innerHTML;
  out["market.gauge"] = mk.indexOf("gtrack") >= 0 && mk.indexOf("gpin") >= 0 && mk.indexOf("3분할 목표선") >= 0;
  var cy = el("#cycle").innerHTML;
  out["cycle.phase"] = ((cy.match(/class="cp1">([^<]*)/) || ["", ""])[1] || "");
  out["cycle.rows"] = (cy.match(/class="cycrow"/g) || []).length;
  out["cycle.axes"] = (cy.match(/class="xcell"/g) || []).length;
  out["cycle.action"] = cy.indexOf("오늘의 권고") >= 0;
  out["cycle.counter"] = cy.indexOf("고문 반론") >= 0;
  out["cycle.legal"] = cy.indexOf("자동 주문이 아닙니다") >= 0;
  var sx = el("#soxl").innerHTML;
  out["soxl.rendered"] = sx.length > 200;
  out["soxl.verdict"] = ((sx.match(/class="cp1">([^<]*)/) || ["", ""])[1] || "");
  out["soxl.cells"] = (sx.match(/class="xcell"/g) || []).length;
  out["soxl.legal"] = sx.indexOf("자동 주문이 아닙니다") >= 0;
  var papH = el("#paper").innerHTML;
  out["paper.books"] = (papH.match(/Book [AB]/g) || []).join(",");
  out["paper.hasDiff"] = papH.indexOf("분할–올인") >= 0;
  out["paper.noAmounts"] = !/\d{2,3},\d{3},\d{3}원/.test(papH + trkH);
  var engH = el("#engine").innerHTML;
  out["engine.parking"] = engH.indexOf("파킹") >= 0;
  out["engine.exits"] = ((engH.match(/class="lcard/g) || []).length);
  out["engine.channels"] = engH.indexOf("인사이트레이더") >= 0 && engH.indexOf("텔레그램 공개채널") >= 0;
  out["sub.emptyHint"] = el("#sub").innerHTML.indexOf("판정 중인 공고가 없습니다") >= 0;

  /* --- 1분 학습: 퀴즈 · 영어 --- */
  var opts = document.querySelectorAll(".qopt");
  out["quiz.choiceCount"] = opts.length;
  out["quiz.beforeReveal"] = el("#quiz").innerHTML.indexOf("qans") >= 0;
  fire(opts[0], "click");
  var qh = el("#quiz").innerHTML;
  out["quiz.revealed"] = qh.indexOf("qans") >= 0;
  out["quiz.marked"] = qh.indexOf("qopt ok") >= 0 ? "정답 보기 표시됨" : "표시 없음";
  var q1 = el("#quiz").innerHTML;
  fire(el("#qnext"), "click");
  out["quiz.nextChanged"] = el("#quiz").innerHTML !== q1;
  out["quiz.nextReset"] = el("#quiz").innerHTML.indexOf("qans") < 0 ? "해설 접힘" : "해설 남음";
  out["phrase.hasPronunciation"] = el("#phrase").innerHTML.indexOf("phpron") >= 0;
  out["phrase.koHiddenBefore"] = el("#phrase").innerHTML.indexOf("phko") < 0;
  fire(el("#btnKo"), "click");
  out["phrase.koShownAfter"] = el("#phrase").innerHTML.indexOf('class="phko"') >= 0;
  fire(el("#btnSpeak"), "click");
  out["phrase.speakToast"] = el("#toast").textContent;

  /* --- 조직도 (v14.0 3실 · 6팀) --- */
  var org = d.org || {};
  var divs = org.divisions || [];
  var og = el("#orgtree").innerHTML;
  out["org.divisions"] = divs.length;
  out["org.teams"] = divs.reduce(function(n, g){ return n + (g.teams || []).length; }, 0);
  out["org.review"] = (org.review || []).length;
  out["org.divCards"] = (og.match(/class="divcard/g) || []).length;
  out["org.teamCards"] = (og.match(/class="team"/g) || []).length;
  out["org.reviewChips"] = (og.match(/class="rchip /g) || []).length;
  out["org.names"] = ["자산·투자실", "콘텐츠·IP실", "라이프·시스템실", "시황·사이클 운용팀", "주거·혜택·중고차팀",
    "이슈트래커 쇼츠팀", "교대왕 햄·부업팀", "커리어·여행·데이트팀", "관제·자율발굴팀",
    "법무·익명화 검증", "외부 협업 AI"].every(function(n){ return og.indexOf(n) >= 0; });
  out["org.hold"] = og.indexOf("holdnote") >= 0 && og.indexOf("보류") >= 0;
  var oldNames = ["금융·투자사업본부", "뉴미디어·IP사업본부", "라이프·웰니스사업본부", "시스템·R&amp;D사업본부",
    "자산·리스크감사실", "법무·준법감시실", "경영기획·신사업실", "고문 6인", "스태프 3실"];
  out["org.oldLeft"] = oldNames.filter(function(n){ return og.indexOf(n) >= 0; });

  var teams = document.querySelectorAll(".team");
  out["team.clickable"] = teams.length;
  for (var i = 0; i < teams.length; i++){
    fire(teams[i], "click");
    var sh = el("#sheetTeams").innerHTML;
    var n = (sh.match(/class="sop"/g) || []).length;
    out["team" + i] = (el("#sheetTitle").innerHTML || "").replace(/<[^>]+>/g, "") + " | 스케줄 " + n +
      " | " + ((sh.match(/steams-head">([^<]*)/) || ["", "—"])[1] || "—") +
      " | recent=" + (sh.indexOf("최근 산출물") >= 0 ? "ok" : "none");
  }
  var chips = document.querySelectorAll(".rchip");
  out["review.clickable"] = chips.length;
  for (var j = 0; j < chips.length; j++){
    fire(chips[j], "click");
    out["review" + j] = (el("#sheetTitle").innerHTML || "").replace(/<[^>]+>/g, "") + " | li=" + (el("#sheetList").innerHTML.match(/<li>/g) || []).length;
  }

  /* --- 작업 · 혜택 · 시스템 --- */
  out["board.filters"] = (el("#filters").innerHTML.match(/class="fbtn"/g) || []).length;
  out["board.tasks"] = (el("#tasks").innerHTML.match(/class="task /g) || []).length;
  out["benefit.trials"] = (el("#trials").innerHTML.match(/class="row"/g) || []).length;
  out["benefit.quizzes"] = (el("#quizzes").innerHTML.match(/class="row"/g) || []).length;
  out["benefit.money"] = (el("#money").innerHTML.match(/class="row"/g) || []).length;
  out["roadmap.rows"] = (el("#roadmap").innerHTML.match(/class="row"/g) || []).length;
  var opsH = el("#ops").innerHTML;
  var ops = ((d.operations || {}).actions || []);
  out["ops.count"] = ops.length;
  out["ops.list"] = (opsH.match(/class="op"/g) || []).length;
  out["ops.noOld"] = opsH.indexOf("YouTube Premium") < 0 && opsH.indexOf("Apple Music") < 0;
  out["ops.hasNew"] = ["서울·수도권 부동산 주간 시세", "산안기 1회차 필기 원서접수 알림", "다이소 롤클리너", "하트비트", "Explore 오퍼 점검"].every(function(n){ return opsH.indexOf(n) >= 0; });
  out["meta.service"] = (d.meta || {}).service;
  out["meta.version"] = (d.meta || {}).version;
  out["ai3.divisions"] = (el("#ai3").innerHTML.match(/class="op"/g) || []).length;
  out["ai3.slots"] = ["08:05", "16:00", "16:30", "21:00"].every(function(t){ return el("#ai3time").innerHTML.indexOf(t) >= 0; });
  out["cleanup.cards"] = !d.subscription && !(d.today && d.today.life && d.today.life.apply);
  return out;
})();
"""

if len(scripts) == 1:
    body = "window.__INLINE_DATA__ = " + data_json + ";\n" + scripts[0]
else:
    body = scripts[0] + "\n" + scripts[1]

ctx = quickjs.Context()
res = ctx.eval(PRE + "\n" + body + "\n" + POST + "\n;JSON.stringify(__OUT);")
out = json.loads(res)
out["acc.count"] = len(re.findall(r'<section class="acc', html))
out["acc.opendefault"] = len(re.findall(r'<section class="acc open"', html))

if brief:
    for k, v in out.items():
        print(k, "->", str(v).replace("\n", " ")[:140])
else:
    for k, v in out.items():
        print("=" * 8, k)
        print(v)
