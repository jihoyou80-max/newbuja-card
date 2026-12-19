#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""명함 시세판 갱신 스크립트 — data/prices.json 하나로 index.html·pyo.html 두 명함을 다시 그린다.

쓰임
  python3 scripts/update_prices.py --fetch --render   # 국토부 실거래가 받아 prices.json·history.json 갱신 후 명함 HTML 반영
  python3 scripts/update_prices.py --render           # prices.json 그대로 명함 HTML만 다시 그림
  python3 scripts/update_prices.py --check            # 명함 HTML이 prices.json과 같은지 검사(다르면 exit 1)
  python3 scripts/update_prices.py --probe 202612     # 41171(안양 만안구) 단지 이름 목록 출력(별칭 맞출 때)

설계 원칙
  * 실거래가를 못 받아오면(키 없음·오류·형식 변경) 절대 기존 데이터를 지우지 않고 그대로 둔다. exit 0.
  * prices.json은 사람(피클)이 직접 고쳐도 되는 파일이다. 스크립트는 정해진 칸만 바꾼다.
    - 단지/평형의 label·spec(타입 표기 포함)은 건드리지 않는다.
    - 거래 목록(sale/jeon), 직전 거래(prev), 표시 기간(win), 조회 기준일(as_of)만 갱신한다.
  * 전세(jeon)에는 월세 계약(monthlyRent > 0)을 넣지 않는다. (국토부 RTMSDataSvcAptRent 응답 필드 monthlyRent)
  * --fetch 는 새 매매 실거래를 data/history.json(매매 전용 전체 기간 그래프용)에 중복 없이 누적한다.
  * 표준 라이브러리만 쓴다(추가 설치 없음).
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "prices.json")
HISTORY = os.path.join(ROOT, "data", "history.json")
PAGES = ["index.html", "pyo.html"]
TZ_SEOUL = dt.timezone(dt.timedelta(hours=9))

# ---------------------------------------------------------------- 단지 설정
# aliases: 국토부 응답의 aptNm에 들어 있는 이름 조각(공백 제거 후 비교)
# umd: 동 이름(같은 이름 단지가 다른 동에 있을 때 걸러내기)
# areas: 평형 라벨 -> (전용면적 하한, 상한) ㎡
LAWD_CD = "41171"  # 경기도 안양시 만안구
COMPLEXES = {
    "ep": dict(aliases=["석수e-편한세상", "석수e편한세상"], umd=["석수동"],
               areas={"24평형": (59.0, 61.0), "32평형": (84.0, 86.0), "42평형": (113.0, 116.0)}),
    "gn": dict(aliases=["석수경남아너스빌", "경남아너스빌"], umd=["석수동"],
               areas={"25평형": (55.0, 57.5), "32평형": (78.0, 79.8), "33평형": (79.8, 81.5), "42평형": (106.5, 109.0), "47평형": (120.0, 123.0)}),
    "art": dict(aliases=["아르테자이"], umd=["안양동"],
                areas={"16평형": (39.0, 40.5), "20평형": (49.0, 50.5), "24평형": (59.0, 61.0), "26평형": (62.0, 64.9), "31평형": (75.0, 77.5), "35평형": (84.0, 86.0)}),
    "ds": dict(aliases=["두산위브더아티움"], umd=["안양동"],
               areas={"16평형": (39.0, 41.0), "19평형": (46.0, 48.0), "24평형": (59.0, 61.0), "30평형": (73.0, 76.0), "34평형": (84.0, 86.0)}),
    "dj": dict(aliases=["대주파크빌"], umd=["석수동"],
               areas={"24평형": (59.0, 61.0), "33평형": (84.0, 86.0)}),
    "jk": dict(aliases=["안양구룡주공그린빌", "주공그린빌"], umd=["석수동"],
               areas={"22평형": (52.0, 54.5), "23평형": (59.0, 61.0), "31평형": (79.5, 82.0), "32평형": (84.0, 86.0), "42평형": (107.0, 110.0)}),
    "hd": dict(aliases=["관악산현대홈타운", "현대홈타운"], umd=["석수동"],
               areas={"26평형": (58.5, 61.0), "35평형": (84.0, 86.0)}),
    "ia": dict(aliases=["관악역이안", "석수이안"], umd=["석수동"],
               areas={"25평형": (59.0, 61.0), "33평형": (84.0, 86.0), "45평형": (120.0, 123.0)}),
}
ORDER = ["ep", "gn", "art", "ds", "dj", "jk", "hd", "ia"]

