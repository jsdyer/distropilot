#!/usr/bin/env python3
"""Publish one complete source check; failures never replace the last good snapshot."""
import csv
from datetime import datetime, timezone, date
from hashlib import sha256
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
AGENT = 'DistroPilot/1.0 (+https://github.com/jsdyer/distropilot/issues)'
SLUG = re.compile(r'[a-z0-9][a-z0-9+_.-]{0,99}')
FIELDS = ('repo', 'subrepo', 'srcname', 'visiblename', 'version', 'origversion', 'summary')
SOURCES = {'ubuntu':'https://debian.pages.debian.net/distro-info-data/ubuntu.csv',
           'debian':'https://debian.pages.debian.net/distro-info-data/debian.csv',
           'alma':'https://wiki.almalinux.org/release-notes/',
           'rocky':'https://docs.rockylinux.org/releases/',
           'alpine':'https://www.alpinelinux.org/releases/'}


def fetch(url):
    with urlopen(Request(url, headers={'User-Agent':AGENT}), timeout=45) as response:
        raw = response.read(8_000_001)
        if response.status != 200 or not raw or len(raw)>8_000_000: raise ValueError('Invalid source response')
        return raw


def normalized_packages(rows, repositories=None):
    if not isinstance(rows,list) or len(rows)>100_000: raise ValueError('Expected bounded package list')
    result, seen = [], set()
    for row in rows:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k] for k in ('repo','version')):
            raise ValueError('Malformed package record')
        if repositories is not None and row['repo'] not in repositories: continue
        item={k:row[k] for k in FIELDS if isinstance(row.get(k),str)}
        key=json.dumps(item,sort_keys=True)
        if key not in seen: result.append(item);seen.add(key)
    return result


def lifecycle(rows, family):
    output={}
    for row in csv.DictReader(io.StringIO(rows.decode('utf-8-sig'))):
        if not row.get('series'): raise ValueError('Invalid lifecycle CSV')
        record={}
        for key in ('release','eol','eol-server','eol-esm','eol-lts','eol-elts','eol-legacy'):
            if row.get(key):
                date.fromisoformat(row[key]);record[key]=row[key]
        output[row['series']]=record
    if len(output)<5: raise ValueError('Incomplete lifecycle CSV')
    return output


def alma_lifecycle(raw, major):
    text=re.sub('<[^>]+>',' ',raw.decode());text=' '.join(text.split())
    match=re.search(rf'Version {major} will have active support until (\d{{1,2}} \w+ \d{{4}}), and security support until (\d{{1,2}} \w+ \d{{4}})',text)
    if not match: raise ValueError(f'AlmaLinux {major} support statement missing')
    return {'eol':datetime.strptime(match[1],'%d %B %Y').date().isoformat(),
            'eol-security':datetime.strptime(match[2],'%d %B %Y').date().isoformat()}


class TableRows(HTMLParser):
    def __init__(self):
        super().__init__();self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self, tag, attrs):
        if tag=='tr':self.row=[]
        elif tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self, text):
        if self.cell is not None:self.cell.append(text)
    def handle_endtag(self, tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()));self.cell=None
        elif tag=='tr' and self.row is not None:
            self.rows.append(self.row);self.row=None


def table_lifecycle(raw, family, series):
    parser=TableRows();parser.feed(raw.decode('utf-8'))
    for row in parser.rows:
        if family=='rocky' and len(row)>=6 and row[0]==f'Rocky Linux {series}':
            value={'release':row[2],'eol':row[3],'eol-security':row[4]}
        elif family=='alpine' and len(row)>=6 and row[0]==f'v{series}':
            matches=re.findall(r'\d{4}-\d{2}-\d{2}',row[4])
            if len(matches)!=1:raise ValueError('Alpine support date missing')
            value={'release':row[1],'eol':matches[0]}
        else:continue
        for item in value.values():date.fromisoformat(item)
        return value
    raise ValueError(f'{family} {series} lifecycle row missing')


def relay_project(base, name, fetcher, clock, sleep):
    """Use the same bounded Repology feed as live lookups, retaining its original date."""
    url = base.rstrip('/') + '/project?name=' + quote(name, safe='')
    try:
        raw = fetcher(url)
    except HTTPError as exc:
        # The shared gateway can briefly be serving another visitor. Respect longer limits.
        if exc.code != 429 or not exc.headers or exc.headers.get('Retry-After') not in ('1', '2'):
            raise
        sleep(2)
        raw = fetcher(url)
    result = json.loads(raw)
    stamp = result.get('fetched_at') if isinstance(result, dict) else None
    if not isinstance(stamp, str) or not stamp.endswith('Z'):
        raise ValueError(f'Missing UTC Repology retrieval time for {name}')
    age = (clock() - datetime.fromisoformat(stamp)).total_seconds()
    if not 0 <= age <= 6 * 3600:
        raise ValueError(f'Out-of-window Repology response for {name}: {stamp}')
    return result['data'], stamp


