r"""Parse Cellar consolidated EU texts into staging CSVs.

Reads refresh/eu_annexes/raw and refresh/eu_food/raw; writes CSVs into the two source folders.
"""
import csv, os, re, sys, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REFRESH = os.path.join(os.environ['LR_STAGING'], 'refresh')
ANN_RAW = os.path.join(REFRESH, 'eu_annexes', 'raw')
FOOD_RAW = os.path.join(REFRESH, 'eu_food', 'raw')
ANN_OUT = os.path.join(REFRESH, 'eu_annexes')
FOOD_OUT = os.path.join(REFRESH, 'eu_food')
OLD_EU = os.path.join(REFRESH, '..', 'eu')
NS = '{http://www.w3.org/1999/xhtml}'

ING_COLS = ['key', 'name', 'cas', 'ec', 'e_number_or_ins', 'inn', 'synonyms', 'segments', 'function',
            'source_file', 'source_ref', 'unii', 'inchikey', 'parent_or_form', 'source_url', 'source_date']
RULE_COLS = ['key', 'region', 'country', 'segment', 'status', 'max_limit', 'conditions', 'regulation',
             'annex_or_entry', 'source_url', 'source_date', 'source_file']
INV_COLS = ['path', 'size', 'duplicate_of', 'contents', 'rows_used_or_skip_reason']

CAS_RE = re.compile(r'\b\d{2,7}-\d{2}-\d\b')
EC_RE = re.compile(r'\b\d{3}-\d{3}-\d\b')
MAX_RE = re.compile(r'(\d[\d.,]*\s*(?:%|mg/kg|mg/l|g/kg|µg/kg|ppm)[^|;]{0,40}|quantum satis)', re.I)
ANNEX_STATUS = {'II': 'banned', 'III': 'restricted', 'IV': 'permitted', 'V': 'permitted', 'VI': 'permitted'}
HEADER_WORDS = {'reference number', 'chemical name/inn', 'chemical name/inn/xan', 'chemical name', 'a', 'b', 'c',
                'd', 'e', 'f', 'g', 'h', 'i', 'j', 'substance identification', 'conditions'}


def txt(e):
    return ' '.join(''.join(e.itertext()).split())


def load(path):
    return ET.parse(path).getroot().find(NS + 'body')


def rows_of(table):
    out = []
    for tr in table.findall('.//' + NS + 'tr'):
        cells = [txt(c) for c in tr if c.tag in (NS + 'td', NS + 'th')]
        out.append(cells)
    return out


def is_header(cells):
    joined = ' '.join(cells).lower()
    first = cells[0].lower() if cells else ''
    if first in HEADER_WORDS or first.startswith('chemical') or first.startswith('reference'):
        return True
    return all(c.lower() in HEADER_WORDS or c == '' for c in cells) and len(cells) > 0 and 'chemical' in joined


def clean(s):
    return re.sub(r'\s+', ' ', s).strip()


def key_of(name):
    return clean(name).lower()


def celex_date(celex):
    m = re.search(r'-(\d{8})$', celex)
    return f'{m.group(1)[0:4]}-{m.group(1)[4:6]}-{m.group(1)[6:8]}' if m else ''


