import unittest

from measurement_view import render


class StaticViewTest(unittest.TestCase):
    def test_layout(self):
        result = render("<p>Move <move 1></p>", [{"ms": -12}])
        self.assertIn("-12 ms", result)
        self.assertIn("default-src 'none'", result)
        self.assertIn("&amp;lt;", render("&lt;", []))

    def test_fallback(self):
        for layout in [
            "<script>",
            '<p onclick="alert()">ok</p>',
            "<img src=x>",
            "<move 0>",
            "<move 2>",
            "<ol><p></ol>",
            "<section>" * 10,
            "a" * 4097,
        ]:
            self.assertFalse(render(layout, [{"ms": 2}]))
