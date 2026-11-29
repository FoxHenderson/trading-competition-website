"""Regression checks for static publication, CSV correctness, and public links."""
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_site import build, load_results, load_teams


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


def make_fixture(root):
    for name in ('templates', 'static', 'resources/downloads'):
        shutil.copytree(ROOT / name, root / name)
    content = root / 'content'
    (content / 'results').mkdir(parents=True)
    (content / 'downloads').mkdir()
    write_json(content / 'site.json', {'title': 'Fixture competition', 'description': 'Testing public content.', 'faqs': []})
    (content / 'teams.csv').write_text('team_id,team_name\na,Alpha\nb,"Beta, partners"\nc,<script>alert(1)</script>\n', encoding='utf-8')
    (content / 'results/overall.csv').write_text('team_id,round_id,score\na,overall,0\nb,overall,0\nc,overall,-10\n', encoding='utf-8')
    (content / 'results/round-1.csv').write_text('team_id,score\na,30.0000000001\nb,25\n', encoding='utf-8')
    (content / 'results/round-2.csv').write_text('team_id,score\nc,99999999\n', encoding='utf-8')
    (content / 'downloads/prices.csv').write_text('timestamp,product\n100,TEST\n', encoding='utf-8')
    (content / 'downloads/secret.csv').write_text('CONFIDENTIAL DATA', encoding='utf-8')
    write_json(content / 'rounds/round-1.json', {
        'slug': 'round-1', 'title': 'Round 1', 'state': 'open', 'description': 'Public round brief.',
        'deadline': '2026-12-10T17:00:00+00:00',
        'datasets': [{'title': 'Market data', 'file': 'prices.csv'}],
        'faqs': [{'question': 'Which data?', 'answer': 'Use the released dataset.'}],
    })
    write_json(content / 'rounds/round-2.json', {
        'slug': 'round-2', 'title': 'Round 2', 'state': 'unreleased', 'description': 'SECRET BRIEF',
        'datasets': [{'title': 'Secret data', 'file': 'secret.csv'}],
        'faqs': [{'question': 'SECRET QUESTION', 'answer': 'SECRET ANSWER'}],
    })
    write_json(content / 'rounds/round-3.json', {
        'slug': 'round-3', 'title': 'Round 3', 'state': 'closed', 'description': 'Closed round brief.',
        'datasets': [{'title': 'Market data', 'file': 'prices.csv'}],
    })
    # Files outside the publish allowlist must never be copied.
    (root / '.local-secret').write_text('PRIVATE SECRET', encoding='utf-8')
    (root / 'data').mkdir()
    (root / 'data/competition.sqlite3').write_bytes(b'PRIVATE DATABASE')


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.urls, self.ids = [], set()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        for key in ('href', 'src'):
            if key in attrs:
                self.urls.append(attrs[key])


def assert_local_links(test, output, prefix):
    for page in output.rglob('*.html'):
        links = Links(page.read_text(encoding='utf-8'))
        for target in links.urls:
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc:
                continue
            if not parsed.path:
                destination = page
            else:
                test.assertTrue(parsed.path.startswith(prefix + '/'), f'{page}: {target}')
                destination = output / unquote(parsed.path[len(prefix) + 1:])
                if destination.is_dir():
                    destination /= 'index.html'
            test.assertTrue(destination.is_file(), f'{page}: broken link {target}')
            if parsed.fragment and destination.suffix == '.html':
                test.assertIn(unquote(parsed.fragment), Links(destination.read_text(encoding='utf-8')).ids, f'{page}: broken anchor {target}')


class CSVTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'overall.csv'
        self.teams = {'a': 'Alpha', 'b': 'Beta', 'c': 'Gamma'}

    def results(self, text):
        self.path.write_text(text, encoding='utf-8')
        return load_results(self.path, 'overall', self.teams)

    def test_decimal_order_ties_and_negative_scores(self):
        rows = self.results('team_id,score\na,-1\nc,100.0000000001\nb,100.0000000001\n')
        self.assertEqual([row['team_id'] for row in rows], ['b', 'c', 'a'])
        self.assertEqual([row['rank'] for row in rows], [1, 1, 3])
        self.assertEqual(rows[0]['score'], '100.0000000001')

    def test_bom_optional_round_and_empty_results(self):
        self.assertEqual(self.results('\ufeffteam_id,score\na,0\n')[0]['score'], '0')
        self.assertEqual(self.results('team_id,round_id,score\n'), [])

    def test_rejects_bad_scores(self):
        for score in ('', 'NaN', 'Infinity', '-Infinity', '1000000000000001', '1e99999', '0.00000000001', '1_000', 'text'):
            with self.subTest(score=score), self.assertRaises(ValueError):
                self.results(f'team_id,score\na,{score}\n')

    def test_rejects_unknown_duplicate_or_wrong_scope(self):
        for text in ('team_id,score\nx,2\n', 'team_id,score\na,2\na,3\n', 'team_id,round_id,score\na,round-1,2\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.results(text)

    def test_rejects_malformed_csv(self):
        for text in ('team_id,score,score\na,1,2\n', 'name,score\na,2\n', 'team_id,score\na\n', 'team_id,score\na,2,extra\n'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.results(text)

    def test_quoted_team_names_and_case_duplicates(self):
        self.path.write_text('team_id,team_name\na,"Alpha, Inc"\n', encoding='utf-8')
        self.assertEqual(load_teams(self.path), {'a': 'Alpha, Inc'})
        self.path.write_text('team_id,team_name\na,Alpha\nA,Beta\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            load_teams(self.path)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        make_fixture(self.root)

    def test_root_and_project_paths_publication_and_downloads(self):
        for prefix in ('', '/trading-comp-website'):
            with self.subTest(prefix=prefix):
                output = build(self.root, prefix)
                assert_local_links(self, output, prefix)
                html = '\n'.join(page.read_text(encoding='utf-8') for page in output.rglob('*.html'))
                for private in ('SECRET BRIEF', 'SECRET QUESTION', 'SECRET ANSWER', '99999999', 'PRIVATE DATABASE', 'PRIVATE SECRET'):
                    self.assertNotIn(private, html)
                self.assertNotIn('<script>alert(1)</script>', html)
                self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)
                for obsolete in ('/accounts/', '/organiser/', 'csrfmiddlewaretoken', '<form', 'Sign in', 'Register'):
                    self.assertNotIn(obsolete, html)
                self.assertFalse((output / 'results/round-2.csv').exists())
                self.assertFalse((output / 'leaderboards/round-2').exists())
                self.assertFalse((output / 'downloads/secret.csv').exists())
                self.assertFalse((output / 'data').exists())
                self.assertEqual((output / 'downloads/rounds/round-1/prices.csv').read_bytes(), (self.root / 'content/downloads/prices.csv').read_bytes())
                self.assertTrue((output / 'downloads/rounds/round-3/prices.csv').is_file())
                self.assertIn('Which data?', (output / 'rounds/round-1/index.html').read_text(encoding='utf-8'))
                self.assertIn('Joint', (output / 'teams/a/index.html').read_text(encoding='utf-8'))
                self.assertIn('Upcoming', (output / 'teams/c/index.html').read_text(encoding='utf-8'))

    def test_failed_build_preserves_last_success_and_rebuild_cleans_old_output(self):
        output = build(self.root)
        before = (output / 'index.html').read_bytes()
        path = self.root / 'content/rounds/round-1.json'
        round_data = json.loads(path.read_text(encoding='utf-8'))
        round_data['datasets'][0]['file'] = '../.local-secret'
        write_json(path, round_data)
        with self.assertRaises(ValueError):
            build(self.root)
        self.assertEqual((output / 'index.html').read_bytes(), before)
        round_data['state'] = 'unreleased'
        write_json(path, round_data)
        build(self.root)
        self.assertFalse((output / 'downloads/rounds/round-1').exists())
        self.assertFalse((output / 'leaderboards/round-1').exists())

    def test_missing_dataset_fails_build(self):
        (self.root / 'content/downloads/prices.csv').unlink()
        with self.assertRaisesRegex(ValueError, 'Dataset is missing'):
            build(self.root)

    def test_dataset_filenames_are_url_encoded(self):
        filename = 'prices #1.csv'
        (self.root / 'content/downloads' / filename).write_text('market data', encoding='utf-8')
        path = self.root / 'content/rounds/round-1.json'
        item = json.loads(path.read_text(encoding='utf-8'))
        item['datasets'][0]['file'] = filename
        write_json(path, item)
        output = build(self.root, '/project')
        assert_local_links(self, output, '/project')
        self.assertIn('prices%20%231.csv', (output / 'rounds/round-1/index.html').read_text(encoding='utf-8'))

    def test_schedule_requires_timezones_and_an_end_after_opening(self):
        path = self.root / 'content/rounds/round-1.json'
        item = json.loads(path.read_text(encoding='utf-8'))
        for opens_at in ('2026-12-02T18:00:00', '2026-12-11T18:00:00+00:00'):
            item['opens_at'] = opens_at
            write_json(path, item)
            with self.subTest(opens_at=opens_at), self.assertRaises(ValueError):
                build(self.root)


if __name__ == '__main__':
    unittest.main()
