#!/usr/bin/env python3
"""Rebuild the site article (index.html) from the Live doc artifact.

Usage: python3 tools/live-sync.py live.html   (the Live artifact's saved page)
       python3 tools/live-sync.py live.json   (its block list alone)

The block list is the JSON in the page's <script id="draft">:
[{"t": kind, "h": inner html, "s": 1 if shaded}, ...].

Only the article itself is replaced: the title, subtitle and author in the
article header, and every section of the article body. Everything else in
index.html (styles, scripts, contents, endnotes, footer) is left as it is.

The doc and the site differ in places, and this is where they are bridged:
- the doc's Heading (h1) starts a top-level section; a Section heading (h2)
  does too until the first Heading, and after it is a subsection (h3)
- sections keep the ids they already have on the site, matched by heading
  text, so links into the article keep working; new ones get a slug
- headings drop the bold and italics the doc gives them, and an ampersand
  in a heading gets the site's lighter ampersand
- the title is set on two lines, broken after its first "of"
- the author keeps the site's link to the author's page
- keywords (kw) become the overview's keywords line
- a section headed Contents is left out of the sidebar contents menu and
  the Overviews page
- list items (li, li2) become dash lists, sub-items nested
- a quotation (quote) becomes a blockquote
- a group label (rev) and the items after it, to the next label or to a
  heading above the group's own headings, become an indented group with
  the label running down its left side
- a paragraph that starts "See also:" is set apart, as a pointer elsewhere
- a paragraph that says only "Forthcoming" becomes a label for what is to come
- an entry in the Contents list that names a heading on the page links to it
- an arrow between two terms in a heading is set larger
- outside links open in a new tab, as they do elsewhere on the site
- the sections shaded in the doc that follow the Overview, one after
  another, join it in its band; other shading has no counterpart on the
  site and is ignored (the Overview has its band regardless)
"""
import html
import json
import re
import sys

ARTICLE = 'index.html'

ARROW = ('<svg viewBox="0 0 28 28" fill="none" stroke="currentColor" stroke-width="1" stroke-linejoin="round">\n'
         '                <polygon points="14,19.469 21.031,8.531 14,11.813 6.969,8.531"/>\n'
         '              </svg>')


def text_of(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h))).strip()


def key(h):
    return text_of(h).lower()


def slug(h):
    return re.sub(r'[^a-z0-9]+', '-', key(h).replace('&', ' ')).strip('-') or 'section'


ROLES = ('Constraint', 'Bypass', 'Affordance', 'Transition')

# the framework drawn once, above its group (whose four terms, in columns,
# label it): a line held beneath a hatched
# ceiling (the constraint, an upper bound) slips past its end and climbs above
# it (the bypass), opens out (the affordance) and runs on at a new level (the
# transition), the old ceiling left behind as a dotted line; an arrowhead
# ends each stage. Each stage is linked to its column in the group below:
# pointing at either brings both into focus (the script at the end of the
# article page)
CHAIN_DIAGRAM = """<div class="chain-diagram">
  <div class="chain-diagram-body">
    <svg viewBox="0 0 760 56" preserveAspectRatio="none" focusable="false" aria-hidden="true">
      <defs><pattern id="chain-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6"/></pattern></defs>
      <line class="ghost" x1="176" y1="27" x2="740" y2="27"/>
      <g class="chain-stage" data-stage="0">
        <rect class="hit" fill="transparent" x="0" y="-12" width="190" height="72"/>
        <rect class="ceiling" x="0" y="22" width="176" height="10"/>
        <line x1="0" y1="42" x2="156" y2="42"/>
        <path class="head" d="M144,36 L156,42 L144,48"/>
      </g>
      <g class="chain-stage" data-stage="1">
        <rect class="hit" fill="transparent" x="190" y="-12" width="190" height="72"/>
        <path d="M156,42 C192,42 184,12 214,12"/>
        <line x1="214" y1="12" x2="380" y2="12"/>
        <path class="head" d="M368,6 L380,12 L368,18"/>
      </g>
      <g class="chain-stage" data-stage="2">
        <rect class="hit" fill="transparent" x="380" y="-12" width="190" height="72"/>
        <polygon class="cone" points="380,12 550,-7.4 550,20.3"/>
        <line class="faint" x1="380" y1="12" x2="550" y2="-7.4"/>
        <line class="faint" x1="380" y1="12" x2="550" y2="20.3"/>
        <line x1="380" y1="12" x2="550" y2="2"/>
        <path class="head" d="M538,-4 L550,2 L538,8"/>
      </g>
      <g class="chain-stage" data-stage="3">
        <rect class="hit" fill="transparent" x="570" y="-12" width="190" height="72"/>
        <polygon class="cone" points="550,-7.4 748,-30 748,30 550,20.3"/>
<line class="faint" x1="550" y1="-7.4" x2="748" y2="-30"/>
<line class="faint" x1="550" y1="20.3" x2="748" y2="30"/>
<line class="bold" x1="550" y1="2" x2="748" y2="2"/>
        <path class="bold" d="M740,-4 L752,2 L740,8"/>
      </g>
    </svg>
  </div>
</div>"""


