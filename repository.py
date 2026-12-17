"""Mini Git의 커밋, 브랜치, 탐색, 검색과 정렬을 메모리에서 관리한다"""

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
        # 왼쪽 절반이 원래 앞에 있었다. 같은 작성자끼리도 커밋 생성 순서를 유지하려고 동률이면 왼쪽을 뽑는다.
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
        # 역색인은 단어에서 커밋을 찾는다. "login LOGIN"도 소문자로 바꾼 뒤 중복을 없애 ID를 한 번만 넣는다.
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
        """기본 로그는 부모가 모두 나온 커밋만 다음에 내보내므로 부모가 자식보다 먼저 나온다. 옵션으로 날짜나 작성자순을 선택할 수 있다"""
        if sort_by is None:
            # 커밋마다 아직 나오지 않은 부모 수를 센다. 부모가 없는 커밋부터 출발한다
            waiting = {uid: len(node.parents) for uid, node in self.commits.items()}
            roots = [uid for uid, count in waiting.items() if count == 0]

            def ready_children(uid):
                """이 커밋이 나오면서 부모가 모두 나온 자식만 돌려준다"""
                for child in self.children[uid]:
                    waiting[child] -= 1
                    if waiting[child] == 0:
                        yield child

            walk = self._traverse(roots, ready_children, breadth_first=True)
            return [self.commits[uid] for uid, _ in walk]
        # 만든 순서대로 넘겨야 키가 같은 커밋끼리 그 순서가 남는다
        records = list(self.commits.values())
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
        # 깊이 우선 탐색(DFS)은 부모만 따라가므로 출발 커밋과 다른 브랜치의 자식이 빠진다
        walk = self._traverse(self.commits[start].parents, self._parents, breadth_first=False)
        return [self.commits[uid] for uid, _ in walk]

    def _parents(self, uid):
        """조상 탐색의 이웃은 부모뿐이다"""
        return self.commits[uid].parents

    def _neighbors(self, uid):
        """경로를 찾을 때만 부모와 자식을 모두 이웃으로 취급한다"""
        yield from self.commits[uid].parents
        yield from self.children[uid]

    def _traverse(self, starts, neighbors, *, breadth_first):
        """LOG, ANCESTORS, PATH가 함께 쓰는 순회. 닿는 커밋을 한 번씩 (해시, 걸음 수)로 내놓는다

        너비 우선은 앞에서 꺼내 가까운 커밋부터, 깊이 우선은 뒤에서 꺼내 마지막에 넣은 커밋부터 따라간다.
        꺼낼 때 방문을 표시하므로 같은 커밋이 여러 번 들어와도 처음 꺼낸 한 번만 나온다
        """
        pending = deque((uid, 0) for uid in starts)
        seen = set()
        while pending:
            uid, steps = pending.popleft() if breadth_first else pending.pop()
            if uid in seen:
                continue
            seen.add(uid)
            yield uid, steps
            pending.extend((nxt, steps + 1) for nxt in neighbors(uid) if nxt not in seen)

    def path(self, start, end):
        """도착점부터 BFS 거리를 구한 뒤, 최단 경로 중 사전순 첫 경로를 복원한다"""
        self._require(start)
        self._require(end)
        # 너비 우선 탐색(BFS)은 가까운 커밋부터 꺼낸다. 목적지에서 시작하면 각 지점의 남은 거리를 얻는다
        distance = {}
        for uid, steps in self._traverse([end], self._neighbors, breadth_first=True):
            distance[uid] = steps
            if uid == start:
                break

        if start not in distance:
            return []
        route = [start]
        while route[-1] != end:
            uid = route[-1]
            best = None
            for neighbor in self._neighbors(uid):
                # 한 걸음으로 남은 거리가 1 줄어야 최단 경로다. 후보가 여럿이면 가장 작은 해시를 고른다.
                if distance.get(neighbor) == distance[uid] - 1:
                    if best is None or neighbor < best:
                        best = neighbor
            # 도달 가능한 정점에는 거리가 1 작은 이웃이 반드시 있다
            assert best is not None
            route.append(best)
        return route
