import unittest
from unittest.mock import patch
import live_check
import conversation

class LiveCheckTests(unittest.TestCase):
    def test_unrun(self):
        d=live_check.check("01")
        self.assertEqual(d["ai"]["status"],"not_run")
        self.assertEqual(d["physical_oled"]["status"],"not_run")
    def test_ai_mock_only(self):
        with patch.object(conversation,"complete",return_value="Hello!"):
            d=live_check.check("01",ai=True)
        self.assertEqual(d["ai"]["status"],"passed")
        self.assertEqual(d["ai"]["reply_chars"],6)
        self.assertEqual(d["voice"]["status"],"not_run")
        self.assertNotIn("Hello!",str(d))
    def test_failure(self):
        with patch.object(conversation,"complete",side_effect=conversation.ConversationError("private detail")):
            d=live_check.check("01",ai=True)
        self.assertEqual(d["ai"]["status"],"failed")
        self.assertNotIn("private detail",str(d))

if __name__=="__main__":unittest.main()
