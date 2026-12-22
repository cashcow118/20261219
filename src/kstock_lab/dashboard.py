"""Self-contained dashboard. No network, third-party scripts or embedded credentials."""
from html import escape
from pathlib import Path

LABELS = {"research_eligible":"조건 충족","excluded":"제외","watch":"관찰","insufficient_data":"자료 부족"}
CATEGORIES = dict(zip("catalyst candle trend flow sector volume nxt oscillator".split(),
                      "공시·뉴스 종가강도 추세 수급 업종 거래량 저녁장 보조지표".split()))
REASONS = dict(zip("risk_blocked low_nxt_turnover wide_spread nxt_premium_chase price_chase below_provisional_score_threshold technical_route_not_confirmed two_or_more_nxt_observations_with_source confirmed_session_history".split(),
                   ["위험 신호","NXT 거래대금 부족","호가 간격 과다","괴리율 과열","급등","기준 점수 미달","기술 조건 미충족","NXT 관측 부족","일봉 연속성 미확인"]))

def fmt(value, pattern=",.0f"):
    return "—" if value is None else format(value,pattern)

def panel(report):
    rows = report.get("results", [])
    selected = next((r for r in rows if r["selected"]),None)
    title = selected["name"]+" · "+selected["symbol"] if selected else "선정 없음"
    summary = (f'{selected["score_lower"]} / 100점' if selected else
               ("공동 1위" if "tie" in report.get("reason","") else "조건 충족 여부와 수집 상태를 확인하세요"))
    if report.get("reason")=="data failure":
        summary = "분석 중단 · 일봉 수집 범위 또는 입력 형식을 확인하세요"
    if "coverage" in report:
        c = report["coverage"]
        summary += f'　·　일봉 {c["history"]}개　·　NXT 관측 {c["quotes"]}개'
    html = f'<article><small>{escape(report["as_of"])}  ·  {len(rows)}종목</small><h2>{escape(title)}</h2>{summary}</article>'
    html += '<div class="scroll"><table><thead><tr>'+''.join(f'<th>{s}</th>' for s in
        ["종목 / 상세 보기","판정","점수","KRX 종가","NXT","괴리율","외국인 억원","기관 억원","NXT 억원"])+'</tr></thead><tbody>'
    for r in sorted(rows,key=lambda r:not r["selected"]):
        n, extra = r["nxt"],r.get("live",{})
        reasons = r["missing"]+r["excluded_reasons"]+r["watch_reasons"]
        detail = " · ".join(REASONS.get(k,k) for k in reasons)
        scores = " / ".join(f'{CATEGORIES[k]} {v["lower"]}–{v["upper"]}' for k,v in r["categories"].items())
        info = [detail,scores,extra.get("headline",""),extra.get("source",""),extra.get("quote_at","")]
        html += '<tr><td><details><summary>'+escape(r["name"]+' '+r["symbol"])+'</summary><p>'+ '<br>'.join(escape(t) for t in info if t)+'</p></details></td>'
        status = "★ 선정" if r["selected"] else LABELS[r["status"]]
        pct = fmt(n.get("premium_pct"),"+.2f")
        cells = [status, str(r["score_lower"]) if r["score_lower"]==r["score_upper"] else f'{r["score_lower"]}–{r["score_upper"]}',
                 fmt(r["krx_close"]),fmt(n.get("last_price")),pct+"%" if pct!="—" else pct]
        cells += [fmt(v/1e8,"+,.2f") if v is not None else "—" for v in
                  (extra.get("foreign_net"),extra.get("institution_net"),n.get("turnover"))]
        html += ''.join(f'<td>{x}</td>' for x in cells)+'</tr>'
    return html+'</tbody></table></div>'

def render(reports, status, demo=False):
    tag = "합성 데이터 · 시연" if demo else "연구용 · KST"
    return """<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>KStock-Lab | 저녁장</title><style>
*{box-sizing:border-box}body{background:#eef3f5;color:#142f40;font:15px/1.6 system-ui;margin:4vw auto;width:min(94%,1180px)}
header,article{border-radius:16px;padding:24px;background:#102f40;color:white}
b,small{color:#79e0cc;letter-spacing:1px}h1,h2{margin:6px 0;font-size:clamp(22px,4vw,32px)}
article{margin-top:20px;background:#105950;border-radius:14px 14px 0 0}
.scroll{overflow:auto;background:white;border-radius:0 0 14px 14px}
table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}
td,th{padding:14px;border-bottom:1px solid #e1eaee}th{color:#527080;font-size:13px}
td:first-child,th:first-child{text-align:left}summary{cursor:pointer;font-weight:650}
details p{white-space:normal;width:260px;overflow-wrap:anywhere}input,button{padding:12px;border:1px solid #bdd0d5;border-radius:8px;background:white}
button{cursor:pointer}tr:hover{background:#eefaf7}footer{margin-top:24px;color:#456174}
</style><header><b>KSTOCK-LAB &nbsp; / &nbsp; """+tag+"""</b>
<h1>다음 거래일 후보</h1>19:00 1차 분석 &nbsp; · &nbsp; 19:40 재평가</header>
<p>"""+escape(status)+"""</p><input placeholder="종목명 또는 코드 검색" aria-label="종목 검색"
oninput="document.querySelectorAll('tbody tr').forEach(r=>r.hidden=!r.querySelector('summary').textContent.toLowerCase().includes(this.value.toLowerCase()))">
<button onclick="location.reload()">새로고침</button>"""+''.join(panel(r) for r in reports)+"""
<footer>점수는 상승 확률이 아닙니다. 수급은 잠정치일 수 있으며 뉴스 제목은 자동 분류하며 원문 검증은 별도입니다. 날짜와 수집 범위를 확인하세요. 자동 주문 기능은 없습니다.</footer></html>"""

def publish(path, reports, status, demo=False):
    path = Path(path)
    temp = path.with_suffix(".tmp")
    temp.write_text(render(reports,status,demo),encoding="utf-8")
    temp.replace(path)
