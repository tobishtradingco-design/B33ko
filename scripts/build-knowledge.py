#!/usr/bin/env python3
"""Build B33KO knowledge registries from knowledge/sources and knowledge/directives.
Outputs knowledge/index.json (repos, directives, agents). Plain ASCII. Re-run after adding sources."""
import json, re, os, hashlib, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = os.path.join(ROOT, 'knowledge')
TODAY = '2026-12-19'
src = open(os.path.join(K, 'sources', 'build-chat-log-2026-12-19.txt'), encoding='utf-8').read()

CATS = [
 ('D Cybersecurity', r'sliver|caldera|adaptix|c2|heretic|pentest|osint|red|security|hack|exploit|nuclei|recon'),
 ('G Tools and integrations', r'mcp|browser|computer|shell|openshell|sandbox|n8n|automation|github-app'),
 ('C Agents', r'agent|paperclip|claude-mem|skills|plugin|ecc|quickstart|knowledge-work|subagent'),
 ('H Business', r'seo|marketing|ads|crm|sales|social|content|ppt|slides|launch'),
 ('E Software', r'motion|remotion|anim|hyperframes|diagram|design|ui|frontend|react|voice|studio'),
 ('B AI', r'llm|model|gpt|ai|ml|rag|embed'),
]
def cat(slug):
    s = slug.lower()
    for c, rx in CATS:
        if re.search(rx, s): return c
    return 'I Research'

repos = {}
for m in re.finditer(r'https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)', src):
    owner, name = m.group(1), m.group(2).rstrip('.)')
    if owner in ('komusbanekayla-afk',): continue
    slug = f'{owner}/{name}'
    if slug.lower() in repos: continue
    repos[slug.lower()] = {
        'id': 'repo:' + slug.lower(), 'title': slug, 'url': f'https://github.com/{slug}',
        'category': cat(slug), 'source': 'knowledge/sources/build-chat-log-2026-12-19.txt',
        'discovered': TODAY, 'last_verified': None, 'reliability': 'unverified (from pasted list)',
        'status': 'DISCOVERED',
        'note': 'Offensive tooling: reference for defensive study only; never deploy against systems without authorisation.' if cat(slug)=='D Cybersecurity' else '',
    }

directives = []
ddir = os.path.join(K, 'directives')
for f in sorted(os.listdir(ddir)):
    t = open(os.path.join(ddir, f), encoding='utf-8').read()
    first = next((l.strip() for l in t.splitlines() if l.strip()), f)
    directives.append({'id': 'directive:' + f[:-4], 'title': first[:120], 'path': f'knowledge/directives/{f}',
        'chars': len(t), 'sha1': hashlib.sha1(t.encode()).hexdigest()[:12], 'status': 'DOCUMENTED', 'discovered': TODAY})

sources = []
hdir = os.path.join(K, 'sources', 'handoff')
for f in sorted(os.listdir(hdir)):
    t = open(os.path.join(hdir, f), encoding='utf-8').read()
    sources.append({'id': 'source:' + f[:-4], 'title': f[:-4], 'path': f'knowledge/sources/handoff/{f}', 'chars': len(t),
        'sha1': hashlib.sha1(t.encode()).hexdigest()[:12], 'status': 'DOCUMENTED', 'discovered': TODAY,
        'reliability': 'owner-supplied handoff; claims unverified until checked against code (see docs/GAP_STATUS.md)'})

# Agents from directive 07 PART 3
d7 = open(os.path.join(ddir, '07-knowledge-directive-and-complete-autonomous-os.txt'), encoding='utf-8').read()
part = d7.split('PART 3', 1)[1].split('PART 4', 1)[0]
agents, division = [], None
for line in part.splitlines():
    m = re.match(r'^([A-F])\. (.+)$', line.strip())
    if m: division = m.group(2).title(); continue
    m = re.match(r'^- (.+?)\.?$', line.strip())
    if m and division:
        n = m.group(1)
        if n.lower() in ('agent discovery','agent registration','dynamic delegation','parallel execution'):
            continue  # orchestration capabilities, not agents
        if division.startswith('Business') and n == 'Reporting': n = 'Business Reporting'
        if division.startswith('Business') and not n.endswith('Agent'): n = n[0].upper() + n[1:] + ' Agent'
        aid = re.sub(r'[^a-z0-9]+', '-', n.lower()).strip('-')
        agents.append({'id': aid, 'name': n, 'division': division, 'status': 'DOCUMENTED',
            'implemented_in': None, 'permissions': 'read-only until approved', 'tools': [], 'source': 'knowledge/directives/07'})
# map agents that have real code
IMPL = {'reporting-agent': 'om_agent.py (OM agent reporting loop)', 'memory-management-agent': 'hark-open/agent/memory.py, vector_memory.py',
        'agent-orchestration-agent': 'hark-open/agent/subagents.py', 'testing-agent': 'tests/', 'identity-and-access-security-agent': 'api/_lib.js authContext (fail-closed)'}
for a in agents:
    if a['id'] in IMPL: a['status'] = 'IMPLEMENTED'; a['implemented_in'] = IMPL[a['id']]

idx = {'version': 1, 'generated': TODAY, 'counts': {'repos': len(repos), 'directives': len(directives), 'sources': len(sources), 'agents': len(agents)},
       'status_ladder': ['DISCOVERED','DOCUMENTED','UNDERSTOOD','IMPLEMENTED','TESTED','VERIFIED','OPERATIONAL'],
       'directives': directives, 'sources': sources, 'agents': agents, 'repos': sorted(repos.values(), key=lambda r: (r['category'], r['title'].lower()))}
json.dump(idx, open(os.path.join(K, 'index.json'), 'w'), indent=1, ensure_ascii=True)
print(json.dumps(idx['counts']))
