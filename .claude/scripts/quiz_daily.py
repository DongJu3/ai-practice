"""/quiz-daily 단계별 도우미.

저장소 어디에서 실행해도 information-processing-quiz/ 를 찾아 그 안의
data/ 와 backup/ 만 읽고 쓴다. 각 단계는 성공 시 'PASS stepN', 실패 시
'FAIL stepN: 이유'를 출력하고 종료 코드 1로 끝난다.

사용법:
  python .claude/scripts/quiz_daily.py structure            # 1단계 구조 파악
  python .claude/scripts/quiz_daily.py check                # 2단계 문항 수·분포·형식 확인
  python .claude/scripts/quiz_daily.py plan N               # 3단계 결손 파악 → N문제 계획
  python .claude/scripts/quiz_daily.py dupes "과목"          # 4단계 같은 과목 기존 문제 목록
  python .claude/scripts/quiz_daily.py validate N < 후보.json # 5단계 후보 검증 → backup/날짜/new-questions.json
  python .claude/scripts/quiz_daily.py apply 백업폴더         # 6단계 백업 → 반영 → 재검증 (실패 시 복원)
  python .claude/scripts/quiz_daily.py report 백업폴더        # 7단계 결과 리포트
"""

import datetime
import difflib
import hashlib
import json
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.stdin.reconfigure(encoding="utf-8")

SUBJECTS = ["소프트웨어 설계", "소프트웨어 개발", "데이터베이스 구축", "프로그래밍 언어 활용", "정보시스템 구축관리"]
DIFFICULTIES = ["초급", "중급", "상급"]
DIFFICULTY_TARGET = {"초급": 0.4, "중급": 0.4, "상급": 0.2}  # 과목 안 난이도 목표 비율
REQUIRED = {
    "id": int, "year": int, "round": int, "questionNumber": int, "answer": int,
    "subject": str, "difficulty": str, "question": str, "explanation": str, "choices": list,
}
MAX_PER_DAY = 5
SIMILARITY_FAIL = 0.85
SIMILARITY_WARN = 0.6


# ---------- 공통 ----------

def find_base():
    for cand in (".", "..", "../.."):
        base = os.path.join(cand, "information-processing-quiz")
        if os.path.isfile(os.path.join(base, "data", "questions.json")):
            return os.path.normpath(base)
    fail(0, "information-processing-quiz/data/questions.json 을 찾을 수 없음 (저장소 안에서 실행하세요)")


def fail(step, msg):
    print(f"FAIL step{step}: {msg}")
    sys.exit(1)


BASE = None
DATA = None
BACKUP_ROOT = None
QPATH = None


def init():
    global BASE, DATA, BACKUP_ROOT, QPATH
    BASE = find_base()
    DATA = os.path.join(BASE, "data")
    BACKUP_ROOT = os.path.join(BASE, "backup")
    QPATH = os.path.join(DATA, "questions.json")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_raw():
    with open(QPATH, "rb") as f:
        return f.read()


def load_questions(step):
    raw = read_raw()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        fail(step, f"questions.json 을 JSON으로 읽을 수 없음: {e}")
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list) or not data["questions"]:
        fail(step, '최상위가 {"questions": [ ... ]} 형식이 아니거나 문제가 없음')
    return data["questions"]


def normalize(text):
    return re.sub(r"[\s\W_]+", "", str(text)).lower()


def question_errors(q, label):
    """문제 하나의 형식 오류 목록."""
    errs = []
    for key, typ in REQUIRED.items():
        if key not in q:
            errs.append(f"{label}: 필수 필드 '{key}' 없음")
        elif not isinstance(q[key], typ) or isinstance(q[key], bool):
            errs.append(f"{label}: '{key}' 타입이 {typ.__name__} 아님")
        elif typ is str and not q[key].strip():
            errs.append(f"{label}: '{key}' 가 비어 있음")
    choices = q.get("choices")
    if isinstance(choices, list):
        if len(choices) != 4:
            errs.append(f"{label}: 보기가 4개가 아님 ({len(choices)}개)")
        if any(not isinstance(c, str) or not c.strip() for c in choices):
            errs.append(f"{label}: 빈 보기 또는 문자열이 아닌 보기")
        elif len({normalize(c) for c in choices}) != len(choices):
            errs.append(f"{label}: 같은 보기가 중복됨")
    if isinstance(q.get("answer"), int) and not 1 <= q["answer"] <= 4:
        errs.append(f"{label}: answer 가 1~4 범위 밖 ({q['answer']})")
    if "subject" in q and q["subject"] not in SUBJECTS:
        errs.append(f"{label}: 알 수 없는 과목 '{q['subject']}'")
    if "difficulty" in q and q["difficulty"] not in DIFFICULTIES:
        errs.append(f"{label}: 알 수 없는 난이도 '{q['difficulty']}'")
    if "verified" in q and not isinstance(q["verified"], bool):
        errs.append(f"{label}: verified 가 true/false 가 아님")
    return errs


