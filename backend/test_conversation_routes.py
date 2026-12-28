"""Regression checks for conversation-route integration contracts.

These checks intentionally use the Python AST so they stay offline and do not
need database credentials, model downloads, or live Groq requests.
"""

import ast
from pathlib import Path
import unittest


MAIN_FILE = Path(__file__).with_name("main.py")


class ConversationRouteContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = MAIN_FILE.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source, filename=str(MAIN_FILE))

    def test_detect_city_is_imported_from_agent_llm(self):
        imports = [
            node
            for node in ast.walk(self.tree)
            if isinstance(node, ast.ImportFrom)
            and node.module == "agent.llm"
        ]
        imported_names = {
            alias.name
            for node in imports
            for alias in node.names
        }
        self.assertIn("detect_city", imported_names)

    def test_ask_route_calls_imported_detect_city(self):
        ask_route = next(
            node
            for node in self.tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "ask_food"
        )
        calls_detect_city = any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "detect_city"
            for node in ast.walk(ask_route)
        )
        self.assertTrue(calls_detect_city)


    def test_conversation_list_route_is_authenticated_and_user_scoped(self):
        route = next(
            node
            for node in self.tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "list_conversations"
        )
        source = ast.get_source_segment(self.source, route)
        self.assertIn("get_authenticated_user_id", source)
        self.assertIn("WHERE user_id = :user_id", source)
        self.assertIn("expires_at > NOW()", source)
        self.assertIn("LIMIT 50", source)

    def test_delete_all_conversations_route_is_authenticated_and_user_scoped(self):
        route = next(
            node
            for node in self.tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "delete_all_conversations"
        )
        source = ast.get_source_segment(self.source, route)
        self.assertIn('get_authenticated_user_id', source)
        self.assertIn('DELETE FROM mcp_conversations WHERE user_id = :user_id', source)

    def test_saved_conversation_route_unpacks_three_values(self):
        route = next(
            node
            for node in self.tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "get_conversation"
        )
        matching_assignments = [
            node
            for node in ast.walk(route)
            if isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id == "load_conversation"
        ]
        self.assertEqual(len(matching_assignments), 1)
        target = matching_assignments[0].targets[0]
        self.assertIsInstance(target, ast.Tuple)
        self.assertEqual(len(target.elts), 3)


if __name__ == "__main__":
    unittest.main()
