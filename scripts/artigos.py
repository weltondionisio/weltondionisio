"""Gera os cartões do perfil com base nos cinco registros públicos do ORCID.

Atualize perfil/artigos/artigos.json em ordem decrescente e execute
python scripts/artigos.py. Dependências: reportlab, PyMuPDF, Pillow e ImageMagick.
FONT_DIR aponta para Inter e Playfair Display em TTF (pacotes Expo Google Fonts).
Os cartões existentes são reutilizados. Para mudar o design, altere EDITION.
"""
import hashlib
import html
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import quote

import fitz
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'perfil/artigos'
FONTS = Path(os.getenv('FONT_DIR', '/usr/share/fonts/truetype/artifacts'))
RAW = 'https://raw.githubusercontent.com/weltondionisio/weltondionisio/main/'
ORCID = 'https://orcid.org/0000-0002-3847-4418'
EDITION = 'v1'
START, END = '<!-- ORCID:START -->', '<!-- ORCID:END -->'
INK, GREEN, PAPER = '#17241d', '#214a33', '#d9e9c8'
for key, family, variant in [
    ('H', 'PlayfairDisplay', '700Bold'), ('I', 'PlayfairDisplay', '700Bold_Italic'),
    ('S', 'Inter', '400Regular'), ('B', 'Inter', '700Bold')
]:
    font_path = next(FONTS.rglob(f'{family}_{variant}.ttf'))
    pdfmetrics.registerFont(TTFont(key, str(font_path)))


def width(text, font, size):
    return pdfmetrics.stringWidth(text, font, size)


def wrap(text, limit, font, size):
    """Evita cortar títulos e mantém a última linha com mais de uma palavra."""
    words = []
    for word in text.split():
        part = ''
        for ch in word:
            if width(part + ch, font, size) > limit:
                words.append(part)
                part = ''
            part += ch
        words.append(part)
    rows = [[]]
    for word in words:
        if rows[-1] and width(' '.join(rows[-1] + [word]), font, size) > limit:
            rows.append([])
        rows[-1].append(word)
    if len(rows) > 1 and len(rows[-1]) < 3:
        while len(rows[-1]) < 4 and len(rows[-2]) > 4:
            if width(' '.join([rows[-2][-1]] + rows[-1]), font, size) > limit:
                break
            rows[-1].insert(0, rows[-2].pop())
    return [' '.join(r) for r in rows]


class Card:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.stream = io.BytesIO()
        self.c = Canvas(self.stream, pagesize=(w, h))
        self.c.setFillColor(HexColor(PAPER))
        self.c.rect(0, 0, w, h, stroke=0, fill=1)
        self.c.setLineCap(1)

    def text(self, x, y, value, font, size, color=INK):
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        self.c.drawString(x, self.h - y, value)

    def arrow(self, x, y, size):
        self.c.setLineWidth(1.85)
        self.c.setStrokeColor(HexColor(GREEN))
        self.c.lines([(x, self.h-y-size, x+size, self.h-y),
                      (x, self.h-y, x+size, self.h-y),
                      (x+size, self.h-y, x+size, self.h-y-size)])

    def icon(self, key, x, y, scale):
        c = self.c
        c.saveState()
        c.translate(x, self.h-y)
        c.scale(scale, -scale)
        palette = {
            'escorpiao': ('#1d543e', '#bad5ae'), 'som': ('#553a2d', '#edd5b9'),
            'ondas': ('#1e5261', '#bddcdb'), 'ossiculo': ('#2a5245', '#c0d7bd'),
            'labirinto': ('#594736', '#e2d7b8'), 'artigo': (GREEN, '#bad5ae')
        }
        fg, bg = palette[key]
        c.setFillColor(HexColor(bg))
        c.circle(0, 0, 43, stroke=0, fill=1)
        path = c.beginPath()
        path.circle(0, 0, 43)
        c.clipPath(path, stroke=0)
        c.setStrokeColor(HexColor(fg))
        c.setFillColor(HexColor(fg))
        c.setLineWidth(1.5)
        if key == 'escorpiao':
            c.scale(1, -1)
            c.rotate(18)
            c.drawImage(str(ROOT/'scripts/escorpiao.webp'), -41, -27, 82, 54, mask='auto')
        elif key == 'som':
            for i in range(-16, 17):
                length = 1 + (.7 + .3*math.cos(i*2.65)) * (
                    27*math.exp(-((i+3)/4.5)**2) + 16*math.exp(-((i-6)/3.1)**2))
                c.line(2.5*i, -length, 2.5*i, length)
        elif key == 'ondas':
            c.setLineWidth(1.15)
            for i in range(-5, 6):
                path = c.beginPath()
                for j in range(101):
                    u = -50 + j
                    v = i*6 + 5*math.sin(u/10+i/3) + 2.5*math.sin(u/6+i/5)
                    (path.lineTo if j else path.moveTo)(u, v)
                c.drawPath(path)
        elif key == 'ossiculo':
            c.setLineWidth(1.3)
            for _ in range(5):
                c.rotate(72)
                c.ellipse(-7, 4, 7, 33)
                c.circle(0, 24, 4.2)
                c.circle(0, 13, 2.2)
                c.circle(11, 15, 1.25, fill=1)
            c.circle(0, 0, 4.2)
        elif key == 'labirinto':
            c.setLineWidth(1.4)
            for _ in range(3):
                c.rotate(120)
                c.lines([(-6, 3.46, -6, 32), (6, 3.46, 6, 32), (-6, 32, 6, 32)])
            for i in range(-2, 3):
                c.circle(0, i*4+19, 1, fill=1)
                c.circle(17+i*3.4, -10-i*2, 1, fill=1)
        else:
            c.roundRect(-17, -22, 34, 44, 3)
            for i in [-13, -5, 3, 11]:
                c.line(-10, i, 4 if i == 11 else 10, i)
        c.restoreState()

    def save(self, path):
        self.c.setStrokeColor(HexColor('#91ae86'))
        self.c.setLineWidth(1)
        self.c.line(0.033*self.w, 1, .967*self.w, 1)
        self.c.save()
        with fitz.open(stream=self.stream.getvalue(), filetype='pdf') as doc:
            png = doc[0].get_pixmap(matrix=fitz.Matrix(2, 2)).tobytes('png')
        result = subprocess.run(['magick', 'png:-', '-quality', '94', 'webp:-'],
                                input=png, check=True, capture_output=True)
        path.write_bytes(result.stdout)