# ---------------- Reg 1223/2009 Annexes II-VI ----------------
def parse_1223():
    celex = os.environ['LR_CELEX_1223']
    src = os.path.join(ANN_RAW, 'cons_1223_' + celex + '.xhtml')
    body = load(src)
    current = None
    ingredients, rules, skipped = {}, [], {'header': 0, 'no_name': 0, 'marker': 0}
    annex_tables = {}
    carry = {}
    for el in body.iter():
        if el.tag in (NS + 'p', NS + 'div', NS + 'span', NS + 'td') and el.tag != NS + 'table':
            t = txt(el)
            if re.fullmatch(r'ANNEX (II|III|IV|V|VI|VII|VIII|IX|X)', t):
                current = t.split()[1]
                continue
            if re.fullmatch(r'ANNEX I', t):
                current = 'I'
                continue
        if el.tag == NS + 'table' and current in ANNEX_STATUS:
            annex_tables.setdefault(current, []).append(el)
    seen_tables = set()
    for annex, tables in annex_tables.items():
        status = ANNEX_STATUS[annex]
        for table in tables:
            if id(table) in seen_tables:
                continue
            seen_tables.add(id(table))
            prev_name = ''
            prev_ref = ''
            for cells in rows_of(table):
                cells = [clean(c) for c in cells]
                nonempty = [c for c in cells if c]
                if len(nonempty) < 2:
                    skipped['marker'] += 1
                    continue
                if is_header(cells):
                    skipped['header'] += 1
                    continue
                joined = ' | '.join(nonempty)
                ref = cells[0] if re.fullmatch(r'\d+', cells[0]) else prev_ref
                name = cells[1] if len(cells) > 1 and cells[1] else ''
                if not name or CAS_RE.fullmatch(name) or EC_RE.fullmatch(name):
                    name = prev_name if not re.fullmatch(r'\d+', cells[0] or '') else ''
                if not name or name.startswith('▼') or name.startswith('►'):
                    skipped['no_name'] += 1
                    continue
                if re.fullmatch(r'[\d\s.,-]+', name):
                    skipped['no_name'] += 1
                    continue
                prev_name = name
                prev_ref = ref
                cas_m = CAS_RE.search(joined)
                ec_m = EC_RE.search(joined)
                cas = cas_m.group(0) if cas_m else ''
                ec = ec_m.group(0) if ec_m else ''
                conditions = clean(' | '.join(c for c in cells[2:] if c))[:400]
                mx = MAX_RE.search(joined)
                max_limit = clean(mx.group(0)) if mx else ''
                key = key_of(name)
                if not key:
                    continue
                src_ref = f'Annex {annex} ref {ref}'.strip()
                url = f'https://publications.europa.eu/resource/celex/{celex}'
                if key not in ingredients:
                    ingredients[key] = dict(key=key, name=name, cas=cas, ec=ec, e_number_or_ins='', inn='',
                                            synonyms='', segments='cosmetic', function='',
                                            source_file='cellar 32009R1223 consolidated', source_ref=src_ref,
                                            unii='', inchikey='', parent_or_form='', source_url=url,
                                            source_date=celex_date(celex))
                rules.append(dict(key=key, region='EU', country='EU', segment='cosmetic', status=status,
                                  max_limit=max_limit, conditions=conditions or joined[:300],
                                  regulation='(EC) 1223/2009', annex_or_entry=f'Annex {annex} ref {ref}',
                                  source_url=url, source_date=celex_date(celex),
                                  source_file='cellar 32009R1223 consolidated'))
    return list(ingredients.values()), rules, skipped, celex


# ---------------- Reg 1333/2008 Annex II (food additives) ----------------
def parse_1333():
    celex = os.environ['LR_CELEX_1333']
    body = load(os.path.join(FOOD_RAW, 'cons_2008R1333_' + celex + '.xhtml'))
    current = None
    ingredients, rules = {}, []
    skipped = {'not_e_number': 0}
    url = f'https://publications.europa.eu/resource/celex/{celex}'
    prev = None
    for el in body.iter():
        if el.tag in (NS + 'p', NS + 'div', NS + 'span') and txt(el) in ('ANNEX I', 'ANNEX II', 'ANNEX III'):
            current = txt(el).split()[1]
            continue
        if el.tag != NS + 'table' or current != 'II':
            continue
        for cells in rows_of(el):
            cells = [clean(c) for c in cells]
            if not cells or not cells[0]:
                if prev and len(cells) > 1 and cells[1]:
                    pass
                continue
            m = re.match(r'^E\s?(\d{2,4}[a-z]?)\b', cells[0])
            if m:
                enum = 'E' + m.group(1)
                name = cells[1] if len(cells) > 1 else ''
                if not name:
                    continue
                prev = (enum, name)
                ref_text = cells[0]
            elif prev and re.match(r'^[A-Za-z(]', cells[0]) and len(cells) > 1 and cells[1] and False:
                continue
            else:
                skipped['not_e_number'] += 1
                continue
            conditions = clean(' | '.join(c for c in cells[2:] if c))[:400]
            mx = MAX_RE.search(' | '.join(cells))
            key = key_of(name)
            if key not in ingredients:
                ingredients[key] = dict(key=key, name=name, cas='', ec='', e_number_or_ins=enum, inn='',
                                        synonyms='', segments='food', function='food additive',
                                        source_file='cellar 32008R1333 consolidated',
                                        source_ref=f'Annex II {ref_text}', unii='', inchikey='',
                                        parent_or_form='', source_url=url, source_date=celex_date(celex))
            rules.append(dict(key=key, region='EU', country='EU', segment='food', status='permitted',
                              max_limit=clean(mx.group(0)) if mx else '', conditions=conditions,
                              regulation='(EC) 1333/2008', annex_or_entry=f'Annex II {enum}',
                              source_url=url, source_date=celex_date(celex),
                              source_file='cellar 32008R1333 consolidated'))
    return list(ingredients.values()), rules, skipped, celex


