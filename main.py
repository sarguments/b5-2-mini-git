"""Mini Git: 파일을 읽거나 쓰지 않는 커밋 그래프 연습용 REPL"""

import shlex
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Commit:
    """생성 후에는 부모 관계와 메타데이터를 바꿀 수 없는 커밋"""

    hash: str
    message: str
    author: str
    timestamp: datetime
    parents: tuple[str, ...]


def merge_sort(items, key):
    """왼쪽을 먼저 선택해 동률 순서를 보존하는 병합 정렬"""
    if len(items) < 2:
        return items

    middle = len(items) // 2
    left = merge_sort(items[:middle], key)
    right = merge_sort(items[middle:], key)
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result


class InvertedIndex:
    """메시지 토큰 및 작성자를 생성 순서의 커밋 ID 목록에 연결한다"""

    def __init__(self):
        """메시지 토큰과 작성자에서 커밋 ID를 찾을 빈 인덱스를 만든다"""
        self.keywords: dict[str, list[str]] = {}
        self.authors: dict[str, list[str]] = {}

    def add(self, commit):
        """같은 커밋에서 여러 번 등장한 단어는 한 번만 등록한다"""
        self.authors.setdefault(commit.author, []).append(commit.hash)
        for token in set(commit.message.lower().split()):
            self.keywords.setdefault(token, []).append(commit.hash)


class Repository:
    """브랜치별 끝점과 부모·자식 연결을 관리하는 세션 저장소"""

    def __init__(self, author, *, clock=None):
        """기본 브랜치와 현재 위치를 만들고 빈 커밋 그래프와 인덱스를 준비한다"""
        self.author = author
        self.clock = clock if clock is not None else lambda: datetime.now(timezone.utc)
        self.head = "main"
        self.branches: dict[str, str | None] = {"main": None}
        self.commits: dict[str, Commit] = {}
        self.children: dict[str, list[str]] = {}
        self.index = InvertedIndex()

    def branch(self, name):
        """현재 끝점을 복사하되 HEAD는 그대로 둔다"""
        if name in self.branches:
            raise ValueError(f"Branch exists: {name}")
        self.branches[name] = self.branches[self.head]

    def switch(self, name):
        """존재하는 브랜치로만 전환한다"""
        if name not in self.branches:
            raise ValueError(f"Unknown branch: {name}")
        self.head = name

    def _require(self, uid):
        """커밋이 등록되어 있는지 검사한다. 없는 해시라면 ValueError를 발생시킨다"""
        if uid not in self.commits:
            raise ValueError(f"Unknown commit: {uid}")

    def commit(self, message, *, extra_parents=()):
        """이미 등록된 부모만 허용해 새 간선이 순환을 만들지 않게 한다"""
        tip = self.branches[self.head]
        parents = (tip,) if tip is not None else ()
        parents = tuple(dict.fromkeys(parents + tuple(extra_parents)))
        for uid in parents:
            self._require(uid)

        uid = f"{len(self.commits) + 1:06x}"
        node = Commit(uid, message, self.author, self.clock(), parents)
        self.commits[uid] = node
        self.children[uid] = []
        for parent in parents:
            self.children[parent].append(uid)
        self.branches[self.head] = uid
        self.index.add(node)
        return node

    def log(self, sort_by=None):
        """기본 로그는 커밋 생성 순서라 부모가 자식보다 먼저 나온다. 옵션으로 날짜나 작성자순을 선택할 수 있다"""
        records = list(self.commits.values())
        if sort_by is None:
            return records
        if sort_by == "date":
            return merge_sort(records, key=lambda node: node.timestamp)
        if sort_by == "author":
            return merge_sort(records, key=lambda node: node.author)
        raise ValueError("Invalid args")

    def search(self, keyword):
        """한 단어는 바로 찾고, 여러 단어는 첫 단어의 후보에서만 구를 확인한다"""
        words = keyword.lower().split()
        if not words:
            return []
        matches = [self.commits[uid] for uid in self.index.keywords.get(words[0], ())]
        if len(words) == 1:
            return matches
        phrase = " " + " ".join(words) + " "
        return [
            node for node in matches
            if phrase in " " + " ".join(node.message.lower().split()) + " "
        ]

    def search_author(self, author):
        """작성자 이름이 정확히 일치하는 커밋만 가져온다"""
        return [self.commits[uid] for uid in self.index.authors.get(author, ())]

    def ancestors(self, start):
        """반복 DFS로 부모 방향만 탐색한다. 시작점과 중복 조상은 제외한다"""
        self._require(start)
        stack = list(self.commits[start].parents)
        seen = set()
        result = []
        while stack:
            uid = stack.pop()
            if uid not in seen:
                seen.add(uid)
                result.append(self.commits[uid])
                stack.extend(self.commits[uid].parents)
        return result

    def _neighbors(self, uid):
        """경로를 찾을 때만 부모와 자식을 모두 이웃으로 취급한다"""
        yield from self.commits[uid].parents
        yield from self.children[uid]

    def path(self, start, end):
        """도착점부터 BFS 거리를 구한 뒤, 최단 경로 중 사전순 첫 경로를 복원한다"""
        self._require(start)
        self._require(end)
        distance = {end: 0}
        queue = deque([end])
        while queue and start not in distance:
            uid = queue.popleft()
            for neighbor in self._neighbors(uid):
                if neighbor not in distance:
                    distance[neighbor] = distance[uid] + 1
                    queue.append(neighbor)

        if start not in distance:
            return []
        route = [start]
        while route[-1] != end:
            uid = route[-1]
            best = None
            for neighbor in self._neighbors(uid):
                if distance.get(neighbor) == distance[uid] - 1:
                    if best is None or neighbor < best:
                        best = neighbor
            # 도달 가능한 정점에는 거리가 1 작은 이웃이 반드시 있다
            assert best is not None
            route.append(best)
        return route