def heading_html(h, roles=False):
    t = html.escape(text_of(h), quote=False)
    t = t.replace(' &amp; ', ' <span class="amp">&amp;</span> ')
    # a chain of terms with arrows between, as in "Constraint → Bypass →
    # Affordance → Transition": each arrow set larger, and kept with the term
    # after it, so a line breaks only before an arrow
    parts = t.split(' → ')
    if len(parts) == 1:
        return t
    if roles and len(parts) == len(ROLES):
        # (a pair's four terms, each under its role in the framework, with an
        # arrow between each and the next)
        # (each arrow kept with the step after it, so a line breaks before one)
        steps = ['<span class="chain-step"><span class="chain-role">%s</span><span class="chain-term">%s</span></span>' % (r, p)
                 for r, p in zip(ROLES, parts)]
        return '<span class="chain-row">%s</span>' % (steps[0] + ''.join(
            '<span class="chain-link"><span class="arrow">→</span>%s</span>' % s for s in steps[1:]))
    return '<span class="chain-part">%s</span>' % parts[0] + ''.join(
        ' <span class="chain-part"><span class="arrow">→</span>&nbsp;%s</span>' % p for p in parts[1:])


def inline(h):
    # outside links open in a new tab
    return re.sub(r'<a href="(https?:[^"]*)">', r'<a href="\1" target="_blank" rel="noopener">', h.strip())


def is_forthcoming(item):
    """A paragraph that says only "Forthcoming", in plain text (it also closes
    a group); in italics it stays body text."""
    return item[0] == 'p' and '<' not in item[1] and text_of(item[1]).strip().strip('()').lower() == 'forthcoming'


