"""Build unseen: data.json + style.css + app.js + sketch.svg + fonts/ + logos/ -> dist/index.html (+ dist/_headers).

    python3 build.py            production page with the CSP meta tag
    python3 build.py --preview  same page without the CSP meta tag (for preview hosts that inject their own scripts)

Everything ends up in one self-contained HTML file. No request ever leaves the page:
logos and fonts are inlined as data: URIs, and the CSP only allows this file's own hashed script and style.

Works without JavaScript: pages switch with :target, picks and filters are checkboxes/radios read by :has().
JavaScript adds the live count, picks saved in the URL hash (#use-...), copy plan, receipts checks and motion.
"""
import base64, hashlib, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).parent
PREVIEW = "--preview" in sys.argv
d = json.loads((ROOT / "data.json").read_text())


# ---------- keep lists alphabetical, so new entries land in the right place on their own ----------
def abc(x):
    """Sort key: case-insensitive, numbers before letters, placeholders ("pick") last."""
    n = str(x).casefold().strip()
    return (" pick" in n or n.startswith("pick"), n)


def by_name(items, key="name"):
    return sorted(items, key=lambda i: abc(i.get(key) or i.get("label", "")))


# categories: most useful first, in the order listed in data.json "category_order"; anything not listed goes after, A-Z
_rank = {cid: i for i, cid in enumerate(d.get("category_order", []))}
d["categories"] = sorted(by_name(d["categories"]), key=lambda c: _rank.get(c["id"], len(_rank)))
for _c in d["categories"]:
    _c["apps"] = by_name(_c["apps"])
    _c["alts"] = sorted(by_name(_c["alts"]), key=lambda a: (not a.get("pick"), bool(a.get("flag"))))  # staff picks first, not-recommended last
d["extensions"] = by_name(d["extensions"])
for _x in d["extensions"]:
    _x["items"] = by_name(_x["items"])