def all_errors(questions):
    errs = []
    seen_id, seen_text = {}, {}
    for i, q in enumerate(questions):
        label = f"id={q.get('id', '?')} (#{i + 1})"
        errs += question_errors(q, label)
        if q.get("id") in seen_id:
            errs.append(f"{label}: id 중복 (#{seen_id[q['id']] + 1} 과 같음)")
        seen_id.setdefault(q.get("id"), i)
        key = normalize(q.get("question", ""))
        if key in seen_text:
            errs.append(f"{label}: 문제 문장 중복 (#{seen_text[key] + 1} 과 같음)")
        seen_text.setdefault(key, i)
    return errs


def count(questions, key, keys):
    c = {k: 0 for k in keys}
    for q in questions:
        c[q.get(key)] = c.get(q.get(key), 0) + 1
    return c


def chi2_answers(questions):
    n = len(questions)
    c = count(questions, "answer", [1, 2, 3, 4])
    exp = n / 4
    return sum((c.get(k, 0) - exp) ** 2 / exp for k in (1, 2, 3, 4)), c


def print_table(title, rows, headers):
    print(f"\n[{title}]")
    print("| " + " | ".join(headers) + " |")
    print("|" + "---|" * len(headers))
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")


def print_distributions(questions):
    n = len(questions)
    subj = count(questions, "subject", SUBJECTS)
    print_table("과목별 문제 수", [(s, subj[s], f"{subj[s] / n:.0%}") for s in subj], ["과목", "문제 수", "비율"])
    diff = count(questions, "difficulty", DIFFICULTIES)
    print_table("난이도 분포", [(d, diff[d], f"{diff[d] / n:.0%}") for d in diff], ["난이도", "문제 수", "비율"])
    chi2, ans = chi2_answers(questions)
    print_table("정답 번호 분포", [(a, ans[a], f"{ans[a] / n:.0%}") for a in ans], ["정답", "문제 수", "비율"])
    print(f"정답 번호 χ² = {chi2:.2f} (기준 7.81) → {'편향 있음' if chi2 >= 7.81 else '편향 없음'}")
    unverified = sum(1 for q in questions if q.get("verified") is False)
    print(f"검수 필요(verified=false): {unverified}개")


def make_plan(questions, n):
    """과목 결손 → 난이도 결손 → 정답 번호 결손 순으로 n개 슬롯을 정한다 (결정적)."""
    qs = [dict(q) for q in questions]
    plan = []
    for _ in range(n):
        subj = count(qs, "subject", SUBJECTS)
        target = max(subj[s] for s in SUBJECTS)
        # 결손이 가장 큰 과목, 같으면 문제 수가 적은 과목, 같으면 과목 순서
        subject = min(SUBJECTS, key=lambda s: (-(target - subj[s]), subj[s], SUBJECTS.index(s)))
        in_subj = [q for q in qs if q.get("subject") == subject]
        total = len(in_subj) + 1
        dc = count(in_subj, "difficulty", DIFFICULTIES)
        difficulty = max(DIFFICULTIES, key=lambda d: (DIFFICULTY_TARGET[d] * total - dc[d], -DIFFICULTIES.index(d)))
        _, ac = chi2_answers(qs)
        answer = min((1, 2, 3, 4), key=lambda a: (ac.get(a, 0), a))
        plan.append({"subject": subject, "difficulty": difficulty, "answer": answer,
                     "subjectCountBefore": subj[subject], "subjectTarget": target})
        qs.append({"subject": subject, "difficulty": difficulty, "answer": answer})
    return plan


def detect_style(raw_text):
    """기존 파일의 들여쓰기·구분자를 읽어 같은 모양으로 새 문제를 쓰기 위함."""
    nl = "\r\n" if "\r\n" in raw_text else "\n"
    m = re.search(r"\n( *)\}\r?\n( *)\]\r?\n\}\s*$", raw_text)
    if not m:
        return None
    obj_ind, arr_ind = m.group(1), m.group(2)
    km = re.search(r"\n( *)\"choices\":(\s*)\[\r?\n( *)\S", raw_text)
    cm = re.search(r"\n( *)\],?\r?\n", raw_text)
    if not km or not cm:
        return None
    return {"nl": nl, "obj": obj_ind, "arr": arr_ind, "key": km.group(1), "sep": ":" + km.group(2),
            "item": km.group(3), "close": cm.group(1)}


