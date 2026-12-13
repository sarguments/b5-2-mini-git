"""프로그램을 실행하지 않고 의존성과 정렬 제약을 검사한다."""

import ast
import unittest
from pathlib import Path


class SourceTests(unittest.TestCase):
    def test_python310_syntax_no_standard_sort_or_graph_libraries(self):
        root = Path(__file__).resolve().parents[1]
        self.assertTrue((root / "repository.py").is_file())
        for path in root.glob("*.py"):
            with self.subTest(file=path.name):
                tree = ast.parse(path.read_text("utf-8"), feature_version=(3, 10))
                allowed = {"collections", "dataclasses", "datetime", "shlex"}
                if path.name == "main.py":
                    allowed.add("repository")
                for node in ast.walk(tree):
                    if isinstance(node, ast.Name):
                        self.assertNotEqual(node.id, "sorted")
                    elif isinstance(node, ast.Attribute):
                        self.assertNotIn(node.attr, {"sort", "sorted"})
                    elif isinstance(node, (ast.Import, ast.ImportFrom)):
                        names = [node.module] if isinstance(node, ast.ImportFrom) else [
                            item.name for item in node.names
                        ]
                        for name in names:
                            self.assertIn(name, allowed)
