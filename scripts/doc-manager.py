"""Markdown 문서 관리 CLI. Python 3.10 이상."""
import argparse
import os
import re
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
FOLDERS = dict(plan="work-plans", spec="proj-specs", note="work-note",
               tech="work-tech", review="work-review")
STATES = dict(planned="planned", working="works", paused="works",
              done="done", deprecated="deprecated")
LABELS = dict(planned="예정", working="진행 중", paused="보류",
              done="완료", deprecated="폐기")
PLANS = DOCS / FOLDERS["plan"]
INDEX = PLANS / "plan-index.md"
LEDGER = DOCS / "ai-rules" / "doc-gen-issue.md"
ID = re.compile(r"(plan|spec|note|tech|review)-([0-9]{4,})")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return path.read_text(encoding="utf-8-sig")


def write(path, data):
    if path.exists() and read(path) == data:
        return
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n",
                                     dir=path.parent, delete=False) as f:
        try:
            f.write(data)
            f.close()
            os.replace(f.name, path)
        finally:
            f.close()
            Path(f.name).unlink(missing_ok=True)


@contextmanager
def lock():
    path = DOCS / ".docs.lock"
    try:
        path.mkdir()
    except FileExistsError:
        raise ValueError("다른 작업이 실행 중이거나 docs/.docs.lock이 남아 있습니다.")
    try:
        yield
    finally:
        path.rmdir()


def paths(kind, pattern="*.md", active=False):
    base = DOCS / FOLDERS[kind]
    dirs = [base]
    if kind == "plan":
        dirs = [base / d for d in (["planned", "works"] if active else sorted(set(STATES.values())))]
    for directory in dirs:
        require(directory.is_dir(), f"폴더 없음 {directory}")
        for p in sorted(directory.glob(pattern)):
            if p.name not in ("_template.md", "tech-stack.md", "plan-index.md"):
                yield p


def locate(key):
    match = ID.fullmatch(key)
    require(match, f"잘못된 ID {key}")
    hits = list(paths(match[1], key + "@*.md"))
    require(len(hits) == 1, f"{key} 문서가 {len(hits)}개입니다.")
    return hits[0]


def encode(meta, body):
    return "---\n" + "".join(f"{k}: {v}\n" for k, v in meta.items()) + "---\n\n" + body


def load(p, brief=False):
    with p.open(encoding="utf-8-sig") as f:
        require(f.readline().strip() == "---", f"메타데이터 없음 {p}")
        meta = {}
        for line in f:
            if line.strip() == "---":
                break
            k, sep, v = line.strip().partition(":")
            require(sep and k not in meta, f"메타데이터 오류 {p}")
            meta[k] = v.strip()
        else:
            raise ValueError(f"메타데이터 끝 누락 {p}")
        body = []
        for line in f:
            if brief and line.startswith("## ") and line.strip() != "## 현재 상태":
                break
            body.append(line)
    body = "".join(body).lstrip()
    key = meta["id"]
    m = ID.fullmatch(key)
    require(m and key == f"{m[1]}-{int(m[2]):04d}" and int(m[2]) > 0
            and p.name.startswith(key + "@") and p.name.count("@") == 1, f"ID 오류 {p}")
    require(str(uuid.UUID(meta["uid"])) == meta["uid"], f"UID 오류 {p}")
    expected = DOCS / FOLDERS[m[1]]
    if m[1] == "plan":
        expected /= STATES[meta["status"]]
        require("## 현재 상태\n" in body, f"현재 상태 누락 {p}")
    require(p.parent == expected and body.startswith("# "), f"경로나 제목 오류 {p}")
    return meta, body


def counters():
    result = {}
    for line in read(LEDGER).splitlines():
        if line.startswith("- "):
            k, v = line[2:].split(": ")
            require(k not in result and v.isdecimal(), "발급 기록 오류")
            result[k] = int(v)
    require(result.keys() == FOLDERS.keys(), "발급 기록 누락")
    return result


def create(a):
    kind = a.kind
    require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", a.slug), "짧은 이름은 영문 소문자·숫자·하이픈을 사용하세요.")
    title = a.title or a.slug
    require(title.strip() and len(title.splitlines()) == 1 and "\n" not in title, "제목은 한 줄로 입력하세요.")
    base = DOCS / FOLDERS[kind]
    template = read(base / "_template.md")
    require("# <" in template, "템플릿 제목 누락")
    body = "# " + title + "\n" + template.split("# <", 1)[1].split("\n", 1)[1]
    nums = counters()
    used = [int(p.name.split("@")[0].split("-")[1]) for p in paths(kind)
            if ID.fullmatch(p.name.split("@")[0])]
    nums[kind] = max([nums[kind], *used]) + 1
    key = f"{kind}-{nums[kind]:04d}"
    today = date.today().isoformat()
    meta = dict(id=key, uid=str(uuid.uuid4()), created=today, updated=today)
    if a.parent:
        require(kind == "plan" and a.parent.startswith("plan-"), "작업만 상하위 연결이 가능합니다.")
        meta["parent"] = load(locate(a.parent), True)[0]["uid"]
    if kind == "plan":
        meta["status"] = "planned"
        base /= "planned"
    path = base / f"{key}@{a.slug}.md"
    # 번호 예약 후 쓰기에 실패해도 이미 예약한 번호를 다시 쓰지 않는다.
    write(LEDGER, "# 종류별 마지막 발급 번호\n\n" +
          "".join(f"- {k}: {v}\n" for k, v in nums.items()))
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(encode(meta, body))
    print(path.relative_to(ROOT))
    if kind == "plan":
        write(INDEX, index_text())


