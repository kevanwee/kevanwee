"""Sort a card collection into themed 3x3 binder pages.

Every card gets weighted features from its species (the S table below, plus any "species" entries in the collection
file): evolution family, types, generation and groups (starter, legendary, mythical, pseudo-legendary, fossil,
Eeveelution, electric rodent, bird, paradox), its printing (anniversary stamp, vintage era, shiny vault, language),
a trainer's partner family, and any connecting art. Two cards are as alike as the features they share.

  0. Pins: cards with "pin": "<page title>" make that page first (any gaps are filled like the rest).
  1. Themed pages: the best theme (how specific x how well it fills a page) takes its unplaced cards; a theme needs
     5 cards (4 if very specific). Over 9: balanced pages in generation order. Connecting art and evolution
     families ("bundles") are never split.
  2. Leftovers join the page they are most like while it has room (strong matches first; weaker ones only join
     a loose page, a type or a region, not a line, group or series they aren't part of).
  3. Underfull pages that fit together merge; anything still left makes pages by similarity.
  4. While there are more pages than the cards need (+1), the weakest small page is broken up into the others.

Pages are titled by what every card shares; inside a page, bundles stay together, families in stage order, then by
National Dex number. Deterministic: the same collection always gives the same pages.

Usage: python sorter.py collection.json [pages.json]
"""
import json, sys
from collections import Counter, defaultdict

