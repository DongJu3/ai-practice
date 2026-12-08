"""/export-report 도우미: teacher_report.html 의 표를 읽어 report_detailed.csv 로 저장한다.

읽는 파일: information-processing-quiz/teacher_report.html
쓰는 파일: information-processing-quiz/report_detailed.csv (UTF-8 BOM - 엑셀에서 한글이 깨지지 않도록)

HTML 안의 두 표를 닉네임으로 합쳐 플레이어당 한 줄로 만든다.
  #players-table  : 순위, 닉네임, 등급, 상위 %, 평균 점수, … , 약점 과목
  #subjects-table : 닉네임 × 과목별 정답률 (마지막 줄 '반 전체')
성공 시 'PASS export', 실패 시 'FAIL export: 이유' 를 출력하고 종료 코드 1로 끝난다.
"""

import csv
import os
import re
import sys
from html.parser import HTMLParser

sys.stdout.reconfigure(encoding="utf-8")

REQUIRED_PLAYER_COLUMNS = ["순위", "닉네임", "등급", "평균 점수", "최고 점수", "정답률", "풀이 횟수"]
CLASS_ROW = "반 전체"


def fail(msg):
    print(f"FAIL export: {msg}")
    sys.exit(1)


def find_base():
    for cand in (".", "..", "../.."):
        base = os.path.join(cand, "information-processing-quiz")
        if os.path.isdir(os.path.join(base, "data")):
            return os.path.normpath(base)
    fail("information-processing-quiz 폴더를 찾을 수 없음 (저장소 안에서 실행하세요)")


class TableParser(HTMLParser):
    """id 가 있는 <table> 의 셀 텍스트를 행 단위로 모은다 (th/td 모두)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self.meta = {}, []
        self._table = self._row = self._cell = None
        self._in_header_p = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table" and a.get("id"):
            self._table = a["id"]
            self.tables[self._table] = []
        elif self._table and tag == "tr":
            self._row = []
        elif self._row is not None and tag in ("td", "th"):
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.tables[self._table].append(self._row)
            self._row = None
        elif tag == "table" and self._table:
            self._table = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)
        elif "생성 " in data and "출처" in data:
            self.meta.append(data.strip())


def numeric_columns(header, rows):
    """값이 모두 '숫자%' 이거나 '-' 인 열은 % 를 떼고 머리글에 (%) 를 붙인다. '-' 는 빈 칸."""
    out_header = list(header)
    out_rows = [list(r) for r in rows]
    for c, name in enumerate(header):
        vals = [r[c] for r in rows if r[c] not in ("", "-")]
        if vals and all(re.fullmatch(r"[+-]?\d+(\.\d+)?%", v) for v in vals):
            out_header[c] = f"{name}(%)"
            for r in out_rows:
                r[c] = "" if r[c] in ("", "-") else r[c].rstrip("%")
        else:
            for r in out_rows:
                if r[c] == "-":
                    r[c] = ""
    return out_header, out_rows


def main():
    base = find_base()
    src = os.path.join(base, "teacher_report.html")
    dst = os.path.join(base, "report_detailed.csv")
    if not os.path.isfile(src):
        fail(f"{src} 가 없음 - 먼저 /create-report html (또는 /teacher-dashboard) 를 실행하세요")

    p = TableParser()
    with open(src, encoding="utf-8") as f:
        p.feed(f.read())
    print(f"읽음: {src} ({os.path.getsize(src)} bytes)")
    if p.meta:
        print("보고서 정보: " + p.meta[0])

    # 1) 플레이어 표
    players = p.tables.get("players-table")
    if not players or len(players) < 2:
        fail("#players-table 이 없거나 비어 있음 - teacher_report.html 을 다시 생성하세요")
    p_header, p_rows = players[0], players[1:]
    missing = [c for c in REQUIRED_PLAYER_COLUMNS if c not in p_header]
    if missing:
        fail(f"#players-table 에 필요한 열이 없음: {missing}")
    if any(len(r) != len(p_header) for r in p_rows):
        fail("#players-table 의 행 길이가 머리글과 다름")
    nick_i = p_header.index("닉네임")
    nicks = [r[nick_i] for r in p_rows]
    if len(set(nicks)) != len(nicks):
        fail("#players-table 에 같은 닉네임이 두 번 있음")
    print(f"#players-table: 플레이어 {len(p_rows)}명, 열 {len(p_header)}개")

    # 2) 과목별 정답률 표
    subjects = p.tables.get("subjects-table")
    if not subjects or len(subjects) < 2:
        fail("#subjects-table 이 없거나 비어 있음")
    s_header, s_rows = subjects[0], subjects[1:]
    subj_names = s_header[1:]
    by_nick = {r[0]: r[1:] for r in s_rows}
    if any(len(v) != len(subj_names) for v in by_nick.values()):
        fail("#subjects-table 의 행 길이가 머리글과 다름")
    not_found = [n for n in nicks if n not in by_nick]
    if not_found:
        fail(f"#subjects-table 에 없는 플레이어: {not_found}")
    print(f"#subjects-table: 과목 {len(subj_names)}개, 행 {len(s_rows)}개 ('{CLASS_ROW}' 포함 여부: {CLASS_ROW in by_nick})")

    # 3) 합치기: 플레이어 열 + '정답률_과목' 열, 마지막 줄은 반 전체 과목 정답률
    header = p_header + [f"정답률_{s}" for s in subj_names]
    rows = [r + by_nick[r[nick_i]] for r in p_rows]
    if CLASS_ROW in by_nick:
        blank = [""] * len(p_header)
        blank[nick_i] = CLASS_ROW
        rows.append(blank + by_nick[CLASS_ROW])
    header, rows = numeric_columns(header, rows)

    with open(dst, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([header] + rows)

    # 4) 다시 읽어 검증
    with open(dst, encoding="utf-8-sig", newline="") as f:
        back = list(csv.reader(f))
    if back[0] != header or back[1:] != rows:
        fail("저장한 CSV 를 다시 읽었을 때 내용이 다름")
    print(f"저장: {dst} ({len(rows)}행 = 플레이어 {len(p_rows)} + 반 전체 {len(rows) - len(p_rows)}, 열 {len(header)}개)")
    print("열: " + ", ".join(header))
    print("PASS export")


if __name__ == "__main__":
    main()
