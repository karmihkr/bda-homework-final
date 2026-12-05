"""Локальные редактируемые PPTX и PDF из единого макета, без облачных сервисов."""
from pathlib import Path
import json
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'presentation'
OUT.mkdir(exist_ok=True)
W, H = 1280, 720
NAVY, PURPLE, ORANGE, GRAY = '11152C', '6B3CF0', 'FF7B3D', '596176'
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333333), Inches(7.5)
prs.core_properties.author = 'Карина Кротова'
prs.core_properties.last_modified_by = 'Карина Кротова'
prs.core_properties.title = 'Прогноз будущих WARN/ERROR по сетевой телеметрии'
prs.core_properties.subject = 'Big Data Analytics · B24-CBS-01 · индивидуальный проект'
pdf = canvas.Canvas(str(OUT / 'BDA_Final_Defense.pdf'), pagesize=(960, 540))
pdf.setTitle('Big Data Analytics: прогноз будущих WARN/ERROR')
pdf.setAuthor('Карина Кротова')
for name, candidates in {
    'Body': ['/System/Library/Fonts/Supplemental/Arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'],
    'Bold': ['/System/Library/Fonts/Supplemental/Arial Bold.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf']
}.items():
    font = next((Path(p) for p in candidates if Path(p).exists()), None)
    if font is None:
        raise RuntimeError('Для сборки PDF установите Arial либо DejaVu Sans')
    pdfmetrics.registerFont(TTFont(name, str(font)))

slide = None
layout_checks = []

def color(value):
    return RGBColor.from_string(value)


def rect(x,y,w,h,fill,line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x/96), Inches(y/96), Inches(w/96), Inches(h/96))
    shape.fill.solid(); shape.fill.fore_color.rgb = color(fill)
    shape.line.fill.background()
    pdf.setFillColor('#'+fill)
    pdf.rect(x*.75,(H-y-h)*.75,w*.75,h*.75,fill=1,stroke=0)


def text(x,y,w,h,value,size=28,fill=NAVY,bold=False):
    # Переносы заданы явно и одинаковы в двух форматах.
    font = 'Bold' if bold else 'Body'
    for line in value.split('\n'):
        if pdfmetrics.stringWidth(line,font,size*.75) > w*.75:
            raise ValueError(f'Текст выходит за ширину: {line}')
    if len(value.split('\n')) * size * 1.24 > h:
        raise ValueError(f'Недостаточная высота: {value}')
    assert 0 <= x and 0 <= y and x+w <= W and y+h <= H
    box = slide.shapes.add_textbox(Inches(x/96), Inches(y/96), Inches(w/96), Inches(h/96))
    tf = box.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.word_wrap = False
    for i, line in enumerate(value.split('\n')):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.name = 'Arial'; p.font.size = Pt(size*.75); p.font.bold = bold
        p.font.color.rgb = color(fill)
        p.line_spacing = Pt(size*1.24*.75)
        p.space_after = Pt(0); p.space_before = Pt(0)
        pdf.setFillColor('#'+fill); pdf.setFont(font,size*.75)
        pdf.drawString(x*.75,(H-y-size*.96-i*size*1.24)*.75,line)
    layout_checks.append({'slide':len(prs.slides),'text':value,'bounds':[x,y,w,h]})


def picture(path,x,y,w,h):
    image = Image.open(path)
    ratio = min(w/image.width,h/image.height)
    iw, ih = image.width*ratio,image.height*ratio
    slide.shapes.add_picture(str(path), Inches(x/96), Inches(y/96), width=Inches(iw/96), height=Inches(ih/96))
    pdf.drawImage(str(path),x*.75,(H-y-ih)*.75,iw*.75,ih*.75)


def start(title,section):
    global slide
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rect(0,0,W,H,'F6F7FB')
    rect(0,0,14,H,PURPLE)
    text(64,28,1150,30,'BDA / '+section,18,PURPLE,True)
    text(64,78,1150,110,title,42,NAVY,True)
    rect(64,654,1150,2,'DDE0EA')
    text(64,674,1050,26,'Карина Кротова  ·  B24-CBS-01  ·  Индивидуальный учебный проект',16,GRAY)
    text(1175,670,40,30,f'{len(prs.slides):02d}',20,PURPLE,True)


def finish(notes):
    slide.notes_slide.notes_text_frame.text = notes
    pdf.showPage()


def card(x,y,w,title,body):
    rect(x,y,w,175,'FFFFFF')
    rect(x,y,5,175,PURPLE)
    text(x+24,y+18,w-46,45,title,27,NAVY,True)
    text(x+24,y+72,w-46,95,body,23,GRAY)