d["swaps"] = by_name(d.get("swaps", []), "from")
d["tools"] = by_name(d.get("tools", []))
d["settings"] = by_name(d.get("settings", []), "platform")
d["brokers"] = by_name(d.get("brokers", []))
CONCERNS = d.get("concerns", {})
# left in the order written on purpose: maxsetup (a step-by-step stack), monitor.watch, monitor.log (newest first)
site = d["site"]
e = lambda s: html.escape(str(s), quote=True)
b64 = lambda p: base64.b64encode(Path(p).read_bytes()).decode()
MIME = {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
SRC = {"open": "Open source", "closed": "Closed source", "mixed": "Partly open", "available": "Source available"}
HOST = {"offline": "Offline", "selfhost": "Self-host", "canselfhost": "Can self-host"}
REV = site["reviewed"]
SAFE = re.compile(r"^[a-z0-9]+$")
RESERVED = {"max", "use"}


def find(folder, name):
    """Look in the folder first, then the repo root (files uploaded loose on GitHub end up there)."""
    for base in (ROOT / folder, ROOT):
        if (base / name).is_file():
            return base / name
    return None

# ---------- logos: each file is embedded once as a CSS class, then reused ----------
logo_css, logo_seen = [], {}


def logo(lid):
    if not lid:
        return ""
    if lid not in logo_seen:
        cls = ""
        for stem in (lid, lid + "-tile"):
            for x in MIME:
                p = find("logos", f"{stem}{x}")
                if p:
                    cls = re.sub(r"[^a-z0-9]", "", lid)
                    logo_css.append(f".L-{cls}{{background-image:url(data:{MIME[x]};base64,{b64(p)})}}")
                    if stem.endswith("-tile"):
                        logo_css.append(f".L-{cls}{{background-size:cover}}")
                    break
            if cls:
                break
        logo_seen[lid] = cls
    cls = logo_seen[lid]
    return f'<span class="lg L-{cls}" aria-hidden="true"></span>' if cls else ""


GOV = d.get("gov", {})

def seetip(ap):
    """App name chip with a hover/tap card: what it sees, what governments get, its track record, sources."""
    aid = ap["id"]
    sees = ap.get("sees") or [ap.get("collects", "")]
    cg = GOV.get(ap["by"]) or {}
    gov = [x for x in (ap.get("gov"), cg.get("text")) if x]
    srcs = list(ap.get("sources", []))
    if cg.get("source") and cg["source"] not in srcs:
        srcs.append(cg["source"])
    body = f'<b>what {e(ap["name"])} sees</b><span class="ls">' + "".join(f'<span class="li">{e(x)}</span>' for x in sees) + '</span>'
    if ap.get("detail"):
        body += f'<span class="dt">{e(ap["detail"])}</span>'
    if gov:
        body += '<b class="h2">handed to governments</b>' + "".join(f'<span class="dt">{e(x)}</span>' for x in gov)
    if ap.get("history"):
        body += '<b class="h2">track record</b><span class="ls">' + "".join(
            f'<span class="hy"><i>{e(y)}</i>{e(t)}</span>' for y, t in ap["history"]) + '</span>'
    if srcs:
        body += '<span class="sr">' + "".join(f'<a href="{e(u)}">{e(t)} →</a>' for t, u in srcs) + '</span>'
    return (f'<span class="why sw" tabindex="0" aria-describedby="st-{aid}">{e(ap["name"])}'
            f'<span class="tip" role="tooltip" id="st-{aid}">{body}</span></span>')

def status(src):
    return f'<p class="st"><span class="{"ok" if src == "open" else ""}">{e(SRC.get(src, ""))}</span><span>Checked {REV}</span></p>'


def tags(items, extra=""):
    return f'<p class="tg">{"".join(f"<span>{e(t).capitalize()}</span>" for t in items if t)}{extra}</p>'


def link(name, url, ref=None):
    if ref:
        return f'<a href="{e(ref)}" rel="sponsored noreferrer noopener">{e(name)}</a>'
    if url and url != "#":
        return f'<a href="{e(url)}" rel="noreferrer noopener">{e(name)}</a>'
    return f'<span>{e(name)}</span>'


REFTAG = '<span class="ref" title="Referral link. It never changes what is listed, and nothing here tracks the click.">Referral</span>'

ICONS = {'browser': '<circle cx="8" cy="8" r="6.2"/><path d="M1.8 8h12.4M8 1.8c2 2 2 10.4 0 12.4M8 1.8c-2 2-2 10.4 0 12.4"/>', 'vpn': '<path d="M8 1.8l5.2 2v4c0 3.2-2.3 5.4-5.2 6.4-2.9-1-5.2-3.2-5.2-6.4v-4z"/>', 'search': '<circle cx="7" cy="7" r="4.6"/><path d="M10.4 10.4l3.6 3.6"/>', 'email': '<rect x="2" y="3.5" width="12" height="9" rx="1.6"/><path d="M2.4 4.4L8 8.8l5.6-4.4"/>', 'messaging': '<path d="M2.5 4.2c0-1 .8-1.7 1.7-1.7h7.6c1 0 1.7.8 1.7 1.7v5c0 1-.8 1.7-1.7 1.7H6.5L3.8 13v-2.1c-.8-.2-1.3-.9-1.3-1.7z"/>', 'passwords': '<circle cx="5.5" cy="10.5" r="3"/><path d="M7.6 8.4L13.5 2.5M11.5 4.5l1.6 1.6M10 6l1.2 1.2"/>', 'storage': '<path d="M4.6 12.5a3 3 0 01-.4-6 4 4 0 017.6-1 3.2 3.2 0 01.2 7z"/>', 'photos': '<rect x="2" y="3" width="12" height="10" rx="1.8"/><circle cx="5.8" cy="6.6" r="1.2"/><path d="M2.4 11.4l3.6-3 2.8 2.4 2-1.6 2.8 2.4"/>', 'phone': '<rect x="4.5" y="1.8" width="7" height="12.4" rx="1.6"/><path d="M7 12h2"/>', 'desktop': '<rect x="1.8" y="2.6" width="12.4" height="8.4" rx="1.4"/><path d="M5.5 13.6h5M8 11v2.6"/>', 'twofa': '<rect x="3.4" y="7" width="9.2" height="7" rx="1.6"/><path d="M5.4 7V5.2a2.6 2.6 0 015.2 0V7"/>', 'docs': '<path d="M4 1.8h5.4L12.6 5v8.8c0 .2-.2.4-.4.4H4c-.2 0-.4-.2-.4-.4V2.2c0-.2.2-.4.4-.4z"/><path d="M9.2 1.8V5.2h3.4M5.8 8.4h4.4M5.8 10.8h4.4"/>', 'notes': '<rect x="3" y="2" width="10" height="12" rx="1.6"/><path d="M5.6 5.6h4.8M5.6 8h4.8M5.6 10.4h3"/>', 'calendar': '<rect x="2.2" y="3" width="11.6" height="11" rx="1.6"/><path d="M2.2 6.4h11.6M5.4 1.8v2.4M10.6 1.8v2.4"/>', 'maps': '<path d="M1.8 3.6l4-1.6 4.4 1.8 4-1.6v10.2l-4 1.6-4.4-1.8-4 1.6z"/><path d="M5.8 2v10.2M10.2 3.8V14"/>', 'keyboard': '<rect x="1.6" y="4" width="12.8" height="8" rx="1.4"/><path d="M4 6.6h.1M6.4 6.6h.1M8.8 6.6h.1M11.2 6.6h.1M5 9.4h6"/>', 'ai': '<path d="M8 1.8l1.6 4.6 4.6 1.6-4.6 1.6L8 14.2l-1.6-4.6L1.8 8l4.6-1.6z"/>', 'home': '<path d="M2.4 7.4L8 2.6l5.6 4.8V13c0 .3-.3.6-.6.6H3c-.3 0-.6-.3-.6-.6z"/><path d="M6.4 13.6V9.8h3.2v3.8"/>', 'media': '<rect x="1.8" y="3" width="12.4" height="10" rx="1.6"/><path d="M6.6 5.8v4.4L10.4 8z"/>', 'torrents': '<path d="M8 2v8.4M4.6 7.2L8 10.6l3.4-3.4M2.6 13.4h10.8"/>', 'sharing': '<path d="M14 2L1.8 7l5 1.6L8.6 14z"/><path d="M14 2L6.8 8.6"/>', 'code': '<path d="M5.4 4.4L2 8l3.4 3.6M10.6 4.4L14 8l-3.4 3.6M9 2.8L7 13.2"/>', 'leaks': '<path d="M2.4 6.4v3.2h2.4l5 3V3.4l-5 3z"/><path d="M12 5.6c.8.8.8 4 0 4.8"/>', 'dns': '<path d="M1.8 6.2a9 9 0 0112.4 0M4 8.6a6 6 0 018 0M6.2 11a3 3 0 013.6 0"/><circle cx="8" cy="13.2" r=".6"/>', 'cars': '<path d="M2.4 10.6V8.4l1.4-3.4c.2-.5.7-.8 1.2-.8h6c.5 0 1 .3 1.2.8l1.4 3.4v2.2"/><rect x="1.8" y="8.2" width="12.4" height="3.6" rx="1"/><circle cx="4.8" cy="12.6" r="1"/><circle cx="11.2" cy="12.6" r="1"/>', 'all': '<rect x="2" y="2" width="5" height="5" rx="1.2"/><rect x="9" y="2" width="5" height="5" rx="1.2"/><rect x="2" y="9" width="5" height="5" rx="1.2"/><rect x="9" y="9" width="5" height="5" rx="1.2"/>'}
def icon(k):
    return f'<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS.get(k, ICONS["all"])}</svg>'

# ---------- switch: alternatives grouped by category ----------
groups, side_cats, side_apps, pick_css = [], [], [], []
total = 0
fno = 0
for c in d["categories"]:
    alts = [a for a in c["alts"] if not a.get("link")]
    n_ok = sum(1 for a in alts if not a.get("flag"))
    if not alts:
        continue
    cid = c["id"]
    assert SAFE.match(cid), cid
    side_cats.append(f'<li><label><input type="radio" name="cat" id="c-{cid}" class="vh">{icon(cid)}<span>{e(c["name"])}</span><i>{n_ok}</i></label></li>')
    pick_css.append(f"body:has(#c-{cid}:checked) #list .grp:not([data-cat={cid}]){{display:none!important}}")
    cols = []
    who = []
    for ap in c["apps"]:
        aid = ap["id"]
        assert SAFE.match(aid) and aid not in RESERVED, aid
        side_apps.append((abc(ap["name"]), f'<label><input type="checkbox" class="pick vh" id="p-{aid}" data-a="{aid}" data-cat="{cid}" data-n="{e(ap["name"])}" data-by="{e(ap["by"])}" data-s="{e((ap.get("sees") or [ap.get("collects","")])[0])}"><span>{e(ap["name"])}</span></label>'))
        pick_css.append(f"body:has(#p-{aid}:checked) #list .grp[data-cat={cid}]{{display:grid}}")
        pick_css.append(f"body:has(#p-{aid}:checked) .col li[data-a={aid}]{{display:flex}}")
        cols.append(f'<li data-a="{aid}"><b>{e(ap["name"])}</b> <span class="by">{e(ap["by"].lower())} sees:</span> <span class="rd" tabindex="0">{e(", ".join(ap.get("sees") or [ap.get("collects", "")]))}</span></li>')
        who.append(seetip(ap))
    replaces = ", ".join(a["name"] for a in c["apps"][:3]) + ("…" if len(c["apps"]) > 3 else "")
    items = []
    for a in alts:
        if a.get("flag"):
            cn = CONCERNS[a["flag"]]
            items.append(
                f'<article class="it nope{" x" if a.get("strike") else ""}" data-flag="{e(a["flag"])}"><div class="hd"><h3>{logo(a.get("id"))}<span>{e(a["name"])}</span></h3>'
                f'<p class="st"><span class="no">Not recommended</span><span class="why" tabindex="0" aria-describedby="tip-{e(a.get("id"))}">why?'
                f'<span class="tip" role="tooltip" id="tip-{e(a.get("id"))}">{e(a.get("flag_note") or cn["short"])} <a href="#nr-{e(a["flag"])}">Full story →</a></span></span></p></div></article>')
            continue
        total += 1
        _lc = lambda t: t if (len(t) > 1 and (t[1].isupper() or t.split()[0].isupper())) else t[:1].lower() + t[1:]
        gets = ", ".join(_lc(t) for t in a.get("tags", [])[:4]) or str(a.get("cost", "Free")).lower()
        call = ""
        if a.get("hosting") == "selfhost":
            call = '<blockquote>You run the server, so nobody else holds the data. Budget an evening for setup.</blockquote>'
        cost = "free" if str(a.get("cost", "Free")).lower().startswith("free") else "paid"
        items.append(
            f'<article class="it{" pick" if a.get("pick") else ""}" data-src="{e(a.get("source", ""))}" data-host="{e(a.get("hosting", ""))}" data-cost="{cost}">'
            f'<div class="hd"><h3>{logo(a.get("id"))}{link(a["name"], a.get("url"), a.get("ref"))}</h3>{status(a.get("source", ""))}</div>'
            f'<p class="io">{e(gets[:1].upper() + gets[1:])}</p>'
            f'<p class="ds">{e(a.get("note", ""))}</p>{call}'
            + tags([a.get("effort", "easy"), a.get("cost", "Free")], ('<span class="sp">Staff pick</span>' if a.get("pick") else "")
                   + "".join(f"<span>{e(t)}</span>" for t in [HOST.get(a.get("hosting"))] + a.get("platforms", [])[:3] if t) + (REFTAG if a.get("ref") else "")
                   + (f'<a class="refl" href="{e(a["ref_link"])}" rel="sponsored noreferrer noopener" title="Optional. The plain link above works the same and costs the same.">referral link (optional)</a>' if a.get("ref_link") else ""))
            + '</article>')
    fno += 1
    groups.append(
        f'<section class="grp" data-cat="{cid}"><h2><span>{e(c["name"])}</span><em>Replaces {e(", ".join(a["name"] for a in c["apps"]))}</em><small>{n_ok} option{"s" if n_ok != 1 else ""}</small></h2>'
        f'<div class="who"><span class="wl">What they see</span>{"".join(who)}</div><ul class="col">{"".join(cols)}</ul>{"".join(items)}</section>')

# ---------- maximum isolation ----------
mx = ['<section class="grp"><h2><span><b>file_00</b> disappear</span><span>maximum isolation · expect a learning curve</span></h2>']
for sec in d["maxsetup"]:
    for g in sec["groups"]:
        where = f'{sec["device"]} {sec["job"].lower()}' + (f' · {g["label"].lower()}' if g.get("label") else "")
        rows = "".join(
            f'<li>{logo(it.get("id")) if it.get("kind") != "setting" else "<span class=lg-set aria-hidden=true></span>"}'
            f'{link(it["name"], it.get("url"))}<span>{e(it.get("note", ""))}</span></li>' for it in g["items"])
        mx.append(
            f'<article class="it mxs"><div class="hd"><h3>{" <i>+</i> ".join(e(it["name"]) for it in g["items"])}</h3><p class="st"><span>{len(g["items"])} pieces</span></p></div>'
            f'<p class="io"><span>{e(where[:1].upper() + where[1:])}</span></p><ul class="stack">{rows}</ul></article>')
sketch = (ROOT / "sketch.svg").read_text()
mx.append(
    f'<article class="it joke"><div class="hd"><h3>Cabin <i>+</i> woods <i>+</i> F150</h3><p class="st"><span>Best solution</span></p></div>'
    f'<p class="io"><span>Everything</span><span class="ar">→</span>nothing, for 50 miles</p>'
    f'<p class="ds">A self sustaining cabin in the woods no one around for 50 miles in any direction. No phone or internet. Custom old school F150 with no electronics.</p>{sketch}</article></section>')

# ---------- extensions ----------
ext, ext_n, ext_side = [], 0, []
for i, cat in enumerate(d["extensions"]):
    ext_side.append(f'<li><a href="#x{i}"><span>{e(cat["name"])}</span><i>{len(cat["items"])}</i></a></li>')
    items = []
    for it in cat["items"]:
        ext_n += 1
        items.append(
            f'<article class="it"><div class="hd"><h3>{logo(it.get("id"))}{link(it["name"], it.get("url"), it.get("ref"))}</h3>{status(it.get("source", ""))}</div>'
            f'<p class="io"><span>{e(it.get("by", ""))}</span><span class="ar">→</span>{e(", ".join(it.get("browsers", [])))}</p>'
            f'<p class="ds">{e(it.get("does", ""))}</p>' + (f'<blockquote>{e(it["note"])}</blockquote>' if it.get("note") else "") + '</article>')
    ext.append(f'<section class="grp" id="x{i}"><h2><span><b>ext_{i + 1:02d}</b> {e(cat["name"].lower())}</span><span>{len(cat["items"])}</span></h2><p class="gb">{e(cat.get("blurb", ""))}</p>{"".join(items)}</section>')

# ---------- harden ----------
hd = ['<section class="grp" id="h-swaps"><h2><span>Quick swaps</span><span>keep the browser, change the add-on</span></h2>']
for s in d["swaps"]:
    hd.append(f'<article class="it"><div class="hd"><h3>{logo(s.get("from_logo"))}{e(s["from"])} <i>→</i> {logo(s.get("to_logo", "ublock"))}{e(s["to"])}</h3></div><p class="ds">{e(s["why"])}</p></article>')
hd.append('</section><section class="grp" id="h-tools"><h2><span>Tools</span><span>strip the junk out</span></h2>')
for t in d["tools"]:
    hd.append(f'<article class="it"><div class="hd"><h3>{logo(t.get("id"))}{link(t["name"], t.get("url"))}</h3>{status(t.get("source", ""))}</div>'
              f'<p class="io"><span>{e(t.get("platform", ""))}</span><span class="ar">→</span>{e(t.get("by", ""))}</p><p class="ds">{e(t["does"])}</p>'
              + (f'<blockquote>{e(t["note"])}</blockquote>' if t.get("note") else "") + '</article>')
hd.append('</section><section class="grp" id="h-settings"><h2><span>Settings worth changing</span><span>about five minutes per device</span></h2><div class="sets">')
for p in d["settings"]:
    hd.append(f'<div><h3>{e(p["platform"])}</h3><ol>{"".join(f"<li>{e(i)}</li>" for i in p["items"])}</ol></div>')
hd.append('</div></section><section class="grp" id="h-brokers"><h2><span>Data brokers</span><span>get your details taken down</span></h2>')
bs = d.get("broker_service")
incogni_card = ""
if bs and not bs.get("hidden"):  # set "hidden": false in data.json to bring the Incogni card back
    wide = find("logos", f'{bs.get("logo", "")}.png')
    img = f'<img class="wide" src="data:image/png;base64,{b64(wide)}" alt="{e(bs["name"])}" height="24">' if wide else f'<b>{e(bs["name"])}</b>'
    href, rel = (bs["ref"], "sponsored noreferrer noopener") if bs.get("ref") else (bs.get("url", "#"), "noreferrer noopener")
    incogni_card = (f'<article class="it feat">{img}<p class="ds">{e(bs["note"])}</p>'
              + tags([bs.get("cost", "Paid")], (REFTAG if bs.get("ref") else "") + f'<a class="go" href="{e(href)}" rel="{rel}">Visit {e(bs["name"])} →</a>') + '</article>')
    hd.append(incogni_card)
hd.append('<ul class="brk">' + "".join(
    f'<li><b>{e(b["name"])}</b><span>{e(b["how"])}</span><span>~{e(b["time"])}</span><a href="{e(b.get("url") or "#")}" rel="noreferrer noopener">Opt out →</a></li>'
    for b in d["brokers"]) + '</ul></section>')

# ---------- monitor ----------
mon = d.get("monitor", {})
nl = site.get("newsletter", {})
watch_opts = "".join(
    f'<label><input type="checkbox" name="tag" value="{e(a.get("id") or re.sub(r"[^a-z0-9]+", "", a["name"].lower()))}" class="vh"><span>{e(a["name"])}</span></label>'
    for c in d["categories"] for a in c["alts"] if not a.get("link"))
log = mon.get("log", [])
log_html = ("".join(
    f'<li><span>{e(x["date"])}</span><b>{e(x["product"])}</b><span class="k">{e(x["kind"])}</span><p>{e(x["summary"])}'
    + (f' <a href="{e(x["source"])}" rel="noreferrer noopener">source ↗</a>' if x.get("source") else "") + '</p></li>' for x in log)
    if log else f'<li class="none"><span>{e(site["reviewed"].lower())}</span><p>Nothing flagged yet. Alerts will show up here, newest first.</p></li>')
form_on = bool(nl.get("action"))
n_watch = watch_opts.count("<label>")
EX = {"Policy changes": ("WeTransfer, Jul 2025", "new terms claimed the right to train AI on uploaded files"),
      "Audits": ("any VPN", "a no-logs audit more than two years old, or one that's never been published"),
      "Ownership": ("Surfshark, 2022", "merged into Nord Security, NordVPN's parent company"),
      "Breaches and demands": ("Authy, Jul 2024", "33 million phone numbers pulled from an unsecured endpoint"),
      "Product changes": ("Firefox, Jul 2024", "ad measurement switched on by default")}
GLYPH = {"Policy changes": "§", "Audits": "✓", "Ownership": "$", "Breaches and demands": "!", "Product changes": "+"}
form_html = ((f'<form class="nl" method="{e(nl.get("method", "post"))}" action="{e(nl["action"])}">' if form_on else '<form class="nl off">')
    + f'<label class="em"><span>email</span><input type="email" name="{e(nl.get("email_field", "email"))}" required autocomplete="email" placeholder="you@example.com"{"" if form_on else " disabled"}></label>'
    '<input type="hidden" name="embed" value="1"><input type="hidden" name="tag" value="waitlist">'
    '<fieldset><legend>watch</legend><div class="chips"><label><input type="radio" name="scope" value="all" class="vh" checked><span>everything listed</span></label>'
    '<label><input type="radio" name="scope" value="some" class="vh"><span>only what I pick</span></label></div>'
    f'<div class="chips pickw">{watch_opts}</div></fieldset>'
    f'<button type="submit"{"" if form_on else " disabled"}>{"join the waitlist →" if form_on else "waitlist opens soon"}</button></form>')
mon_html = (
    '<section class="mn-card" id="signup">'
    '<div class="mn-main"><p class="mn-status"><i></i>waitlist open · alerts start at launch</p>'
    '<h3>Get one email when something you use is compromised.</h3>'
    '<p class="mn-sub">No digest, no marketing. Only a changed policy, a failed audit, a sale or a breach.</p>'
    + form_html + '</div>'
    '<ul class="mn-promise"><li><b>alerts only</b>your email is never sold or shared</li><li><b>plain text</b>no tracking pixels, no tracked links</li>'
    '<li><b>one-click out</b>unsubscribing deletes your address</li><li><b>via Buttondown</b>you confirm once, by email</li></ul></section>'

    '<section class="grp" id="mn-how"><h2><span><b>watch_01</b> how it works</span></h2><ol class="mn-steps">'
    f'<li><i>01</i><b>we check</b><span>All {n_watch} apps on this site, every week: policies, audits, owners, incidents.</span></li>'
    '<li><i>02</i><b>we confirm</b><span>Every change is read in full and checked against a primary source before it counts.</span></li>'
    '<li><i>03</i><b>you hear once</b><span>One short email saying what changed, why it matters and what to switch to.</span></li></ol></section>'

    '<section class="grp" id="mn-what"><h2><span><b>watch_02</b> what we watch</span><span>real past examples</span></h2><div class="mn-tiles">'
    + "".join(f'<div class="mn-t"><i>{GLYPH.get(k, "·")}</i><b>{e(k)}</b><p>{e(v)}</p>'
              + (f'<p class="eg"><span>e.g. {e(EX[k][0])}</span>{e(EX[k][1])}</p>' if k in EX else "") + '</div>'
              for k, v in mon.get("watch", []))
    + '<div class="mn-t mn-skip"><i>×</i><b>What we skip</b><p>Rumours, hot takes and anything without a primary source. If we can\'t link to it, we don\'t send it.</p></div></div></section>'

    '<section class="grp" id="mn-eg"><h2><span><b>watch_03</b> what an alert looks like</span><span>example</span></h2>'
    '<div class="mn-mail"><div class="mh"><span>subject</span>WeTransfer changed its terms of service</div>'
    '<dl><div><dt>what</dt><dd>New terms gave WeTransfer the right to use files you upload to train AI.</dd></div>'
    '<div><dt>why it matters</dt><dd>Anything you send through it could end up inside a model. The wording was walked back days later, after a backlash.</dd></div>'
    '<div><dt>what to do</dt><dd>Send files with <a href="#c-sharing">OnionShare</a> instead. It goes straight from your computer to theirs.</dd></div>'
    '<div><dt>source</dt><dd>wetransfer.com/legal/terms · Jul 2025</dd></div></dl></div></section>'

    '<section class="grp" id="mn-log"><h2><span><b>watch_04</b> alert log</span><span>newest first</span></h2>'
    f'<div class="mn-stats"><div><b>{n_watch}</b><span>apps watched</span></div><div><b>{len(log)}</b><span>alerts sent</span></div><div><b>{e(site["reviewed"])}</b><span>last full review</span></div></div>'
    + (f'<ul class="log">{log_html}</ul>' if log else '<p class="mn-empty">Nothing flagged yet. When something is, it shows up here and in your inbox.</p>')
    + '</section>')

# ---------- bottom of the main page: the watchdog and the data broker shortcut ----------
home_extra = (
    '<section class="grp home-x" id="home-watch"><h2><span><b>watch</b> know when one goes bad</span><a href="#monitor">how it works →</a></h2>'
    '<p class="ds">We keep checking every company on this page. If one rewrites its privacy policy, gets sold or fails an audit, people on the waitlist hear first. One email, only when it matters.</p>'
    + (f'<form class="nl inline" method="{e(nl.get("method", "post"))}" action="{e(nl["action"])}">' if form_on else '<form class="nl inline off">')
    + f'<label class="em"><span class="vh">email</span><input type="email" name="{e(nl.get("email_field", "email"))}" required autocomplete="email" placeholder="you@example.com"{"" if form_on else " disabled"}></label>'
    '<input type="hidden" name="embed" value="1"><input type="hidden" name="tag" value="waitlist">'
    f'<button type="submit"{"" if form_on else " disabled"}>{"join the waitlist →" if form_on else "waitlist opens soon"}</button></form>'
    '<p class="gb">No tracking pixels, no tracked links. One-click unsubscribe deletes your address.</p></section>'
    + (f'<section class="grp home-x"><h2><span><b>brokers</b> get your details taken down</span><a href="#h-brokers">free opt-outs →</a></h2>{incogni_card}</section>' if incogni_card else ""))

# ---------- about ----------
ab = site.get("about", {})
about_html = (
    '<section class="grp"><h2><span><b>about_01</b> what this is</span><span></span></h2>'
    f'<p class="ds">{e(site["name"])} is two things. A switching guide: tell it which big-company apps you use and it shows private alternatives, with their source code, hosting and cost laid out plainly. '
    'And a watchdog: we keep checking every company we recommend, because a good app can be sold, change its policy or fail an audit overnight. When that happens we flag it here and email anyone who asked.</p></section>'
    '<section class="grp"><h2><span><b>about_02</b> how picks are chosen</span><span></span></h2><dl class="kv">'
    '<div><dt>Open source first</dt><dd>Code anyone can read beats a promise. Closed apps are listed only when nothing open comes close, and they are labelled.</dd></div>'
    '<div><dt>Proof over claims</dt><dd>Independent audits, warrant canaries and real court cases count. Marketing pages do not.</dd></div>'
    '<div><dt>Business model</dt><dd>If the product is free and the company sells ads, you are the product. We look at how each one makes money.</dd></div>'
    '<div><dt>Who owns it</dt><dd>Owners decide what happens next. Ownership changes go straight onto the watchlist.</dd></div>'
    '<div><dt>No paid placement</dt><dd>Nobody can pay to be listed or to rank higher.</dd></div></dl></section>'
    + ('<section class="grp" id="not-recommended"><h2><span><b>about_03</b> not recommended</span><span>and why</span></h2>'
       '<p class="ds">Some well-known names are missing on purpose. They still appear, grayed out, where you would expect them, so nobody wonders whether we forgot. Here is the full story.</p>'
       + "".join(f'<article class="it nope" id="nr-{e(k)}"><div class="hd"><h3>{logo(cn.get("logo"))}{e(cn["name"])}</h3><p class="st"><span class="no">Not recommended</span></p></div>'
                 f'<p class="io"><span>Applies to</span><span class="ar">→</span>{e(cn.get("applies", cn["name"]))}</p>'
                 + "".join(f'<p class="ds">{e(par)}</p>' for par in cn["long"])
                 + f'<p class="tg">{"".join(f"<a href={chr(34)}{e(u)}{chr(34)} rel={chr(34)}noreferrer noopener{chr(34)}>{e(t)} ↗</a>" for t, u in cn.get("sources", []))}</p></article>' for k, cn in CONCERNS.items())
       + '</section>' if CONCERNS else "")
    + '<section class="grp"><h2><span><b>about_04</b> who runs it</span><span></span></h2>'
    f'<p class="ds">{e(ab.get("who", ""))}</p>'
    + (f'<p class="ds">Contact: {e(ab["contact"])}</p>' if ab.get("contact") else "") + '</section>')

# ---------- receipts ----------
from urllib.parse import urlsplit
_nl = site.get("newsletter", {}).get("action", "")
FORM_SRC = f"{urlsplit(_nl).scheme}://{urlsplit(_nl).netloc}" if _nl.startswith("https://") else "'none'"
if "buttondown.com" in FORM_SRC:
    FORM_SRC += " https://buttondown.email"  # Buttondown sometimes answers from its older domain
SUGGEST = "https://github.com/mtm557/nologs.sh/issues/new"
FORM_SRC = (FORM_SRC + " https://github.com").replace("'none' ", "")
SHOWN = f"default-src 'none'; script-src (hashes of this page's own scripts); style-src (hash of its own styles); img-src data:; font-src data:; base-uri 'none'; form-action {FORM_SRC}; frame-ancestors 'none'"
facts = [
    ("Analytics", "None. No counters, pixels, heatmaps or “privacy-friendly” analytics either."),
    ("Cookies and storage", "None set. Your picks live only in the address bar after the #, which browsers never send to the server. Day or night mode follows your device and isn't saved."),
    ("Fonts and logos", "Built into this one file, so nothing is fetched from anywhere. The wordmark uses Anonymous Pro under the SIL Open Font License; everything else uses your device's own system font."),
    ("Headers", "Referrer-Policy: no-referrer. A Permissions-Policy denies camera, mic, location and interest cohorts. X-Content-Type-Options: nosniff."),
    ("Server logs", site["host_logs"]),
    ("Without JavaScript", "Everything works. Script only adds the live count, saving picks in the link, motion and the plan copier."),
    ("Newsletter", "The only thing that ever leaves this page is an email address you choose to type into the waitlist. It goes to our list on Buttondown and nowhere else. Open and click tracking are off."),
    ("Money", "No ads, no paid sponsors and no paid placements. Optional donations, plus a few affiliate links that are labelled \u201creferral\u201d and sit next to a normal link."),
]
src_links = " · ".join(x for x in [
    f'<a href="{e(site["repo"])}" rel="noreferrer noopener">source code</a>' if site.get("repo") else "",
    f'<a href="{e(site["onion"])}">onion mirror</a>' if site.get("onion") else ""] if x) or "add links"
rc = ('<section class="grp"><h2><span>Checked live, this visit</span><span>in your browser</span></h2>'
      '<ul class="kv"><li><span>Files loaded</span><b id="c-f" class="jsonly">…</b></li><li><span>Requests to other servers</span><b id="c-req" class="jsonly">…</b></li>'
      '<li><span>Cookies</span><b id="c-ck" class="jsonly">…</b></li><li><span>Items in storage</span><b id="c-st" class="jsonly">…</b></li><li><span>Scripts from elsewhere</span><b id="c-sc" class="jsonly">…</b></li></ul>'
      '<p class="gb nojs">Script is off, so nothing ran, which is also a fine result. Open the Network tab and reload: you will see one request.</p></section>'
      '<section class="grp"><h2><span>Content Security Policy</span><span class="ok">ENFORCED</span></h2>'
      f'<pre class="code" id="csp">{e(SHOWN)}</pre><p class="gb">The browser is told to refuse anything not inside this file, even if someone slipped something in.</p></section>'
      '<section class="grp"><h2><span>Everything else</span><span></span></h2><dl class="kv">'
      + "".join(f'<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>' for k, v in facts)
      + f'<div><dt>Source</dt><dd>{src_links}</dd></div></dl></section>')

sup = site.get("support", {})
sp_rows = []
for label, key, host in [("Buy me a coffee", "buymeacoffee", "buymeacoffee.com"), ("Liberapay", "liberapay", "liberapay.com")]:
    if sup.get(key) and sup[key] != "#":
        sp_rows.append(f'<li><span>{label}</span><a href="{e(sup[key])}" rel="noreferrer noopener">{host} →</a></li>')
if sup.get("kofi"):
    sp_rows.insert(0, f'<li><span>Ko-fi</span><div class="addr"><a href="{e(sup["kofi"])}" rel="noreferrer noopener">{e(sup["kofi"].split("//", 1)[-1])} →</a>'
                      '<small>card or PayPal, no crypto needed. Ko-fi\'s own site uses cookies and analytics.</small></div></li>')
for label, key, note in [("Monero (XMR)", "monero", "private: amounts and addresses stay hidden"),
                         ("Ethereum (ETH)", "ethereum", "public: every donation is visible on the blockchain")]:
    if sup.get(key):
        sp_rows.append(f'<li><span>{label}</span><div class="addr"><code class="xmr" tabindex="0">{e(sup[key])}</code><small>{note}</small></div></li>')
sp = ('<section class="grp"><h2><span>Support</span><span>optional, always</span></h2>'
      '<p class="ds">No ads, no sponsors, no tracking. If this saved you time, you can chip in. Nothing here carries a tracking code.</p>'
      f'<ul class="kv">{"".join(sp_rows)}</ul></section>')

# ---------- page-level CSS generated from data ----------
PAGES = ["switch", "monitor", "extensions", "harden", "receipts", "about", "support"]
route_css = [
    ".page{display:none}",
    "body:not(:has(.page:target,.page :target)) #switch{display:block}",
    ".page:is(:target,:has(:target)){display:block}",
    ".side{display:none}",
    "body:not(:has(.page:target,.page :target)) .side[data-for=switch]{display:block}",
    "body:not(:has(.page:target,.page :target)) nav.pages a[href='#switch']{color:var(--ink);font-weight:600}",
]
for p in PAGES:
    route_css.append(f"body:has(#{p}:target,#{p} :target) .side[data-for={p}]{{display:block}}")
    route_css.append(f"body:has(#{p}:target,#{p} :target) nav.pages a[href='#{p}']{{color:var(--ink);font-weight:600}}")
pick_css += [
    "body:has(.pick:checked) #list .grp{display:none}",
    "body:has(#f-open:checked) #list .it:not([data-src=open]){display:none!important}",
    "body:has(#f-self:checked) #list .it:not([data-host=offline]):not([data-host=selfhost]):not([data-host=canselfhost]){display:none!important}",
    "body:has(#f-free:checked) #list .it:not([data-cost=free]){display:none!important}",
    "body:has(#f-open:checked) #list .grp:not(:has(.it[data-src=open])){display:none!important}",
    "body:has(#f-self:checked) #list .grp:not(:has(.it:is([data-host=offline],[data-host=selfhost],[data-host=canselfhost]))){display:none!important}",
    "body:has(#f-free:checked) #list .grp:not(:has(.it[data-cost=free])){display:none!important}",
]

FONTS = "".join(
    f'@font-face{{font-family:"{fam}";src:url(data:font/woff;base64,{b64(find("fonts", f + ".woff"))}) format("woff");font-weight:{w};font-display:swap}}'
    for fam, f, w in [("Anon", "AnonymousPro-Regular", 400), ("Anon", "AnonymousPro-Bold", 700)])

CSS = FONTS + (ROOT / "style.css").read_text() + "\n".join(route_css + pick_css + logo_css)
JS = (ROOT / "app.js").read_text().replace("{{NAME}}", site["name"])

FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#0b0b0b"/>'
           '<g stroke="#ececec" stroke-width="5" stroke-linecap="round"><path d="M17 22h30M17 32h22M17 42h26"/></g>'
           '<path d="M14 50L50 14" stroke="#5ff2a0" stroke-width="5" stroke-linecap="round"/></svg>')