def format_question(q, st):
    nl = st["nl"]
    lines = []
    for k, v in q.items():
        if isinstance(v, list):
            items = ("," + nl).join(st["item"] + json.dumps(x, ensure_ascii=False) for x in v)
            val = "[" + nl + items + nl + st["close"] + "]"
        else:
            val = json.dumps(v, ensure_ascii=False)
        lines.append(f'{st["key"]}{json.dumps(k)}{st["sep"]}{val}')
    return st["obj"] + "{" + nl + ("," + nl).join(lines) + nl + st["obj"] + "}"


def resolve_backup_dir(path, step):
    full = os.path.normpath(path)
    if os.path.normpath(os.path.dirname(full)) != os.path.normpath(BACKUP_ROOT):
        fail(step, f"백업 폴더는 {BACKUP_ROOT}/ 바로 아래여야 함: {path}")
    if not os.path.isfile(os.path.join(full, "new-questions.json")):
        fail(step, f"{full}/new-questions.json 이 없음 (5단계 validate 를 먼저 통과해야 함)")
    return full


# ---------- 단계 ----------

def step_structure():
    print("[data 폴더]")
    for f in sorted(os.listdir(DATA)):
        print(f"  {f}\t{os.path.getsize(os.path.join(DATA, f))} bytes")
    if not os.path.isfile(os.path.join(DATA, "results.json")):
        print("  (results.json 없음 - 이 명령은 questions.json 만 수정하므로 계속 가능)")
    raw = read_raw()
    print(f"questions.json: BOM={raw.startswith(b'\xef\xbb\xbf')}, CRLF={b'\r\n' in raw}")
    questions = load_questions(1)
    print(f"문제 수: {len(questions)}")
    print(f"필드 순서(첫 문제): {list(questions[0].keys())}")
    st = detect_style(raw.decode("utf-8-sig"))
    if not st:
        fail(1, "파일 서식(들여쓰기/배열 끝)을 인식할 수 없어 안전하게 끼워 넣을 수 없음")
    print(f"서식: 객체 들여쓰기 {len(st['obj'])}칸, 키 {len(st['key'])}칸, 구분자 '{st['sep']} '")
    print("PASS step1")


def step_check():
    questions = load_questions(2)
    errs = all_errors(questions)
    print(f"전체 문제: {len(questions)}개")
    print_distributions(questions)
    if errs:
        print("\n[형식 오류]")
        for e in errs:
            print("  - " + e)
        fail(2, f"기존 데이터에 형식 오류 {len(errs)}건 - 오류가 있는 데이터에는 추가하지 않음 (/quiz-check 로 확인)")
    print("PASS step2")


def step_plan(n):
    questions = load_questions(3)
    plan = make_plan(questions, n)
    subj = count(questions, "subject", SUBJECTS)
    target = max(subj.values())
    print_table("과목별 결손 (최다 과목 기준)", [(s, subj[s], target - subj[s]) for s in SUBJECTS],
                ["과목", "현재", "결손"])
    print("\n[오늘 추가 계획]")
    for i, p in enumerate(plan, 1):
        print(f"  {i}. {p['subject']} / {p['difficulty']} / 정답 번호 {p['answer']}")
    print("PLAN_JSON " + json.dumps(plan, ensure_ascii=False))
    print("PASS step3")


def step_dupes(subject):
    if subject not in SUBJECTS:
        fail(4, f"알 수 없는 과목 '{subject}'")
    questions = load_questions(4)
    rows = [q for q in questions if q.get("subject") == subject]
    print(f"[{subject}] 기존 문제 {len(rows)}개 - 이 개념들과 겹치지 않게 출제할 것")
    for q in rows:
        correct = q["choices"][q["answer"] - 1] if 1 <= q.get("answer", 0) <= 4 else "?"
        print(f"  id={q['id']} [{q.get('difficulty')}] {q['question']}  → 정답: {correct}")
    print(f"전체 문제 문장 수(중복 비교 대상): {len(questions)}")
    print("PASS step4")


