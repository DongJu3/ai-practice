"""선생님 모드 도우미 (/collect-results, /analyze-results, /create-report, /teacher-dashboard).

읽는 파일: information-processing-quiz/data/results.json 과 data/results-*.json
         (학생이 앱의 [결과 내보내기]로 받은 results.json 을 results-이름.json 으로 넣으면 함께 수집)
쓰는 파일: information-processing-quiz/teacher_report.html (html 단계만)

사용법:
  python .claude/scripts/teacher_report.py collect   # 수집·검증
  python .claude/scripts/teacher_report.py analyze   # 분석·비교
  python .claude/scripts/teacher_report.py report    # 플레이어별 점수·정답률·등급(상대평가) 보고서 (Markdown 출력)
  python .claude/scripts/teacher_report.py html      # teacher_report.html 생성
각 단계는 성공 시 'PASS <단계>', 실패 시 'FAIL <단계>: 이유' 를 출력하고 종료 코드 1로 끝난다.
"""

import datetime
import glob
import html
import json
import os
import re
import statistics
import sys

sys.stdout.reconfigure(encoding="utf-8")

SUBJECTS = ["소프트웨어 설계", "소프트웨어 개발", "데이터베이스 구축", "프로그래밍 언어 활용", "정보시스템 구축관리"]
DIFFICULTIES = ["초급", "중급", "상급"]
# 상대평가: 평균 점수 순위의 상위 비율(백분위) 기준. (등급, 상위 몇 % 이내)
GRADES = [("A", 20), ("B", 40), ("C", 60), ("D", 80), ("F", 100)]
GRADE_RULE = "상대평가, 평균 점수 순위의 상위 비율 기준: A 상위 20% · B 20~40% · C 40~60% · D 60~80% · F 80~100%"
NICKNAME = re.compile(r"^[가-힣A-Za-z0-9_]{2,12}$")


def fail(step, msg):
    print(f"FAIL {step}: {msg}")
    sys.exit(1)


def find_base():
    for cand in (".", "..", "../.."):
        base = os.path.join(cand, "information-processing-quiz")
        if os.path.isdir(os.path.join(base, "data")):
            return os.path.normpath(base)
    fail("init", "information-processing-quiz/data 폴더를 찾을 수 없음 (저장소 안에서 실행하세요)")


BASE = find_base()
DATA = os.path.join(BASE, "data")
OUT_HTML = os.path.join(BASE, "teacher_report.html")


# ---------- 수집 ----------

def clean_scores(m):
    out = {}
    if isinstance(m, dict):
        for k, v in m.items():
            try:
                c, t = int(v["correct"]), int(v["total"])
            except (TypeError, KeyError, ValueError):
                continue
            if 0 <= c <= t:
                out[str(k)] = {"correct": c, "total": t}
    return out


def clean_record(r):
    """앱(js/results.js)의 가져오기 규칙과 같은 검증. 잘못되면 (None, 이유)."""
    if not isinstance(r, dict):
        return None, "객체가 아님"
    t, c = r.get("totalQuestions"), r.get("correctAnswers")
    if not isinstance(t, int) or isinstance(t, bool) or t <= 0:
        return None, "totalQuestions 가 1 이상의 정수가 아님"
    if not isinstance(c, int) or isinstance(c, bool) or not 0 <= c <= t:
        return None, "correctAnswers 가 0~totalQuestions 범위 밖"
    if not isinstance(r.get("date"), str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["date"]):
        return None, "date 형식이 YYYY-MM-DD 가 아님"
    score = round(c / t * 100)
    rec = {"date": r["date"], "timestamp": r.get("timestamp") if isinstance(r.get("timestamp"), str) else None,
           "total": t, "correct": c, "score": score,
           "subjects": clean_scores(r.get("subjectScores")), "difficulties": clean_scores(r.get("difficultyScores"))}
    note = None
    if r.get("score") is not None and r.get("score") != score:
        note = f"파일 score {r.get('score')} ≠ 재계산 {score} (재계산 값 사용)"
    return rec, note


