"""Build public competition pages. No database, server, or browser runtime needed."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup, escape

from simulator import BOILERPLATE_FILENAME, guide_context

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*\Z')
TEAM_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,99}\Z')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def read_csv(path, required):
    if path.stat().st_size > 1024 * 1024:
        raise ValueError(f'{path}: CSV must be at most 1 MB')
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source, strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not required.issubset(fields):
            raise ValueError(f'{path}: expected unique columns including {", ".join(sorted(required))}')
        rows = []
        for line, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f'{path}:{line}: column count does not match the header')
            rows.append({key: value.strip() for key, value in row.items()})
            if len(rows) > 1000:
                raise ValueError(f'{path}: maximum 1,000 rows')
        return rows


def load_teams(path):
    teams = {}
    names = set()
    for row in read_csv(path, {'team_id', 'team_name'}):
        team_id, name = row['team_id'], row['team_name']
        if not TEAM_ID.fullmatch(team_id) or not name:
            raise ValueError(f'{path}: each team needs a URL-safe ID and a name')
        if team_id.casefold() in {key.casefold() for key in teams} or name.casefold() in names:
            raise ValueError(f'{path}: duplicate team ID or name: {team_id}')
        teams[team_id] = name
        names.add(name.casefold())
    return teams


def load_results(path, scope, teams):
    if not path.exists():
        return []
    rows, seen = [], set()
    for line, row in enumerate(read_csv(path, {'team_id', 'score'}), start=2):
        team_id = row['team_id']
        if team_id not in teams or team_id in seen:
            raise ValueError(f'{path}:{line}: unknown or duplicate team_id {team_id!r}')
        if row.get('round_id', scope) != scope:
            raise ValueError(f'{path}:{line}: round_id must be {scope!r}')
        raw_score = row['score']
        if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', raw_score):
            raise ValueError(f'{path}:{line}: score must be a finite number')
        try:
            score = Decimal(raw_score)
            if not score.is_finite() or abs(score) > Decimal('1e15') or score.as_tuple().exponent < -10:
                raise ValueError
        except (InvalidOperation, ValueError):
            raise ValueError(f'{path}:{line}: score must be finite, at most 10 decimal places, and within +/- 10^15') from None
        seen.add(team_id)
        rows.append({'team_id': team_id, 'team_name': teams[team_id], 'value': score})
    rows.sort(key=lambda row: (-row['value'], row['team_name'].casefold()))
    previous, rank = None, 0
    for position, row in enumerate(rows, start=1):
        if row['value'] != previous:
            rank = position
        previous = row['value']
        row['rank'] = rank
        row['score'] = format(row['value'], 'f') if row['value'] else '0'
    return rows


def linebreaks(value):
    paragraphs = str(value).replace('\r\n', '\n').split('\n\n')
    return Markup('').join(Markup('<p>') + escape(p).replace('\n', Markup('<br>')) + Markup('</p>') for p in paragraphs if p)


def usd(value):
    amount = format(value, ',.2f')
    return f'-${amount[1:]}' if amount.startswith('-') else f'${amount}'


def template_environment(root=ROOT):
    env = Environment(loader=FileSystemLoader(root / 'templates'), autoescape=select_autoescape(['html']), undefined=StrictUndefined)
    env.filters['linebreaks'] = linebreaks
    env.filters['usd'] = usd
    return env


def validate_faqs(items, label):
    if not isinstance(items, list) or any(not isinstance(item, dict) or not isinstance(item.get('question'), str) or not isinstance(item.get('answer'), str) for item in items):
        raise ValueError(f'{label}: FAQs need question and answer strings')


def schedule_time(value, field, path):
    if not value:
        return None, ''
    moment = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if moment.tzinfo is None:
        raise ValueError(f'{path}: {field} needs a timezone offset, for example +00:00')
    clock = str(moment.hour % 12 or 12)
    if moment.minute:
        clock += f':{moment.minute:02d}'
    clock += 'am' if moment.hour < 12 else 'pm'
    zone = 'GMT' if moment.utcoffset().total_seconds() == 0 else moment.tzname()
    return moment, f'{moment:%a} {moment.day} {moment:%b %Y}, {clock} {zone}'


def load_rounds(content):
    rounds, seen = [], set()
    for path in sorted((content / 'rounds').glob('*.json')):
        item = read_json(path)
        slug = item.get('slug', '')
        if not SLUG.fullmatch(slug) or slug in seen or slug == 'overall':
            raise ValueError(f'{path}: invalid or duplicate round slug')
        if item.get('state') not in ('unreleased', 'open', 'closed') or not item.get('title'):
            raise ValueError(f'{path}: provide a title and state (unreleased, open, closed)')
        seen.add(slug)
        item.setdefault('description', '')
        item.setdefault('subtitle', '')
        item.setdefault('hide_subtitle', False)
        item.setdefault('opens_at', '')
        item.setdefault('deadline', '')
        item.setdefault('datasets', [])
        item.setdefault('faqs', [])
        validate_faqs(item['faqs'], path)
        item['order'] = item.get('order', len(rounds) + 1)
        item['state_label'] = {'unreleased': 'Upcoming', 'open': 'Open', 'closed': 'Closed'}[item['state']]
        opens, item['opens_at_label'] = schedule_time(item['opens_at'], 'opens_at', path)
        ends, item['deadline_label'] = schedule_time(item['deadline'], 'deadline', path)
        if opens and ends and ends <= opens:
            raise ValueError(f'{path}: deadline must be after opens_at')
        rounds.append(item)
    rounds.sort(key=lambda item: (item['order'], item['slug']))
    for number, item in enumerate(rounds, start=1):
        item['number'] = number
    return rounds


def dataset_source(content, dataset):
    relative = dataset.get('file', '')
    if not relative or '\\' in relative or any(part in ('', '.', '..') for part in relative.split('/')):
        raise ValueError(f'Invalid dataset file: {relative!r}')
    downloads = (content / 'downloads').resolve()
    source = (downloads / relative).resolve()
    if not source.is_relative_to(downloads) or not source.is_file():
        raise ValueError(f'Dataset is missing or outside content/downloads: {relative}')
    if not dataset.get('title'):
        raise ValueError(f'Dataset needs a title: {relative}')
    return source


def build(root=ROOT, base_path=''):
    root = Path(root).resolve()
    content = root / 'content'
    output = root / 'dist'
    # Only the generated directory in this checkout can be replaced.
    if output.is_symlink() or output.resolve().parent != root:
        raise ValueError('dist must be a regular directory inside the project')
    base_path = '/' + base_path.strip('/') if base_path.strip('/') else ''
    if base_path and not re.fullmatch(r'(?:/[A-Za-z0-9_.-]+)+', base_path):
        raise ValueError('base path must be a URL path, for example /trading-comp-website')
    if any(part in ('.', '..') for part in base_path.split('/')):
        raise ValueError('base path cannot contain . or .. segments')

    def url(path=''):
        return base_path + '/' + quote(path.lstrip('/'), safe='/')

    site = read_json(content / 'site.json')
    if not site.get('title'):
        raise ValueError('content/site.json needs a title')
    site.setdefault('description', '')
    site.setdefault('documentation', '')
    site.setdefault('faqs', [])
    validate_faqs(site['faqs'], 'content/site.json')
    teams = load_teams(content / 'teams.csv')
    rounds = load_rounds(content)
    released = [item for item in rounds if item['state'] != 'unreleased']
    scopes = ['overall'] + [item['slug'] for item in rounds]
    for path in (content / 'results').glob('*.csv'):
        if path.stem not in scopes:
            raise ValueError(f'{path}: no matching round')
    boards = {scope: load_results(content / 'results' / f'{scope}.csv', scope, teams) for scope in scopes}
    current = next((item for item in rounds if item['state'] == 'open'), None)
    common = dict(site_settings=site, rounds=rounds, leaderboard_rounds=released,
                  team_count=len(teams), round_count=len(rounds), current_round=current,
                  url=url, boilerplate_url=url(f'downloads/{BOILERPLATE_FILENAME}'), **guide_context())
    env = template_environment(root)

    # Build separately so a bad CSV/template/download leaves the last good preview intact.
    with tempfile.TemporaryDirectory(prefix='.build-', dir=root) as directory:
        staging = Path(directory)

        def render(template, target, **context):
            destination = staging / target
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(env.get_template(template).render(**common, **context) + '\n', encoding='utf-8')

        shutil.copytree(root / 'static', staging / 'static')
        (staging / 'downloads').mkdir()
        shutil.copyfile(root / 'resources' / 'downloads' / BOILERPLATE_FILENAME,
                        staging / 'downloads' / BOILERPLATE_FILENAME)

        for item in rounds:
            if item['state'] != 'unreleased':
                for dataset in item['datasets']:
                    source = dataset_source(content, dataset)
                    target = f'downloads/rounds/{item["slug"]}/{dataset["file"]}'
                    destination = staging / target
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, destination)
                    dataset['url'] = url(target)
                    dataset['filename'] = source.name
            render('competition/round_detail.html', f'rounds/{item["slug"]}/index.html', round=item, rows=boards[item['slug']])
        render('competition/rounds.html', 'rounds/index.html')
        render('competition/documentation.html', 'documentation/index.html', faqs=site['faqs'])
        render('404.html', '404.html')

        for scope in ['overall'] + [item['slug'] for item in released]:
            title = next((item['title'] for item in released if item['slug'] == scope), 'Overall')
            target = 'index.html' if scope == 'overall' else f'leaderboards/{scope}/index.html'
            render('competition/home.html', target, rows=boards[scope], selected_round=scope, leaderboard_title=title)
            # Export only the public columns, never arbitrary extra columns from an input CSV.
            results_file = staging / 'results' / f'{scope}.csv'
            results_file.parent.mkdir(exist_ok=True)
            with results_file.open('w', encoding='utf-8', newline='') as source:
                writer = csv.writer(source)
                writer.writerow(['team_id', 'round_id', 'score'])
                writer.writerows((row['team_id'], scope, row['score']) for row in boards[scope])

        def standing(scope, team_id):
            rows = boards[scope]
            row = next((row for row in rows if row['team_id'] == team_id), None)
            return {'row': row, 'tied': bool(row and sum(other['rank'] == row['rank'] for other in rows) > 1),
                    'ranked_teams': len(rows), 'status': 'Results published' if row else ('Not listed' if rows else 'Awaiting results')}

        for team_id, name in teams.items():
            results = [{'round': item, 'standing': standing(item['slug'], team_id) if item['state'] != 'unreleased' else
                        {'row': None, 'tied': False, 'ranked_teams': 0, 'status': 'Upcoming'}} for item in rounds]
            render('competition/team_performance.html', f'teams/{team_id}/index.html',
                   team_name=name, overall=standing('overall', team_id), round_results=results,
                   scored_round_count=sum(bool(item['standing']['row']) for item in results))
        (staging / '.nojekyll').touch()
        if output.exists():
            shutil.rmtree(output)
        shutil.copytree(staging, output)
    print(f'Built {len(list(output.rglob("*.html")))} static pages in {output}')
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-path', default=os.environ.get('PAGES_BASE_PATH', ''), help='GitHub project path, e.g. /trading-comp-website')
    args = parser.parse_args()
    try:
        build(base_path=args.base_path)
    except (ValueError, OSError, csv.Error) as error:
        parser.exit(1, f'Build failed: {error}\n')
