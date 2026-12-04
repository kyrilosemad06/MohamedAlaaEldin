#!/usr/bin/env python3
"""
Gallery builder.

Every sub-folder of assets/galleries/ is one independent collection.
For each folder this script:
  1. finds all images (jpg / jpeg / jfif / png / webp / avif / gif)
  2. makes small WebP thumbnails in <folder>/thumbs/   (originals are never touched)
  3. writes the collection data (title, count, size + path of every image)
     into index.html between the GALLERIES:START / GALLERIES:END markers.

Run it again whenever you add / remove images or edit a collection.json:

    python3 tools/build-galleries.py

Optional <folder>/collection.json:
  { "screen": "events" | "press",      # which screen the collection belongs to
    "order": 1,                        # position inside that screen
    "title":       {"ar": "...", "en": "..."},   # default: the folder name
    "description": {"ar": "...", "en": "..."},   # optional
    "pin_first": ["file.jpg"], "pin_last": ["file.jpg"],   # optional ordering
    "display_names": {"file.jpg": "name shown in the viewer"} }
Requires Pillow (pip install pillow).
"""
import json, os, re, sys
from urllib.parse import quote
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAL = os.path.join(ROOT, 'assets', 'galleries')
HTML = os.path.join(ROOT, 'index.html')
EXT = ('.jpg', '.jpeg', '.jfif', '.png', '.webp', '.avif', '.gif')
THUMB = 720          # longest side of a thumbnail, px
START, END = '<!--GALLERIES:START-->', '<!--GALLERIES:END-->'

def natural(name):
    # "x (2).jpg" sorts after "x.jpg" and before "x (10).jpg"
    stem = os.path.splitext(name)[0]
    m = re.match(r'^(.*?)(?: \((\d+)\))?$', stem)
    base, n = m.group(1), int(m.group(2) or 0)
    return ([int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', base)], n)

def url(*parts):
    return '/'.join(quote(p) for p in parts)

def build():
    collections = []
    for folder in sorted(os.listdir(GAL)):
        d = os.path.join(GAL, folder)
        if not os.path.isdir(d):
            continue
        cfg = {}
        cj = os.path.join(d, 'collection.json')
        if os.path.exists(cj):
            cfg = json.load(open(cj, encoding='utf-8'))
        files = [f for f in os.listdir(d) if f.lower().endswith(EXT)]
        files.sort(key=natural)
        first = [f for f in cfg.get('pin_first', []) if f in files]
        last = [f for f in cfg.get('pin_last', []) if f in files]
        files = first + [f for f in files if f not in first + last] + last
        if not files:
            continue
        td = os.path.join(d, 'thumbs')
        os.makedirs(td, exist_ok=True)
        names = cfg.get('display_names', {})
        items = []
        keep = set()
        for f in files:
            stem = os.path.splitext(f)[0]
            tn = stem + '.webp'
            keep.add(tn)
            im = Image.open(os.path.join(d, f))
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            tp = os.path.join(td, tn)
            if not os.path.exists(tp) or os.path.getmtime(tp) < os.path.getmtime(os.path.join(d, f)):
                t = im.convert('RGB')
                t.thumbnail((THUMB, THUMB), Image.LANCZOS)
                t.save(tp, 'WEBP', quality=80, method=6)
            items.append({'name': names.get(f, f), 'w': w, 'h': h,
                          'full': 'assets/galleries/' + url(folder, f),
                          'thumb': 'assets/galleries/' + url(folder, 'thumbs', tn)})
        for f in os.listdir(td):                      # drop thumbs of removed images
            if f not in keep:
                os.remove(os.path.join(td, f))
        title = cfg.get('title') or {'ar': folder, 'en': folder}
        collections.append({'id': folder, 'screen': cfg.get('screen', 'events'),
                            'order': cfg.get('order', 99), 'title': title,
                            'description': cfg.get('description'), 'count': len(items),
                            'items': items})
    collections.sort(key=lambda c: (c['screen'], c['order'], c['id']))
    return collections

def main():
    data = build()
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = open(HTML, encoding='utf-8').read()
    block = START + '\n<script type="application/json" id="gal-data">' + blob + '</script>\n' + END
    if START in html:
        html = re.sub(re.escape(START) + r'.*?' + re.escape(END), lambda m: block, html, flags=re.S)
    else:
        sys.exit('markers not found in index.html')
    open(HTML, 'w', encoding='utf-8').write(html)
    for c in data:
        print(f"{c['screen']:7} {c['id']:20} {c['count']} images")

if __name__ == '__main__':
    main()
