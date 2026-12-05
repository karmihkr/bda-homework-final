"""Шесть редактируемых слайдов и PDF из одного проверяемого макета.

Оформление: подлинный шаблон преподавателя; источники assets/sources.json.
PDF: ReportLab (тот же макет), --export-powerpoint на macOS,
либо --export-office для экспорта через LibreOffice.
"""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import tempfile
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from reportlab import rl_config
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'presentation'
ASSETS = OUT / 'assets'
W, H = 1280, 720
INK, PURPLE, ORANGE, GRAY = '25222C', '7900FF', 'FF4F12', '6D6875'
PALE, LINE = 'F0E7FA', 'E7E2EC'
TITLES = [
    'Прогнозирование сетевых сбоев на основе телеметрии',
    'Проблема и задача', 'Архитектура решения',
    'Демонстрация и результаты', 'Надёжность и эксплуатация',
    'Идеи для улучшения и выводы',
]


def build(export_office=False, export_powerpoint=False):
    OUT.mkdir(exist_ok=True)
    rl_config.useA85 = False
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333333), Inches(7.5)
    prs.core_properties.author = prs.core_properties.last_modified_by = 'Карина Кротова'
    prs.core_properties.title = TITLES[0]
    prs.core_properties.subject = 'Аналитика больших данных · B24-CBS-01'
    pdf = canvas.Canvas(str(OUT / 'BDA_Final_Defense.pdf'), pagesize=(960, 540), invariant=1)
    pdf.setTitle(TITLES[0]); pdf.setAuthor('Карина Кротова')
    for name, candidates in {
        'Body': ['/System/Library/Fonts/Supplemental/Arial.ttf', '/usr/share/fonts/truetype/msttcorefonts/Arial.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'],
        'Bold': ['/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/usr/share/fonts/truetype/msttcorefonts/Arial_Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'],
    }.items():
        font = next((Path(p) for p in candidates if Path(p).exists()), None)
        if font is None:
            raise RuntimeError('Для сборки PDF необходим Arial или DejaVu Sans')
        pdfmetrics.registerFont(TTFont(name, str(font)))
    checks, pictures = [], []
    slide = None

    def rect(x, y, w, h, fill):
        shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x/96), Inches(y/96), Inches(w/96), Inches(h/96))
        shape.fill.solid(); shape.fill.fore_color.rgb = RGBColor.from_string(fill)
        shape.line.fill.background()
        pdf.setFillColor('#'+fill)
        pdf.rect(x*.75, (H-y-h)*.75, w*.75, h*.75, fill=1, stroke=0)

    def text(x, y, w, h, value, size=24, fill=INK, bold=False):
        font = 'Bold' if bold else 'Body'
        lines = []
        for paragraph in value.split('\n'):
            line = ''
            for word in paragraph.split(' '):
                candidate = (line + ' ' + word).strip()
                if line and pdfmetrics.stringWidth(candidate, font, size*.75) > (w-2)*.75:
                    lines.append(line); line = word
                else:
                    line = candidate
            lines.append(line)
        assert all(pdfmetrics.stringWidth(s, font, size*.75) <= w*.75 for s in lines), value
        assert len(lines)*size*1.22 <= h, (value, len(lines)*size*1.22, h)
        assert 0 <= x and 0 <= y and x+w <= W and y+h <= H, value
        box = slide.shapes.add_textbox(Inches(x/96), Inches(y/96), Inches(w/96), Inches(h/96))
        tf = box.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.word_wrap = False
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = line; p.font.name = 'Arial'; p.font.size = Pt(size*.75)
            p.font.bold = bold; p.font.color.rgb = RGBColor.from_string(fill)
            p.line_spacing = Pt(size*1.22*.75); p.space_after = p.space_before = Pt(0)
            pdf.setFillColor('#'+fill); pdf.setFont(font, size*.75)
            pdf.drawString(x*.75, (H-y-size*.96-i*size*1.22)*.75, line)
        checks.append({'slide': len(prs.slides), 'text': '\n'.join(lines), 'bounds': [x,y,w,h], 'font_pt': size*.75})

    def picture(path, x, y, w, h, crop_top=0.):
        with Image.open(path) as im:
            cut = round(im.height*crop_top)
            viewport = im.crop((0,cut,im.width,im.height))
            ratio = min(w/viewport.width, h/viewport.height)
            iw, ih = viewport.width*ratio, viewport.height*ratio
        x += (w-iw)/2; y += (h-ih)/2
        shape = slide.shapes.add_picture(str(path), Inches(x/96), Inches(y/96), width=Inches(iw/96), height=Inches(ih/96))
        shape.crop_top = crop_top
        pdf.drawImage(ImageReader(viewport), x*.75, (H-y-ih)*.75, iw*.75, ih*.75, mask='auto')
        pictures.append({'slide': len(prs.slides), 'source': str(path.relative_to(ROOT)), 'bounds': [x,y,iw,ih], 'crop_top':crop_top})

    def start(index, subtitle=None, cover=False):
        nonlocal slide
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        rect(0,0,W,H,'FFFFFF')
        if cover:
            picture(ASSETS/'rtk_cover.png',0,0,W,H)
            picture(ASSETS/'rtk_logo_white.png',56,40,245,70)
        else:
            text(56,30,1120,60,TITLES[index-1],36,INK,True)
            picture(ASSETS/'rtk_mark.png',1232,24,26,44)
            rect(56,110,66,4,ORANGE)
            if subtitle:
                text(145,102,1055,36,subtitle,20,GRAY)
        text(1184,680,40,28,f'{index:02d}',20,'FFFFFF' if cover else GRAY)

    def finish(notes):
        slide.notes_slide.notes_text_frame.text = notes
        pdf.showPage()

    def panel(x,y,w,h,title,body):
        rect(x,y,w,h,'F8F7FA'); rect(x,y,4,h,PURPLE)
        text(x+22,y+20,w-44,50,title,26,INK,True)
        text(x+22,y+83,w-44,h-95,body,23,GRAY)

    compose = json.loads((ROOT/'docs/compose_validation.json').read_text())
    summary = compose['full']['summary']; metrics = summary['metrics']
    reference = json.loads((ROOT/'docs/reference/evaluation.json').read_text())
    for name, m in metrics.items():
        for key in ('roc_auc','average_precision'):
            assert abs(m[key]-reference['test_metrics'][name][key]) < 1e-12
    assert summary['test_rows'] == 84981
    assert compose['full']['before_repeat'] == compose['full']['after_repeat'] == '2|6|85221'
    tuned = metrics['XGBoost tuned']

    start(1,cover=True)
    text(56,173,1165,185,'Прогнозирование сетевых сбоев\nна основе телеметрии',54,'FFFFFF',True)
    rect(56,380,90,5,ORANGE)
    text(56,412,1120,90,'Архитектура и эксплуатация\nаналитического конвейера',32,'FFFFFF')
    text(56,548,800,48,'Карина Кротова  ·  B24-CBS-01',28,'FFFFFF',True)
    text(56,610,1000,30,'Аналитика больших данных',21,'FFFFFF')
    finish('Тема: '+TITLES[0]+'. Студент: Карина Кротова, группа B24-CBS-01. '
           'Обложка и логотип взяты из подлинного шаблона преподавателя: assets/sources.json. '
           'В названии обозначена прикладная область. Фактическая целевая переменная — будущие WARN/ERROR; '
           'она является прокси, а не независимо подтверждённым сетевым сбоем.')

    v2 = json.loads((ROOT/'docs/telemetry_v2/results.json').read_text())
    controls = json.loads((ROOT/'docs/telemetry_v2/negative_control_results.json').read_text())
    assert all(not c['mean_outside_warning_range'] for c in controls['summary'].values())
    integration = json.loads((ROOT/'docs/telemetry_v2/integration_validation.json').read_text())
    assert integration['models_verified'] and integration['pytest_passed']
    start(2,'Два разных исследования · общий горизонт прогноза: 7 суток')
    panel(56,180,352,365,'Исходная задача','Будущие WARN/ERROR.\nИсторическая телеметрия.\nROC-AUC около 0.50.\nУстойчивого сигнала нет.')
    panel(456,180,352,365,'Сценарий v2','Скрытая деградация.\nСлучайные инциденты.\nЛожные предупреждения.\nЦель — начало инцидента в следующие 7 суток.')
    panel(856,180,368,365,'Проверяемая польза','Ранжирование узлов.\nОценка FP и FN.\nБюджет тревог.\nРезультат v2 относится только к симуляции.')
    rect(56,580,1168,65,PALE)
    text(78,594,1124,42,'Version B — новая цель и новые данные. Это не рост качества прежней модели.',25,INK,True)
    finish('Исходная задача использует WARN/ERROR как прокси, не подтверждённые сетевые аварии. Исходный XGBoost ROC-AUC 0.490520884, AP 0.023886681; forward-time средний AUC 0.502946860. '
           'В отдельном симуляторе v2 latent health влияет на телеметрию и stochastic hazard. Onset событий создаётся независимо от итоговой таблицы признаков; внезапные события и ложные WARN сохраняются. '
           'Общий горизонт 7 суток обеспечивает методологическую, но не численную сопоставимость разных целей. Производственный эффект не доказан.')

    start(3,'Исходный pipeline сохранён · Version B подключается отдельным профилем')
    lanes = [
        (180,'Исходный поток',[('JSONL','Учебная телеметрия'),('Признаки','Оригинальный Parquet'),('ML','LR и XGBoost'),('PostgreSQL / BI','Исходная цель WARN/ERROR')]),
        (395,'Отдельная симуляция v2',[('Симулятор','Телеметрия + инциденты'),('DVC v2','Канонический набор'),('Модель','Прогноз без обучения'),('PostgreSQL / BI','Отдельные run_id и цель')])]
    for y,label,nodes in lanes:
        text(56,y-37,1168,32,label,23,PURPLE,True)
        for col,(title,sub) in enumerate(nodes):
            x=56+col*300
            rect(x,y,268,123,PALE if col in (1,3) else 'F8F7FA')
            text(x+16,y+18,238,38,title,22,INK,True)
            text(x+16,y+69,238,54,sub,20,GRAY)
            if col<3:text(x+271,y+42,28,40,'→',25,PURPLE,True)
    rect(56,568,1168,77,'F8F7FA')
    text(76,584,1128,45,'DVC: отдельные версии · Compose: режим v2 · PostgreSQL: без дублей · BI: выбор запуска',23,PURPLE,True)
    finish('По умолчанию docker compose up --build по-прежнему запускает исходные db/pipeline/bi. '
           'Дополнительный docker-compose.v2.yml объявляет profile v2. final_bda.pipeline_v2 только загружает проверенные модели и canonical-данные; модели не переобучаются. '
           'run_id учитывает SHA-256 данных, модели и кода. Существующая транзакционная схема PostgreSQL сохраняет отдельные строки runs, metrics и predictions; повтор идемпотентен. '
           'BI подписывает разные цели и позволяет сравнивать seed внутри v2. Данные v2 отслеживаются отдельно data/telemetry_v2/canonical.dvc. Google Drive push оставлен автору, облачная загрузка не заявляется.')

    start(4,'Синтетическая телеметрия v2; прогноз симулированных инцидентов за 7 дней')
    headers=[(68,130,'Seed'),(210,400,'Выбрано по validation'),(650,180,'ROC-AUC'),(855,160,'AP'),(1030,170,'Доля класса')]
    for x,w,label in headers:text(x,174,w,35,label,22,GRAY,True)
    labels={'xgb_default':'XGBoost: базовый','lr_C1':'Логистическая регрессия','xgb_regularized':'XGBoost: регуляризация'}
    for i,entry in enumerate(v2['seeds']):
        m=entry['models'][entry['selected']]['test'];y=232+i*78
        rect(56,y-10,1168,64,PALE if i%2==0 else 'F8F7FA')
        for x,w,value in [(68,130,str(entry['seed'])),(210,400,labels[entry['selected']]),(650,180,f"{m['roc_auc']:.6f}"),(855,160,f"{m['average_precision']:.6f}"),(1030,170,f"{m['prevalence']:.2%}")]:
            text(x,y,w,40,value,25,INK,True)
    text(68,469,1150,72,'Пилот и три заранее заданных seed. Test зарезервирован до выбора моделей.\nКонтроли с перестановкой меток: средний AUC 0.480 / 0.482 / 0.500.',23,GRAY)
    rect(56,580,1168,65,PALE)
    text(78,594,1124,42,'Результат симуляции. Качество на реальных авариях не проверено.',27,INK,True)
    finish('Числа прочитаны из docs/telemetry_v2/results.json; они пересчитаны из сохранённых моделей и y/score. '
           'Модели и пороги для всех трёх seed выбраны до первого test score. Три seed имеют по1200 узлов,252 суток и9600 test-прогнозов. '
           'При validation-пороге20/1000: precision/recall/F1 и FP/FN приведены в полном отчёте. Численный порог может превысить бюджет на test, отдельный top-K удерживает его. '
           '96 новых label-permutation рефитов дают средние AUC около0.5; ни один не достиг исходной выбранной модели. Это диагностический null при зависимых узлах/датах, не строгий тест exchangeability. '
           'Нельзя представлять это как улучшение с0.49 до0.78 на прежнем наборе. Нет production validation; требуется реальная наблюдаемая телеметрия и независимые метки.')

    start(5,'Выполненные локальные проверки · удалённый CI учитывается отдельно')
    panel(56,173,568,182,'Данные и версии','DVC: исходный набор и v2\nЛокальное восстановление: SHA-256\nGoogle Drive push ожидает автора')
    panel(656,173,568,182,'Сервисы и хранение','Оригинальный demo сохранён\nРежим v2 → PostgreSQL → BI\nПовторная запись без дублей')
    panel(56,380,568,182,'Тесты и контроль утечки',f"pytest: {integration['pytest_count']} тестов пройдено\nБудущее и скрытые состояния исключены\n96 обучений с перестановкой меток")
    panel(656,380,568,182,'Воспроизводимость','Модель → прогноз → метрики\nПороги выбираются на validation\nУдалённый CI не проверялся')
    rect(56,590,1168,57,PALE)
    text(78,604,1124,38,'Учебная симуляция. Промышленное внедрение не заявляется.',25,PURPLE,True)
    finish('Источники: docs/telemetry_v2/integration_validation.json, negative_control_results.json и dvc_verification.json. '
           'Полный pytest включает оригинальный smoke, SQLite idempotency, BI AppTest и тесты v2. '
           'DVC local restore из отдельной временной папки совпал по SHA-256; Google Drive push/pull в текущем запуске не выполнялся. '
           'Optional Compose smoke и проверка PostgreSQL описаны отдельно в runtime evidence; статус удалённого CI не подменяется локальным PASS. '
           'Вероятности между macOS/Linux: atol1e-12, для float32 дополнительно rtol4epsilon; ранговые и операционные метрики должны совпадать точно. '
           'Проверены cutoff, target horizon, временные границы, delayed incident registry, отсутствие latent/scenario полей в X, повторный fit и сериализация.')

    start(6,'Инженерный результат и границы научного вывода')
    panel(56,180,352,365,'Что достигнуто','Исходный конвейер\nОтдельная симуляция v2\nDVC и модели\nОтдельный режим Compose\nPostgreSQL и Streamlit\nПроверяемые результаты')
    panel(456,180,352,365,'Ограничения','WARN/ERROR: AUC около0.50\nv2: иная цель и данные\nСимулятор не откалиброван по реальной сети\nКонтроли имеют разброс')
    panel(856,180,368,365,'Следующие шаги','Реальная телеметрия\nПодтверждённые инциденты\nУчёт времени доставки\nВнешняя временная проверка\nПороги по затратам и ресурсу инженеров')
    rect(56,580,1168,65,PALE)
    text(78,594,1124,42,'Симуляция проверяет гипотезу. Реальная эксплуатационная польза ещё не доказана.',25,INK,True)
    finish('Исходное заключение не переписано: исходная синтетическая задача WARN/ERROR почти случайна. '
           'Version B позволяет проверить работу процесса прогнозирования при наличии явно заданной временной деградации, но не доказывает полезность для реальных аварий. '
           'Реалистичность hazard, шумов и пропусков требует независимой калибровки. Три seed и8 test-cutoff ограничивают устойчивость вывода. '
           'Label-shuffle распределения и feature-permutation контроли не являются универсальным доказательством отсутствия утечки. '
           'Следующий шаг — наблюдаемые production-данные, подтверждённые onset инцидентов, ingest timestamps и измеренная операционная ёмкость.')

    prs.save(OUT/'BDA_Final_Defense.pptx'); pdf.save()
    pdf_method = 'ReportLab: общий с PPTX макет; не нативный экспорт Office'
    # При ошибке Office протокол должен описывать реально оставшийся PDF,
    # а не хранить устаревший PASS предыдущей сборки.
    (OUT/'layout_validation.json').write_text(json.dumps({
        'slides':6,'titles':TITLES,'bounds_and_line_width_checks':'PASS',
        'pdf_method':pdf_method,'elements':checks,'images':pictures,
    },ensure_ascii=False,indent=2))
    if export_powerpoint:
        # Нативный PDF сохраняем во временный файл, проверяем и только затем заменяем.
        import pymupdf
        with tempfile.TemporaryDirectory(dir='/tmp') as temp:
            target = Path(temp)/'export.pdf'
            source = Path(temp)/f'BDA_Export_{Path(temp).name}.pptx'
            shutil.copyfile(OUT/'BDA_Final_Defense.pptx', source)
            script = ('with timeout of 50 seconds\n'
                      'tell application "Microsoft PowerPoint"\n'
                      f'open POSIX file {json.dumps(str(source))}\n'
                      f'save active presentation in POSIX file {json.dumps(str(target))} as save as PDF\n'
                      'end tell\nend timeout\n')
            subprocess.run(['osascript','-e',script],check=True,timeout=60)
            with pymupdf.open(target) as exported:
                assert len(exported) == 6
            shutil.copyfile(target, OUT/'BDA_Final_Defense.pdf')
        pdf_method = 'Microsoft PowerPoint: экспорт фактического PPTX'
    if export_office:
        office = shutil.which('libreoffice') or shutil.which('soffice')
        if not office:
            raise RuntimeError('LibreOffice недоступен. PDF общего макета сохранён; нативный экспорт не выполнен.')
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([office,'--headless','--convert-to','pdf','--outdir',temp,str(OUT/'BDA_Final_Defense.pptx')], check=True)
            shutil.copyfile(Path(temp)/'BDA_Final_Defense.pdf',OUT/'BDA_Final_Defense.pdf')
        pdf_method = 'LibreOffice: экспорт фактического PPTX'
    reopened = Presentation(OUT/'BDA_Final_Defense.pptx')
    assert len(reopened.slides) == 6
    (OUT/'layout_validation.json').write_text(json.dumps({
        'slides': 6, 'titles': TITLES, 'bounds_and_line_width_checks': 'PASS',
        'pdf_method': pdf_method, 'elements': checks, 'images': pictures,
    },ensure_ascii=False,indent=2))
    print('Созданы PPTX и PDF: 6 слайдов; границы и ширина строк проверены.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export-office', action='store_true')
    parser.add_argument('--export-powerpoint', action='store_true')
    args = parser.parse_args()
    if args.export_office and args.export_powerpoint:
        parser.error('Выберите один механизм экспорта Office')
    build(args.export_office, args.export_powerpoint)