BASE_TRADE = "https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
BASE_RENT = "https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent"
MAX_ROWS = 6          # 평형당 최대 표시 건수
MONTHS_BACK = 36      # 직전 거래를 찾기 위해 거슬러 볼 개월 수 — 거래가 드문 평형(주공그린빌 42평형 매매 직전 2024.05, 31평형 2024.07, 경남 42평형 전세 직전 2025.05)의 직전 거래까지 잡도록 3년치를 본다

CHEV = ('<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>')


# ---------------------------------------------------------------- HTML 그리기
def rows_html(rows):
    out = []
    for r in rows:
        g = '<i class="g">%s</i>' % r["tag"] if r.get("tag") else ""
        out.append('<li><b class="p">%s</b><span class="m">%s · %s</span>%s</li>'
                   % (r["price"], r["date"], r["floor"], g))
    return "".join(out)


def col_html(kind, rows, prev, shared=False):
    lab = ' class="lab j"' if kind == "jeon" else ' class="lab"'
    name = "전세" if kind == "jeon" else "매매"
    head = '<div class="colhead"><span%s>%s</span>' % (lab, name)
    if rows:
        head += '<span class="cnt">%d</span>' % len(rows)
    head += "</div>"
    if rows:
        body = '<ul class="txs">%s</ul>' % rows_html(rows)
    else:
        none = "" if shared else '<p class="none">최근 1개월 거래 없음</p>'
        if prev:
            body = none + '<p class="prevtx"><span class="lab">직전</span><b>%s</b></p>' % prev
        else:
            body = none or '<p class="none">최근 1개월 거래 없음</p>'
    return '<div class="col">%s%s</div>' % (head, body)


def _area_id(key, label):
    m = re.match(r"(\d+)", label or "")
    return "%s%s" % (key, m.group(1) if m else re.sub(r"\W", "", label or ""))


def _panel_html(aid, label):
    return (
        '<button class="ch-toggle" type="button" aria-expanded="false" aria-controls="chart%(id)s">'
        '<span class="ic" aria-hidden="true">📊</span><span class="tx">매매 시세 그래프 보기</span>%(chev)s</button>'
        '<div class="ch-panel" id="chart%(id)s" hidden>'
        '<div class="ch-card">'
        '<div class="ch-head">'
        '<div class="ch-sum">'
        '<p class="ch-k" data-k>최근 평균</p>'
        '<p class="ch-v"><b data-v>–</b><span data-d>–</span></p>'
        '<p class="ch-n" data-n></p>'
        '</div>'
        '<div class="seg" role="tablist" aria-label="기간 선택">'
        '<button type="button" role="tab" data-period="1y" aria-selected="false">1년</button>'
        '<button type="button" role="tab" data-period="3y" aria-selected="true">3년</button>'
        '<button type="button" role="tab" data-period="all" aria-selected="false">전체</button>'
        '</div>'
        '</div>'
        '<svg class="ch-svg" viewBox="0 0 306 268" role="img" aria-label="%(label)s 매매 실거래 월 평균 추이"></svg>'
        '<div class="ch-legend">'
        '<span class="lg"><i class="ln"></i>월 평균</span>'
        '<span class="lg"><i class="dot"></i>개별 거래</span>'
        '<span class="src">국토부 매매 실거래</span>'
        '</div>'
        '</div>'
        '<div class="deals">'
        '<div class="deals-head"><span class="dh-lab">매매 실거래 내역</span><span class="dh-cnt" data-cnt></span></div>'
        '<ul class="deal-grid"></ul>'
        '<p class="deal-note">최신 12건 표시 · 해제·직거래 제외</p>'
        '</div>'
        '</div>'
        % {"id": aid, "label": label, "chev": CHEV})


