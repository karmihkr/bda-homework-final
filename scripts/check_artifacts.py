"""Проверки документов, относительных ссылок и презентации без облачных обращений."""
from pathlib import Path
import re
from pptx import Presentation
from pypdf import PdfReader
from PIL import Image

root = Path(__file__).resolve().parents[1]
for md in [root/'README.md',root/'architecture.md']:
    for link in re.findall(r'\]\(([^)]+)\)',md.read_text()):
        if '://' not in link and not link.startswith('#'):
            assert (md.parent/link.split('#')[0]).exists(), (md,link)
prs=Presentation(root/'presentation/BDA_Final_Defense.pptx')
assert len(prs.slides)==6
for slide in prs.slides:
    assert slide.has_notes_slide
    for shape in slide.shapes:
        # Прямоугольник фона может иметь погрешность в 1 EMU при переводе размеров.
        assert shape.left >= 0 and shape.top >= 0
        assert shape.left+shape.width <= prs.slide_width+10
        assert shape.top+shape.height <= prs.slide_height+10
pdf=PdfReader(root/'presentation/BDA_Final_Defense.pdf')
assert len(pdf.pages)==6
assert 'Карина' in pdf.pages[0].extract_text()
for page in pdf.pages[1:]:
    assert 'Карина' not in page.extract_text() and 'B24-CBS-01' not in page.extract_text()
assert Image.open(root/'architecture.png').width >= 1200
print('PASS: ссылки README/architecture, PPTX 6 слайдов + notes, PDF 6 страниц, границы объектов, PNG')