# species: (dex, family, types, generation, groups)
S = {
    'dratini': (147, 'dratini', 'dragon', 1, 'pseudo'), 'dragonair': (148, 'dratini', 'dragon', 1, 'pseudo'),
    'dragonite': (149, 'dratini', 'dragon flying', 1, 'pseudo'), 'kommo-o': (784, 'jangmo-o', 'dragon fighting', 7, 'pseudo'),
    'goodra-hisui': (706, 'goomy', 'steel dragon', 8, 'pseudo regional'), 'garchomp': (445, 'gible', 'dragon ground', 4, 'pseudo'),
    'yveltal': (717, 'yveltal', 'dark flying', 6, 'legendary'), 'latios': (381, 'latios', 'dragon psychic', 3, 'legendary'),
    'mewtwo': (150, 'mewtwo', 'psychic', 1, 'legendary'), 'giratina': (487, 'giratina', 'ghost dragon', 4, 'legendary'),
    'zapdos-galar': (145, 'zapdos', 'fighting flying', 8, 'legendary bird regional'), 'zapdos': (145, 'zapdos', 'electric flying', 1, 'legendary bird'),
    'meloetta': (648, 'meloetta', 'normal psychic', 5, 'mythical'), 'kyogre': (382, 'kyogre', 'water', 3, 'legendary'),
    'solgaleo': (791, 'cosmog', 'psychic steel', 7, 'legendary'), 'lunala': (792, 'cosmog', 'psychic ghost', 7, 'legendary'),
    'zeraora': (807, 'zeraora', 'electric', 7, 'mythical'), 'jirachi': (385, 'jirachi', 'steel psychic', 3, 'mythical'),
    'zacian': (888, 'zacian', 'fairy steel', 8, 'legendary'), 'mew': (151, 'mew', 'psychic', 1, 'mythical'),
    'darkrai': (491, 'darkrai', 'dark', 4, 'mythical'),
    'fuecoco': (909, 'fuecoco', 'fire', 9, 'starter'), 'crocalor': (910, 'fuecoco', 'fire', 9, 'starter'),
    'skeledirge': (911, 'fuecoco', 'fire ghost', 9, 'starter'),
    'applin': (840, 'applin', 'grass dragon', 8, ''), 'flapple': (841, 'applin', 'grass dragon', 8, ''), 'appletun': (842, 'applin', 'grass dragon', 8, ''),
    'pikachu': (25, 'pichu', 'electric', 1, 'rodent'), 'pawmi': (921, 'pawmi', 'electric', 9, 'rodent'),
    'pawmo': (922, 'pawmi', 'electric fighting', 9, 'rodent'), 'pawmot': (923, 'pawmi', 'electric fighting', 9, 'rodent'),
    'morpeko': (877, 'morpeko', 'electric dark', 8, 'rodent'), 'maushold': (925, 'tandemaus', 'normal', 9, 'rodent'),
    'yamper': (835, 'yamper', 'electric', 8, ''),
    'squirtle': (7, 'squirtle', 'water', 1, 'starter'), 'treecko': (252, 'treecko', 'grass', 3, 'starter'),
    'torchic': (255, 'torchic', 'fire', 3, 'starter'), 'blaziken': (257, 'torchic', 'fire fighting', 3, 'starter'),
    'mudkip': (258, 'mudkip', 'water', 3, 'starter'), 'piplup': (393, 'piplup', 'water', 4, 'starter'),
    'infernape': (392, 'chimchar', 'fire fighting', 4, 'starter'), 'samurott': (503, 'oshawott', 'water', 5, 'starter'),
    'froakie': (656, 'froakie', 'water', 6, 'starter'), 'rowlet': (722, 'rowlet', 'grass flying', 7, 'starter'),
    'primarina': (730, 'popplio', 'water fairy', 7, 'starter'),
    'espurr': (677, 'espurr', 'psychic', 6, ''), 'poochyena': (261, 'poochyena', 'dark', 3, ''), 'cinccino': (573, 'minccino', 'normal', 5, ''),
    'flygon': (330, 'trapinch', 'ground dragon', 3, ''), 'doublade': (680, 'honedge', 'steel ghost', 6, ''),
    'skarmory': (227, 'skarmory', 'steel flying', 2, 'bird'), 'gardevoir': (282, 'ralts', 'psychic fairy', 3, ''),
    'iron-valiant': (1006, 'ralts', 'fairy fighting', 9, 'paradox'),
    'tyrunt': (696, 'tyrunt', 'rock dragon', 6, 'fossil'), 'aurorus': (699, 'amaura', 'rock ice', 6, 'fossil'),
    'bastiodon': (411, 'shieldon', 'steel rock', 4, 'fossil'),
    'growlithe': (58, 'growlithe', 'fire', 1, ''), 'arcanine': (59, 'growlithe', 'fire', 1, ''),
    'eevee': (133, 'eevee', 'normal', 1, 'eeveelution'), 'umbreon': (197, 'eevee', 'dark', 2, 'eeveelution'),
    'flareon': (136, 'eevee', 'fire', 1, 'eeveelution'), 'silvally': (773, 'type-null', 'normal', 7, ''),
    'spewpa': (665, 'scatterbug', 'bug', 6, ''), 'beautifly': (267, 'wurmple', 'bug flying', 3, ''),
    'azurill': (298, 'marill', 'normal fairy', 3, ''), 'excadrill': (530, 'drilbur', 'ground steel', 5, ''),
    'toucannon': (733, 'pikipek', 'normal flying', 7, 'bird'), 'goldeen': (118, 'goldeen', 'water', 1, ''),
    'manectric': (310, 'electrike', 'electric', 3, ''), 'chandelure': (609, 'litwick', 'ghost fire', 5, ''),
    'bisharp': (625, 'pawniard', 'dark steel', 5, ''), 'magmortar': (467, 'magby', 'fire', 4, ''),
    'zorua': (570, 'zorua', 'dark', 5, ''), 'zoroark': (571, 'zorua', 'dark', 5, ''),
    'zorua-hisui': (570, 'zorua', 'normal ghost', 8, 'regional'), 'zoroark-hisui': (571, 'zorua', 'normal ghost', 8, 'regional'),
    'gengar': (94, 'gastly', 'ghost poison', 1, ''), 'fidough': (926, 'fidough', 'fairy', 9, ''),
    'toxtricity': (849, 'toxel', 'poison electric', 8, ''), 'delcatty': (301, 'skitty', 'normal', 3, ''),
    'spearow': (21, 'spearow', 'normal flying', 1, 'bird'), 'diancie': (719, 'diancie', 'rock fairy', 6, 'mythical'),
    'greninja': (658, 'froakie', 'water dark', 6, 'starter'),
}
TRAINERS = {'gladion': (7, 'type-null'), 'dawn': (4, 'piplup')}       # a trainer's region and the family they go with
REGION = {1: 'Kanto', 2: 'Johto', 3: 'Hoenn', 4: 'Sinnoh', 5: 'Unova', 6: 'Kalos', 7: 'Alola', 8: 'Galar', 9: 'Paldea'}
STAGE = {'dratini': 0, 'dragonair': 1, 'dragonite': 2, 'fuecoco': 0, 'crocalor': 1, 'skeledirge': 2, 'applin': 0, 'flapple': 1, 'appletun': 1,
         'pawmi': 0, 'pawmo': 1, 'pawmot': 2, 'growlithe': 0, 'arcanine': 1, 'eevee': 0, 'umbreon': 1, 'flareon': 1, 'zorua': 0, 'zoroark': 1,
         'zorua-hisui': 0, 'zoroark-hisui': 1, 'torchic': 0, 'blaziken': 2, 'gardevoir': 2, 'iron-valiant': 3}


