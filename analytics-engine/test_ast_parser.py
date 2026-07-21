import unittest

import ast_parser


@unittest.skipIf(
    ast_parser.TREE_SITTER_IMPORT_ERROR is not None,
    "tree-sitter Python bindings are not installed",
)
class AstParserTests(unittest.TestCase):
    def test_analyzes_python_source_change(self):
        old_code = """
        def classify(value):
            return "small"
        """
        new_code = """
        def classify(value):
            if value > 10 and value < 100:
                return "medium"
            return "small"
        """

        result = ast_parser.analyze_python_change(old_code, new_code, "example.py")

        self.assertGreater(result["logic_delta"], 0)
        self.assertEqual(result["cyclomatic_delta"], 2)
        self.assertEqual(result["old_metrics"]["parse_errors"], 0)
        self.assertEqual(result["new_metrics"]["parse_errors"], 0)

    def test_analyzes_unified_patch_with_context(self):
        event = {
            "files": [
                {
                    "filename": "example.py",
                    "patch": """@@ -1,2 +1,4 @@
 def classify(value):
-    return "small"
+    if value > 10:
+        return "medium"
+    return "small"
""",
                }
            ]
        }

        result = ast_parser.analyze_complexity(event, return_details=True)

        self.assertGreater(result["logic_delta"], 0)
        self.assertEqual(result["cyclomatic_delta"], 1)
        self.assertEqual(result["files"][0]["file_path"], "example.py")

    def test_ignores_non_python_files(self):
        event = {
            "files": [
                {
                    "filename": "example.js",
                    "old_code": "function f() { return 1; }",
                    "new_code": "function f() { if (x) return 1; }",
                }
            ]
        }

        self.assertEqual(ast_parser.analyze_complexity(event), 0)
        self.assertEqual(event["ast_metrics"]["files"], [])


@unittest.skipIf(
    ast_parser.TREE_SITTER_IMPORT_ERROR is not None,
    "tree-sitter Python bindings are not installed",
)
class BooleanOperatorTests(unittest.TestCase):
    """Verify boolean operators are counted structurally, not via text."""

    def test_single_and(self):
        code = '''
def f(x, y):
    if x and y:
        pass
'''
        result = ast_parser.analyze_python_change("", code)
        # 1 (function) + 1 (if) + 1 (and) = 3
        self.assertEqual(result["new_metrics"]["cyclomatic_complexity"], 3)

    def test_chained_and_or(self):
        code = '''
def f(a, b, c, d):
    if a and b or c and d:
        pass
'''
        result = ast_parser.analyze_python_change("", code)
        # 1 (function) + 1 (if) + 3 (and, or, and) = 5
        self.assertEqual(result["new_metrics"]["cyclomatic_complexity"], 5)

    def test_boolean_in_string_not_counted(self):
        """Ensure 'and'/'or' inside string literals don't inflate complexity."""
        code = '''
def f():
    return "this and that or another"
'''
        result = ast_parser.analyze_python_change("", code)
        # 1 (function only, no real boolean operators)
        self.assertEqual(result["new_metrics"]["cyclomatic_complexity"], 1)


@unittest.skipIf(
    ast_parser.TREE_SITTER_IMPORT_ERROR is not None,
    "tree-sitter Python bindings are not installed",
)
class ComprehensionAndAssertTests(unittest.TestCase):
    """Verify comprehension if-clauses and asserts count as decision points."""

    def test_list_comprehension_if(self):
        code = '''
def f(items):
    return [x for x in items if x > 0]
'''
        result = ast_parser.analyze_python_change("", code)
        # 1 (function) + 1 (for_in_clause) + 1 (if_clause) = 3
        self.assertEqual(result["new_metrics"]["cyclomatic_complexity"], 3)

    def test_nested_comprehension_filters(self):
        code = '''
def f(matrix):
    return [x for row in matrix if row for x in row if x > 0]
'''
        result = ast_parser.analyze_python_change("", code)
        # 1 (function) + 2 (for_in_clause x2) + 2 (if_clause x2) = 5
        self.assertEqual(result["new_metrics"]["cyclomatic_complexity"], 5)

    def test_assert_statement(self):
        code = '''
def validate(x):
    assert x > 0, "must be positive"
    assert isinstance(x, int)
    return x
'''
        result = ast_parser.analyze_python_change("", code)
        # 1 (function) + 2 (assert x2) = 3
        self.assertEqual(result["new_metrics"]["cyclomatic_complexity"], 3)


@unittest.skipIf(
    ast_parser.TREE_SITTER_IMPORT_ERROR is not None,
    "tree-sitter Python bindings are not installed",
)
class PerFunctionMetricsTests(unittest.TestCase):
    """Verify per-function complexity breakdown is reported."""

    def test_single_function_metrics(self):
        code = '''
def process(data):
    for item in data:
        if item > 0:
            yield item
'''
        result = ast_parser.analyze_python_change("", code)
        functions = result["new_metrics"]["functions"]
        self.assertEqual(len(functions), 1)
        fn = functions[0]
        self.assertEqual(fn["name"], "process")
        self.assertEqual(fn["parameter_count"], 1)
        # 1 (base) + 1 (for) + 1 (if) = 3
        self.assertEqual(fn["cyclomatic_complexity"], 3)
        self.assertGreater(fn["nesting_depth"], 0)

    def test_multiple_functions(self):
        code = '''
def simple():
    return 42

def complex_fn(a, b, c):
    if a > 0:
        for x in range(b):
            if x and c:
                yield x
    elif b:
        pass
'''
        result = ast_parser.analyze_python_change("", code)
        functions = result["new_metrics"]["functions"]
        self.assertEqual(len(functions), 2)

        simple = next(f for f in functions if f["name"] == "simple")
        self.assertEqual(simple["cyclomatic_complexity"], 1)
        self.assertEqual(simple["parameter_count"], 0)

        complex_fn = next(f for f in functions if f["name"] == "complex_fn")
        self.assertGreater(complex_fn["cyclomatic_complexity"], 3)
        self.assertEqual(complex_fn["parameter_count"], 3)

    def test_nesting_depth_reported(self):
        code = '''
def deep():
    if True:
        for x in []:
            if x:
                while True:
                    pass
'''
        result = ast_parser.analyze_python_change("", code)
        self.assertGreaterEqual(result["new_metrics"]["max_nesting_depth"], 4)


@unittest.skipIf(
    ast_parser.TREE_SITTER_IMPORT_ERROR is not None,
    "tree-sitter Python bindings are not installed",
)
class EdgeCaseTests(unittest.TestCase):
    def test_empty_to_empty(self):
        result = ast_parser.analyze_python_change("", "")
        self.assertEqual(result["cyclomatic_delta"], 0)
        self.assertEqual(result["new_metrics"]["functions"], [])

    def test_syntax_error_still_parses(self):
        code = "def f(:\n    pass"
        result = ast_parser.analyze_python_change("", code)
        self.assertGreater(result["new_metrics"]["parse_errors"], 0)

    def test_lambda_adds_complexity(self):
        code = '''
f = lambda x: x if x > 0 else -x
'''
        result = ast_parser.analyze_python_change("", code)
        # 1 (lambda) + 1 (conditional_expression) = 2
        self.assertEqual(result["new_metrics"]["cyclomatic_complexity"], 2)


if __name__ == "__main__":
    unittest.main()
