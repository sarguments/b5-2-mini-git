"""저장소 동작을 확인한다. 작성자가 한 명인 명령행에서는 만들 수 없는 사례도 검사한다."""

import unittest
from datetime import datetime, timezone

from main import Repository


def ids(commits):
    return [commit.hash for commit in commits]


class RepositoryTests(unittest.TestCase):
    def test_unknown_parent_rejected_before_writes(self):
        repo = Repository("A")
        root = repo.commit("root")
        self.assertEqual(root.parents, ())
        with self.assertRaisesRegex(ValueError, "Unknown commit: missing"):
            repo.commit("bad", extra_parents=("missing",))
        after = repo.commit("after")
        self.assertEqual(after.parents, (root.hash,))
        self.assertEqual(repo.log(), [root, after])
        self.assertEqual(repo.search("bad"), [])
        self.assertEqual(repo.search_author("A"), [root, after])

    def test_diamond_and_reversed_lexical_order(self):
        repo = Repository("A")
        root = repo.commit("root").hash
        repo.branch("other")
        left = repo.commit("left").hash
        repo.switch("other")
        right = repo.commit("right").hash
        join = repo.commit("join", extra_parents=(left,))
        self.assertEqual(join.parents, (right, left))
        end = repo.commit("end").hash
        self.assertEqual(repo.path(end, root), [end, join.hash, left, root])
        self.assertEqual(repo.path(root, end), [root, left, join.hash, end])
        self.assertCountEqual(ids(repo.ancestors(end)), [join.hash, right, left, root])
        self.assertEqual(ids(repo.log()), [root, left, right, join.hash, end])

    def test_log_waits_for_parents_through_shared_traversal(self):
        repo = Repository("A")
        root = repo.commit("root").hash
        repo.branch("side")
        second = repo.commit("second").hash
        third = repo.commit("third").hash
        repo.switch("side")
        side = repo.commit("side").hash
        join = repo.commit("join", extra_parents=(third,)).hash
        walked = []
        original = repo._traverse

        def spy(*args, **kwargs):
            walked.append(kwargs["breadth_first"])
            return original(*args, **kwargs)

        repo._traverse = spy
        self.assertEqual(ids(repo.log()), [root, second, side, third, join])
        self.assertEqual(walked, [True])
        self.assertEqual(ids(repo.log("author")), [root, second, third, side, join])

    def test_shorter_route_beats_smaller_neighbor(self):
        repo = Repository("A")
        root = repo.commit("root").hash
        repo.branch("side")
        repo.commit("detour")
        long = repo.commit("long").hash
        repo.switch("side")
        short = repo.commit("short").hash
        end = repo.commit("end", extra_parents=(long,)).hash
        self.assertEqual(repo.path(end, root), [end, short, root])

    def test_sort_is_stable_and_does_not_change_default_log(self):
        dates = iter(datetime(2026, 1, d, tzinfo=timezone.utc) for d in (3, 1, 1, 2, 1))
        repo = Repository("Zoe", clock=dates.__next__)
        a = repo.commit("a")
        repo.author = "Amy"
        b = repo.commit("b")
        repo.author = "Zoe"
        c = repo.commit("c")
        repo.author = "Max"
        d = repo.commit("d")
        repo.author = "Amy"
        e = repo.commit("e")
        self.assertEqual(repo.log("date"), [b, c, e, d, a])
        self.assertEqual(repo.log("author"), [b, e, d, a, c])
        self.assertEqual(repo.log(), [a, b, c, d, e])
        self.assertEqual(repo.search_author("Zoe"), [a, c])

    def test_search_reads_only_candidate_hashes(self):
        class Guarded(dict):
            def __getitem__(self, key):
                if key not in allowed:
                    raise AssertionError(f"unrelated commit read: {key}")
                return super().__getitem__(key)

            def no_scan(self):
                raise AssertionError("full scan")

            __iter__ = keys = values = items = no_scan

        repo = Repository("Zoe")
        hit = repo.commit("한국어 TEST test")
        repo.author = "Amy"
        for _ in range(50):
            repo.commit("unrelated testing")
        allowed = {hit.hash}
        repo.commits = Guarded(repo.commits)
        self.assertEqual(repo.search("test"), [hit])
        self.assertEqual(repo.search("한국어 TEST"), [hit])
        self.assertEqual(repo.search_author("Zoe"), [hit])
        allowed.clear()
        self.assertEqual(repo.search("absent"), [])
        self.assertEqual(repo.search_author("absent"), [])

    def test_long_history_uses_iterative_traversal(self):
        repo = Repository("A")
        chain = [repo.commit("same").hash for _ in range(2100)]
        self.assertEqual(len(set(chain)), len(chain))
        self.assertEqual(repo.path(chain[0], chain[-1]), chain)
        self.assertCountEqual(ids(repo.ancestors(chain[-1])), chain[:-1])
        self.assertEqual(ids(repo.log("author")), chain)