def render(item, mobile, path):
    w = 400 if mobile else 782
    if not item:
        c = Card(w, 58 if mobile else 75)
        c.text(16 if mobile else 26, 38 if mobile else 49, 'Artigos recentes', 'H', 23 if mobile else 31)
        c.text(w-116 if mobile else 634, 35 if mobile else 46, 'Ver ORCID', 'B', 13 if mobile else 15, GREEN)
        c.arrow(w-31 if mobile else 735, 25 if mobile else 34, 11 if mobile else 12)
        return c.save(path)

    title_size, leading, x = (17, 22, 17) if mobile else (18.3, 24, 136)
    meta = item['ano'] + '   ·   ' + item['periodico']
    journal = wrap(meta, 280 if mobile else 565, 'B', 14)
    title = wrap(item['titulo'], 362 if mobile else 567, 'H', title_size)
    dois = wrap(item['doi'], 319 if mobile else 520, 'S', 13)
    top = max(76, 39 + len(journal)*18) if mobile else 55 + (len(journal)-1)*18
    bottom = top + len(title)*leading + (4 if mobile else 9)
    height = bottom + 19 + (len(dois)-1)*17
    c = Card(w, height)
    c.icon(item.get('icone', 'artigo'), 36 if mobile else 69, 32 if mobile else height/2,
           .49 if mobile else 1)
    for k, label in enumerate(journal):
        c.text(69 if mobile else x, (36 - (len(journal)-1)*8 if mobile else 27)+18*k,
               label, 'B', 14, GREEN)
    for k, row in enumerate(title):
        cursor = x
        for word in row.split():
            face = 'I' if word in ('Thyonidium', 'seguroensis') else 'H'
            c.text(cursor, top + leading*k, word, face, title_size)
            cursor += width(word, face, title_size) + width(' ', 'H', title_size)
    c.text(x, bottom, 'DOI', 'B', 12, GREEN)
    for k, code in enumerate(dois):
        c.text(x+33, bottom+17*k, code, 'S', 13, GREEN)
    c.arrow(369 if mobile else 732, 25 if mobile else height/2-8, 13 if mobile else 15)
    c.save(path)


def card(item):
    if item:
        doi = item['doi']
        if not re.fullmatch(r'10\.[0-9]{4,9}/[^\s<>"]+', doi):
            raise ValueError(f'DOI inválido: {doi}')
        url = 'https://doi.org/' + quote(doi, safe='/.-_():;')
        alt = f"{item['ano']} · {item['periodico']} — {item['titulo']} — DOI {doi}"
        name = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()[:12]
    else:
        url, alt, name = ORCID, 'Artigos recentes — Ver ORCID de Welton Dionisio-da-Silva', 'orcid'
    paths = []
    for mobile in (False, True):
        file = OUT / (name + '-' + EDITION + ('-mobile' if mobile else '') + '.webp')
        if not file.exists():
            render(item, mobile, file)
        paths.append(file.relative_to(ROOT).as_posix())
    return (f'<a href="{html.escape(url)}"><picture>'
            f'<source media="(max-width: 767px)" srcset="{RAW}{paths[1]}">'
            f'<img src="./{paths[0]}" width="100%" alt="{html.escape(alt)}"></picture></a>')


def main():
    items = json.loads((OUT/'artigos.json').read_text(encoding='utf-8'))
    if len(items) != 5 or len({a['doi'].lower() for a in items}) != 5:
        raise ValueError('Forneça cinco artigos com DOIs distintos.')
    readme = ROOT / 'README.md'
    md = readme.read_text(encoding='utf-8')
    if md.count(START) != 1 or md.count(END) != 1 or md.index(START) > md.index(END):
        raise ValueError('Verifique os delimitadores ORCID no README.')
    cards = '<br>\n'.join(card(item) for item in [None] + items)
    block = f'{START}\n<p>\n{cards}\n</p>\n{END}'
    readme.write_text(md.split(START)[0] + block + md.split(END)[1], encoding='utf-8')


if __name__ == '__main__':
    main()