def emit(items, I, in_group=False):
    """The lines of HTML for a run of a section's items, indented by I."""
    out, j, band, top = [], 0, False, False
    while j < len(items):
        t, v = items[j]
        out.append('')
        # the framework, from its four-part heading to the last of the
        # transitions it runs through, in a band of its own
        if band and (t == 'hr' or is_forthcoming((t, v)) or (t == 'h' and v[0] <= 4)):
            if top:
                out.append(I + '</div>')
                top = False
            out.append(I + '</div>')
            out.append('')
            band = False
        if t == 'h' and not in_group and v[0] == 4 and len(v[2].split(' → ')) == 4:
            # (and its top, to the end of the framework, in a darker band)
            out.append(I + '<div class="in-band cbat-band">')
            out.append(I + '<div class="cbat-top">')
            band = top = True
        if t == 'rev':
            # a group label: a header over the items after it, to the next
            # label or to a heading above the group's own
            k = j + 1
            first = next((x[1][0] for x in items[k:] if x[0] == 'h'), None)
            while k < len(items) and items[k][0] != 'rev' and items[k][0] != 'hr' and not is_forthcoming(items[k]) and not (items[k][0] == 'h' and first and items[k][1][0] < first):
                k += 1
            if text_of(v).strip() == 'Framework':
                out.extend(I + l for l in CHAIN_DIAGRAM.split('\n'))
            out.append(I + '<div class="rev-group">')
            # (in the margin to its left, a mark: a dash for the framework,
            # and for each transition as many chevrons as its number)
            if text_of(v).strip() == 'Framework':
                mark = '&mdash;'
            else:
                mark = '&gt;' * (1 + sum(1 for x in items[:j] if x[0] == 'rev' and text_of(x[1]).strip() != 'Framework'))
            out.append(I + '  <p class="rev-label"><span class="rev-mark" aria-hidden="true">%s</span><span>%s</span></p>' % (mark, html.escape(text_of(v), quote=False)))
            # (the paragraphs before the group's first heading introduce it)
            body = items[j + 1:k]
            while body and body[0][0] == 'p':
                out.append(I + '  <p class="rev-intro">%s</p>' % inline(body[0][1]))
                body = body[1:]
            out.append(I + '  <div class="rev-body">')
            if text_of(v).strip() == 'Framework':
                # (the framework's terms side by side, one to a column, in
                # line with the drawing above, each after the first led in by
                # an arrow)
                cols = []
                for it in body:
                    if it[0] == 'h' or not cols:
                        cols.append([])
                    cols[-1].append(it)
                out.append(I + '    <div class="framework-grid">')
                for n, col in enumerate(cols):
                    out.append(I + '      <div class="framework-col">')
                    if n:
                        out.append(I + '        <span class="arrow" aria-hidden="true">→</span>')
                    out.extend(l for l in emit(col, I + '        ') if l)
                    out.append(I + '      </div>')
                out.append(I + '    </div>')
            else:
                out.extend(l for l in emit(body, I + '    ', True) if l)
            out.append(I + '  </div>')
            out.append(I + '</div>')
            if top and text_of(v).strip() == 'Framework':
                out.append(I + '</div>')
                top = False
            j = k
            continue
        if t == 'h':
            level, sid, h = v
            out.append(I + '<h%d id="%s"><a class="heading-link" href="#%s">%s</a></h%d>' % (level, sid, sid, heading_html(h, in_group), level))
        elif t == 'quote':
            out.append(I + '<blockquote><p>%s</p></blockquote>' % inline(v))
        elif t == 'kw':
            out.append(I + '<p class="overview-keywords">%s</p>' % inline(v))
        elif t == 'hr':
            out.append(I + '<hr class="article-rule">')
        elif t in ('li', 'li2'):
            # a run of list items, sub-items nested in the item before them
            lines, open_item, open_sub = [I + '<ul class="dash-list live-list">'], False, False
            while j < len(items) and items[j][0] in ('li', 'li2'):
                lt, lh = items[j]
                if lt == 'li':
                    if open_sub:
                        lines.append(I + '    </ul>'); lines.append(I + '  </li>'); open_sub = False
                    elif open_item:
                        lines[-1] += '</li>'
                    lines.append(I + '  <li>' + inline(lh)); open_item = True
                else:
                    if not open_item:
                        lines.append(I + '  <li>'); open_item = True
                    if not open_sub:
                        lines.append(I + '    <ul class="dash-list live-sub">'); open_sub = True
                    lines.append(I + '      <li>%s</li>' % inline(lh))
                j += 1
            if open_sub:
                lines.append(I + '    </ul>'); lines.append(I + '  </li>')
            else:
                lines[-1] += '</li>'
            lines.append(I + '</ul>')
            out.extend(lines)
            continue
        elif is_forthcoming((t, v)):
            # a paragraph that says only "Forthcoming": a label marking what is still to come
            out.append(I + '<p class="forthcoming"><span>Forthcoming</span></p>')
        elif text_of(v).startswith('See also:'):
            # a pointer to elsewhere on the site, set apart from the text
            out.append(I + '<p class="see-also">%s</p>' % inline(v))
        else:
            body = inline(v)
            # (a pair's paragraph, a sentence for each part of the heading
            # above it: each sentence marked, to be brought into focus with
            # its part)
            prev = items[j - 1] if j else None
            if in_group and prev and prev[0] == 'h' and len(prev[1][2].split(' → ')) == 4:
                sents = re.split(r'(?<=[.!?])\s+(?=[A-Z])', body)
                if len(sents) == 4:
                    body = ' '.join('<span class="part-sent">%s</span>' % x for x in sents)
            out.append(I + '<p>%s</p>' % body)
        j += 1
    if top:
        out.append(I + '</div>')
    if band:
        out.append(I + '</div>')
    return out