start('Прогноз будущих WARN/ERROR\nпо сетевой телеметрии','ФИНАЛЬНЫЙ ПРОЕКТ')
text(68,240,1000,90,'От учебных JSONL до воспроизводимой\nаналитической системы',34,GRAY)
rect(68,365,820,5,ORANGE)
text(68,410,1020,110,'Карина Кротова\nГруппа B24-CBS-01 · индивидуальная работа',30,NAVY,True)
text(68,557,1120,60,'Синтетические данные · Big Data Analytics\nАвторский корпоративный стиль; не официальный шаблон РТК ИТ',20,GRAY)
finish('Учебный проект объединяет существующее исследование телеметрии с DVC, PostgreSQL, BI и CI. '
       'Подлинный редактируемый шаблон РТК ИТ среди файлов проекта не найден; используются собственные макеты без корпоративных логотипов.')

start('Проблема и цель исследования','ПОСТАНОВКА ЗАДАЧИ')
card(64,200,555,'Проблема','Можно ли заранее выделить узлы,\nна которых появятся WARN/ERROR?\nЭто сообщения логов, не аварии.')
card(650,200,565,'Данные','1 849 246 измерений · 45 000 узлов\n90 суток синтетической телеметрии\nCDR и обращения — вне модели.')
card(64,415,555,'Метод','История 7 суток → прогноз 7 суток\nХронологические train / val / test\nLR и два варианта XGBoost')
card(650,415,565,'Ожидаемый результат','Честная оценка качества и тревог\nСохранённые прогнозы и метрики\nПовторяемый запуск системы')
finish('CDR и обращения присутствуют в исходном комплекте, но проверенного ключа для связи с сетевым узлом нет. '
       'Выбрана существующая задача с воспроизводимыми признаками и метками. Отсутствие полезного сигнала также является исследовательским результатом.')

start('Архитектура: данные → модель → BI','СИСТЕМА')
boxes = [(64,'Телеметрия','JSONL / demo'),(298,'ETL','Проверка + UTC'),(532,'Признаки','Parquet · 7 суток'),(766,'Модель','LR / XGBoost'),(1000,'Результат','Метрики + БД')]
for x,title,sub in boxes:
    rect(x,220,210,125,'FFFFFF')
    text(x+12,239,188,42,title,26,NAVY,True)
    text(x+12,294,190,35,sub,19,GRAY)
    if x < 1000:
        text(x+211,260,23,32,'→',20,PURPLE,True)
rect(64,395,340,145,'EEE9FE'); text(84,412,300,42,'DVC → Google Drive',26,PURPLE,True)
text(84,463,300,60,'Версия полного Parquet\nID задан; OAuth не завершён',21,GRAY)
rect(434,395,365,145,'FFFFFF'); text(454,412,320,42,'PostgreSQL → Streamlit',25,NAVY,True)
text(454,463,320,60,'Транзакции и уникальные ключи\nПанель читает данные из БД',21,GRAY)
rect(829,395,386,145,'FFFFFF'); text(849,412,340,42,'Docker Compose + CI',26,NAVY,True)
text(849,463,340,60,'pipeline / db / bi\nКаждый push: тесты и build',21,GRAY)
text(68,578,1120,42,'Порог и параметры выбираются по validation. Test — только окончательная оценка.',22,GRAY)
finish('Полная схема находится в architecture.md и architecture.png. DVC версионирует полный набор признаков. '
       'Google Drive не объявляется работающим без успешной OAuth-проверки. Docker Compose фактически проверен: PostgreSQL и BI healthy, pipeline exit 0. '
       'Компактный demo использует тот же код признаков и моделей; это отдельный эксперимент.')

start('Результаты: полезный сигнал не выявлен','ОЦЕНКА И ДЕМОНСТРАЦИЯ')
e = json.loads((ROOT/'docs/reference/evaluation.json').read_text())
text(64,195,510,70,'Полный расчёт в Docker Compose\n84 981 наблюдение на test',26,NAVY,True)
t = e['test_metrics']['XGBoost tuned']; a=e['threshold']['test']
text(64,290,520,170,f'XGBoost tuned\nROC-AUC  {t["roc_auc"]:.4f}    AP  {t["average_precision"]:.4f}\nДоля класса  {t["positives"]/t["n"]:.2%}\nRecall при val-пороге  {a["recall"]:.2%}',27,NAVY)
text(64,490,505,125,'Качество близко к случайному.\nОснований для внедрения нет.\nПорог: 44,94 тревоги / 1000 на test\nпри бюджете 20 / 1000 на validation.',23,GRAY)
shot = ROOT/'docs/dashboard_compose.png'
if not shot.exists():
    shot = ROOT/'docs/dashboard_demo.png'