def features(c):
    """A card's features, each with how much sharing it ties two cards together."""
    f = {}
    sp = c.get('species') or []
    for s in sp:
        if s not in S: continue
        dex, fam, types, gen, groups = S[s]
        f['fam:' + fam] = 10
        for t in types.split(): f['type:' + t] = 3
        f['gen:%d' % gen] = 1
        for g in groups.split():
            f['grp:' + g] = {'eeveelution': 9, 'rodent': 8, 'fossil': 8, 'pseudo': 7, 'starter': 5, 'legendary': 6, 'mythical': 6,
                             'bird': 5, 'paradox': 4, 'regional': 3}[g]
            if g in ('legendary', 'mythical'): f['grp:legend'] = 6
            if g == 'starter': f['grp:starter-%d' % gen] = 8
    if c.get('trainer'):
        gen, fam = TRAINERS[c['trainer']]; f['fam:' + fam] = 6; f['gen:%d' % gen] = 1; f['grp:trainer'] = 4
    if c.get('art'): f['art:' + c['art']] = 20
    if c.get('celebration'): f['set:celebration'] = 4
    if c.get('era') == 'vintage': f['set:vintage'] = 5
    if c.get('rarity') == 'S': f['set:shiny'] = 4
    if c.get('lang') in ('en', 'zh'): f['lang:' + c['lang']] = 1
    return f


THEME_NAME = {'grp:eeveelution': 'Eevee and its evolutions', 'grp:rodent': 'Electric rodents', 'grp:fossil': 'Fossils',
              'grp:pseudo': 'Pseudo-legendaries', 'grp:legend': 'Legendaries and mythicals', 'grp:legendary': 'Legendaries',
              'grp:mythical': 'Mythicals', 'grp:bird': 'Birds', 'grp:starter': 'Starters', 'set:celebration': 'Anniversary stamps',
              'set:vintage': 'Vintage', 'set:shiny': 'Shiny vault', 'grp:trainer': 'Trainers', 'grp:regional': 'Regional forms'}


def theme_title(key, cards):
    if key in THEME_NAME: return THEME_NAME[key]
    kind, val = key.split(':', 1)
    if kind == 'fam':
        names = [c['name'] for c in cards if any(S[s][1] == val for s in c.get('species', []))]
        first = min((s for c in cards for s in c.get('species', []) if S[s][1] == val), key=lambda s: (STAGE.get(s, 0), S[s][0]))
        return first.split('-')[0].title() + ' line'
    if kind == 'grp' and val.startswith('starter-'): return REGION[int(val.split('-')[1])] + ' starters'
    if kind == 'type': return val.title() + ' types'
    if kind == 'gen': return REGION[int(val)]
    if kind == 'art': return 'Connecting art'
    return key