# ---------------- Reg 1334/2008 flavourings list (Annex I) ----------------
def parse_1334():
    celex = os.environ['LR_CELEX_1334']
    body = load(os.path.join(FOOD_RAW, 'cons_2008R1334_' + celex + '.xhtml'))
    url = f'https://publications.europa.eu/resource/celex/{celex}'
    ingredients, rules = {}, []
    skipped = {'header': 0, 'no_name': 0}
    for table in body.iter(NS + 'table'):
        rows = rows_of(table)
        if not rows or not any('FL No' in ' '.join(r) for r in rows[:3]):
            continue
        for cells in rows:
            cells = [clean(c) for c in cells]
            if is_header(cells) or 'FL No' in cells[0]:
                skipped['header'] += 1
                continue
            if not re.match(r'^\d{2}\.\d{3}$|^\d{2}\.\d{3}\.\d+', cells[0] or ''):
                skipped['no_name'] += 1
                continue
            fl = cells[0]
            name = cells[1] if len(cells) > 1 else ''
            if not name:
                skipped['no_name'] += 1
                continue
            cas = cells[2] if len(cells) > 2 and CAS_RE.search(cells[2]) else ''
            restr = clean(' | '.join(c for c in cells[5:] if c))[:400]
            key = key_of(name)
            if key not in ingredients:
                ingredients[key] = dict(key=key, name=name, cas=cas, ec='', e_number_or_ins='', inn='',
                                        synonyms='', segments='food', function='flavouring',
                                        source_file='cellar 32008R1334 consolidated',
                                        source_ref=f'FL {fl}', unii='', inchikey='',
                                        parent_or_form=f'FL {fl}', source_url=url,
                                        source_date=celex_date(celex))
            rules.append(dict(key=key, region='EU', country='EU', segment='food', status='permitted',
                              max_limit='', conditions=restr, regulation='(EC) 1334/2008',
                              annex_or_entry=f'Annex I FL {fl}', source_url=url,
                              source_date=celex_date(celex), source_file='cellar 32008R1334 consolidated'))
    return list(ingredients.values()), rules, skipped, celex


# ---------------- Reg 2017/2470 Union list of novel foods ----------------
def parse_2470():
    celex = os.environ['LR_CELEX_2470']
    body = load(os.path.join(FOOD_RAW, 'cons_2017R2470_' + celex + '.xhtml'))
    url = f'https://publications.europa.eu/resource/celex/{celex}'
    ingredients, rules = {}, []
    skipped = {'no_name': 0}
    for table in body.iter(NS + 'table'):
        rows = rows_of(table)
        head = ' '.join(' '.join(r) for r in rows[:3])
        if 'Specified food category' not in head:
            continue
        prev_name = ''
        for cells in rows:
            cells = [clean(c) for c in cells]
            if is_header(cells) or 'Specified food category' in ' '.join(cells):
                continue
            name = cells[0] if cells and cells[0] else prev_name
            if not name or name.startswith('▼') or re.fullmatch(r'[\d\s.,-]+', name):
                skipped['no_name'] += 1
                continue
            prev_name = name
            category = cells[1] if len(cells) > 1 else ''
            levels = cells[2] if len(cells) > 2 else ''
            designation = cells[3] if len(cells) > 3 else ''
            if not category:
                continue
            key = key_of(name)
            if key not in ingredients:
                ingredients[key] = dict(key=key, name=name, cas='', ec='', e_number_or_ins='', inn='',
                                        synonyms='', segments='food', function='novel food',
                                        source_file='cellar 32017R2470 consolidated',
                                        source_ref='Union list', unii='', inchikey='', parent_or_form='',
                                        source_url=url, source_date=celex_date(celex))
            mx = MAX_RE.search(levels)
            rules.append(dict(key=key, region='EU', country='EU', segment='food', status='permitted',
                              max_limit=clean(mx.group(0)) if mx else clean(levels)[:80],
                              conditions=clean(f'{category}; {levels}; {designation}')[:400],
                              regulation='(EU) 2017/2470', annex_or_entry='Union list novel foods',
                              source_url=url, source_date=celex_date(celex),
                              source_file='cellar 32017R2470 consolidated'))
    return list(ingredients.values()), rules, skipped, celex


def write_csv(path, cols, rows):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        for r in rows:
            w.writerow(r)


def inventory_for(folder, celex_list):
    out = []
    raw = os.path.join(folder, 'raw')
    for name in sorted(os.listdir(raw)):
        p = os.path.join(raw, name)
        size = os.path.getsize(p)
        out.append(dict(path=p, size=size, duplicate_of='', contents=f'downloaded {name}',
                        rows_used_or_skip_reason=''))
    return out


