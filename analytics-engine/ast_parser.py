import logging
import os
import textwrap
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, Iterator, List, Optional

logger = logging.getLogger(__name__)

try:
    from tree_sitter import Language, Parser
    import tree_sitter_python
except ImportError as exc:
    Language = None
    Parser = None
    tree_sitter_python = None
    TREE_SITTER_IMPORT_ERROR = exc
else:
    TREE_SITTER_IMPORT_ERROR = None


PYTHON_EXTENSIONS = (".py", ".pyi")

SOURCE_OLD_KEYS = (
    "old_code",
    "before_code",
    "previous_code",
    "old_source",
    "before_source",
    "base_source",
    "previous_content",
    "old_content",
    "base_content",
)
SOURCE_NEW_KEYS = (
    "new_code",
    "after_code",
    "current_code",
    "new_source",
    "after_source",
    "head_source",
    "new_content",
    "content",
    "head_content",
)
PATCH_KEYS = ("patch", "diff", "unified_diff")
DIFF_URL_KEYS = ("diff_url",)
PATH_KEYS = ("filename", "file_path", "filepath", "path", "name")

NON_LOGIC_NODE_TYPES = {
    "module",
    "comment",
    "identifier",
    "property_identifier",
    "attribute",
    "dotted_name",
    "relative_import",
    "string",
    "string_content",
    "integer",
    "float",
    "true",
    "false",
    "none",
    "escape_sequence",
    "interpolation",
    "type",
    "keyword_identifier",
    "ERROR",
}

# Node types that represent a decision point in the control flow graph.
# Each adds 1 to cyclomatic complexity.
DECISION_NODE_TYPES = {
    "if_statement",
    "elif_clause",
    "for_statement",
    "while_statement",
    "except_clause",
    "conditional_expression",   # ternary: x if cond else y
    "case_clause",              # match/case
    "assert_statement",         # assert cond — raises on failure
    "for_in_clause",            # comprehension `for x in ...` (generator loops)
}

# Comprehension filter clauses: `if` inside list/set/dict/generator comprehensions.
# These are separate from DECISION_NODE_TYPES because tree-sitter uses
# "if_clause" for the filtering predicate within comprehensions.
COMPREHENSION_IF_TYPE = "if_clause"

FUNCTION_NODE_TYPES = {"function_definition", "lambda"}
BOOLEAN_OPERATOR_TYPE = "boolean_operator"

# Nesting-depth node types: entering one of these increases the nesting level.
NESTING_NODE_TYPES = {
    "if_statement",
    "elif_clause",
    "else_clause",
    "for_statement",
    "while_statement",
    "try_statement",
    "except_clause",
    "with_statement",
    "case_clause",
}

_PARSER = None


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class FunctionMetrics:
    """Per-function cyclomatic complexity and metadata."""
    name: str
    line: int
    end_line: int
    cyclomatic_complexity: int
    nesting_depth: int
    parameter_count: int


@dataclass
class AstMetrics:
    logic_nodes: int
    cyclomatic_complexity: int
    parse_errors: int
    max_nesting_depth: int = 0
    functions: List[FunctionMetrics] = field(default_factory=list)


@dataclass
class FileDelta:
    file_path: str
    logic_delta: int
    cyclomatic_delta: int
    old_metrics: AstMetrics
    new_metrics: AstMetrics


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_complexity(event_data: Dict[str, Any], return_details: bool = False):
    """
    Parse Python PR changes with tree-sitter and calculate cyclomatic complexity delta.

    The existing analytics pipeline stores this function's return value in the
    scalar `complexity_delta` field, so the default return remains an integer.
    Passing `return_details=True` returns file-level AST and cyclomatic metrics.
    """
    if TREE_SITTER_IMPORT_ERROR is not None:
        logger.warning(
            "tree-sitter Python bindings are unavailable; complexity delta is 0: %s",
            TREE_SITTER_IMPORT_ERROR,
        )
        summary = {
            "logic_delta": 0,
            "cyclomatic_delta": 0,
            "files": [],
        }
        event_data["ast_metrics"] = summary
        return summary if return_details else 0

    file_deltas = list(_analyze_event_changes(event_data))
    summary = {
        "logic_delta": sum(delta.logic_delta for delta in file_deltas),
        "cyclomatic_delta": sum(delta.cyclomatic_delta for delta in file_deltas),
        "files": [_file_delta_to_dict(delta) for delta in file_deltas],
    }

    event_data["ast_metrics"] = summary
    logger.info(
        "Parsed %s Python change(s): logic_delta=%s cyclomatic_delta=%s",
        len(file_deltas),
        summary["logic_delta"],
        summary["cyclomatic_delta"],
    )

    return summary if return_details else summary["cyclomatic_delta"]