def step_validate(n):
    questions = load_questions(5)
    try:
        cands = json.loads(sys.stdin.read())
    except json.JSONDecodeError as e:
        fail(5, f"후보 JSON 을 읽을 수 없음: {e}")
    if not isinstance(cands, list) or len(cands) != n:
        fail(5, f"후보는 길이 {n} 인 JSON 배열이어야 함")

    plan = make_plan(questions, n)
    key_order = list(questions[0].keys())
    key_order = [k for k in key_order if k != "verified"] + ["verified"]
    max_id = max(q["id"] for q in questions)
    max_qn = max(q["questionNumber"] for q in questions)
    year = datetime.date.today().year
    errs, warns = [], []

    existing = [(q["id"], normalize(q["question"]), q) for q in questions]
    for i, (c, p) in enumerate(zip(cands, plan)):
        label = f"후보 {i + 1}"
        if not isinstance(c, dict):
            errs.append(f"{label}: 객체가 아님")
            continue
        errs += question_errors(c, label)
        if list(c.keys()) != key_order:
            errs.append(f"{label}: 필드/순서가 기존과 다름 - 기대 {key_order}, 실제 {list(c.keys())}")
        expect = {"id": max_id + 1 + i, "questionNumber": max_qn + 1 + i, "year": year, "round": 0,
                  "verified": False, "subject": p["subject"], "difficulty": p["difficulty"]}
        for k, v in expect.items():
            if c.get(k) != v:
                errs.append(f"{label}: {k} 는 {v!r} 이어야 함 (현재 {c.get(k)!r})")
        if c.get("answer") != p["answer"]:
            warns.append(f"{label}: 계획한 정답 번호 {p['answer']} 와 다름 ({c.get('answer')})")
        key = normalize(c.get("question", ""))
        others = existing + [(f"후보{j + 1}", normalize(o.get("question", "")), o)
                             for j, o in enumerate(cands[:i]) if isinstance(o, dict)]
        for oid, okey, oq in others:
            ratio = difflib.SequenceMatcher(None, key, okey).ratio()
            if ratio >= SIMILARITY_FAIL:
                errs.append(f"{label}: id={oid} 문제와 문장이 거의 같음 (유사도 {ratio:.2f})")
            elif ratio >= SIMILARITY_WARN:
                warns.append(f"{label}: id={oid} 문제와 문장이 비슷함 (유사도 {ratio:.2f}) - 개념이 다른지 확인")
            try:
                same_answer = normalize(oq["choices"][oq["answer"] - 1]) == normalize(c["choices"][c["answer"] - 1])
            except (KeyError, IndexError, TypeError):
                same_answer = False
            if same_answer and oq.get("subject") == c.get("subject"):
                errs.append(f"{label}: id={oid} 와 같은 과목에서 정답 보기가 같음 - 같은 개념 중복 의심")

    for w in warns:
        print("WARN " + w)
    if errs:
        for e in errs:
            print("  - " + e)
        fail(5, f"후보 검증 실패 {len(errs)}건 (파일은 바뀌지 않음)")

    today = datetime.date.today().isoformat()
    target = os.path.join(BACKUP_ROOT, today)
    k = 2
    while os.path.exists(target):
        target = os.path.join(BACKUP_ROOT, f"{today}_{k}")
        k += 1
    os.makedirs(target)
    staged = {"createdAt": datetime.datetime.now().isoformat(timespec="seconds"),
              "sourceSha256": sha256(QPATH), "plan": plan, "questions": cands}
    with open(os.path.join(target, "new-questions.json"), "w", encoding="utf-8") as f:
        json.dump(staged, f, ensure_ascii=False, indent=2)
    print(f"BACKUP_DIR {target}")
    print("PASS step5")


