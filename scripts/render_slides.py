"""Отрендерить все шесть страниц PDF, созданного из общего с PPTX макета."""
from pathlib import Path
import pymupdf
from PIL import Image
root = Path(__file__).resolve().parents[1] / 'presentation'
doc = pymupdf.open(root / 'BDA_Final_Defense.pdf')
assert len(doc) == 6
contact = Image.new('RGB', (1280,1080), 'white')
for i, page in enumerate(doc):
    path = root / f'slide_{i+1:02d}.png'
    page.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).save(path)
    im = Image.open(path)
    im.thumbnail((640,360))
    contact.paste(im, ((i%2)*640,(i//2)*360))
contact.save(root / 'slides_overview.png')
print('PASS: отрендерены все 6 страниц PDF, созданного из общего с PPTX макета')