def collect(config, fetcher=fetch, sleep=time.sleep, now=None, clock=lambda: datetime.now(timezone.utc)):
    projects=config['projects'];repos=config['repositories']
    if not projects or len(projects)>100 or len(set(projects))!=len(projects) or not all(SLUG.fullmatch(x) for x in projects): raise ValueError('Invalid configured projects')
    repo_ids={r['id'] for r in repos}
    if len(repo_ids)!=len(repos): raise ValueError('Duplicate repositories')
    now=now or datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
    families={r['family'] for r in repos}
    sources={k:fetcher(u) for k,u in SOURCES.items() if k in families}
    life={k:lifecycle(sources[k],k) for k in ('ubuntu','debian') if k in sources}
    final_repos=[]
    for repo in repos:
        row=dict(repo)
        if repo['family'] in life and repo.get('series'):
            row['lifecycle']=life[repo['family']].get(repo['series'],{})
            if not row['lifecycle']:raise ValueError('Lifecycle series missing: '+repo['id'])
        elif repo['family']=='alma': row['lifecycle']=alma_lifecycle(sources['alma'],repo['major'])
        elif repo['family'] in ('rocky','alpine'):row['lifecycle']=table_lifecycle(sources[repo['family']],repo['family'],repo.get('major',repo.get('series')))
        else:
            row['lifecycle']=repo.get('reviewed_lifecycle',{})
            for item in row['lifecycle'].values():date.fromisoformat(item)
        row['lifecycle_basis']='fetched' if repo['family'] in sources and repo.get('release_model')!='development' else 'reviewed'
        final_repos.append(row)
    results={};coverage=set()
    relay = False
    for index, name in enumerate(projects):
        if index: sleep(1.25)
        stamp = now
        if not relay:
            try:
                rows = json.loads(fetcher('https://repology.org/api/v1/project/'+name))
            except (URLError, TimeoutError) as exc:
                # Never retry an explicit refusal, rate limit or malformed source via the relay.
                if isinstance(exc, HTTPError) or not config.get('api_base'):
                    raise
                print(f'Repology connection failed on {name} ({exc}). Checking the CoolCode gateway.', flush=True)
                relay = True
                sleep(1.25)
        if relay:
            rows, stamp = relay_project(config['api_base'], name, fetcher, clock, sleep)
        # Empty is valid for an arbitrary new project but a configured starter needs evidence.
        if not rows: raise ValueError('No source records for configured project: '+name)
        packages=normalized_packages(rows,repo_ids)
        if not packages:raise ValueError('No configured repository evidence for project: '+name)
        coverage.update(p['repo'] for p in packages)
        info=config.get('project_info',{}).get(name,{})
        results[name]={'project':name,'label':str(info.get('label',name))[:150],'category':str(info.get('category','Other'))[:80],'checked_at':stamp,'packages':packages}
        if relay:
            results[name]['via'] = 'CoolCode Repology gateway'
    for repo in final_repos: repo['observed_in_capture']=repo['id'] in coverage
    missing=repo_ids-coverage
    if missing:raise ValueError('Configured repositories have no source evidence: '+', '.join(sorted(missing)))
    return {'schema':1,'checked_at':now,'projects':results,'repositories':final_repos,'coverage_notes':config.get('coverage_notes',[]),'config':{k:config[k] for k in ('default_repositories','default_projects','max_projects','max_repositories','api_base')},'sources':{k:SOURCES[k] for k in sources}}


def write_json(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf-8') as file:
        json.dump(value,file,ensure_ascii=False,indent=2);file.write('\n');temp=Path(file.name)
    temp.replace(path)


def main():
    from rpm_snapshot import collect_rpms
    rpm_capture = collect_rpms()
    data=collect(json.loads((ROOT/'config/catalogue.json').read_text()))
    encoded=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()
    # All network and validation work is complete before either publication file changes.
    write_json(ROOT/'web/data/rpm-packages.json',rpm_capture)
    write_json(ROOT/'web/data/catalogue.json',data)
    write_json(ROOT/'web/data/status.json',{'checked_at':data['checked_at'],'count':len(data['projects']),'repository_count':len(data['repositories']),'sha256':sha256(encoded).hexdigest()})
    print(f"Checked {len(data['projects'])} projects and {len(data['repositories'])} configured releases")


if __name__=='__main__': main()
