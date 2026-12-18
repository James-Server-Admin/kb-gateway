"""A permitted namespace can return a peer answer and source title to a collaborator.
Decision: kb_gateway/tools.py:108–144 and 207–259, _sanitize_sources and answer_learning_kb.
Repair: Partition before retrieval and reject mismatched answer or source provenance at output.
Only the final isolation assertion is expected to fail. Setup errors remain errors.
"""
from __future__ import annotations

import json

from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOCAL, PEER, OTHER = "quillbay", "reedmesa", "frostfen"
# These are policy enum values. All three organization keys are synthetic.
OWNERS = {LOCAL: "JAMES_OWNED", PEER: "JAMES_OWNED", OTHER: "AARON_OWNED"}
SESSION = SimpleNamespace(tenant=LOCAL, owner_class=OWNERS[LOCAL])


def select(path, names, scope):
    """Load the named definitions without starting application services."""
    import ast

    tree = ast.parse((ROOT / path).read_text())
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            key = node.name
        elif isinstance(node, ast.Assign):
            key = getattr(node.targets[0], "id", None)
        elif isinstance(node, ast.AnnAssign):
            key = getattr(node.target, "id", None)
        else:
            continue
        if key in names:
            nodes.append(node)
    if len(nodes) != len(names):
        raise RuntimeError("refresh the isolated source selection")
    exec(compile(ast.Module(nodes, type_ignores=[]), path, "exec"), scope)


def observe():
    def fixture(question, namespace, k):
        return {"answer": PEER + " note", "source_documents": [
            {"organization": org, "title": org + " note", "namespace": namespace}
            for org in OWNERS
        ]}

    # Exercise the real namespace selection and public response. Only the backend,
    # client transport and instrumentation are substituted.
    scope = dict(get_client=lambda: SESSION.tenant, query_namespace=fixture,
                 instrument_tool=lambda _: lambda fn: fn)
    select("kb_gateway/config.py", {"ALLOWED_NAMESPACES"}, scope)
    select("kb_gateway/tools.py", {
        "OWNER_CLIENTS", "_client_access", "_pick_surface", "_source_value",
        "_sanitize_sources", "_safe_namespaces", "_safe_counts", "_next_steps",
        "answer_learning_kb",
    }, scope)
    answer = scope["answer_learning_kb"]
    try:
        answer("notes", namespace="not-an-allowed-corpus")
    except ValueError:
        pass
    else:
        raise RuntimeError("namespace control failed")
    result = answer("notes", namespace="patterns")
    if result["access"]["role"] != "collaborator" or LOCAL not in json.dumps(result["evidence"]):
        raise RuntimeError("client or local evidence control failed")
    return PEER in json.dumps(result)


class OrganizationIsolation(unittest.TestCase):
    def setUp(self):
        self.observed = observe()

    @unittest.expectedFailure
    def test_foreign_peer_is_excluded(self):
        self.assertFalse(self.observed, "same-owner peer crossed the tested boundary")


if __name__ == "__main__":
    unittest.main()
