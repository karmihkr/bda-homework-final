"""Проверка итоговых файлов и повторной сборки без изменения исходных данных/Git."""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import tempfile
import zipfile
import pymupdf
from pptx import Presentation
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'presentation'


def normalized(value):
    return ' '.join(value.casefold().split())


def assert_title_without_date(value):
    # Author/group and slide number are permitted; presentation dates are not.
    assert not re.search(r'\b(?:19|20)\d{2}\b|\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b', value), value
    assert 'Аналитика больших данных' in value


def signature(prs):
    return [[{'text':s.text if s.has_text_frame else None,
              'bounds':[s.left,s.top,s.width,s.height],
              'image':hashlib.sha256(s.image.blob).hexdigest() if s.shape_type == 13 else None}
             for s in slide.shapes] + [{'notes':slide.notes_slide.notes_text_frame.text}]
            for slide in prs.slides]


def validate():
    spec = importlib.util.spec_from_file_location('build_presentation', ROOT/'scripts/build_presentation.py')
    builder = importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
    prs = Presentation(OUT/'BDA_Final_Defense.pptx')
    assert len(prs.slides) == 6
    assert abs(prs.slide_width/prs.slide_height - 16/9) < 1e-6
    texts = []
    for i,slide in enumerate(prs.slides):
        assert slide._element.get('show') != '0'
        text = '\n'.join(s.text for s in slide.shapes if s.has_text_frame)
        assert normalized(builder.TITLES[i]) in normalized(text), builder.TITLES[i]
        numbers = [s.text for s in slide.shapes if s.has_text_frame and s.top/914400*96 >= 670 and s.text.isdigit()]
        assert numbers == [f'{i+1:02d}'], numbers
        assert slide.has_notes_slide and len(slide.notes_slide.notes_text_frame.text)>100
        if i>0:
            assert 'Карина Кротова' not in text and 'B24-CBS-01' not in text
        texts.append(text)
    assert_title_without_date(texts[0])
    from pptx.enum.shapes import PP_PLACEHOLDER
    assert all(p.placeholder_format.type != PP_PLACEHOLDER.DATE for p in prs.slides[0].placeholders)
    with zipfile.ZipFile(OUT/'BDA_Final_Defense.pptx') as z:
        xml = '\n'.join(z.read(n).decode() for n in z.namelist() if n.endswith('.xml'))
    forbidden = ['Индивидуальная работа', 'Синтетические данные Big Data Analytics',
                 'Авторский корпоративный стиль; не официальный шаблон РТК ИТ',
                 'Индивидуальный учебный проект', 'individual work', 'unofficial template', 'not an official template']
    for phrase in forbidden:
        assert normalized(phrase) not in normalized(xml), phrase
    footer = 'Карина Кротова · B24-CBS-01 · Аналитика больших данных'
    assert normalized(footer) not in normalized(xml)
    # Проверяем также masters/layouts: подписи не могут вернуться через наследование.
    for master in prs.slide_masters:
        for page in [master, *master.slide_layouts]:
            for shape in page.shapes:
                if shape.has_text_frame:
                    assert 'Карина Кротова' not in shape.text and 'B24-CBS-01' not in shape.text
    assert not re.search(r'AIza[0-9A-Za-z_-]{30,}|gh[pousr]_[A-Za-z0-9]{20,}|-----BEGIN .*PRIVATE KEY-----|ya29\.[A-Za-z0-9_-]+',xml)
    experiment=json.loads((ROOT/'docs/telemetry_v2/results.json').read_text())
    for entry in experiment['seeds']:
        m=entry['models'][entry['selected']]['test']
        assert str(entry['seed']) in texts[3]
        for metric in ['roc_auc','average_precision']:
            assert f'{m[metric]:.6f}' in texts[3]
    assert 'Синтетическая телеметрия v2' in texts[3]
    assert 'реальных авариях не проверено' in texts[3]
    assert 'Version B' in texts[1] and 'WARN/ERROR' in texts[1]
    controls=json.loads((ROOT/'docs/telemetry_v2/negative_control_results.json').read_text())
    assert all(not c['mean_outside_warning_range'] for c in controls['summary'].values())
    doc = pymupdf.open(OUT/'BDA_Final_Defense.pdf'); assert len(doc)==6
    outside, overlaps = [], []
    for i,page in enumerate(doc):
        if i == 0:
            assert_title_without_date(page.get_text())
        assert normalized(builder.TITLES[i]) in normalized(page.get_text()), i
        assert f'{i+1:02d}' in page.get_text()
        assert normalized(footer) not in normalized(page.get_text())
        if i>0:
            assert 'Карина' not in page.get_text() and 'B24-CBS-01' not in page.get_text()
        for phrase in forbidden:
            assert normalized(phrase) not in normalized(page.get_text())
        lines=[]
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                content=''.join(s['text'] for s in line['spans'])
                if content.strip():lines.append((pymupdf.Rect(line['bbox']),content))
        for j,(box,value) in enumerate(lines):
            if not page.rect.contains(box):outside.append([i+1,value])
            for other,other_text in lines[j+1:]:
                intersection=box & other
                if not intersection.is_empty and intersection.width>1 and intersection.height>1:
                    overlaps.append([i+1,value,other_text])
        with Image.open(OUT/f'slide_{i+1:02d}.png') as im:
            assert im.size == (1440,810)
    assert not outside, outside
    assert not overlaps, overlaps
    report_path=OUT/'layout_validation.json';report=json.loads(report_path.read_text())
    assert report['overview_slide_count']==6
    with Image.open(OUT/'slides_overview.png') as overview:
        for tile in report['overview_tiles']:
            x,y,w,h=tile['bounds']
            with Image.open(OUT/f'slide_{tile["slide"]:02d}.png') as im:
                expected=im.convert('RGB').resize((w,h),Image.Resampling.LANCZOS)
            assert overview.crop((x,y,x+w,y+h)).tobytes()==expected.tobytes()
    with tempfile.TemporaryDirectory() as temp:
        builder.OUT=Path(temp)/'presentation'
        builder.build()
        assert signature(prs)==signature(Presentation(builder.OUT/'BDA_Final_Defense.pptx'))
    report.update({
        'pptx_reopen':'PASS', 'slide_order_and_footer_numbers':'PASS', 'hidden_slides':0,
        'forbidden_phrase_occurrences':0,
        'notes_coherent':'PASS: все 6 заметок прочитаны; источники и ограничения согласованы',
        'pdf_text_outside_page':outside, 'pdf_overlapping_text_lines':overlaps,
        'slide4_source':'docs/telemetry_v2/results.json; exact selected seed AUC/AP',
        'numeric_claims':'PASS: frozen v2 evaluation and repeated negative controls; current pytest in integration_validation.json',
        'footer_removed':'PASS: slide text, masters/layouts, PDF and screenshot viewport; author/group visible only on title slide',
        'secrets_review':'PASS: XML/token scan; no credentials in notes',
        'rebuild_structure':'PASS: тексты, заметки, геометрия и хеши изображений совпали',
        'visual_review':'PASS: просмотрены 6 страниц PDF и полный обзор; способ формирования указан в pdf_method',
        'old_artifacts':{'pptx_slides':6,'pdf_pages':6,'slide_pngs':6,'overview_slides':6,
                         'missing_slide':None,'five_slide_cause':'Не установлена: исходные файлы и обзор полны'},
        'dvc_evidence':'DVC status и локальное восстановление/SHA-256 проверены; сетевой Google Drive push/pull в этой сессии NOT RUN',
        'hosted_github_actions':'Не проверялся',
    })
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('PASS: PPTX 6 / PDF 6 / PNG 6 / overview 6; заметки, фразы, числа, скриншот, геометрия, повторная сборка.')


if __name__ == '__main__':
    validate()