def collect():
    files = sorted(set(glob.glob(os.path.join(DATA, "results.json")) + glob.glob(os.path.join(DATA, "results-*.json"))))
    if not files:
        fail("collect", "data/results.json 또는 data/results-*.json 이 없음")
    players, sources, issues = {}, [], []
    for path in files:
        name = os.path.basename(path)
        try:
            with open(path, "rb") as f:
                data = json.loads(f.read().decode("utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            issues.append(f"{name}: 읽을 수 없음 ({e}) - 파일 전체 제외")
            sources.append((name, 0, 0))
            continue
        if not isinstance(data, dict) or not isinstance(data.get("players"), list):
            issues.append(f"{name}: players 배열이 없음 - 파일 전체 제외")
            sources.append((name, 0, 0))
            continue
        if isinstance(data.get("version"), int) and data["version"] > 1:
            issues.append(f"{name}: version {data['version']} (지원 1) - 읽을 수 있는 필드만 사용")
        n_players = n_records = 0
        for p in data["players"]:
            nick = p.get("profile", {}).get("nickname") if isinstance(p, dict) and isinstance(p.get("profile"), dict) else None
            if not isinstance(nick, str) or not NICKNAME.fullmatch(nick.strip()):
                issues.append(f"{name}: 닉네임 규칙에 맞지 않는 플레이어 제외 ({str(nick)[:20]!r})")
                continue
            nick = nick.strip()
            entry = players.setdefault(nick, {"nickname": nick, "sources": [], "records": [], "keys": set()})
            entry["sources"].append(name)
            n_players += 1
            for i, r in enumerate(p.get("records") or []):
                rec, note = clean_record(r)
                if rec is None:
                    issues.append(f"{name} / {nick} / 기록 #{i + 1}: {note} - 제외")
                    continue
                if note:
                    issues.append(f"{name} / {nick} / 기록 #{i + 1}: {note}")
                key = rec["timestamp"] or f"{rec['date']}|{rec['total']}|{rec['correct']}"
                if key in entry["keys"]:
                    continue  # 여러 파일에 같은 기록이 있으면 한 번만
                entry["keys"].add(key)
                entry["records"].append(rec)
                n_records += 1
        sources.append((name, n_players, n_records))
    for p in players.values():
        p["records"].sort(key=lambda r: r["timestamp"] or r["date"])  # 오래된 → 최신
        del p["keys"]
    return players, sources, issues


# ---------- 분석 ----------

def rate(c, t):
    return c / t * 100 if t else None


def grade_of(percentile):
    """상위 백분위(0~100, 작을수록 상위) → 등급."""
    for g, cut in GRADES:
        if percentile <= cut:
            return g
    return "F"


def assign_relative_grades(rows):
    """정렬된 rows 에 상위 백분위와 등급을 매긴다.
    i번째(0부터) 플레이어의 백분위 = (i + 0.5) / N × 100 (중간 순위 백분위).
    동점(같은 순위) 플레이어들은 그 자리들의 백분위 평균을 함께 쓴다 → 같은 등급."""
    n = len(rows)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and rows[j + 1]["rank"] == rows[i]["rank"]:
            j += 1
        pct = statistics.mean((k + 0.5) / n * 100 for k in range(i, j + 1))
        for k in range(i, j + 1):
            rows[k]["percentile"] = pct
            rows[k]["grade"] = grade_of(pct)
        i = j + 1


def merge_scores(records, key):
    out = {}
    for r in records:
        for k, v in r[key].items():
            o = out.setdefault(k, {"correct": 0, "total": 0})
            o["correct"] += v["correct"]
            o["total"] += v["total"]
    return out


def analyze(players):
    rows = []
    for p in players.values():
        recs = p["records"]
        if not recs:
            continue
        scores = [r["score"] for r in recs]
        subj = merge_scores(recs, "subjects")
        diff = merge_scores(recs, "difficulties")
        subj_rates = {s: rate(v["correct"], v["total"]) for s, v in subj.items() if v["total"]}
        avg = statistics.mean(scores)
        rows.append({
            "nickname": p["nickname"], "sources": p["sources"], "attempts": len(recs),
            "avg": avg, "best": max(scores), "worst": min(scores),
            "accuracy": rate(sum(r["correct"] for r in recs), sum(r["total"] for r in recs)),
            "questions": sum(r["total"] for r in recs),
            "recent3": statistics.mean(scores[-3:]),
            "trend": scores[-1] - scores[0] if len(scores) > 1 else 0,
            "first": recs[0]["date"], "last": recs[-1]["date"],
            "scores": scores, "dates": [r["date"] for r in recs],
            "subjects": subj, "subject_rates": subj_rates,
            "difficulties": diff,
            # 과목이 2개 이상 기록돼야 강점/약점을 비교할 수 있음
            "strong": max(subj_rates, key=subj_rates.get) if len(subj_rates) >= 2 else None,
            "weak": min(subj_rates, key=subj_rates.get) if len(subj_rates) >= 2 else None,
        })
    # 등급 기준과 같은 평균 점수로 정렬, 같으면 정답률 → 풀이 횟수
    rows.sort(key=lambda r: (-r["avg"], -r["accuracy"], -r["attempts"]))
    rank = 0
    for i, r in enumerate(rows):
        if i == 0 or round(r["avg"], 1) != round(rows[i - 1]["avg"], 1):
            rank = i + 1
        r["rank"] = rank
    assign_relative_grades(rows)
    cls = {}
    if rows:
        cls["players"] = len(rows)
        cls["attempts"] = sum(r["attempts"] for r in rows)
        cls["avg"] = statistics.mean(r["avg"] for r in rows)
        cls["median"] = statistics.median(r["avg"] for r in rows)
        cls["grades"] = {g: sum(1 for r in rows if r["grade"] == g) for g, _ in GRADES}
        allsubj = merge_scores([{"subjects": r["subjects"]} for r in rows], "subjects")
        cls["subject_rates"] = {s: rate(v["correct"], v["total"]) for s, v in allsubj.items() if v["total"]}
        alldiff = merge_scores([{"difficulties": r["difficulties"]} for r in rows], "difficulties")
        cls["difficulty_rates"] = {d: rate(v["correct"], v["total"]) for d, v in alldiff.items() if v["total"]}
        for r in rows:
            r["vs_class"] = r["avg"] - cls["avg"]
    return rows, cls


def fmt(v, suffix="", digits=1):
    return "-" if v is None else f"{v:.{digits}f}{suffix}"


def signed(v):
    return f"{v:+.1f}"


def trend_text(r):
    return signed(r["trend"]) if r["attempts"] > 1 else "-"


def subject_order(keys):
    return [s for s in SUBJECTS if s in keys] + sorted(k for k in keys if k not in SUBJECTS)


def table(headers, rows):
    print("| " + " | ".join(headers) + " |")
    print("|" + "---|" * len(headers))
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")


def load_all(step):
    players, sources, issues = collect()
    rows, cls = analyze(players)
    if not rows:
        fail(step, "유효한 기록이 있는 플레이어가 없음")
    return players, sources, issues, rows, cls


# ---------- 단계 ----------

def step_collect():
    players, sources, issues = collect()
    print("[수집한 파일]")
    table(["파일", "플레이어", "기록(중복 제외)"], sources)
    print("\n[플레이어]")
    table(["닉네임", "기록 수", "기간", "출처"],
          [(p["nickname"], len(p["records"]),
            f"{p['records'][0]['date']} ~ {p['records'][-1]['date']}" if p["records"] else "-",
            ", ".join(p["sources"])) for p in players.values()])
    print("\n[문제]")
    for i in issues or ["없음"]:
        print("  - " + i)
    if not any(p["records"] for p in players.values()):
        fail("collect", "유효한 기록이 하나도 없음")
    print("PASS collect")


def step_analyze():
    _, _, _, rows, cls = load_all("analyze")
    print(f"[반 전체] 플레이어 {cls['players']}명, 풀이 {cls['attempts']}회, "
          f"평균 점수 {cls['avg']:.1f}, 중앙값 {cls['median']:.1f}")
    print("\n[플레이어 비교] (평균 점수 순)")
    table(["순위", "닉네임", "평균", "반 평균 대비", "최고", "최저", "최근 3회 평균", "첫→마지막", "강점 과목", "약점 과목"],
          [(r["rank"], r["nickname"], fmt(r["avg"]), signed(r["vs_class"]), r["best"], r["worst"],
            fmt(r["recent3"]), trend_text(r), r["strong"] or "-", r["weak"] or "-") for r in rows])
    subjects = subject_order(cls["subject_rates"].keys())
    print("\n[과목별 정답률 (%)]")
    table(["닉네임"] + subjects,
          [[r["nickname"]] + [fmt(r["subject_rates"].get(s), digits=0) for s in subjects] for r in rows]
          + [["반 전체"] + [fmt(cls["subject_rates"].get(s), digits=0) for s in subjects]])
    if cls["difficulty_rates"]:
        print("\n[난이도별 정답률 (반 전체)]")
        table(["난이도", "정답률"], [(d, fmt(cls["difficulty_rates"].get(d), "%")) for d in DIFFICULTIES])
    weakest = min(cls["subject_rates"], key=cls["subject_rates"].get)
    print(f"\n반 전체 약점 과목: {weakest} ({cls['subject_rates'][weakest]:.1f}%)")
    print("PASS analyze")


def step_report():
    _, sources, issues, rows, cls = load_all("report")
    today = datetime.date.today().isoformat()
    print(f"# 플레이어별 성적 보고서 ({today})\n")
    print(f"- 대상: {cls['players']}명 / 풀이 {cls['attempts']}회 / 출처: {', '.join(s[0] for s in sources)}")
    print(f"- 등급({GRADE_RULE})")
    if cls["players"] < len(GRADES):
        print(f"- 플레이어가 {cls['players']}명이라 {len(GRADES)}개 등급이 모두 나올 수는 없음")
    print(f"- 반 평균 {cls['avg']:.1f}점, 중앙값 {cls['median']:.1f}점\n")
    table(["순위", "닉네임", "등급", "상위 비율", "평균 점수", "최고 점수", "정답률", "풀이 횟수", "푼 문제"],
          [(r["rank"], r["nickname"], r["grade"], fmt(r["percentile"], "%"), fmt(r["avg"]), r["best"], fmt(r["accuracy"], "%"),
            r["attempts"], r["questions"]) for r in rows])
    print("\n등급 분포: " + ", ".join(f"{g} {n}명" for g, n in cls["grades"].items()))
    print("\n## 플레이어별 의견 (데이터 기반)")
    for r in rows:
        if r["attempts"] < 2:
            trend_text = "기록이 1회뿐이라 추이는 판단할 수 없음"
        else:
            trend = "상승" if r["trend"] > 0 else "하락" if r["trend"] < 0 else "변화 없음"
            trend_text = f"첫 회 대비 마지막 회 {signed(r['trend'])}점 {trend}"
        print(f"- **{r['nickname']}** ({r['grade']}): 평균 {r['avg']:.1f}점(반 평균 대비 {signed(r['vs_class'])}), "
              f"{trend_text}. "
              f"강점 {r['strong'] or '-'}, 보완 필요 {r['weak'] or '-'}"
              + (f" ({r['subject_rates'][r['weak']]:.0f}%)" if r["weak"] else "") + ".")
    if issues:
        print("\n## 데이터 참고")
        for i in issues:
            print("- " + i)
    print("PASS report")


# ---------- HTML ----------

def heat(v):
    """정답률 0~100 → 단일 색상(남색) 명도 단계. 글자색은 배경 밝기에 맞춤."""
    if v is None:
        return "#f3f4f6", "#6b7280"
    t = max(0.0, min(1.0, v / 100))
    lo, hi = (238, 242, 255), (49, 46, 129)  # #eef2ff → #312e81
    rgb = tuple(round(a + (b - a) * t) for a, b in zip(lo, hi))
    return "#%02x%02x%02x" % rgb, ("#ffffff" if t > 0.55 else "#111827")


def svg_bars(rows):
    w, bar_h, gap, left, right = 640, 26, 12, 120, 56
    h = len(rows) * (bar_h + gap) + 40
    x = lambda v: left + (w - left - right) * v / 100
    out = [f'<svg class="bars" viewBox="0 0 {w} {h}" role="img" aria-label="플레이어별 평균 점수 막대 그래프">']
    for tick in (0, 25, 50, 75, 100):
        out.append(f'<line class="cut" x1="{x(tick):.1f}" x2="{x(tick):.1f}" y1="8" y2="{h - 26}"/>'
                   f'<text class="axis" x="{x(tick):.1f}" y="{h - 10}" text-anchor="middle">{tick}</text>')
    for i, r in enumerate(rows):
        y = 12 + i * (bar_h + gap)
        name = html.escape(r["nickname"])
        out.append(
            f'<g class="bar"><title>{name}: 평균 {r["avg"]:.1f}점 / 최고 {r["best"]}점 / 등급 {r["grade"]}</title>'
            f'<text class="label" x="{left - 10}" y="{y + bar_h * 0.68:.1f}" text-anchor="end">{name} ({r["grade"]})</text>'
            f'<rect x="{left}" y="{y}" width="{max(x(r["avg"]) - left, 2):.1f}" height="{bar_h}" rx="4"/>'
            f'<line class="best" x1="{x(r["best"]):.1f}" x2="{x(r["best"]):.1f}" y1="{y - 3}" y2="{y + bar_h + 3}"/>'
            f'<text class="value" x="{x(r["avg"]) + 8:.1f}" y="{y + bar_h * 0.68:.1f}">{r["avg"]:.1f}</text></g>')
    out.append("</svg>")
    return "".join(out)


def svg_spark(r):
    w, h, pad = 220, 100, 8
    n = len(r["scores"])
    xs = [pad + (w - 2 * pad) * (i / (n - 1) if n > 1 else 0.5) for i in range(n)]
    ys = [pad + (h - 2 * pad) * (1 - s / 100) for s in r["scores"]]
    path = " ".join(f"{'M' if i == 0 else 'L'}{a:.1f},{b:.1f}" for i, (a, b) in enumerate(zip(xs, ys)))
    dots = "".join(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4"><title>{d}: {s}점</title></circle>'
                   for a, b, s, d in zip(xs, ys, r["scores"], r["dates"]))
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(r["nickname"])} 점수 추이">'
            f'<line class="grid" x1="{pad}" x2="{w - pad}" y1="{pad + (h - 2 * pad) * 0.4:.1f}" y2="{pad + (h - 2 * pad) * 0.4:.1f}"/>'
            f'<path d="{path}"/>{dots}</svg>')