def format_commits(records, empty="No commits"):
    """로그·검색·조상 출력에 같은 필드를 사용한다"""
    return "\n".join(
        f"commit {node.hash} ({node.author}, {node.timestamp.isoformat(sep=' ')})"
        f"\n{node.message}"
        for node in records
    ) or empty


def execute(repo, command, args):
    """초기화 이후의 명령을 처리하고 한 번에 출력할 결과를 돌려준다"""
    if command == "log":
        if not args:
            return format_commits(repo.log())
        if len(args) == 1 and args[0].startswith("--sort-by="):
            return format_commits(repo.log(args[0].removeprefix("--sort-by=")))
        raise ValueError("Invalid args")

    if command == "path" and len(args) == 2:
        route = repo.path(*args)
        return "Path: " + "->".join(route) if route else "No path"

    if len(args) != 1:
        raise ValueError("Invalid args")
    arg = args[0]
    if command == "branch":
        repo.branch(arg)
        return f"Created branch: {arg}"
    if command == "switch":
        repo.switch(arg)
        return f"Switched to branch: {arg}"
    if command == "commit":
        node = repo.commit(arg)
        return f"[{repo.head} {node.hash}] {node.message}"
    if command == "ancestors":
        return format_commits(repo.ancestors(arg), "No ancestors")
    if command == "search":
        if arg.startswith("--author="):
            name = arg.removeprefix("--author=")
            if not name.strip():
                raise ValueError("Invalid args")
            matches = repo.search_author(name)
        elif arg.startswith("--"):
            raise ValueError("Invalid args")
        else:
            matches = repo.search(arg)
        count = len(matches)
        header = f"Found {count} {'commit' if count == 1 else 'commits'}."
        return header + "\n" + format_commits(matches) if count else header
    raise ValueError("Invalid args")


def main():
    """따옴표를 해석하며 잘못된 입력 뒤에도 같은 세션에서 계속 실행한다"""
    repo = None
    while True:
        try:
            line = input("mini-git> ")
        except (EOFError, KeyboardInterrupt):
            break
        try:
            words = shlex.split(line)
        except ValueError:
            print("Invalid args")
            continue
        if not words:
            continue
        command, *args = words
        command = command.lower()
        try:
            if any(not arg.strip() for arg in args):
                raise ValueError("Invalid args")
            if command in ("exit", "quit"):
                if args:
                    raise ValueError("Invalid args")
                break
            if command == "init":
                if len(args) != 1:
                    raise ValueError("Invalid args")
                if repo is not None:
                    raise ValueError("Already initialized")
                repo = Repository(args[0])
                print("Initialized repository.")
                print(f"Current branch: {repo.head}\nCurrent user: {repo.author}")
            elif repo is None:
                print("Not initialized")
            else:
                print(execute(repo, command, args))
        except ValueError as error:
            print(error)


if __name__ == "__main__":
    main()