def area_html(a, key=None, lo=0.0, hi=999.0):
    both_empty = not a.get("sale") and not a.get("jeon")
    note = '<p class="noneline">최근 1개월 매매·전세 실거래 없음</p>' if both_empty else ""
    aid = _area_id(key or "", a["label"])
    attrs = ''
    if key:
        attrs = ' data-cx="%s" data-label="%s" data-lo="%s" data-hi="%s"' % (key, a["label"], ("%g" % lo), ("%g" % hi))
        if str(a.get("win", "")).startswith("최근 1개월 없음"):
            attrs += ' data-stale="1"'
    head = ('<div class="area-top">'
            '<div class="at-head"><b>%s</b><span class="chips" data-chips></span></div>'
            '<div class="spark" data-spark aria-hidden="true"></div>'
            '<div class="specrow"><span class="spec">%s</span><span class="win">%s</span></div>'
            '</div>'
            % (a["label"], a["spec"], a.get("win", "")))
    return ('<div class="area"%s>%s%s<div class="tx2">%s%s</div>%s%s</div>'
            % (attrs, head, note,
               col_html("sale", a.get("sale") or [], a.get("sale_prev") or "", both_empty),
               col_html("jeon", a.get("jeon") or [], a.get("jeon_prev") or "", both_empty),
               _panel_html(aid, a["label"]), ""))


def _find_article(html, key):
    m = re.search(r'<article class="cx" data-cx="%s">' % re.escape(key), html)
    if not m:
        raise ValueError("단지 블록을 찾지 못했습니다: %s" % key)
    end = html.find("</article>", m.end())
    if end < 0:
        raise ValueError("단지 블록 끝을 찾지 못했습니다: %s" % key)
    return m.end(), end


def render_page(html, data):
    as_of = data["as_of"]                     # 2026-12-17
    dotted = as_of.replace("-", ".")           # 2026.12.17
    p = data["period"]
    p_from = p["from"][5:].replace("-", ".")   # 11.17
    p_to = p["to"][5:].replace("-", ".")       # 12.17
    m_start = "%d.1" % int(p["from"][5:7])     # 11.1

    for key in ORDER:
        cx = data["complexes"].get(key)
        if not cx:
            continue
        cfg = COMPLEXES.get(key, {})
        bands = cfg.get("areas", {})
        start, end = _find_article(html, key)
        inner = html[start:end]
        cut = inner.find('<div class="area"')
        if cut < 0:
            raise ValueError("평형 블록을 찾지 못했습니다: %s" % key)
        head = inner[:cut].rstrip()
        areas_html = []
        for a in cx["areas"]:
            lo, hi = bands.get(a["label"], (0.0, 999.0))
            areas_html.append(area_html(a, key, lo, hi))
        new_inner = head + "\n" + "".join(areas_html) + "\n        "
        html = html[:start] + new_inner + html[end:]

    # 조회 기준 스탬프
    html = re.sub(r'(<div class="stamp">)[^<]*(<br>조회 기준</div>)',
                  lambda m: m.group(1) + dotted + m.group(2), html, count=1)

    # 자료 안내 문구의 날짜
    html = re.sub(r"교차 확인 · [0-9.\~ ]+ 조회\.",
                  "교차 확인 · %s 조회." % dotted, html, count=1)
    html = re.sub(r"기간은 최근 1개월\([0-9.]+\~[0-9.]+\)",
                  "기간은 최근 1개월(%s~%s)" % (p_from, p_to), html, count=1)
    html = re.sub(r"11월 전체\([0-9.]+\~[0-9.]+\)",
                  "11월 전체(%s~%s)" % (m_start, p_to), html, count=1)
    return html


def canon(html):
    """비교용 정규화 — 태그 사이 공백만 접는다."""
    return re.sub(r">\s+<", "><", html.replace("\r\n", "\n")).strip()


def page_paths():
    return [os.path.join(ROOT, n) for n in PAGES]


def do_render(data, dry=False):
    changed = []
    for path in page_paths():
        html = open(path, encoding="utf-8").read()
        new = render_page(html, data)
        if canon(new) != canon(html):
            if not dry:
                open(path, "w", encoding="utf-8").write(new)
            changed.append(os.path.basename(path))
    print("[render] 갱신:", ", ".join(changed) if changed else "변동 없음")
    return changed


def do_check(data):
    bad = []
    for path in page_paths():
        html = open(path, encoding="utf-8").read()
        if canon(render_page(html, data)) != canon(html):
            bad.append(os.path.basename(path))
    if bad:
        print("[check] prices.json 과 다른 파일:", ", ".join(bad))
        return 1
    print("[check] OK — 명함 HTML이 data/prices.json 과 일치합니다.")
    return 0