def sort_pages(cards, size=9):
    cards = [c for c in cards if not c.get('exclude')]
    F = {c['id']: features(c) for c in cards}
    by_id = {c['id']: c for c in cards}

    def sim(a, b):
        fa, fb = F[a], F[b]
        return sum(min(fa[k], fb[k]) for k in fa.keys() & fb.keys())

    # bundles: connecting art first, then evolution families (kept whole wherever they fit on a page)
    def bundles(ids):
        out, seen = [], set()
        for key_kind in ('art:', 'fam:'):
            groups = defaultdict(list)
            for i in ids:
                if i in seen: continue
                ks = [k for k in F[i] if k.startswith(key_kind)]
                if ks: groups[ks[0]].append(i)
            for k, g in groups.items():
                if key_kind == 'art:' or len(g) > 1: out.append(g); seen.update(g)
        out += [[i] for i in ids if i not in seen]
        return out

    def page_sim(b, page): return sum(sim(x, y) for x in b for y in page) / (len(b) * max(1, len(page)))

    # Phase 1: themed cores. The best theme (specific x how well it fills a page) takes up to 9 of its unplaced cards,
    # whole bundles first; a theme needs 5 cards for a page of its own (4 if it is very specific).
    unplaced, pages = set(by_id), []
    pins = defaultdict(list)
    for i in sorted(by_id):
        if by_id[i].get('pin'): pins[by_id[i]['pin']].append(i)
    for title, ids in pins.items():
        for k in range(0, len(ids), size):
            pages.append(dict(key=None, cards=ids[k:k + size], filler=[], pinned=title))
        unplaced -= set(ids)
    while True:
        themes = Counter(k for i in sorted(unplaced) for k in F[i] if not k.startswith(('lang:', 'art:')))
        best = None
        for key, n in sorted(themes.items()):
            weight = max(F[i][key] for i in sorted(unplaced) if key in F[i])
            if n < (4 if weight >= 8 else 5): continue
            fill = 1.0 if n == size else n / size if n < size else 0.95
            if best is None or (weight * fill, key) > best: best = (weight * fill, key)
        if best is None: break
        key = best[1]; members = [i for i in sorted(unplaced) if key in F[i]]
        # pull in the rest of any connecting art a member is part of
        for i in list(members):
            for k in F[i]:
                if k.startswith('art:'): members += [j for j in sorted(unplaced) if k in F[j] and j not in members]
        # more than a page: split into balanced pages in generation order, bundles kept whole
        k = -(-len(members) // size)
        def gen_of(b): return min((min(S[sp][3] for sp in by_id[i].get('species') or ['mew']), S[(by_id[i].get('species') or ['mew'])[0]][0]) for i in b)
        chunks, cur, target = [], [], len(members) / k
        for b in sorted(bundles(members), key=gen_of):
            if cur and (len(cur) + len(b) > size or (len(cur) >= target and len(chunks) < k - 1)): chunks.append(cur); cur = []
            cur += b
        chunks.append(cur)
        unplaced -= set(members)
        for ch in chunks: pages.append(dict(key=key, cards=list(ch), filler=[]))

    # Phase 2: what's left joins the page it fits best (strongest matches first), while there is room: first only
    # where it shares more than a region, then anywhere it shares something at all.
    for floor in (2, 0.5):
        while unplaced:
            best = None
            for b in bundles(sorted(unplaced)):
                for pg in pages:
                    # a weak match only joins a loose page (a type or a region), never a line, group or series it isn't part of
                    strict = floor < 2 and (pg['key'] or '').startswith(('fam:', 'grp:', 'set:')) and not all(pg['key'] in F[i] for i in b)
                    if len(pg['cards']) + len(b) <= size and not strict:
                        v = page_sim(b, pg['cards'])
                        if v >= floor and (best is None or v > best[0]): best = (v, b, pg)
            if best is None: break
            _, b, pg = best; pg['cards'] += b; pg['filler'] += b; unplaced -= set(b)

    # Phase 3: underfull pages that fit together merge (most alike first); leftovers make pages by similarity.
    merged = True
    while merged:
        merged = False
        small = [p for p in pages if len(p['cards']) < size]
        pairs = [(page_sim(a['cards'], b['cards']), a, b) for x, a in enumerate(small) for b in small[x + 1:] if len(a['cards']) + len(b['cards']) <= size]
        if pairs:
            _, a, b = max(pairs, key=lambda t: t[0])
            a['cards'] += b['cards']; a['filler'] += b['filler']; a['also'] = a.get('also', []) + [b['key']] + b.get('also', []); pages.remove(b); merged = True
    rest = sorted(unplaced)
    while rest:
        seed = rest.pop(0); page = [seed]
        while len(page) < size and rest:
            nxt = max(rest, key=lambda i: page_sim([i], page)); page.append(nxt); rest.remove(nxt)
        pages.append(dict(key=None, cards=page, filler=[]))

    # Phase 4: a binder shouldn't be mostly gaps. While there are more pages than the cards need (+1 for slack),
    # break up the weakest small page and rehome its bundles where they fit best; stop if they can't all move.
    target = -(-len(by_id) // size) + 1
    while len(pages) > target:
        cands = sorted((p for p in pages if len(p['cards']) < size), key=lambda p: (len(p['cards']), p['key'] is not None))
        moved = False
        for victim in cands:
            others = [p for p in pages if p is not victim]
            room = {id(p): size - len(p['cards']) for p in others}
            plan, ok = [], True
            for b in sorted(bundles(victim['cards']), key=len, reverse=True):
                fits = [p for p in others if room[id(p)] >= len(b)]
                if not fits: ok = False; break
                # the page it is most like; a line, group or series it isn't part of only if it is strongly like it
                def fit(p):
                    v = page_sim(b, p['cards'])
                    loose = not (p['key'] or '').startswith(('fam:', 'grp:', 'set:')) or all(p['key'] in F[i] for i in b)
                    return (loose or v >= 2, v)
                dest = max(fits, key=fit)
                room[id(dest)] -= len(b); plan.append((b, dest))
            if ok:
                for b, dest in plan: dest['cards'] += b; dest['filler'] += b
                pages.remove(victim); moved = True; break
        if not moved: break

    for pg in pages:
        cs = [by_id[i] for i in pg['cards']]
        pg['theme'] = pg.get('pinned') or title_for(pg, cs, F)
        pg['cards'] = order(pg['cards'], F, by_id)
    return pages


def title_for(pg, cs, F):
    """Named for what every card on the page shares, else its theme (and the themes merged into it)."""
    common = set.intersection(*(set(F[c['id']]) for c in cs)) - {k for k in F[cs[0]['id']] if k.startswith(('lang:', 'art:'))}
    grp = sorted((k for k in common if k.startswith('grp:')), key=lambda k: -F[cs[0]['id']][k])
    typ = [k for k in common if k.startswith('type:')]
    if pg.get('filler') or pg.get('also'):
        if grp and typ and grp[0] == 'grp:starter': return typ[0][5:].title() + ' starters'
        if grp: return theme_title(grp[0], cs)
        if typ: return theme_title(typ[0], cs)
        names = [theme_title(k, cs) for k in [pg['key']] + pg.get('also', []) if k]
        fill = [c for c in cs if c['id'] in pg['filler']]
        if fill and pg['key']:      # name the fillers too when they hang together (e.g. a second family)
            shared = set.intersection(*(set(F[c['id']]) for c in fill)) - {k for k in common}
            shared = sorted((k for k in shared if k.startswith(('fam:', 'grp:', 'type:'))), key=lambda k: -F[fill[0]['id']][k])
            if shared and len(fill) > 1: names.append(theme_title(shared[0], fill))
        names = list(dict.fromkeys(names))
        if len(names) == 2 and all(n.endswith(' line') for n in names): return names[0][:-5] + ' & ' + names[1][:-5] + ' lines'
        return ' & '.join(names) if names else 'Odds and ends'
    return theme_title(pg['key'], cs) if pg['key'] else 'Odds and ends'


def order(ids, F, by_id):
    """Bundles together; families in stage order; then by dex number."""
    def first_dex(i):
        sp = by_id[i].get('species') or []
        return min((S[s][0] for s in sp), default=999)
    def fam(i):
        ks = [k for k in F[i] if k.startswith('art:')] or [k for k in F[i] if k.startswith('fam:')]
        return ks[0] if ks else i
    fam_dex = defaultdict(lambda: 9999)
    for i in ids: fam_dex[fam(i)] = min(fam_dex[fam(i)], first_dex(i))
    def stage(i): return min((STAGE.get(s, 0) for s in by_id[i].get('species') or []), default=9)
    return sorted(ids, key=lambda i: (fam_dex[fam(i)], fam(i), stage(i), first_dex(i), i))


def load(collection):
    """Merge the collection's own species entries into the table; returns the cards."""
    for name, row in collection.get('species', {}).items(): S[name] = tuple(row)
    return collection['cards']


def check(cards):
    """Problems the admin should see: unknown species, duplicate ids, unknown trainers."""
    out, seen = [], set()
    for c in cards:
        if c['id'] in seen: out.append(f"{c['id']}: duplicate id")
        seen.add(c['id'])
        for s in c.get('species') or []:
            if s not in S: out.append(f"{c['id']} {c['name']}: unknown species '{s}' (add it under \"species\")")
        if c.get('trainer') and c['trainer'] not in TRAINERS: out.append(f"{c['id']}: unknown trainer '{c['trainer']}'")
        if not (c.get('species') or c.get('trainer') or c.get('art') or c.get('stadium')): out.append(f"{c['id']} {c['name']}: no species or trainer")
    return out


if __name__ == '__main__':
    data = json.load(open(sys.argv[1], encoding='utf-8'))
    for w in check(load(data)): print('!', w)
    pages = sort_pages(data['cards'])
    byid = {c['id']: c for c in data['cards']}
    for n, p in enumerate(pages, 1):
        print(f"\nPage {n}: {p['theme']}  [{p['key']}]")
        for r in range(0, len(p['cards']), 3):
            print('   ' + ' | '.join(f"{byid[i]['name']}{'*' if i in p['filler'] else ''}" for i in p['cards'][r:r + 3]))
    if len(sys.argv) > 2:
        json.dump(dict(pages=pages), open(sys.argv[2], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
