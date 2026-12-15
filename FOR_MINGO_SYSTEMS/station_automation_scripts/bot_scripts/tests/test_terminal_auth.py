"""Isolated station terminal authorization tests; never import the live bot."""
import ast
import hmac
import os
import stat
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "minitrasgo_bot.py"
NAMES = {"terminal_user_allowed", "load_terminal_password", "terminal_session_allowed",
         "handle_terminal", "request_bot_restart", "restart_bot_callback"}


class TestTerminalAuth(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(SOURCE.read_text())
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in NAMES]
        for node in nodes:
            node.decorator_list = []
        self.bot = Mock()
        self.env = {"MINITRASGO_TERMINAL_PASSWORD": "fixture-only-secret"}
        self.ns = dict(os=SimpleNamespace(environ=self.env, execv=Mock()), stat=stat, hmac=hmac,
                       passwords={}, TERMINAL_ALLOWED_USER_IDS={6445882713},
                       TERMINAL_ACTIVE_CHATS=set(), TERMINAL_CHAT_CWDS={},
                       TERMINAL_BASE_DIRECTORY=Path.home(), bot=self.bot,
                       restart_bot_keyboard=lambda: None,
                       sys=SimpleNamespace(executable="/usr/bin/python3", argv=["bot.py","1"]),
                       SCRIPT_PATH=SOURCE)
        exec(compile(ast.Module(body=nodes,type_ignores=[]),str(SOURCE),"exec"),self.ns)

    def message(self, user=6445882713, chat=None, kind="private", text="/terminal fixture-only-secret"):
        return SimpleNamespace(chat=SimpleNamespace(id=user if chat is None else chat,type=kind),
                               from_user=SimpleNamespace(id=user),text=text,message_id=1)

    def test_common_password_authorized_private_user(self):
        self.ns["handle_terminal"](self.message(text="/terminal incorrect"))
        self.assertFalse(self.ns["TERMINAL_ACTIVE_CHATS"])
        self.ns["handle_terminal"](self.message())
        self.assertTrue(self.ns["terminal_session_allowed"](self.message()))

    def test_denies_other_user_and_groups_even_with_password(self):
        for message in (self.message(user=123), self.message(kind="group"),
                        self.message(user=123,chat=6445882713)):
            self.ns["handle_terminal"](message)
        self.assertFalse(self.ns["TERMINAL_ACTIVE_CHATS"])

    def test_restart_requires_session_and_clicking_user(self):
        restart=self.ns["restart_bot_callback"]
        msg=self.message()
        call=SimpleNamespace(id="1",message=msg,from_user=msg.from_user)
        restart(call)
        self.ns["os"].execv.assert_not_called()
        self.ns["handle_terminal"](msg)
        restart(SimpleNamespace(id="2",message=msg,from_user=SimpleNamespace(id=123)))
        self.ns["os"].execv.assert_not_called()
        restart(call)
        self.ns["os"].execv.assert_called_once_with("/usr/bin/python3",["/usr/bin/python3",str(SOURCE),"1"])


if __name__ == "__main__":
    unittest.main()
