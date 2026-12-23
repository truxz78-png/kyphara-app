"""Builds kb.json for "Ask Kyphara" from src/kb/*.md (the reviewed articles) + src/kb/keywords.json + the store cards.
Called by build.py. kb.json is downloaded only when somebody opens Ask Kyphara."""
import glob, html, json, os, re, unicodedata

IDS = ['skin-type','routine','sunscreen','dark-spots','acne','wrinkles','dark-circles','pores','dry-winter',
       'hyaluronic','niacinamide','vitamin-c','retinol','acids','peptides','soothing','ingredient-list',
       'undertone','natural-makeup','party-makeup','eyes','brows','lips','false-lashes','brushes','remove-makeup',
       'hair-types','damaged-hair','hair-loss','hair-dye','heat-tools','wigs',
       'manicure','gel-nails','weak-nails','men-skin','beard','shaving','men-perfume',
       'scent-families','perfume-types','perfume-last','oud','fake-perfume',
       'ayurveda','arabian','kbeauty','jbeauty','home-remedies','forwarding','fakes','gifts','budget','courses']
NAMES = {  # name used in "Where to find it" -> link ids of the store cards
 'Skincare (AliExpress)':['ae-skincare'],'Makeup (AliExpress)':['ae-makeup'],'Hair care (AliExpress)':['ae-hair'],
 'Wigs (AliExpress)':['ae-wigs'],'False eyelashes (AliExpress)':['ae-lashes'],'Nails (AliExpress)':['ae-nails'],
 'Beard and shaving (AliExpress)':['ae-beard'],'Sa Sa':['sasa'],'DermaZone':['dermazone'],'Plum':['plum'],'Nykaa':['nykaa'],
 'HOK Makeup':['hok-makeup'],'Gold Apple':['gold-apple'],'NAOS (Bioderma)':['naos-ru'],'FOREO':['foreo'],
 'Forest Essentials':['forest-essentials'],'Kama Ayurveda':['kama-in'],'Patrick Ta Beauty':['patrick-ta'],
 'al.ive Body':['alive-au'],'Bath & Body Works':['bbw-me'],"Victoria's Secret":['vs-me'],'Vperfumes':['vperfumes'],
 'Nazih':['nazih-sa'],'Letual':['letual-ru'],'Il de Beauté':['iledebeaute-ru'],'Rive Gauche':['rivegauche-ru'],
 'SHEIN Beauty':['shein-beauty'],'Miravia':['miravia-es'],'TYMO Beauty':['tymo'],'Joico':['joico-br'],
 'Planet Express':['planet-express'],'Shipito':['shipito'],
 'Courses (Udemy: makeup, nails, hairstyling, perfume) and the beauty diploma in the Courses section.':
   ['udemy-makeup','udemy-nails','udemy-hairstyling','udemy-perfume','ioa'],
}

def norm(s):
    s = unicodedata.normalize('NFD', s.lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return ' '.join(re.sub(r"[^\w]+", ' ', s).split())

def articles(root):
    out = []
    for fn in sorted(glob.glob(os.path.join(root, 'src', 'kb', '*.md'))):
        txt = open(fn, encoding='utf-8').read()
        for part in re.split(r'\n## ', txt)[1:]:
            head = part.split('\n', 1)[0]
            head = re.sub(r'^[\d.]+\s*', '', head).strip()
            t_en, t_es = [x.strip() for x in head.split(' · ', 1)]
            en = re.search(r'\*\*EN\.\*\*\s*(.+)', part).group(1).strip().replace('**', '')
            es = re.search(r'\*\*ES\.\*\*\s*(.+)', part).group(1).strip().replace('**', '')
            where = re.search(r'\*\*Where to find it:\*\*\s*(.+)', part).group(1).strip()
            src = re.search(r'\*\*Sources:\*\*\s*(.+)', part).group(1).strip()
            stores = []
            if where in NAMES: stores = NAMES[where]
            else:
                for n in [x.strip().rstrip('.') for x in where.split(',')]:
                    if n in NAMES: stores += NAMES[n]
                    elif not n.startswith('Any store'): raise SystemExit(f'Unknown store name in {fn}: {n}')
            out.append(dict(t=t_en, te=t_es, en=en, es=es, st=stores, src=src))
    return out

def build(root, G, L):
    arts = articles(root)
    assert len(arts) == len(IDS), f'{len(arts)} articles, {len(IDS)} ids'
    kw = json.load(open(os.path.join(root, 'src', 'kb', 'keywords.json'), encoding='utf-8'))
    for a, i in zip(arts, IDS):
        a['id'] = i
        a['k'] = sorted({norm(x) for x in kw[i]})
        for s in a['st']: assert s in L, f'{i}: {s} not in links.json'
    stores = {}
    for h in G.values():
        for m in re.finditer(r'<div class="store"[^>]*><div><b[^>]*>(.*?)</b><span>(.*?)</span></div><a class="go" data-link="([^"]+)"[^>]*>[^<]*<span class="notranslate">(.*?)</span>', h):
            title, desc, lid, brand = [html.unescape(x) for x in m.groups()]
            if lid not in stores: stores[lid] = dict(n=f'{brand} {title}' if brand not in title else title, d=desc)
    kb = dict(a=arts, s=stores)
    open(os.path.join(root, 'kb.json'), 'w', encoding='utf-8').write(json.dumps(kb, ensure_ascii=False, separators=(',', ':')))
    return len(arts), len(stores)
