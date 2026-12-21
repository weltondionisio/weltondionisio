"""Gera os cartões das três publicações mais recentes do ORCID.

Atualize perfil/artigos/artigos.json em ordem decrescente e execute
python scripts/artigos.py. Dependências: reportlab, PyMuPDF, Pillow e ImageMagick.
FONT_DIR aponta para Inter e Playfair Display em TTF (pacotes Expo Google Fonts).
Os cartões existentes são reutilizados. Para mudar o design, altere EDITION.
Para capítulos, use tipo "book-chapter", o livro em "periodico" e, quando
o DOI identificar o livro inteiro, defina "doi_do_livro" como true.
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
EDITION = 'v2'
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
            'labirinto': ('#594736', '#e2d7b8'), 'artigo': (GREEN, '#bad5ae'),
            'livro': (GREEN, '#bcd6b0')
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
        elif key == 'livro':
            c.scale(1, -1)
            c.setLineWidth(1.7)
            for s in (-1, 1):
                page = c.beginPath()
                page.moveTo(0, 12)
                page.curveTo(6*s, 18, 14*s, 17, 23*s, 17)
                page.lineTo(23*s, -13)
                page.curveTo(12*s, -13, 6*s, -12, 0, -18)
                page.close()
                c.drawPath(page)
                for v in (9, 3, -3):
                    c.bezier(5*s, v-2, 9*s, v, 13*s, v, 18*s, v)
                c.bezier(0, -21, 8*s, -16, 17*s, -17, 27*s, -17)
                c.line(27*s, -17, 27*s, 13)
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


def labels(item):
    parts = [item['ano']]
    if item.get('tipo') == 'book-chapter':
        parts.append(('Capítulo ' + str(item.get('capitulo', ''))).strip())
    parts.append(item['periodico'])
    return ' · '.join(parts), 'DOI do livro' if item.get('doi_do_livro') else 'DOI'


def render(item, mobile, path):
    w = 400 if mobile else 782
    if not item:
        c = Card(w, 45 if mobile else 55)
        c.text(14 if mobile else 23, 30 if mobile else 37, 'Publicações recentes', 'H', 22 if mobile else 28)
        c.text(w-111 if mobile else 637, 28 if mobile else 35, 'Ver ORCID', 'B', 13 if mobile else 15, GREEN)
        c.arrow(w-28 if mobile else 741, 18 if mobile else 23, 11 if mobile else 12)
        return c.save(path)

    # Em telas largas, compartilhe a linha do periódico com o DOI se houver espaço.
    meta, doi_label = labels(item)
    offset = 78 if item.get('doi_do_livro') else 30
    meta_size = 13.5 if mobile else (13 if item.get('doi_do_livro') else 14)
    code = item['doi']
    size, leading, x = (16.5, 20.5, 14) if mobile else (17.6, 22, 99)
    usable = 370 if mobile else 621
    inline = not mobile and width(meta, 'B', meta_size) + width(code, 'S', 13) + offset + 14 < usable
    journal = wrap(meta, 307 if mobile else usable, 'B', meta_size)
    if mobile and item.get('tipo') == 'book-chapter':
        journal = [meta.rsplit(' · ', 1)[0]] + wrap(item['periodico'], 307, 'B', meta_size)
    title = wrap(item['titulo'], usable, 'H', size)
    dois = wrap(code, usable - offset - 2, 'S', 13)
    authors = wrap(item['autores'], usable, 'S', 13.5) if item.get('autores') else []
    top = (51 if mobile else 46) + (len(journal) - 1) * 16
    last_title = top + (len(title)-1) * leading
    last = last_title + (6 + 17 * len(authors) if authors else 0)
    height = math.ceil(last + (18 if inline else 36 + 16*(len(dois)-1)))
    c = Card(w, height)
    c.icon(item.get('icone', 'artigo'), 27 if mobile else 53,
           19 + (len(journal)-1)*8 if mobile else height/2, .34 if mobile else .68)
    for k, label in enumerate(journal):
        c.text(51 if mobile else x, (24 if mobile else 21)+16*k, label,
               'B', meta_size, GREEN)
    for k, row in enumerate(title):
        cursor = x
        for word in row.split():
            face = 'I' if word in ('Thyonidium', 'seguroensis') else 'H'
            c.text(cursor, top + leading*k, word, face, size)
            cursor += width(word, face, size) + width(' ', 'H', size)
    for k, row in enumerate(authors):
        c.text(x, last_title + 23 + 17*k, row, 'S', 13.5)
    doi_x = x + usable - width(code, 'S', 13) - offset if inline else x
    doi_y = 21 if inline else last + 22
    c.text(doi_x, doi_y, doi_label, 'B', 12, GREEN)
    for k, label in enumerate(dois):
        c.text(doi_x + offset, doi_y + 16*k, label, 'S', 13, GREEN)
    c.arrow(372 if mobile else 741, 13 if mobile else height/2-7, 12 if mobile else 14)
    c.save(path)


def card(item):
    if item:
        doi = item['doi']
        if not re.fullmatch(r'10\.[0-9]{4,9}/[^\s<>"]+', doi):
            raise ValueError(f'DOI inválido: {doi}')
        url = 'https://doi.org/' + quote(doi, safe='/.-_():;')
        meta, doi_label = labels(item)
        authors = ' — ' + item['autores'] if item.get('autores') else ''
        alt = f"{meta} — {item['titulo']}{authors} — {doi_label} {doi}"
        name = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()[:12]
    else:
        url, alt, name = ORCID, 'Publicações recentes — Ver ORCID de Welton Dionisio-da-Silva', 'publicacoes'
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
    if len(items) != 3 or len({a['doi'].lower() for a in items}) != 3:
        raise ValueError('Forneça três publicações com DOIs distintos.')
    readme = ROOT / 'README.md'
    md = readme.read_text(encoding='utf-8')
    if md.count(START) != 1 or md.count(END) != 1 or md.index(START) > md.index(END):
        raise ValueError('Verifique os delimitadores ORCID no README.')
    cards = '<br>\n'.join(card(item) for item in [None] + items)
    block = f'{START}\n<p>\n{cards}\n</p>\n{END}'
    readme.write_text(md.split(START)[0] + block + md.split(END)[1], encoding='utf-8')


if __name__ == '__main__':
    main()