def analyze_python_change(
    old_code: str,
    new_code: str,
    file_path: str = "<memory>.py",
) -> Dict[str, Any]:
    """Return AST node and cyclomatic deltas for one Python source change."""
    delta = _analyze_file_change(file_path, old_code, new_code)
    return _file_delta_to_dict(delta)


# ---------------------------------------------------------------------------
# Internal: event → file changes
# ---------------------------------------------------------------------------

def _analyze_event_changes(event_data: Dict[str, Any]) -> Iterator[FileDelta]:
    seen = set()
    for change in _iter_change_blocks(event_data):
        key = (change["file_path"], change["old_code"], change["new_code"])
        if key in seen:
            continue
        seen.add(key)
        if not _is_python_path(change["file_path"]):
            continue
        yield _analyze_file_change(
            change["file_path"],
            change.get("old_code", ""),
            change.get("new_code", ""),
        )


def _analyze_file_change(file_path: str, old_code: str, new_code: str) -> FileDelta:
    old_metrics = _measure_python(old_code)
    new_metrics = _measure_python(new_code)
    return FileDelta(
        file_path=file_path,
        logic_delta=new_metrics.logic_nodes - old_metrics.logic_nodes,
        cyclomatic_delta=(
            new_metrics.cyclomatic_complexity - old_metrics.cyclomatic_complexity
        ),
        old_metrics=old_metrics,
        new_metrics=new_metrics,
    )


# ---------------------------------------------------------------------------
# Core: tree-sitter measurement
# ---------------------------------------------------------------------------

def _measure_python(code: str) -> AstMetrics:
    """Parse *code* with tree-sitter and return file-level + per-function metrics."""
    prepared_code = _prepare_source(code)
    if not prepared_code:
        return AstMetrics(logic_nodes=0, cyclomatic_complexity=0, parse_errors=0)

    tree = _get_parser().parse(prepared_code.encode("utf-8"))

    logic_nodes = 0
    cyclomatic = 0
    parse_errors = 0
    max_nesting = 0
    functions: List[FunctionMetrics] = []

    # --- File-level walk ---
    stack: list = [(tree.root_node, 0)]  # (node, nesting_depth)
    while stack:
        node, depth = stack.pop()
        for child in reversed(node.children):
            child_depth = depth + 1 if node.type in NESTING_NODE_TYPES else depth
            stack.append((child, child_depth))

        if depth > max_nesting:
            max_nesting = depth

        if node.has_error and node.type == "ERROR":
            parse_errors += 1

        if _is_logic_node(node):
            logic_nodes += 1

        if node.type in FUNCTION_NODE_TYPES:
            cyclomatic += 1
        if node.type in DECISION_NODE_TYPES:
            cyclomatic += 1
        if node.type == COMPREHENSION_IF_TYPE:
            cyclomatic += 1
        if node.type == BOOLEAN_OPERATOR_TYPE:
            cyclomatic += _count_boolean_operators(node)

        # --- Per-function metrics ---
        if node.type == "function_definition":
            fn_metrics = _measure_function(node)
            if fn_metrics is not None:
                functions.append(fn_metrics)

    # Module-level code with logic but no function gets base complexity of 1.
    if cyclomatic == 0 and logic_nodes > 0:
        cyclomatic = 1

    return AstMetrics(
        logic_nodes=logic_nodes,
        cyclomatic_complexity=cyclomatic,
        parse_errors=parse_errors,
        max_nesting_depth=max_nesting,
        functions=functions,
    )