def step_html():
    _, sources, issues, rows, cls = load_all("html")
    esc = html.escape
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    subjects = subject_order(cls["subject_rates"].keys())

    player_rows = "".join(
        f'<tr><td>{r["rank"]}</td><td class="name">{esc(r["nickname"])}</td>'
        f'<td><span class="grade g{r["grade"]}">{r["grade"]}</span></td><td>{fmt(r["percentile"], "%")}</td>'
        f'<td>{r["avg"]:.1f}</td><td>{r["best"]}</td><td>{fmt(r["accuracy"], "%")}</td>'
        f'<td>{r["attempts"]}</td><td>{r["questions"]}</td><td>{signed(r["vs_class"])}</td>'
        f'<td>{trend_text(r)}</td><td>{esc(r["strong"] or "-")}</td><td>{esc(r["weak"] or "-")}</td></tr>'
        for r in rows)

    def heat_cell(v, label):
        bg, fg = heat(v)
        return f'<td class="heat" style="background:{bg};color:{fg}" title="{esc(label)}: {fmt(v, "%")}">{fmt(v, "%", 0)}</td>'

    heat_rows = "".join(
        f'<tr><th>{esc(r["nickname"])}</th>'
        + "".join(heat_cell(r["subject_rates"].get(s), f'{r["nickname"]} / {s}') for s in subjects) + "</tr>"
        for r in rows)
    heat_rows += ('<tr class="total"><th>반 전체</th>'
                  + "".join(heat_cell(cls["subject_rates"].get(s), f"반 전체 / {s}") for s in subjects) + "</tr>")

    sparks = "".join(
        f'<div class="spark"><div class="spark-head"><strong>{esc(r["nickname"])}</strong>'
        f'<span>{r["scores"][0]} → {r["scores"][-1]}점 ({trend_text(r)})</span></div>{svg_spark(r)}'
        f'<div class="spark-foot">{r["first"]} ~ {r["last"]} · {r["attempts"]}회</div></div>'
        for r in rows)

    grade_dist = "".join(f'<li><span class="grade g{g}">{g}</span> {n}명</li>' for g, n in cls["grades"].items())
    criteria = GRADE_RULE.split(": ", 1)[1]
    few = (f" (플레이어가 {cls['players']}명이라 {len(GRADES)}개 등급이 모두 나올 수는 없음)"
           if cls["players"] < len(GRADES) else "")
    diff_rows = "".join(f"<tr><td>{d}</td><td>{fmt(cls['difficulty_rates'].get(d), '%')}</td></tr>"
                        for d in DIFFICULTIES if d in cls["difficulty_rates"])
    issue_list = "".join(f"<li>{esc(i)}</li>" for i in issues) or "<li>없음</li>"
    source_list = ", ".join(f"{esc(n)} ({p}명, {c}건)" for n, p, c in sources)
    weakest = min(cls["subject_rates"], key=cls["subject_rates"].get)

    page = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>선생님 보고서 - 정보처리기사 필기 퀴즈</title>
