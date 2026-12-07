from io import BytesIO
import json
from unittest import TestCase
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.request import Request

from scripts.check_hosted_access import NoRedirect, check


class HostedAccessTests(TestCase):
    def test_missing_key_makes_no_request(self):
        opener = Mock()
        ok, message = check("pinned-model", "", opener)
        self.assertFalse(ok)
        self.assertIn("no request made", message)
        opener.open.assert_not_called()

    def test_success_probes_pinned_model_once_with_bounded_input(self):
        opener = Mock()
        opener.open.return_value = BytesIO(b"unused")
        ok, _ = check("pinned-model", "example-key", opener)
        self.assertTrue(ok)
        opener.open.assert_called_once()
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(request.method, "POST")
        self.assertEqual(json.loads(request.data),
                         {"model": "pinned-model", "input": "Reply OK.", "max_output_tokens": 16,
                          "reasoning": {"effort": "none"}, "store": False})

    def test_quota_code_only_no_body_or_headers(self):
        opener = Mock()
        response = b'{"error":{"code":"insufficient_quota","message":"private value"}}'
        opener.open.side_effect = HTTPError("https://api.openai.com/v1/responses", 429,
                                           "private text", {"X-Foo": "private label"}, BytesIO(response))
        ok, message = check("pinned-model", "example-key", opener)
        self.assertFalse(ok)
        self.assertEqual(message, "Hosted model probe failed: HTTP 429; code=insufficient_quota.")
        opener.open.assert_called_once()

    def test_unexpected_code_and_body_are_not_exposed(self):
        for body in (b"unstructured private response", b'{"error":{"code":"private"}}',
                     b'{"error":{"code":[]}}'):
            opener = Mock()
            opener.open.side_effect = HTTPError("https://api.openai.com/v1/responses", 429,
                                               "private text", {}, BytesIO(body))
            self.assertEqual(check("pinned-model", "example-key", opener),
                             (False, "Hosted model probe failed: HTTP 429; code=unclassified."))

    def test_redirects_are_not_followed(self):
        request = Request("https://api.openai.com/v1/responses")
        self.assertIsNone(NoRedirect().redirect_request(request, None, 302, "", {},
                                                       "https://example.com/"))