def _measure_function(func_node) -> Optional[FunctionMetrics]:
    """Compute cyclomatic complexity for a single function_definition node."""
    name_node = func_node.child_by_field_name("name")
    name = name_node.text.decode("utf-8") if name_node else "<anonymous>"

    # Count parameters
    params_node = func_node.child_by_field_name("parameters")
    param_count = 0
    if params_node is not None:
        for child in params_node.children:
            if child.is_named and child.type in (
                "identifier",
                "typed_parameter",
                "default_parameter",
                "typed_default_parameter",
                "list_splat_pattern",
                "dictionary_splat_pattern",
            ):
                param_count += 1

    # Walk the function subtree for decision/boolean nodes
    cyclomatic = 1  # base complexity for the function itself
    max_nesting = 0
    stack: list = [(func_node, 0)]
    while stack:
        node, depth = stack.pop()
        for child in reversed(node.children):
            child_depth = depth + 1 if node.type in NESTING_NODE_TYPES else depth
            stack.append((child, child_depth))

        if depth > max_nesting:
            max_nesting = depth

        # Skip nested function definitions — they have their own scope.
        if node.type == "function_definition" and node is not func_node:
            continue

        if node.type in DECISION_NODE_TYPES:
            cyclomatic += 1
        if node.type == COMPREHENSION_IF_TYPE:
            cyclomatic += 1
        if node.type == BOOLEAN_OPERATOR_TYPE:
            cyclomatic += _count_boolean_operators(node)

    return FunctionMetrics(
        name=name,
        line=func_node.start_point[0] + 1,
        end_line=func_node.end_point[0] + 1,
        cyclomatic_complexity=cyclomatic,
        nesting_depth=max_nesting,
        parameter_count=param_count,
    )


# ---------------------------------------------------------------------------
# Helpers: tree-sitter
# ---------------------------------------------------------------------------

def _get_parser():
    global _PARSER
    if _PARSER is not None:
        return _PARSER

    language_capsule = tree_sitter_python.language()
    try:
        language = Language(language_capsule)
    except TypeError:
        language = language_capsule

    try:
        _PARSER = Parser(language)
    except TypeError:
        parser = Parser()
        if hasattr(parser, "set_language"):
            parser.set_language(language)
        else:
            parser.language = language
        _PARSER = parser

    return _PARSER


def _is_logic_node(node) -> bool:
    return node.is_named and node.type not in NON_LOGIC_NODE_TYPES


def _count_boolean_operators(node) -> int:
    """Count distinct `and`/`or` operators inside a boolean_operator node.

    Tree-sitter represents ``a and b or c`` as a nested tree:

        boolean_operator
          boolean_operator
            identifier "a"
            "and"
            identifier "b"
          "or"
          identifier "c"

    We walk the subtree and count *anonymous* "and"/"or" keyword children
    that are direct parts of a boolean_operator node, which gives an
    accurate count even with deeply nested or chained expressions.
    """
    count = 0
    stack = [node]
    while stack:
        current = stack.pop()
        if current.type == BOOLEAN_OPERATOR_TYPE:
            for child in current.children:
                if not child.is_named and child.type in ("and", "or"):
                    count += 1
        # Recurse only into nested boolean_operator children to avoid
        # walking unrelated subtrees.
        for child in current.children:
            if child.type == BOOLEAN_OPERATOR_TYPE:
                stack.append(child)
    return count


def _prepare_source(code: Optional[str]) -> str:
    if not code:
        return ""
    return textwrap.dedent(code).strip("\n")


# ---------------------------------------------------------------------------
# Helpers: change extraction from event payloads
# ---------------------------------------------------------------------------

def _iter_change_blocks(event_data: Dict[str, Any]) -> Iterator[Dict[str, str]]:
    for container in _candidate_containers(event_data):
        direct_change = _change_from_container(container)
        if direct_change is not None:
            yield direct_change

        for file_info in _iter_file_entries(container):
            file_change = _change_from_container(file_info)
            if file_change is not None:
                yield file_change

        for patch_key in PATCH_KEYS:
            patch = container.get(patch_key)
            if isinstance(patch, str):
                yield from _changes_from_unified_diff(patch, _path_from(container))

        for diff_url_key in DIFF_URL_KEYS:
            diff_url = container.get(diff_url_key)
            if isinstance(diff_url, str):
                diff_text = _fetch_diff(diff_url)
                if diff_text:
                    yield from _changes_from_unified_diff(diff_text)