FAVICON_URI = "data:image/svg+xml;base64," + base64.b64encode(FAVICON.encode()).decode()
_touch = find("logos", "nologs-icon-180.png") or (ROOT / "nologs-icon-180.png")
TOUCH_URI = "data:image/png;base64," + b64(_touch) if _touch.is_file() else ""
N_APPS = sum(len(c["apps"]) for c in d["categories"])
N_CATS = len(d["categories"])
nav = "".join(f'<a href="#{p}">{p.capitalize()}</a>' for p in PAGES[:6])
page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
{{{{CSP_META}}}}
<title>{e(site["name"])}</title>
<link rel="icon" type="image/svg+xml" href="{FAVICON_URI}">{f'<link rel="apple-touch-icon" href="{TOUCH_URI}">' if TOUCH_URI else ""}
<meta name="description" content="{e(site["tagline"])}">
<script>document.documentElement.classList.add('js')</script>
<style>{CSS}</style></head>
<body>
<header class="top"><div class="in">
  <a class="brand" href="#switch" aria-label="{e(site["name"])}"><b><i class="pr" aria-hidden="true">›</i>{e(site["name"].split(".")[0])}<span class="g">.{e(site["name"].split(".", 1)[1])}</span><i class="cu" aria-hidden="true"></i></b></a>
  <nav class="pages">{nav}</nav>
  <label class="tm" title="Day or night"><input type="checkbox" id="tm" aria-label="Switch between day and night mode"><svg class="su" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="3"/><path d="M8 1.5v1.6M8 12.9v1.6M1.5 8h1.6M12.9 8h1.6M3.4 3.4l1.1 1.1M11.5 11.5l1.1 1.1M3.4 12.6l1.1-1.1M11.5 4.5l1.1-1.1"/></svg><svg class="mo" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" aria-hidden="true"><path d="M13.5 9.6A5.6 5.6 0 016.4 2.5a5.6 5.6 0 107.1 7.1z"/></svg></label>
  <a class="sup" href="#support">Support</a>