# ---------------------------------------------------------------- 국토부 API
def _http(url, timeout=30, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bizcard-updater/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def _local(tag):
    return tag.split("}")[-1]


def _fix_text(s):
    """국토부 상세 API(Dev)가 한글을 \\xNN 이스케이프로 보내는 것을 복원한다."""
    if "\\x" in s:
        try:
            return (s.encode("latin1", "backslashreplace").decode("unicode_escape")
                    .encode("latin1").decode("utf-8"))
        except Exception:  # noqa: BLE001
            return s
    return s


def _items(raw):
    """XML 또는 JSON 응답에서 item 목록만 뽑는다."""
    text = raw.decode("utf-8", "replace").strip()
    if text.startswith("{"):
        obj = json.loads(text)
        body = (obj.get("response") or {}).get("body") or {}
        items = body.get("items") or {}
        item = items.get("item") if isinstance(items, dict) else items
        if item is None:
            return []
        return item if isinstance(item, list) else [item]
    root = ET.fromstring(raw)
    code, msg = None, None
    for el in root.iter():
        n = _local(el.tag)
        if n == "resultCode":
            code = (el.text or "").strip()
        elif n == "resultMsg":
            msg = (el.text or "").strip()
    if code not in (None, "00", "000"):
        raise RuntimeError("API 오류 resultCode=%s %s" % (code, msg))
    out = []
    for el in root.iter():
        if _local(el.tag) != "item":
            continue
        out.append({_local(c.tag): _fix_text((c.text or "").strip()) for c in el})
    return out


def fetch_month(base, key, ym, rows=1000):
    """한 달치 목록. 1000건을 넘으면 다음 페이지를 이어 받는다."""
    got, page = [], 1
    while page <= 5:
        q = urllib.parse.urlencode({
            "serviceKey": key, "LAWD_CD": LAWD_CD, "DEAL_YMD": ym,
            "pageNo": page, "numOfRows": rows,
        }, safe="")
        batch = _items(_http("%s?%s" % (base, q)))
        got += batch
        if len(batch) < rows:
            break
        page += 1
    return got


def probe(ym):
    key = os.environ.get("MOLIT_API_KEY", "").strip()
    names = {}
    for base in (BASE_TRADE, BASE_RENT):
        for it in fetch_month(base, key, ym):
            n = (it.get("aptNm") or "").replace(" ", "")
            u = (it.get("umdNm") or "").replace(" ", "")
            names[(n, u)] = names.get((n, u), 0) + 1
    for (n, u), c in sorted(names.items(), key=lambda x: (-x[1], x[0])):
        print("%-24s %-8s %4d건" % (n, u, c))
    return 0


def _won(man):
    man = int(str(man).replace(",", "").strip() or 0)
    if man >= 10000:
        eok, rest = divmod(man, 10000)
        return "%d억%s" % (eok, (" %s" % format(rest, ",")) if rest else "")
    return format(man, ",")


def _date_of(it):
    try:
        return dt.date(int(it.get("dealYear") or 0), int(it.get("dealMonth") or 0),
                       int(it.get("dealDay") or 0))
    except ValueError:
        return None


def _monthly_rent(it):
    """월세 계약 여부 — RTMSDataSvcAptRent 응답의 monthlyRent(월세금액)가 0보다 크면 월세."""
    for k in ("monthlyRent", "monthlyRentAmount", "monthlyRentManwon"):
        v = str(it.get(k) or "").replace(",", "").strip()
        if v in ("", "0", "-"):
            continue
        try:
            if float(v) > 0:
                return True
        except ValueError:
            return True
    return False


def _is_monthly(it):
    return _monthly_rent(it)


def month_list(today, back=MONTHS_BACK):
    y, m = today.year, today.month
    out = []
    for _ in range(back):
        out.append("%04d%02d" % (y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out


def fetch_all(key, today):
    """최근 몇 달치 매매·전세 원본 목록(단지 무관)을 한 번만 받아 둔다."""
    trade, rent = [], []
    for ym in month_list(today):
        trade += fetch_month(BASE_TRADE, key, ym)
        rent += fetch_month(BASE_RENT, key, ym)
    return trade, rent


def pick(rows, cfg):
    """해당 단지·동의 거래만 고르고, 해제 거래는 뺀다."""
    got = []
    for it in rows:
        if (it.get("cdealType") or "").upper() == "O":       # 해제된 거래 제외
            continue
        n = (it.get("aptNm") or "").replace(" ", "")
        # 별칭이 단지 이름 안에 들어 있는지만 본다. 반대 방향(n in 별칭)까지 허용하면
        # 이름이 짧은 다른 단지(예: 석수동 '석수')가 '석수이안·석수경남아너스빌' 별칭에 걸려 들어온다.
        if not any(a in n for a in cfg["aliases"]):
            continue
        if cfg["umd"] and (it.get("umdNm") or "").replace(" ", "") not in cfg["umd"]:
            continue
        try:
            area = float(it.get("excluUseAr") or 0)
        except ValueError:
            continue
        d = _date_of(it)
        if not d:
            continue
        got.append((d, area, it))
    return got


def build_areas(old_areas, cfg, trade, rent, today):
    """기존 평형 틀(label·spec)은 그대로 두고 거래 칸만 새로 채운다.

    표시 기간: 이번 달 거래가 있으면 최근 1개월(오늘-30일 ~ 오늘),
    이번 달 거래가 없으면 지난달 1일 ~ 오늘(‘11월 전체’).
    전세(jeon)에는 월세 계약(monthlyRent > 0)을 넣지 않는다.
    """
    prev_month_first = (today.replace(day=1) - dt.timedelta(days=1)).replace(day=1)

    def rows_for(items, lo, hi, kind, start, end):
        sel = []
        for d, area, it in items:
            if not (lo <= area <= hi):
                continue
            if not (start <= d <= end):
                continue
            if kind == "jeon" and _monthly_rent(it):    # 월세는 시세판에서 제외
                continue
            sel.append((d, it))
        sel.sort(key=lambda x: x[0], reverse=True)
        return sel[:MAX_ROWS]

    def prev_for(items, lo, hi, kind, start):
        sel = []
        for d, area, it in items:
            if not (lo <= area <= hi) or d >= start:
                continue
            if kind == "jeon" and _monthly_rent(it):
                continue
            sel.append((d, it))
        if not sel:
            return ""
        d, it = max(sel, key=lambda x: x[0])
        amt = it.get("deposit") if kind == "jeon" else it.get("dealAmount")
        return "%s · %s · %s층" % (d.strftime("%y.%m.%d"), _won(amt), it.get("floor") or "?")

    def fmt(items, lo, hi, kind, start, end):
        out = []
        for d, it in rows_for(items, lo, hi, kind, start, end):
            if kind == "sale":
                amt, tag = it.get("dealAmount"), ""
            else:
                amt = it.get("deposit")
                ct = it.get("contractType") or ""
                tag = "갱신요구권" if "갱신요구권" in ct else ("갱신" if "갱신" in ct else "")
            out.append({"price": _won(amt), "date": d.strftime("%m.%d"),
                        "floor": "%s층" % (it.get("floor") or "?"), "tag": tag})
        return out

    def in_month(items, lo, hi, kind, start, end):
        for d, area, it in items:
            if not (lo <= area <= hi) or not (start <= d <= end):
                continue
            if kind == "jeon" and _monthly_rent(it):
                continue
            return True
        return False

    areas = []
    for a in old_areas:
        lo, hi = cfg["areas"].get(a["label"], (0.0, 999.0))
        cur_first = today.replace(day=1)
        has_cur = (in_month(trade, lo, hi, "sale", cur_first, today)
                   or in_month(rent, lo, hi, "jeon", cur_first, today))
        if has_cur:
            start, end = today - dt.timedelta(days=30), today
        else:
            start, end = prev_month_first, today
        sale = fmt(trade, lo, hi, "sale", start, end)
        jeon = fmt(rent, lo, hi, "jeon", start, end)
        if not sale and not jeon:
            win = "최근 1개월 없음"
            start = today - dt.timedelta(days=30)
        elif has_cur or any(int(r["date"].split(".")[0]) == today.month for r in sale + jeon):
            win = "%d.%02d~%d.%02d" % (start.month, start.day, today.month, today.day)
        else:
            win = "%d월 전체" % start.month
        areas.append(dict(a, win=win, sale=sale, jeon=jeon,
                          sale_prev=prev_for(trade, lo, hi, "sale", start),
                          jeon_prev=prev_for(rent, lo, hi, "jeon", start)))
    return areas


def _hist_record(d, it):
    return [int(d.strftime("%Y%m%d")),
            int(str(it.get("dealAmount") or "0").replace(",", "").strip() or 0),
            int(round(float(it.get("excluUseAr") or 0) * 100)),
            int(str(it.get("floor") or "0").strip() or 0)]


def update_history(trade, today):
    """이번에 받은 매매 실거래를 data/history.json 에 중복 없이 누적한다(해제·직거래 제외)."""
    if not os.path.exists(HISTORY):
        print("[history] data/history.json 이 없어 누적을 건너뜁니다.")
        return False
    try:
        h = json.load(open(HISTORY, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("[history] 읽기 실패 — 기존 파일 유지 (%s)" % e)
        return False
    cxmap = h.get("complexes") or {}
    added_total = 0
    for key in ORDER:
        cfg = COMPLEXES[key]
        old = cxmap.get(key) or []
        have = set(tuple(r) for r in old)
        new = []
        for d, area, it in pick(trade, cfg):
            if (it.get("dealingGbn") or "").strip() == "직거래":
                continue
            r = _hist_record(d, it)
            t = tuple(r)
            if t in have or r[1] <= 0 or r[2] <= 0:
                continue
            have.add(t)
            new.append(r)
        if new:
            merged = sorted(old + new)
            cxmap[key] = merged
            added_total += len(new)
            print("[history] %s +%d건 (총 %d건)" % (key, len(new), len(merged)))
    if added_total:
        h["as_of"] = today.isoformat()
        h.setdefault("range", {})["to"] = today.isoformat()
        with open(HISTORY, "w", encoding="utf-8") as f:
            json.dump(h, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    print("[history] 누적 %d건 — %s" % (added_total, HISTORY))
    return added_total > 0


def do_fetch(data):
    key = os.environ.get("MOLIT_API_KEY", "").strip()
    if not key:
        print("[fetch] MOLIT_API_KEY 가 없어 실거래가 조회를 건너뜁니다. "
              "(data/prices.json 그대로 유지)")
        return False
    today = dt.datetime.now(TZ_SEOUL).date()
    try:
        trade, rent = fetch_all(key, today)
    except Exception as e:  # noqa: BLE001
        print("[fetch] 실거래가 조회 실패 → 기존 데이터 유지 (%s: %s)" % (type(e).__name__, e))
        return False
    if not trade and not rent:
        print("[fetch] 응답이 비어 있어 기존 데이터를 유지합니다.")
        return False

    updated, rows_total, warnings = {}, 0, []
    for ckey in ORDER:
        old = data["complexes"].get(ckey)
        if not old:
            continue
        cfg = COMPLEXES[ckey]
        areas = build_areas(old["areas"], cfg, pick(trade, cfg), pick(rent, cfg), today)
        got = sum(len(a["sale"]) + len(a["jeon"]) for a in areas)
        if got == 0:
            warnings.append("%s: 새 거래 없음(기존 값 유지)" % ckey)
            continue
        updated[ckey] = {"areas": areas}
        rows_total += got
        print("[fetch] %s: %d건" % (ckey, got))
    for w in warnings:
        print("[fetch]", w)

    # 안전장치: 너무 적게 잡히면 파일을 건드리지 않는다.
    if len(updated) < 4:
        print("[fetch] 갱신된 단지가 %d곳뿐이라 데이터를 유지합니다." % len(updated))
        return False
    old_rows = sum(len(a["sale"]) + len(a["jeon"])
                   for c in data["complexes"].values() for a in c["areas"])
    if old_rows and rows_total < old_rows * 0.4:
        print("[fetch] 거래 건수가 급감(%d → %d)해 데이터를 유지합니다." % (old_rows, rows_total))
        return False

    data["complexes"].update(updated)
    data["as_of"] = today.isoformat()
    data["period"] = {"from": (today - dt.timedelta(days=30)).isoformat(), "to": today.isoformat()}
    data["updated_by"] = "scripts/update_prices.py (국토교통부 실거래가 공개 API)"
    print("[fetch] prices.json 갱신 완료 — %s 기준 %d건" % (data["as_of"], rows_total))
    update_history(trade, today)
    return True


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="명함 시세판 갱신")
    ap.add_argument("--fetch", action="store_true", help="국토부 실거래가를 받아 data/prices.json 갱신")
    ap.add_argument("--render", action="store_true", help="명함 HTML 다시 그리기(기본 동작)")
    ap.add_argument("--check", action="store_true", help="명함 HTML이 데이터와 일치하는지 검사")
    ap.add_argument("--probe", metavar="YYYYMM", help="단지 이름 목록 출력")
    args = ap.parse_args()

    if args.probe:
        return probe(args.probe)

    with open(DATA, encoding="utf-8") as f:
        data = json.load(f)

    if args.check:
        return do_check(data)

    if args.fetch:
        if do_fetch(data):
            with open(DATA, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.write("\n")
    do_render(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