def _candidate_containers(event_data: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
    seen = set()
    stack = [event_data]
    while stack:
        value = stack.pop()
        if not isinstance(value, dict):
            continue
        marker = id(value)
        if marker in seen:
            continue
        seen.add(marker)
        yield value

        for key in ("payload", "pull_request", "changes"):
            nested = value.get(key)
            if isinstance(nested, dict):
                stack.append(nested)


def _iter_file_entries(container: Dict[str, Any]) -> Iterator[Dict[str, Any]]:
    files = container.get("files")
    if isinstance(files, list):
        for file_info in files:
            if isinstance(file_info, dict):
                yield file_info


def _change_from_container(container: Dict[str, Any]) -> Optional[Dict[str, str]]:
    path = _path_from(container)
    old_code = _first_string(container, SOURCE_OLD_KEYS)
    new_code = _first_string(container, SOURCE_NEW_KEYS)

    if old_code is not None or new_code is not None:
        return {
            "file_path": path or "<memory>.py",
            "old_code": old_code or "",
            "new_code": new_code or "",
        }

    for patch_key in PATCH_KEYS:
        patch = container.get(patch_key)
        if isinstance(patch, str):
            changes = list(_changes_from_unified_diff(patch, path))
            if len(changes) == 1:
                return changes[0]

    return None


def _changes_from_unified_diff(
    diff_text: str,
    default_path: Optional[str] = None,
) -> Iterator[Dict[str, str]]:
    file_path = default_path or "<patch>.py"
    old_lines: List[str] = []
    new_lines: List[str] = []

    def flush() -> Optional[Dict[str, str]]:
        if not old_lines and not new_lines:
            return None
        return {
            "file_path": file_path,
            "old_code": "\n".join(old_lines),
            "new_code": "\n".join(new_lines),
        }

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            change = flush()
            if change is not None:
                yield change
            old_lines = []
            new_lines = []
            file_path = _path_from_diff_header(line) or default_path or "<patch>.py"
            continue

        if line.startswith("+++ "):
            parsed_path = _path_from_diff_file_marker(line[4:])
            if parsed_path:
                file_path = parsed_path
            continue
        if line.startswith("--- ") or line.startswith("@@"):
            continue

        if line.startswith("\\ No newline at end of file"):
            continue
        if line.startswith("+"):
            new_lines.append(line[1:])
        elif line.startswith("-"):
            old_lines.append(line[1:])
        elif line.startswith(" "):
            old_lines.append(line[1:])
            new_lines.append(line[1:])

    change = flush()
    if change is not None:
        yield change


def _path_from(container: Dict[str, Any]) -> Optional[str]:
    return _first_string(container, PATH_KEYS)


def _first_string(container: Dict[str, Any], keys: Iterable[str]) -> Optional[str]:
    for key in keys:
        value = container.get(key)
        if isinstance(value, str):
            return value
    return None


def _path_from_diff_header(line: str) -> Optional[str]:
    parts = line.split()
    if len(parts) >= 4:
        return _strip_diff_prefix(parts[3])
    return None


def _path_from_diff_file_marker(marker: str) -> Optional[str]:
    marker = marker.strip()
    if marker == "/dev/null":
        return None
    return _strip_diff_prefix(marker)


def _strip_diff_prefix(path: str) -> str:
    if path.startswith(("a/", "b/")):
        return path[2:]
    return path


def _fetch_diff(diff_url: str) -> Optional[str]:
    try:
        import requests

        headers = {"Accept": "application/vnd.github.diff"}
        token = os.getenv("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"

        response = requests.get(diff_url, headers=headers, timeout=15)
        response.raise_for_status()
        return response.text
    except Exception as exc:
        logger.warning("Failed to fetch PR diff from %s: %s", diff_url, exc)
        return None


def _is_python_path(path: Optional[str]) -> bool:
    if path is None:
        return True
    return path == "<memory>.py" or path == "<patch>.py" or path.endswith(PYTHON_EXTENSIONS)


def _file_delta_to_dict(delta: FileDelta) -> Dict[str, Any]:
    return {
        "file_path": delta.file_path,
        "logic_delta": delta.logic_delta,
        "cyclomatic_delta": delta.cyclomatic_delta,
        "old_metrics": _metrics_to_dict(delta.old_metrics),
        "new_metrics": _metrics_to_dict(delta.new_metrics),
    }


def _metrics_to_dict(metrics: AstMetrics) -> Dict[str, Any]:
    """Serialize AstMetrics to a dict, including per-function breakdown."""
    return {
        "logic_nodes": metrics.logic_nodes,
        "cyclomatic_complexity": metrics.cyclomatic_complexity,
        "parse_errors": metrics.parse_errors,
        "max_nesting_depth": metrics.max_nesting_depth,
        "functions": [asdict(fn) for fn in metrics.functions],
    }