def change(a):
    require(a.key.startswith("plan-"), "작업 상태만 변경할 수 있습니다.")
    p = locate(a.key)
    meta, body = load(p)
    dest = PLANS / STATES[a.state] / p.name
    meta.update(status=a.state, updated=date.today().isoformat())
    data = encode(meta, body)
    if dest == p:
        write(p, data)
    else:
        with dest.open("x", encoding="utf-8", newline="\n") as f:
            f.write(data)
        p.unlink()
    print(dest.relative_to(ROOT))
    write(INDEX, index_text())


def index_text():
    lines = ["# 활성 작업 목록", "", "자동 생성 문서입니다. 작업 문서를 수정한 뒤 python scripts/doc-manager.py reindex 로 갱신하세요.", "",
             "| 작업 ID | 작업 문서 | 상태 | 다음 행동 |", "| --- | --- | --- | --- |"]
    seen = set()
    for p in sorted(paths("plan", active=True), key=lambda x: x.name):
        meta, body = load(p, True)
        key = meta["id"]
        require(key not in seen, f"ID 충돌 {key}")
        seen.add(key)
        title = re.sub(r"([|\[\]])", r"\\\1", body.splitlines()[0][2:])
        action = re.search(r"^- 다음 행동:[ \t]*(.*)$", body, re.M)
        step = action[1].replace("|", r"\|") if action else ""
        link = p.relative_to(PLANS).as_posix()
        lines.append(f"| {key} | [{title}]({link}) | {LABELS[meta['status']]} | {step} |")
    return "\n".join(lines) + "\n"


def validate():
    nums, ids, plans, uids = counters(), set(), {}, set()
    for kind in FOLDERS:
        for p in paths(kind):
            m, _ = load(p, True)
            key, uid = m["id"], m["uid"]
            require(key not in ids and uid not in uids, f"ID 또는 UID 중복 {p}")
            require(int(key.split("-")[1]) <= nums[kind], f"발급 기록보다 큰 번호 {key}")
            ids.add(key)
            uids.add(uid)
            if kind == "plan":
                plans[uid] = m.get("parent")
            else:
                require("parent" not in m, f"잘못된 상위 작업 {p}")
    checked = set()
    for uid in plans:
        chain = set()
        while uid is not None and uid not in checked:
            require(uid in plans and uid not in chain, f"상위 작업 누락 또는 순환 {uid}")
            chain.add(uid)
            uid = plans[uid]
        checked.update(chain)
    require(read(INDEX) == index_text(), "활성 목록이 다릅니다. reindex를 실행하세요.")
    print(f"검사 통과 · 문서 {len(ids)}개")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    new = sub.add_parser("create", help="문서 생성")
    new.add_argument("kind", choices=FOLDERS)
    new.add_argument("slug")
    new.add_argument("--title")
    new.add_argument("--parent")
    for cmd in ("show", "summary", "children", "status"):
        arg = sub.add_parser(cmd)
        arg.add_argument("key")
        if cmd == "status":
            arg.add_argument("state", choices=STATES)
    sub.add_parser("list").add_argument("--status", choices=[*STATES, "all"])
    sub.add_parser("search").add_argument("text")
    sub.add_parser("validate")
    sub.add_parser("reindex")
    a = parser.parse_args()
    if a.cmd in ("create", "status", "reindex"):
        with lock():
            if a.cmd == "create":
                create(a)
            elif a.cmd == "status":
                change(a)
            else:
                write(INDEX, index_text())
    elif a.cmd == "validate":
        validate()
    elif a.cmd == "search":
        for kind in FOLDERS:
            for p in paths(kind):
                if a.text.casefold() in (p.name + "\n" + read(p)).casefold():
                    print(p.relative_to(ROOT))
    elif a.cmd in ("summary", "show"):
        p = locate(a.key)
        m, body = load(p, a.cmd == "summary")
        print(p.relative_to(ROOT))
        print(encode(m, body).rstrip())
    else:
        parent = load(locate(a.key), True)[0]["uid"] if a.cmd == "children" else None
        for p in paths("plan", active=not parent and not a.status):
            m, body = load(p, True)
            if parent and m.get("parent") != parent:
                continue
            if not parent and a.status and a.status not in ("all", m["status"]):
                continue
            print(m["id"], LABELS[m["status"]], body.splitlines()[0][2:])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, IndexError) as error:
        sys.exit(f"문서 처리 오류 · {error}")