def diff_against_old(new_ing, new_rules, old_sources, segment, label):
    old_path = os.path.join(OLD_EU, 'ingredients.csv')
    old = {}
    with open(old_path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            seg_ok = segment in (r.get('segments') or '').split('|')
            src_ok = any(t in old_sources for t in (r.get('source_file') or '').split('|'))
            if seg_ok and src_ok:
                old[r['key']] = r
    new = {r['key']: r for r in new_ing}

    def norm(s):
        return re.sub(r'[^a-z0-9]+', '', (s or '').lower().replace("''", ''))

    # match each old row to a new row: CAS first, then E-number, then normalised name
    new_by_cas = {}
    new_by_enum = {}
    new_by_norm = {}
    for k, r in new.items():
        if r['cas']:
            new_by_cas.setdefault(r['cas'], k)
        if r['e_number_or_ins']:
            new_by_enum.setdefault(r['e_number_or_ins'], k)
        new_by_norm.setdefault(norm(r['name']), k)
    matched_new = set()
    rows = []
    for k, o in old.items():
        nk = None
        if o.get('cas') and o['cas'] in new_by_cas:
            nk = new_by_cas[o['cas']]
        elif o.get('e_number_or_ins') and o['e_number_or_ins'] in new_by_enum:
            nk = new_by_enum[o['e_number_or_ins']]
        elif norm(o['name']) in new_by_norm:
            nk = new_by_norm[norm(o['name'])]
        if nk is None:
            rows.append(dict(change='removed', key=k, name=o['name'], cas=o.get('cas', ''),
                             e_number=o.get('e_number_or_ins', ''), source=label))
        else:
            matched_new.add(nk)
            r = new[nk]
            if o.get('cas') and r.get('cas') and o['cas'] != r['cas']:
                rows.append(dict(change='changed', key=nk, name=r['name'], cas=r['cas'],
                                 e_number=r['e_number_or_ins'], source=label))
    for k, r in new.items():
        if k not in matched_new:
            rows.append(dict(change='new', key=k, name=r['name'], cas=r['cas'], e_number=r['e_number_or_ins'],
                             source=label))
    return rows


def main():
    stats = {}
    # --- eu_annexes (cosmetics, Reg 1223/2009)
    ing, rules, skipped, celex = parse_1223()
    write_csv(os.path.join(ANN_OUT, 'ingredients.csv'), ING_COLS, ing)
    write_csv(os.path.join(ANN_OUT, 'rules.csv'), RULE_COLS, rules)
    d = diff_against_old(ing, rules, {'COSING_Annex_II_v2.csv', 'COSING_Annex_III_v2.csv', 'COSING_Annex_IV_v2.csv',
                                      'COSING_Annex_V_v2.csv', 'COSING_Annex_VI_v2.csv'}, 'cosmetic',
                         'eu_annexes 1223/2009')
    stats['annexes'] = (len(ing), len(rules), skipped, celex, len(d))
    # --- eu_food
    food_ing, food_rules, food_diff = [], [], []
    res = {}
    for name, fn, old_src in [
        ('1333', parse_1333, {'eu_food_additives_consolidated.csv'}),
        ('1334', parse_1334, {'food flavourings.csv', 'smoke-flavourings.csv'}),
        ('2470', parse_2470, {'novel-food.csv'}),
    ]:
        i, r, s, c = fn()
        res[name] = (len(i), len(r), s, c)
        food_ing += i
        food_rules += r
        food_diff += diff_against_old(i, r, old_src, 'food', f'eu_food {name}')
    # dedupe ingredients by key (first wins)
    seen = set()
    uniq = []
    for r in food_ing:
        if r['key'] not in seen:
            seen.add(r['key'])
            uniq.append(r)
    write_csv(os.path.join(FOOD_OUT, 'ingredients.csv'), ING_COLS, uniq)
    write_csv(os.path.join(FOOD_OUT, 'rules.csv'), RULE_COLS, food_rules)
    stats['food'] = (res, len(uniq), len(food_rules), len(food_diff))
    # diff.csv per folder
    write_csv(os.path.join(ANN_OUT, 'diff.csv'), ['change', 'key', 'name', 'cas', 'e_number', 'source'], d)
    write_csv(os.path.join(FOOD_OUT, 'diff.csv'), ['change', 'key', 'name', 'cas', 'e_number', 'source'], food_diff)
    write_csv(os.path.join(ANN_OUT, 'inventory.csv'), INV_COLS, inventory_for(ANN_OUT, []))
    write_csv(os.path.join(FOOD_OUT, 'inventory.csv'), INV_COLS, inventory_for(FOOD_OUT, []))
    for k, v in stats.items():
        print(k, v)


if __name__ == '__main__':
    main()