<style>
  :root {{ --primary:#4f46e5; --text:#111827; --muted:#6b7280; --border:#e5e7eb; --bg:#f9fafb; --card:#fff; }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:'Segoe UI','Malgun Gothic',sans-serif; background:var(--bg); color:var(--text); line-height:1.6; padding:32px 20px; }}
  main {{ max-width:1100px; margin:0 auto; display:flex; flex-direction:column; gap:24px; }}
  header h1 {{ font-size:1.8rem; }}
  header p, .muted {{ color:var(--muted); font-size:.92rem; }}
  section {{ background:var(--card); border-radius:12px; padding:24px; box-shadow:0 1px 3px rgba(0,0,0,.08); }}
  h2 {{ font-size:1.15rem; margin-bottom:14px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:14px; }}
  .kpi {{ background:var(--bg); border-radius:8px; padding:16px; }}
  .kpi .label {{ color:var(--muted); font-size:.85rem; }}
  .kpi .value {{ font-size:1.9rem; font-weight:700; }}
  .grades {{ list-style:none; display:flex; gap:12px; flex-wrap:wrap; margin-top:6px; }}
  table {{ width:100%; border-collapse:collapse; font-size:.92rem; }}
  th, td {{ padding:9px 8px; border-bottom:1px solid var(--border); text-align:center; white-space:nowrap; }}
  thead th {{ background:var(--bg); font-weight:600; }}
  td.name, tbody th {{ text-align:left; font-weight:600; }}
  .scroll {{ overflow-x:auto; }}
  .grade {{ display:inline-block; min-width:28px; padding:1px 8px; border-radius:6px; font-weight:700; border:1.5px solid currentColor; }}
  .gA {{ color:#15803d; }} .gB {{ color:#1d4ed8; }} .gC {{ color:#a16207; }} .gD {{ color:#c2410c; }} .gF {{ color:#b91c1c; }}
  svg {{ width:100%; height:auto; display:block; }}
  svg.bars {{ max-width:760px; }}
  .bar rect {{ fill:var(--primary); }}
  .bar:hover rect {{ fill:#3730a3; }}
  .bar .best {{ stroke:var(--text); stroke-width:2; }}
  .label, .value {{ font-size:13px; fill:var(--text); }}
  .value {{ font-weight:600; }}
  .axis {{ font-size:11px; fill:var(--muted); }}
  .cut {{ stroke:var(--border); stroke-width:1; stroke-dasharray:4 4; }}
  .legend {{ display:flex; gap:18px; font-size:.85rem; color:var(--muted); margin-top:8px; flex-wrap:wrap; }}
  .sw {{ display:inline-block; width:14px; height:10px; border-radius:2px; vertical-align:middle; margin-right:5px; }}
  td.heat {{ font-weight:600; min-width:90px; }}
  tr.total th, tr.total td {{ border-top:2px solid var(--text); }}
  .sparks {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:14px; }}
  .spark {{ background:var(--bg); border-radius:8px; padding:12px; }}
  .spark-head {{ display:flex; justify-content:space-between; font-size:.9rem; }}
  .spark-head span, .spark-foot {{ color:var(--muted); font-size:.8rem; }}
  .spark path {{ fill:none; stroke:var(--primary); stroke-width:2; stroke-linejoin:round; }}
  .spark circle {{ fill:var(--primary); stroke:var(--bg); stroke-width:2; }}
  .spark .grid {{ stroke:var(--border); stroke-dasharray:3 3; }}
  ul.notes {{ padding-left:20px; font-size:.9rem; color:var(--muted); }}
  @media print {{ body {{ background:#fff; padding:0; }} section {{ box-shadow:none; border:1px solid var(--border); break-inside:avoid; }} }}
</style>
</head>
<body>
<main>
  <header>
    <h1>📋 선생님 보고서</h1>
    <p>정보처리기사 필기 퀴즈 · 생성 {now} · 출처 {source_list}</p>
  </header>

  <section>
    <h2>요약</h2>
    <div class="kpis">
      <div class="kpi"><div class="label">플레이어</div><div class="value">{cls['players']}명</div></div>
      <div class="kpi"><div class="label">총 풀이</div><div class="value">{cls['attempts']}회</div></div>
      <div class="kpi"><div class="label">반 평균 점수</div><div class="value">{cls['avg']:.1f}</div></div>
      <div class="kpi"><div class="label">반 약점 과목</div><div class="value" style="font-size:1.1rem;padding-top:8px">{esc(weakest)}<br>{cls['subject_rates'][weakest]:.1f}%</div></div>
    </div>
    <p class="muted" style="margin-top:14px">등급(상대평가, 평균 점수 순위의 상위 비율 기준): {criteria}{few}</p>
    <ul class="grades">{grade_dist}</ul>
  </section>

  <section>
    <h2>플레이어별 성적</h2>
    <div class="scroll"><table id="players-table">
      <thead><tr><th>순위</th><th>닉네임</th><th>등급</th><th>상위 비율</th><th>평균 점수</th><th>최고 점수</th><th>정답률</th><th>풀이 횟수</th><th>푼 문제</th><th>반 평균 대비</th><th>첫→마지막</th><th>강점 과목</th><th>약점 과목</th></tr></thead>
      <tbody>{player_rows}</tbody>
    </table></div>
    <p class="muted" style="margin-top:8px">순위는 평균 점수 순입니다 (앱 리더보드는 최고 점수 순이라 다를 수 있음).</p>
  </section>

  <section>
    <h2>평균 점수 비교</h2>
    {svg_bars(rows)}
    <div class="legend"><span><span class="sw" style="background:var(--primary)"></span>평균 점수</span>
      <span><span class="sw" style="background:var(--text);width:3px;height:14px"></span>최고 점수</span>
      <span>점선: 25점 간격 눈금 · 이름 옆 괄호는 등급</span></div>
  </section>

  <section>
    <h2>과목별 정답률</h2>
    <div class="scroll"><table id="subjects-table">
      <thead><tr><th>닉네임</th>{''.join(f'<th>{esc(s)}</th>' for s in subjects)}</tr></thead>
      <tbody>{heat_rows}</tbody>
    </table></div>
    <div class="legend"><span>색이 진할수록 정답률이 높음</span>
      <span><span class="sw" style="background:{heat(20)[0]}"></span>20%</span>
      <span><span class="sw" style="background:{heat(50)[0]}"></span>50%</span>
      <span><span class="sw" style="background:{heat(80)[0]}"></span>80%</span>
      <span><span class="sw" style="background:{heat(100)[0]}"></span>100%</span></div>
    {f'<h2 style="margin-top:20px">난이도별 정답률 (반 전체)</h2><table style="max-width:360px"><thead><tr><th>난이도</th><th>정답률</th></tr></thead><tbody>{diff_rows}</tbody></table>' if diff_rows else ''}
  </section>

  <section>
    <h2>점수 추이</h2>
    <div class="sparks">{sparks}</div>
    <p class="muted" style="margin-top:8px">세로축 0~100점, 점선은 60점 참고선. 점에 마우스를 올리면 날짜와 점수가 보입니다.</p>
  </section>

  <section>
    <h2>데이터 참고</h2>
    <ul class="notes">{issue_list}</ul>
  </section>
</main>
</body>
</html>
"""
    with open(OUT_HTML, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(f"생성: {OUT_HTML} ({os.path.getsize(OUT_HTML)} bytes, 플레이어 {len(rows)}명)")
    print("PASS html")


def main():
    steps = {"collect": step_collect, "analyze": step_analyze, "report": step_report, "html": step_html}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        print(__doc__)
        sys.exit(1)
    steps[sys.argv[1]]()


if __name__ == "__main__":
    main()