</div></header>
<div class="shell">
<aside>
  <div class="side" data-for="switch">
    <p class="count"><b id="n">{total}</b> of {total} alternatives</p>
    <h4><span>Apps you use</span><label class="more"><input type="checkbox" id="appsall" class="vh"><span class="o">all {len(side_apps)}</span><span class="c">less</span></label></h4>
    <div class="chips apps">{"".join(h for _, h in sorted(side_apps))}</div>
    <h4>Categories</h4>
    <ul class="cats"><li><label><input type="radio" name="cat" id="c-all" class="vh" checked>{icon("all")}<span>All</span><i>{total}</i></label></li>{"".join(side_cats)}</ul>
    <h4>Filters</h4>
    <div class="togs"><label class="tog"><span>Open source only</span><input type="checkbox" id="f-open" class="vh"><i></i></label><label class="tog"><span>Offline or self-host</span><input type="checkbox" id="f-self" class="vh"><i></i></label><label class="tog"><span>Free</span><input type="checkbox" id="f-free" class="vh"><i></i></label><label class="tog"><span>Maximum isolation</span><input type="checkbox" id="mx" class="vh"><i></i></label></div>
    <div class="acts jsonly"><button type="button" id="copy">Copy plan</button><button type="button" id="reset">Reset</button></div>
  </div>
  <div class="side" data-for="extensions"><p class="count"><b>{ext_n}</b> extensions</p><h4>Categories</h4><ul class="cats">{"".join(ext_side)}</ul></div>
  <div class="side" data-for="harden"><p class="count">keep your apps, leak less</p><h4>On this page</h4><ul class="cats">
    <li><a href="#h-swaps"><span>Quick swaps</span><i>{len(d["swaps"])}</i></a></li><li><a href="#h-tools"><span>Tools</span><i>{len(d["tools"])}</i></a></li>
    <li><a href="#h-settings"><span>Settings</span><i>{len(d["settings"])}</i></a></li><li><a href="#h-brokers"><span>Data brokers</span><i>{len(d["brokers"]) + (1 if bs else 0)}</i></a></li></ul></div>
  <div class="side" data-for="monitor"><p class="count">watching every company here</p><h4>On this page</h4><ul class="cats"><li><a href="#signup"><span>Get the alert</span><i>→</i></a></li><li><a href="#mn-how"><span>How it works</span><i>→</i></a></li><li><a href="#mn-what"><span>What we watch</span><i>→</i></a></li><li><a href="#mn-eg"><span>Example alert</span><i>→</i></a></li><li><a href="#mn-log"><span>Alert log</span><i>→</i></a></li></ul></div>
  <div class="side" data-for="about"><p class="count">what this is, and who</p></div>
  <div class="side" data-for="receipts"><p class="count">proof, not promises</p></div>
  <div class="side" data-for="support"><p class="count">thank you</p></div>
  <a class="coffee" href="#support">☕ Buy me a coffee</a>
