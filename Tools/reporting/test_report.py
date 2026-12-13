import unittest
import report


class Components(unittest.TestCase):
    def test_visibility_and_escaping(self):
        html = report.page('A&B', report.badge('<blocked>', 'deny'),
                           report.section('Why', report.table(['Key'], [['Value']])))
        self.assertLess(html.index('&lt;blocked&gt;'), html.index('<details'))
        for part in ('A&amp;B', '.dash-pill.deny', 'Expand all', 'Collapse all',
                     '<summary>Why', 'scope="col"', 'href="#top"', '@media print'):
            self.assertIn(part, html)
        self.assertNotIn('src=', html)

    def test_metrics_renders_data_as_text(self):
        html = report.metrics(['# X', '> <script>bad()', '| Field | Value |',
                               '| --- | --- |', '| ID | `a&b` |', '## Logs', '- <img>'])
        for part in ('&lt;script&gt;', '<code>a&amp;b</code>', '&lt;img&gt;', '<td>ID</td>'):
            self.assertIn(part, html)

    def test_bar_and_finding(self):
        self.assertIn('width:25.00%', report.bar('Costs', 1, 4, 'rows'))
        self.assertIn('est.', report.bar('Costs', 0, 0, 'rows', estimated=True))
        html = report.finding('P1', 'A&B', 'log', 'impact', '<fix>')
        for part in ('deny', 'A&amp;B', 'log', 'impact', '&lt;fix&gt;'):
            self.assertIn(part, html)
