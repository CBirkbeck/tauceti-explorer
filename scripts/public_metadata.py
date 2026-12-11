"""Project the native public Atlas to names, graph and progress metadata."""
import hashlib
import re
from urllib.parse import quote, urlparse

# Only explicitly selected values cross the public data boundary. In particular a
# field changing from a scalar to a richer upstream object cannot leak its contents.
def fields(obj, keys):
    def scalar(x):
        return x is None or type(x) in (bool, int, float, str)
    return {k: obj[k] for k in keys.split() if k in obj and
            (scalar(obj[k]) or (type(obj[k]) is list and all(map(scalar, obj[k]))))}

def source_link(value):
    if href := safe_link(value):
        return href
    if isinstance(value, str) and re.fullmatch(r"(?:Completed|TauCetiRoadmap)/(?:[A-Za-z0-9_.-]+/)+README\.md", value):
        if not set(value.split("/")) & {".", ".."}:
            return "https://github.com/TauCetiProject/TauCetiRoadmap/blob/main/" + quote(value)
    return None

def safe_link(v):
    if not isinstance(v, str):
        return None
    u = urlparse(v)
    if u.scheme == "https" and u.netloc in ("taucetiproject.org", "taucetiproject.github.io", "github.com"):
        return v
    return None

def project(s, board_paths=None):
    board_paths = board_paths or {}
    # Replace layer slugs with stable opaque IDs: even long original titles are not emitted.
    layer_ids = {v['id']: v['owner'] + '#layer-' + hashlib.sha256(v['id'].encode()).hexdigest()[:20]
                 for v in s['stages'] if not v.get('expansion')}
    if len(set(layer_ids.values())) != len(layer_ids):
        raise ValueError("Layer ID collision")
    roadmap_ids = {v['id'] for v in s['roadmaps']}
    seq = {}
    def layer(v):
        owner = v['owner']
        seq[owner] = seq.get(owner, 0) + 1
        out = fields(v, 'owner depth status origin headingLevel sectionKind isLeaf')
        out.update(id=layer_ids[v['id']], title=f'Layer {seq[owner]}', key=str(seq[owner]))
        for k in ('requires', 'consumers'):
            out[k] = [layer_ids[x] for x in v.get(k, []) if x in layer_ids]
        if v.get('parentStageId') in layer_ids:
            out['parentStageId'] = layer_ids[v['parentStageId']]
        return out

    def roadmap(v):
        out = fields(v, 'id title group arxiv area origin lifecycle parentRoadmapId')
        out['stages'] = [layer_ids[x] for x in v['stages'] if x in layer_ids]
        for key in ('prerequisites', 'consumers'):
            out[key] = [x for x in v.get(key, []) if x in roadmap_ids]
        p = v.get('page') or {}
        src = (source_link(board_paths.get(v['id'])) if v.get('origin') == 'tauceti' else None) or source_link(v.get('sourcePath')) or source_link(v.get('repositoryPath')) or safe_link(v.get('readmeSource'))
        if src:
            out['sourcePath'] = src
        if (href := safe_link(p.get('href'))):
            out['page'] = {'href': href, 'on': 'repo'}
        if v.get('pull'):
            out['pull'] = fields(v['pull'], 'number draft author')
            if href := safe_link(v['pull'].get('url')):
                out['pull']['url'] = href
            out['pull']['labels'] = [x for x in v['pull'].get('labels', []) if isinstance(x, str) and re.fullmatch(r'awaiting-[a-z-]+', x)]
        return out

    def stage_edge(v):
        return {'source': layer_ids[v['source']], 'target': layer_ids[v['target']]} | fields(v, 'origin')

    def progress_board(v):
        result = fields(v, 'completed layers')
        if v.get('assessment') in (None, 'marker', 'hand-read'):
            result['assessment'] = v.get('assessment')
        if href := safe_link(v.get('status')):
            result['status'] = href
        result['activity'] = fields(v.get('activity') or {}, 'last open recent since_report total weekly')
        return result

    p = s['taucetiProgress']
    out = {
        **fields(s, 'variant'),
        'namesOnly': True,
        'meta': fields(s['meta'], 'roadmapCount stageCount groupCount originalStageCount'),
        'roadmaps': [roadmap(r) for r in s['roadmaps']],
        'stages': [layer(v) for v in s['stages'] if v['id'] in layer_ids],
        'groups': [fields(g, 'id label short arxiv area field roadmapIds sector direction color distance') for g in s['groups']],
        'fields': [fields(f, 'id label short code color groupIds roadmaps distance') for f in s.get('fields', [])],
        'edges': [fields(e, 'source target kind stageCount origin') for e in s['edges']
                  if e['source'] in roadmap_ids and e['target'] in roadmap_ids],
        'stageEdges': [stage_edge(v) for v in s['stageEdges'] if v['source'] in layer_ids and v['target'] in layer_ids],
        'external': [],  # external dependency IDs can contain prose from the source
        'derived': {'version': 1, 'landmarks': [], 'references': {'layers': {}}},
        'progress': {
            'schemaVersion': 1,
            'stages': {layer_ids[k]: fields(v, 'status percent snapshotDate snapshotStatus commit')
                       for k, v in s['progress'].get('stages', {}).items() if k in layer_ids},
            'roadmaps': {k:fields(v, 'status percent snapshotDate snapshotStatus commit')
                         for k,v in s['progress'].get('roadmaps', {}).items()},
        },
        'stagePresentation': {layer_ids[k]: {'hidden': True} for k,v in s.get('stagePresentation', {}).items()
                              if k in layer_ids and v.get('hidden')},
        'taucetiProgress': {
            **fields(p, 'exportedAt recentDays readmeLayers'),
            'page': safe_link(p.get('page')),
            'roadmaps': {k: progress_board(v) for k,v in p.get('roadmaps', {}).items()},
            'counts': fields(p.get('counts', {}), 'done partial untouched unassessed proposed total'),
            'unplaced': [fields(v, 'id title') for v in p.get('unplaced', [])],
        },
        'roadmapDistances': {'roadmaps': {k: fields(v, 'distance basis low high judgements measurement') | {
            'structure': fields(v.get('structure') or {}, 'restsOn proposed unfinished prerequisites chain missingLayers missingTargets suppliers depth')
        } for k,v in s['roadmapDistances']['roadmaps'].items()}},
        'roadmapClassification': {'roadmaps': {k:fields(v, 'cluster distance primaryMsc secondaryMsc basis galaxy tags arxiv arxivBasis')
                                              for k,v in s['roadmapClassification']['roadmaps'].items()}},
        'live': fields(s['live'], 'repo labelPrefix idPrefix snapshot'),
    }
    if s.get('proposals'):
        out['proposals'] = fields(s['proposals'], 'repository openPulls pulls roadmaps layers unplaced updatedAt')
    # Mathlib's own declarations are not roadmap text and are a separate Atlas layer.
    # No lazy parts or statements are retained; this preserves that disk's core geometry.
    if s.get('mathlibDisk'):
        disk = s['mathlibDisk']
        out['mathlibDisk'] = fields(disk, 'inner outer commit max measure')
        out['mathlibDisk']['sectors'] = [fields(v, 'id label short code field color a0 a1 items') for v in disk['sectors']]
        out['mathlibDisk']['items'] = [fields(v, 'id n t k s l r a p q d i m f ln c w') for v in disk['items']]
        out['mathlibDisk']['dust'] = fields(disk['dust'], 'bins') | {
            'areas': {k: v for k, v in disk['dust'].get('areas', {}).items()
                      if type(v) is list and all(type(n) is int for n in v)}
        }
    return out