</aside>
<main>
<section class="page" id="switch">
  <div class="hero">
    <div class="tx" aria-live="polite">
      <p class="eyebrow">Independent privacy index</p>
      <h1>You didn't sign up to be watched.</h1>
      <p class="m2" id="m2">See what the apps you use know about you.</p>
      <p class="m3" id="m3">Then switch to ones that can't. Pick the apps you use to start.</p>
      <ul class="stats"><li><b>{N_APPS}</b><span>apps checked</span></li><li><b>{N_CATS}</b><span>categories</span></li><li class="z"><b>0</b><span>trackers here</span></li><li class="z"><b>0</b><span>sponsors</span></li></ul>
      <p class="wd">Also a watchdog: if a company listed here changes its policy, gets sold or fails an audit, <a href="#monitor">we'll tell you</a>.</p>
    </div>
    <div class="win" id="win" aria-hidden="true"><canvas id="eyes"></canvas><p class="cap"><span class="hv">Hover</span><span class="tp">Tap</span> to close the blinds</p></div>
  </div>
  <div id="list">
{chr(10).join(groups)}
  <p class="empty jsonly" id="empty" hidden>Nothing matches. Turn a filter off.</p>
  </div>
  <div id="max">
{chr(10).join(mx)}
  </div>
{home_extra}