def step_apply(path):
    bdir = resolve_backup_dir(path, 6)
    with open(os.path.join(bdir, "new-questions.json"), encoding="utf-8") as f:
        staged = json.load(f)
    if os.path.exists(os.path.join(bdir, "data")):
        fail(6, f"{bdir}/data 가 이미 있음 - 이미 반영된 백업 폴더. 처음부터 다시 실행하세요")
    if sha256(QPATH) != staged["sourceSha256"]:
        fail(6, "5단계 검증 뒤에 questions.json 이 바뀌었음 - 처음부터 다시 실행하세요")

    # 6-1 백업 + 해시 확인
    bdata = os.path.join(bdir, "data")
    shutil.copytree(DATA, bdata)
    for f in sorted(os.listdir(DATA)):
        src, dst = os.path.join(DATA, f), os.path.join(bdata, f)
        if os.path.isfile(src) and sha256(src) != sha256(dst):
            fail(6, f"백업 해시 불일치: {f}")
        print(f"  백업 {f}  sha256={sha256(dst)[:12]}…")
    print("백업 확인 완료")

    # 6-2 서식을 유지한 채 배열 끝에 끼워 넣기
    raw = read_raw()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    before = json.loads(text)["questions"]
    st = detect_style(text)
    if not st:
        fail(6, "서식을 인식할 수 없음 (파일은 바뀌지 않음)")
    m = re.search(r"\n( *)\}(\r?\n)( *)\]\r?\n\}\s*$", text)
    block = ("," + st["nl"]).join(format_question(q, st) for q in staged["questions"])
    new_text = text[:m.start()] + "\n" + m.group(1) + "}," + st["nl"] + block + st["nl"] + m.group(3) + "]" + st["nl"] + "}" + st["nl"]
    if st["nl"] == "\r\n":
        new_text = new_text.replace("\r\n", "\n").replace("\n", "\r\n")
    with open(QPATH, "wb") as f:
        f.write((b"\xef\xbb\xbf" if bom else b"") + new_text.encode("utf-8"))

    # 6-3 재검증, 실패하면 백업에서 복원
    def restore(msg):
        shutil.copy2(os.path.join(bdata, "questions.json"), QPATH)
        fail(6, msg + " → 백업에서 questions.json 복원함")

    try:
        after = json.loads(read_raw().decode("utf-8-sig"))["questions"]
    except Exception as e:  # noqa: BLE001
        restore(f"반영 후 JSON 파싱 실패: {e}")
    if after[:len(before)] != before:
        restore("기존 문제가 바뀌었음")
    if after[len(before):] != staged["questions"]:
        restore("추가된 문제가 검증한 후보와 다름")
    errs = all_errors(after)
    if errs:
        restore("반영 후 형식 오류: " + "; ".join(errs))
    raw_after = read_raw()
    if raw_after.startswith(b"\xef\xbb\xbf") != bom or (b"\r\n" in raw_after) != (st["nl"] == "\r\n"):
        restore("BOM/줄바꿈이 바뀌었음")
    print(f"반영 완료: {len(before)} → {len(after)}문제")
    print("PASS step6")


def step_report(path):
    bdir = resolve_backup_dir(path, 7)
    with open(os.path.join(bdir, "new-questions.json"), encoding="utf-8") as f:
        staged = json.load(f)
    before = json.loads(open(os.path.join(bdir, "data", "questions.json"), "rb").read().decode("utf-8-sig"))["questions"]
    after = load_questions(7)
    print(f"# quiz-daily 리포트 ({datetime.date.today().isoformat()})")
    print(f"- 문제 수: {len(before)} → {len(after)} (+{len(after) - len(before)})")
    print(f"- 백업: {bdir}/data/ ({', '.join(sorted(os.listdir(os.path.join(bdir, 'data'))))})")
    print(f"- 추가 후보 원본: {bdir}/new-questions.json")
    print_table("추가한 문제", [(q["id"], q["subject"], q["difficulty"], q["answer"], q["question"]) for q in staged["questions"]],
                ["id", "과목", "난이도", "정답", "문제"])
    subj_b, subj_a = count(before, "subject", SUBJECTS), count(after, "subject", SUBJECTS)
    print_table("과목별 변화", [(s, subj_b[s], subj_a[s]) for s in SUBJECTS], ["과목", "이전", "이후"])
    diff_b, diff_a = count(before, "difficulty", DIFFICULTIES), count(after, "difficulty", DIFFICULTIES)
    print_table("난이도 변화", [(d, diff_b[d], diff_a[d]) for d in DIFFICULTIES], ["난이도", "이전", "이후"])
    cb, ab = chi2_answers(before)
    ca, aa = chi2_answers(after)
    print_table("정답 번호 변화", [(a, ab[a], aa[a]) for a in (1, 2, 3, 4)], ["정답", "이전", "이후"])
    print(f"정답 번호 χ²: {cb:.2f} → {ca:.2f} (기준 7.81)")
    print(f"검수 필요(verified=false): {sum(1 for q in after if q.get('verified') is False)}개")
    print("PASS step7")


def main():
    init()
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    cmd = args[0]
    if cmd == "structure":
        step_structure()
    elif cmd == "check":
        step_check()
    elif cmd in ("plan", "validate"):
        try:
            n = int(args[1]) if len(args) > 1 else 1
        except ValueError:
            fail(3, f"문제 수는 1~{MAX_PER_DAY} 정수여야 함: {args[1]}")
        if not 1 <= n <= MAX_PER_DAY:
            fail(3, f"문제 수는 1~{MAX_PER_DAY} 이어야 함: {n}")
        step_plan(n) if cmd == "plan" else step_validate(n)
    elif cmd == "dupes" and len(args) > 1:
        step_dupes(args[1])
    elif cmd in ("apply", "report") and len(args) > 1:
        step_apply(args[1]) if cmd == "apply" else step_report(args[1])
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