if shot.exists():
    picture(shot,610,195,605,393)
    text(610,596,605,43,'Реальный BI · полный набор · PostgreSQL' if 'compose' in shot.name else 'Реальный локальный BI · demo · SQLite',19,GRAY)
else:
    rect(610,210,605,370,'EEE9FE')
    text(640,245,540,220,'Демонстрация на защите\n\nCompose → PostgreSQL → BI\nПовторный pipeline без дублей\nDVC status и pytest\nМетрики из сохранённых данных',26,PURPLE)
finish('Числа относятся к сохранённому историческому эксперименту; новый локальный расчёт описан отдельно в docs/final_validation.md. Источник чисел — неизменённый evaluation.json предыдущего полного расчёта: поиск по двум кандидатам, не 16 из стандартного config.json. '
       'AP сопоставим с частотой положительного класса. При validation-пороге на test превышен бюджет тревог. '
       'Скриншот показывает реальную панель полного набора в PostgreSQL Docker Compose. Повторный Linux-расчёт воспроизвёл исторические ROC-AUC и AP всех трёх моделей; см. docs/compose_validation.json. '
       'Демонстрация: запустить Compose, дождаться pipeline, открыть BI, повторить pipeline и сравнить количество строк.')

start('Надёжность и воспроизводимость','ИНЖЕНЕРНАЯ ЧАСТЬ')
card(64,200,555,'Данные и признаки','DVC: полный features.parquet\nSHA-256, схема и происхождение\nGoogle Drive: OAuth требуется')
card(650,200,565,'Автоматические проверки','pytest: границы времени и схема\nЗагрузка моделей, BI, идемпотентность\nCI: тесты + build + Compose smoke')
card(64,415,555,'Запуск и хранение','Compose: pipeline / db / bi\nHealthcheck, volume, повтор чтения\nОдин run_id → без дублей в БД')
card(650,415,565,'Контроль эксперимента','Seed 42 · версии зависимостей\nTrain-only обучение preprocessing\nСтарые модели и отчёты сохранены')
finish('Различаем написанный код и проверенную инфраструктуру. Локальные Python-проверки описаны в docs/final_validation.md. '
       'GitHub Actions начнёт работу после личного push автора; зелёный статус заранее не заявляется. '
       'Docker runtime и восстановление BI после временного отключения БД проверены. Google Drive ожидает личной OAuth-авторизации.')

start('Выводы и следующие шаги','ИТОГИ')
text(64,200,1120,62,'Собрана единая система: признаки → модели → метрики → БД → BI.',29,NAVY,True)
rect(64,295,555,290,'FFFFFF'); rect(650,295,565,290,'EEE9FE')
text(88,317,510,44,'Что ограничивает результат',28,NAVY,True)
text(88,385,510,170,'• Синтетическая телеметрия\n• WARN/ERROR вместо инцидентов\n• Нет времени доставки ingest_ts\n• Слабое качество ранжирования',25,GRAY)
text(674,317,515,44,'Что улучшать дальше',28,PURPLE,True)
text(674,385,515,170,'• Независимая разметка аварий\n• Учёт доступности данных во времени\n• Проверка дрейфа и калибровки\n• DVC remote и мониторинг качества',25,GRAY)
text(68,605,1120,32,'Итог: воспроизводимое исследование с честной оценкой границ применимости.',23,NAVY,True)
finish('Главное достижение — инженерная воспроизводимость существующего исследования с прозрачными ограничениями. '
       'Следующий научный шаг — улучшить разметку и проверить наличие предиктивного сигнала, а не маскировать слабые метрики. '
       'Автор лично проверяет изменения, создаёт commit и выполняет push. Сдаётся только URL репозитория.')

prs.save(OUT/'BDA_Final_Defense.pptx')
pdf.save()
assert len(Presentation(OUT/'BDA_Final_Defense.pptx').slides) == 6
(OUT/'layout_validation.json').write_text(json.dumps({'slides':6,'text_boxes':len(layout_checks),
    'bounds_and_line_width_checks':'PASS','elements':layout_checks},ensure_ascii=False,indent=2))
print('Созданы PPTX и PDF: 6 слайдов; границы и ширина строк проверены.')