def main(path):
    raw = open(path, encoding='utf-8').read()
    if raw.lstrip().startswith('<'):
        m = re.search(r'<script type="application/json" id="draft">(.*?)</script>', raw, re.S)
        if not m:
            sys.exit('No <script id="draft"> block list in ' + path)
        raw = m.group(1)
    blocks = json.loads(raw)
    if not any(b.get('t') == 'title' for b in blocks):
        sys.exit('The block list has no title; refusing to rebuild the article from it')
    site = open(ARTICLE, encoding='utf-8').read()

    # the ids headings already have on the site, by heading text
    known = {}
    for m in re.finditer(r'<h[23][^>]*>\s*<a class="heading-link" href="#([^"]+)">(.*?)</a>', site, re.S):
        known.setdefault(key(m.group(2)), m.group(1))
    known.setdefault('overview', 'overview')

    head = {b['t']: b['h'] for b in blocks if b['t'] in ('title', 'subtitle', 'author') and b['h']}
    body = [b for b in blocks if b['t'] not in ('title', 'subtitle', 'author')]

    # sections: [{id, title, items: [(kind, html)]}]
    sections, seen_h1, used = [], False, set()

    def new_section(title):
        sid = known.get(key(title)) or slug(title)
        base, n = sid, 2
        while sid in used:
            sid, n = '%s-%d' % (base, n), n + 1
        used.add(sid)
        sections.append({'id': sid, 'title': title, 'items': [], 's': False})

    for b in body:
        t, h = b['t'], b.get('h', '')
        if t != 'hr' and not text_of(h):
            continue
        if t == 'h1' or (t == 'h2' and not seen_h1):
            seen_h1 = seen_h1 or t == 'h1'
            new_section(h)
            sections[-1]['s'] = bool(b.get('s'))
            continue
        if not sections:
            new_section('Introduction')
        if t in ('h2', 'h3', 'h4'):
            level = {'h2': 3, 'h3': 4, 'h4': 5}[t] if seen_h1 else {'h2': 3, 'h3': 3, 'h4': 4}[t]
            sid = known.get(key(h)) or slug(h)
            base, n = sid, 2
            while sid in used:
                sid, n = '%s-%d' % (base, n), n + 1
            used.add(sid)
            sections[-1]['items'].append(('h', (level, sid, h)))
        else:
            sections[-1]['items'].append((t, h))

    # the shaded sections straight after the Overview join its band
    band, k = set(), 1
    if sections and sections[0]['id'] == 'overview':
        while k < len(sections) and sections[k]['s']:
            band.add(sections[k]['id']); k += 1
    band_alt = {sid: n % 2 == 0 for n, sid in enumerate(s['id'] for s in sections[1:k])}

    # the article's contents list: each entry that names a heading on the
    # page links to it (entries for sections not yet written stay as text)
    ids = {}
    for sec in sections:
        ids.setdefault(key(sec['title']), sec['id'])
        for t, v in sec['items']:
            if t == 'h':
                ids.setdefault(key(v[2]), v[1])
    for sec in sections:
        if key(sec['title']) != 'contents':
            continue
        for n, (t, v) in enumerate(sec['items']):
            if t in ('li', 'li2') and '<a ' not in v and key(v) in ids and ids[key(v)] != sec['id']:
                sec['items'][n] = (t, '<a href="#%s">%s</a>' % (ids[key(v)], v.strip()))

    I = ' ' * 14
    out = []
    for i, s in enumerate(sections):
        nxt = sections[i + 1]['id'] if i + 1 < len(sections) else None
        # the article's own contents list stays out of the sidebar menu
        off = ' data-toc="off"' if key(s['title']) == 'contents' else ''
        # every other one a shade darker, as the doc alternates them
        cls = (' class="in-band band-alt"' if band_alt.get(s['id']) else ' class="in-band"') if s['id'] in band else ''
        out.append('            <section id="%s"%s%s>' % (s['id'], cls, off))
        if s['id'] == 'overview' and nxt:
            out.append(I + '<button class="next-screen next-screen-overview" type="button" data-target="%s" aria-label="Continue to the next section">' % nxt)
            out.append('                ' + ARROW)
            out.append(I + '</button>')
            out.append('')
        out.append(I + '<h2><a class="heading-link" href="#%s">%s</a></h2>' % (s['id'], heading_html(s['title'])))
        out.extend(emit(s['items'], I))
        out.append('            </section>')
        out.append('')
    new_body = '\n'.join(out).rstrip() + '\n'

    start = site.index('<div class="article-body">')
    end = site.index('</article>')
    end = site.rindex('</div>', start, end)
    site = site[:start] + '<div class="article-body">\n' + new_body + '          ' + site[end:]

    # the site's title may run on past the doc's (a further line set on the
    # site itself): left as it is while it begins with the doc's title
    cur = re.search(r'<h1 class="article-title"><a class="heading-link title-top" href="#">(.*?)</a></h1>', site, re.S)
    if 'title' in head and cur and key(cur.group(1)).startswith(key(head['title'])):
        del head['title']
    if 'title' in head:
        t = text_of(head['title'])
        m = re.match(r'(.*?\bof)\s+(.+)$', t)
        parts = [m.group(1), m.group(2)] if m else [t]
        lines = ' '.join('<span class="title-line">%s</span>' % html.escape(p, quote=False) for p in parts)
        site = re.sub(r'(<h1 class="article-title"><a class="heading-link title-top" href="#">).*?(</a></h1>)',
                      lambda m: m.group(1) + lines + m.group(2), site, count=1, flags=re.S)
    if 'subtitle' in head:
        site = re.sub(r'(<p class="article-subtitle">).*?(</p>)',
                      lambda m: m.group(1) + inline(head['subtitle']) + m.group(2), site, count=1, flags=re.S)
    # (the author line is the site's own when it says more than the name, as
    # "Part of ... by ..." with a status beside it: only a bare name is set)
    if 'author' in head:
        site = re.sub(r'(<p class="article-author"><a class="author-link"[^>]*>)[^<]*(</a></p>)',
                      lambda m: m.group(1) + html.escape(text_of(head['author']), quote=False) + m.group(2), site, count=1, flags=re.S)
    # the header's arrow continues to the first section
    if sections:
        site = re.sub(r'(<button class="next-screen" type="button" data-target=")[^"]*(")',
                      lambda m: m.group(1) + sections[0]['id'] + m.group(2), site, count=1)

    open(ARTICLE, 'w', encoding='utf-8').write(site)
    print('%d sections: %s' % (len(sections), ', '.join(s['id'] for s in sections)))


if __name__ == '__main__':
    main(sys.argv[1])
