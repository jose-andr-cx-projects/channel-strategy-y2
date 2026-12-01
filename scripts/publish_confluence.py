import base64
from datetime import datetime
import html
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

import markdown

SITE = os.environ['ATLASSIAN_SITE'].rstrip('/')
EMAIL = os.environ['ATLASSIAN_EMAIL']
TOKEN = os.environ['ATLASSIAN_API_TOKEN']
SPACE_KEY = os.environ['CONFLUENCE_SPACE_KEY'].strip()
MODE = os.environ['PUBLISH_MODE']

if urlparse(SITE).scheme != 'https':
    raise RuntimeError('ATLASSIAN_SITE must begin with https://')
if not SPACE_KEY:
    raise RuntimeError('Confluence space key required')
if MODE not in ('validate', 'publish', 'plan-create', 'create'):
    raise RuntimeError('Invalid PUBLISH_MODE')


def api(method, path, payload=None):
    if not path.startswith('/wiki/'):
        raise RuntimeError('Only Confluence API paths are allowed')
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    secret = base64.b64encode(f'{EMAIL}:{TOKEN}'.encode()).decode()
    req = Request(
        SITE + path,
        data=data,
        method=method,
        headers={
            'Authorization': 'Basic ' + secret,
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
    )
    try:
        with urlopen(req, timeout=40) as response:
            body = response.read()
            return json.loads(body) if body else {}
    except HTTPError as exc:
        raise RuntimeError(
            f'Confluence {method} failed (HTTP {exc.code}) at {path.split("?")[0]}'
        ) from None


def all_results(path):
    results = []
    while path:
        response = api('GET', path)
        results.extend(response.get('results', []))
        next_path = response.get('_links', {}).get('next')
        if next_path and next_path.startswith('https://'):
            parsed = urlparse(next_path)
            if parsed.netloc != urlparse(SITE).netloc:
                raise RuntimeError('Unexpected pagination domain')
            next_path = parsed.path + ('?' + parsed.query if parsed.query else '')
        path = next_path
    return results


# Exact-key lookup avoids accepting a misleading first listing result.
direct = api('GET', '/wiki/rest/api/space/' + quote(SPACE_KEY, safe=''))
print('Direct space key:', direct.get('key'))
print('Direct space ID:', direct.get('id'))
# Verify the configured organisational space before any page operation.
EXPECTED_SPACE_ID = os.environ['CONFLUENCE_SPACE_ID']
if not direct.get('id'):
    raise RuntimeError('Confluence space ID is missing')
space_id = str(direct['id'])
if space_id != EXPECTED_SPACE_ID:
    raise RuntimeError('Unexpected Confluence space ID; stopping')

# All target identities must be explicitly verified in the organisational workspace.
targets = {}
sources = {
    'project_management': ['project-overview.md'],
    'discovery': ['executive/discovery-and-insights.md'],
    'experience': ['executive/experience-concepts-and-validation.md'],
    'playbacks': ['executive/stakeholder-playbacks.md'],
}


def find_unique(key):
    target = targets[key]
    page = api('GET', '/wiki/api/v2/pages/' + quote(str(target['id']), safe=''))
    if (str(page.get('id')) != str(target['id'])
            or str(page.get('spaceId')) != space_id
            or page.get('status') != 'current'
            or page.get('title') != target['title']
            or str(page.get('parentId')) != str(target['parent_id'])):
        raise RuntimeError(f'Target identity mismatch: {key}')
    return page


def render(filenames):
    sections = []
    dates = []
    for filename in filenames:
        path = Path(filename)
        if not path.is_file():
            raise RuntimeError(f'Missing source document {path}')
        source = path.read_text(encoding='utf-8')
        # Use the latest source-document update for the Confluence page date.
        # Search only the document header, not dates in historical evidence.
        header = source.split('\n## ', 1)[0]
        matches = re.findall(r'(?m)^Last updated:[ \t]*(.+?)[ \t]*$', header)
        if len(matches) != 1:
            raise RuntimeError(f'Expected one Last updated field in {path}')
        try:
            dates.append(datetime.strptime(matches[0].strip(), '%d %B %Y').date())
        except ValueError as exc:
            raise RuntimeError(f'Invalid Last updated date in {path}: {matches[0]}') from exc
        # Official-only publishing boundary: reject collaboration-only references.
        # Run in BOTH validation and publication, before any Confluence writes.
        prohibited = re.search(
            r'(?i)github|collaboration mirror|collaboration workspace|'
            r'github[ ]*[→-][ ]*bitbucket',
            source,
        )
        if prohibited:
            raise RuntimeError(
                f'Official publishing content check failed in {path}: '
                f'found {prohibited.group(0)!r}. '
                'Remove unofficial workflow references before publishing.'
            )
        # Avoid broken repository-relative Markdown links in Confluence.
        source = re.sub(r'\[([^\]]+)\]\((?:\.\./)?docs/[^)]+\.md\)', r'\1', source)
        source = re.sub(r'\[([^\]]+)\]\([a-zA-Z0-9_./-]+\.md\)', r'\1', source)
        sections.append(markdown.markdown(source, extensions=['tables'], output_format='xhtml'))
    newest = max(dates)
    date_display = f'{newest.day} {newest.strftime("%B %Y")}'
    # A single authoritative page-level date; section dates remain intact.
    return (
        f'<p><strong>Page last updated: {html.escape(date_display)}</strong></p>'
        + '\n<hr/>\n'.join(sections)
    )


# Content coverage regression gate: a successful transfer must also include
# the active project-management narrative. Keep this check in both modes.
required_project_management_sections = (
    'Current sprint objectives',
    'Value-drop roadmap',
    'Decisions and dependencies',
)
project_management_source = Path('project-overview.md').read_text(encoding='utf-8')
for heading in required_project_management_sections:
    if not re.search(r'(?m)^#{2,3} ' + re.escape(heading) + r'(?:[ \t]|$)', project_management_source):
        raise RuntimeError(f'Project Management content coverage failed: missing {heading}')
print('Project Management content coverage passed: sprint, roadmap, dependencies.')

# Bootstrap only the new executive structure. Existing unrelated pages are never adopted.
titles = {
    'project_management': 'Channel Strategy Y2 - Project Management',
    'discovery': 'Channel Strategy Y2 - Discovery and Insights',
    'experience': 'Channel Strategy Y2 - Experience Concepts and Validation',
    'playbacks': 'Channel Strategy Y2 - Stakeholder Playbacks',
}
marker = 'Generated from Channel Strategy Y2 Markdown'
commit = html.escape(os.environ.get('BITBUCKET_COMMIT', 'unknown'))
footer = (
    '<hr/><p>' + marker + '; Bitbucket commit: ' + commit +
    '. Review status remains as marked in source documents.</p>'
)
bodies = {key: render(names) for key, names in sources.items()}
space = api('GET', '/wiki/api/v2/spaces/' + quote(space_id, safe=''))
home = str(space.get('homepageId') or '')
if not home or str(space.get('id')) != space_id:
    raise RuntimeError('Space homepage not verified')
homepage = api('GET', '/wiki/api/v2/pages/' + quote(home, safe=''))
if str(homepage.get('spaceId')) != space_id or homepage.get('status') != 'current':
    raise RuntimeError('Space homepage identity mismatch')

def locate(key):
    title = titles[key]
    matches = [item for item in all_results('/wiki/api/v2/pages?' + urlencode({
        'space-id': space_id, 'title': title, 'status': 'current', 'limit': 100,
    })) if item.get('title') == title]
    if len(matches) > 1:
        raise RuntimeError('Ambiguous current page: ' + title)
    if not matches:
        return None
    page = api('GET', '/wiki/api/v2/pages/' + str(matches[0]['id']) + '?body-format=storage')
    if (str(page.get('spaceId')) != space_id or page.get('status') != 'current'
            or page.get('title') != title
            or marker not in page.get('body', {}).get('storage', {}).get('value', '')):
        raise RuntimeError('Existing page is not an identified managed page: ' + title)
    return page

existing = {key: locate(key) for key in sources}
root = existing['project_management']
for key, page in existing.items():
    if page:
        parent = home if key == 'project_management' else str(root['id']) if root else None
        if parent is None or str(page.get('parentId')) != parent:
            raise RuntimeError('Unexpected parent for ' + titles[key])

if MODE in ('plan-create', 'create'):
    for key, page in existing.items():
        print(('KEEP: ' if page else 'CREATE: ') + titles[key])
    if MODE == 'plan-create':
        print('Read-only creation plan passed; no writes performed.')
        raise SystemExit(0)
    for key in sources:
        page = existing[key]
        parent = home if key == 'project_management' else str(existing['project_management']['id'])
        if not page:
            # Recheck for collisions immediately before creating.
            if locate(key):
                raise RuntimeError('Page appeared during setup; rerun the plan')
            page = api('POST', '/wiki/api/v2/pages', {
                'spaceId': space_id, 'status': 'current', 'title': titles[key],
                'parentId': parent,
                'body': {'representation': 'storage', 'value': bodies[key] + footer},
            })
            verified = locate(key)
            if not verified or str(verified['id']) != str(page['id']) or str(verified.get('parentId')) != parent:
                raise RuntimeError('Created page verification failed: ' + titles[key])
            existing[key] = verified
            print('CREATED: ' + titles[key] + ' ID ' + str(verified['id']))
    print('Setup complete. Existing managed pages were not overwritten.')
else:
    if not all(existing.values()):
        raise RuntimeError('Managed pages missing; run creation plan and setup first')

targets = {key: {'id': str(page['id']), 'title': titles[key],
                 'parent_id': str(page['parentId'])} for key, page in existing.items()}
if len({target['id'] for target in targets.values()}) != 4:
    raise RuntimeError('Duplicate target IDs')
print('Verified target mapping: ' + json.dumps(targets))
if MODE == 'create':
    raise SystemExit(0)

# Resolve all targets and source documents before any writes.
resolved = [(targets[key]['title'], find_unique(key), render(names)) for key, names in sources.items()]
for title, page, body in resolved:
    print(f'OK: {title} (page ID {page["id"]}; HTML {len(body)} chars)')

if MODE == 'validate':
    print('READ-ONLY VALIDATION PASSED ; no pages created or updated.')
else:
    # Validation succeeded; publishing still requires explicit approval.
    if os.environ.get('CONFLUENCE_TARGETS_APPROVED') != 'true':
        raise RuntimeError('Publishing blocked: explicit approval required')
    # Publishing replaces the full body of each existing Confluence page.
    for title, page, body in resolved:
        current = api('GET', f'/wiki/api/v2/pages/{page["id"]}?body-format=storage')
        if (str(current.get('spaceId')) != space_id or current.get('title') != page.get('title')
                or current.get('parentId') != page.get('parentId')
                or current.get('status') != 'current'
                or current['version']['number'] != page['version']['number']):
            raise RuntimeError(f'Page identity changed for {title}; stopping')
        version = current['version']['number']
        commit = html.escape(os.environ.get('BITBUCKET_COMMIT', 'unknown'))
        footer = (
            '<hr/><p>Generated from Channel Strategy Y2 Markdown; '
            f'Bitbucket commit: {commit}. '
            'Review status remains as marked in source documents.</p>'
        )
        payload = {
            'id': str(page['id']),
            'spaceId': space_id,
            'status': 'current',
            'title': title,
            'body': {'representation': 'storage', 'value': body + footer},
            'version': {
                'number': version + 1,
                'message': 'Sync from controlled project Markdown',
            },
        }
        api('PUT', f'/wiki/api/v2/pages/{page["id"]}', payload)
        print(f'UPDATED: {title} (page ID {page["id"]})')
    print('Four existing pages updated; no Jira operations performed.')