</section>
<section class="page" id="monitor">
  <div class="intro"><h1>Trust, but keep checking.</h1><p>A private app today can be sold, rewrite its policy or fail an audit tomorrow. We watch every company we recommend and tell you when one slips.</p></div>
{mon_html}
</section>
<section class="page" id="extensions">
  <div class="intro"><h1>Every extension is a stranger in your browser.</h1><p>Prevent browser leaks, and kill tracking and ads before they start.</p></div>
{chr(10).join(ext)}
</section>
<section class="page" id="harden">
  <div class="intro"><h1>Not ready to leave? Then don't make it easy for them.</h1><p>You don't need to replace everything at once. These settings limit how much data the apps you keep can collect.</p></div>
{chr(10).join(hd)}
</section>
<section class="page" id="receipts">
  <div class="intro"><h1>You shouldn't trust us either.</h1><p>So don't. Here's everything this page does, measured by your own browser.</p></div>
{rc}
</section>
<section class="page" id="about">
  <div class="intro"><h1>About {e(site["name"])}</h1><p>A switching guide and a watchdog, with no logs of its own.</p></div>
{about_html}
</section>
<section class="page" id="support">
{sp}
</section>
<details class="sg" id="suggest"><summary>+ Suggest a tool</summary>
<form action="{SUGGEST}" method="get" class="sgf">
<input type="hidden" name="labels" value="suggestion">
<label><span>Tool name</span><input name="title" required maxlength="80" placeholder="e.g. Organic Maps"></label>
<label><span>Link <i>optional</i></span><input type="url" data-sg="link" maxlength="200" placeholder="https://"></label>
<label><span>What it replaces <i>optional</i></span><input data-sg="replaces" maxlength="80" placeholder="e.g. Google Maps"></label>
<label><span>Why you'd recommend it</span><textarea name="body" required maxlength="1500" rows="4" placeholder="what makes it private, how long you've used it, anything to watch out for"></textarea></label>
<p class="sgn">This opens a public suggestion on GitHub (you'll need a free account). Nothing is sent until you press submit there.</p>
<button type="submit">Open suggestion →</button>
</form></details>
<footer><span>{e(site["name"])} · no trackers, no cookies, no logs · last reviewed {e(site["reviewed"])}</span><span>we were <b>never</b> here.</span>
<p class="aff">Links marked “referral” are affiliate links. They help support the creator and don't track you. {e(site["name"])} has zero paid sponsors, and every recommendation here is an app I actually use.</p></footer>
</main>
</div>
<script>{JS}</script>
</body></html>"""


def sha(s):
    return "'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'"


# section labels: drop the old file_01-style prefixes and start headings with a capital
page = re.sub(r'<b>(?:watch|brokers|about|ext|file)(?:_\d+)?</b> (\w)', lambda m: m.group(1).upper(), page)

# every link to another site opens in a new tab (links within the page stay put)
page = re.sub(r'<a (?![^>]*target=)([^>]*href="https?://)', r'<a target="_blank" \1', page)

scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
styles = re.findall(r"<style>(.*?)</style>", page, re.S)
csp = ("default-src 'none'; script-src " + " ".join(sha(x) for x in scripts) + "; style-src " + " ".join(sha(x) for x in styles)
       + f"; img-src data:; font-src data:; base-uri 'none'; form-action {FORM_SRC}")
page = page.replace("{{CSP_META}}", "" if PREVIEW else f'<meta http-equiv="Content-Security-Policy" content="{e(csp)}">')
assert "{{" not in page, re.findall(r"\{\{\w+\}\}", page)

dist = ROOT / "dist"
dist.mkdir(exist_ok=True)
(dist / "index.html").write_text(page)
(dist / "_headers").write_text(
    "/*\n"
    f"  Content-Security-Policy: {csp}; frame-ancestors 'none'\n"
    "  Referrer-Policy: no-referrer\n"
    "  Permissions-Policy: camera=(), microphone=(), geolocation=(), interest-cohort=(), browsing-topics=()\n"
    "  X-Content-Type-Options: nosniff\n"
    "  Cross-Origin-Opener-Policy: same-origin\n")
print(f"built dist/index.html ({len(page) // 1024} KB){' [preview]' if PREVIEW else ''}")
