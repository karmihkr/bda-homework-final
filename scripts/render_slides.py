"""Рендер всех страниц PDF и обзор 2 × 3 с явными номерами и полями."""
from pathlib import Path
import json
import pymupdf
from PIL import Image, ImageDraw, ImageFont


def render():
    root = Path(__file__).resolve().parents[1] / 'presentation'
    doc = pymupdf.open(root / 'BDA_Final_Defense.pdf')
    assert len(doc) == 6, f'Ожидалось 6 страниц, получено {len(doc)}'
    thumb_w, thumb_h, gap, label_h = 640, 360, 24, 34
    contact = Image.new('RGB', (2*thumb_w+3*gap, 3*(thumb_h+label_h)+4*gap), '#E7E2EC')
    draw = ImageDraw.Draw(contact)
    font_paths = ['/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
    font = ImageFont.truetype(next(p for p in font_paths if Path(p).exists()), 20)
    tiles = []
    for i, page in enumerate(doc):
        path = root / f'slide_{i+1:02d}.png'
        page.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5), alpha=False).save(path)
        with Image.open(path) as source:
            im = source.convert('RGB').resize((thumb_w,thumb_h),Image.Resampling.LANCZOS)
        x,y = gap+(i%2)*(thumb_w+gap), gap+(i//2)*(thumb_h+label_h+gap)
        draw.text((x+4,y+3),f'{i+1:02d} / 06',fill='#25222C',font=font)
        contact.paste(im,(x,y+label_h))
        # Доказывает, что в обзоре помещён каждый полный слайд.
        assert contact.crop((x,y+label_h,x+thumb_w,y+label_h+thumb_h)).tobytes() == im.tobytes()
        tiles.append({'slide':i+1,'bounds':[x,y+label_h,thumb_w,thumb_h]})
    contact.save(root / 'slides_overview.png')
    report_path = root / 'layout_validation.json'
    report = json.loads(report_path.read_text())
    report.update({'pdf_pages':len(doc),'rendered_png_count':len(tiles),'overview_slide_count':len(tiles),
                   'overview_tiles':tiles,'overview_complete_image_checks':'PASS'})
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('PASS: 6 страниц, 6 PNG; обзор содержит 6 полных изображений с нумерацией.')


if __name__ == '__main__':
    render()
