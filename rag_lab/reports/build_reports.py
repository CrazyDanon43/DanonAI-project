from __future__ import annotations

from pathlib import Path
import json
import math

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "reports" / "final_assets"
OUT = ROOT / "reports" / "final"
OUT.mkdir(parents=True, exist_ok=True)

NAME = "Шайхутдинов Д.Р."
SHORT = "Шайхутдинов Д.Р."
GROUP = "831-73"
UNIVERSITY = "ФГБОУ ВО «Казанский национальный исследовательский технологический университет»"
DEPARTMENT = "Кафедра интеллектуальных систем и управления информационными ресурсами"
DIRECTION = "01.03.02 «Прикладная математика и информатика»"
CITY = "Казань, 2026"


def set_cell_bg(cell, color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=100, right=100) -> None:
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar")
        tcPr.append(tcMar)
    for tag, value in (("top", top), ("bottom", bottom), ("start", left), ("end", right)):
        node = tcMar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tcMar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run._r.addnext(fld)


def setup_document(header_text: str | None = None) -> Document:
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.first_line_indent = Cm(1.25)
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    if header_text:
        header = section.header.paragraphs[0]
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = header.add_run(header_text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run()
    run.font.name = "Times New Roman"
    run.font.size = Pt(10)
    add_page_number(footer)
    return doc


def p(doc, text: str = "", *, align=WD_ALIGN_PARAGRAPH.JUSTIFY, bold=False, italic=False,
      size=14, first=True, space_before=0, space_after=0, keep=False, color=None):
    par = doc.add_paragraph()
    par.alignment = align
    par.paragraph_format.first_line_indent = Cm(1.25) if first else Cm(0)
    par.paragraph_format.space_before = Pt(space_before)
    par.paragraph_format.space_after = Pt(space_after)
    par.paragraph_format.line_spacing = 1.5
    if keep:
        par.paragraph_format.keep_with_next = True
    run = par.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    run.font.name = "Times New Roman"
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    return par


def contents_line(doc, text: str, page: int) -> None:
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER

    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.line_spacing = 1.15
    par.paragraph_format.space_after = Pt(2)
    par.paragraph_format.tab_stops.add_tab_stop(Cm(16.2), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    run = par.add_run(f"{text}\t{page}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)


def h1(doc, text: str, *, center=False, page_break=False) -> None:
    par = doc.add_paragraph()
    if page_break:
        par.paragraph_format.page_break_before = True
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_before = Pt(8)
    par.paragraph_format.space_after = Pt(8)
    par.paragraph_format.keep_with_next = True
    run = par.add_run(text)
    run.bold = True
    run.font.size = Pt(16)
    run.font.name = "Times New Roman"


def h2(doc, text: str) -> None:
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_before = Pt(10)
    par.paragraph_format.space_after = Pt(4)
    par.paragraph_format.keep_with_next = True
    run = par.add_run(text)
    run.bold = True
    run.font.size = Pt(14)
    run.font.name = "Times New Roman"


def bullet(doc, text: str) -> None:
    par = doc.add_paragraph(style="List Bullet")
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.line_spacing = 1.5
    par.paragraph_format.space_after = Pt(0)
    run = par.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)


def caption(doc, text: str) -> None:
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_before = Pt(4)
    par.paragraph_format.space_after = Pt(8)
    run = par.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.italic = True


def figure(doc, path: Path, caption_text: str, width=16.0) -> None:
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_before = Pt(6)
    par.paragraph_format.space_after = Pt(2)
    run = par.add_run()
    run.add_picture(str(path), width=Cm(width))
    caption(doc, caption_text)


def code(doc, text: str, size=8.5) -> None:
    lines = text.strip("\n").splitlines()
    for line in lines:
        par = doc.add_paragraph()
        par.paragraph_format.first_line_indent = Cm(0)
        par.paragraph_format.left_indent = Cm(0.5)
        par.paragraph_format.line_spacing = 1.0
        par.paragraph_format.space_after = Pt(0)
        run = par.add_run(line if line else " ")
        run.font.name = "Consolas"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        run.font.size = Pt(size)
        run.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
        pPr = par._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "F2F2F2")
        pPr.append(shd)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def table(doc, headers: list[str], rows: list[list[str]], caption_text: str,
          widths: list[float] | None = None, size=11) -> None:
    caption(doc, caption_text)
    table_obj = doc.add_table(rows=1, cols=len(headers))
    table_obj.style = "Table Grid"
    table_obj.alignment = WD_TABLE_ALIGNMENT.CENTER
    table_obj.autofit = True
    hdr = table_obj.rows[0].cells
    for i, head in enumerate(headers):
        hdr[i].text = ""
        par = hdr[i].paragraphs[0]
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.first_line_indent = Cm(0)
        run = par.add_run(head)
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        set_cell_bg(hdr[i], "DCE6F1")
        set_cell_margins(hdr[i])
    trPr = table_obj.rows[0]._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    for row in rows:
        cells = table_obj.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            par = cells[i].paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER if i else WD_ALIGN_PARAGRAPH.LEFT
            par.paragraph_format.first_line_indent = Cm(0)
            par.paragraph_format.line_spacing = 1.0
            run = par.add_run(str(value))
            run.font.name = "Times New Roman"
            run.font.size = Pt(size)
            set_cell_margins(cells[i])
            cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    if widths:
        for i, width in enumerate(widths):
            for row in table_obj.rows:
                row.cells[i].width = Cm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def title_page(doc, kind: str, number: str | None, title: str, discipline: str, break_after=True) -> None:
    p(doc, "МИНОБРНАУКИ РОССИИ", align=WD_ALIGN_PARAGRAPH.CENTER, size=12, first=False)
    p(doc, "федеральное государственное бюджетное образовательное учреждение", align=WD_ALIGN_PARAGRAPH.CENTER, size=12, first=False)
    p(doc, "высшего образования", align=WD_ALIGN_PARAGRAPH.CENTER, size=12, first=False)
    p(doc, UNIVERSITY, align=WD_ALIGN_PARAGRAPH.CENTER, size=12, bold=True, first=False)
    p(doc, DEPARTMENT, align=WD_ALIGN_PARAGRAPH.CENTER, size=12, first=False)
    p(doc, DIRECTION, align=WD_ALIGN_PARAGRAPH.CENTER, size=12, first=False)
    p(doc, f"Группа {GROUP}", align=WD_ALIGN_PARAGRAPH.CENTER, size=12, first=False)
    for _ in range(4):
        p(doc, "", first=False)
    if kind == "lab":
        p(doc, "ОТЧЁТ", align=WD_ALIGN_PARAGRAPH.CENTER, size=24, bold=True, first=False)
        p(doc, f"по лабораторной работе № {number}", align=WD_ALIGN_PARAGRAPH.CENTER, size=16, first=False)
        p(doc, f"по дисциплине «{discipline}»", align=WD_ALIGN_PARAGRAPH.CENTER, size=14, first=False)
    else:
        p(doc, "КУРСОВОЙ ПРОЕКТ", align=WD_ALIGN_PARAGRAPH.CENTER, size=22, bold=True, first=False)
        p(doc, f"по дисциплине «{discipline}»", align=WD_ALIGN_PARAGRAPH.CENTER, size=14, first=False)
    p(doc, "на тему", align=WD_ALIGN_PARAGRAPH.CENTER, size=12, first=False)
    p(doc, f"«{title}»", align=WD_ALIGN_PARAGRAPH.CENTER, size=15, bold=True, first=False)
    for _ in range(5):
        p(doc, "", first=False)
    p(doc, f"Выполнил: {NAME}, группа {GROUP}", align=WD_ALIGN_PARAGRAPH.RIGHT, size=13, first=False)
    role = "Проверил" if kind == "lab" else "Руководитель"
    p(doc, f"{role}: Ахметшин Д.А.", align=WD_ALIGN_PARAGRAPH.RIGHT, size=13, first=False)
    for _ in range(4):
        p(doc, "", first=False)
    p(doc, CITY, align=WD_ALIGN_PARAGRAPH.CENTER, size=13, first=False)
    if break_after:
        doc.add_page_break()


def add_lab_intro(doc, title: str, goal: str, tasks: list[str], theory: list[str]) -> None:
    h1(doc, title, center=True)
    h2(doc, "Цель работы")
    p(doc, goal)
    h2(doc, "Задание")
    for item in tasks:
        bullet(doc, item)
    h2(doc, "Краткие теоретические сведения")
    for text in theory:
        p(doc, text)


def lab1() -> Path:
    doc = setup_document(f"{SHORT}, гр. {GROUP}")
    title_page(doc, "lab", "2", "Разработка RAG-системы для базы знаний КНИТУ", "Машинное обучение")
    add_lab_intro(
        doc,
        "ЛАБОРАТОРНАЯ РАБОТА № 2\nРАЗРАБОТКА RAG-СИСТЕМЫ ДЛЯ БАЗЫ ЗНАНИЙ КНИТУ",
        "разработать систему retrieval-augmented generation, которая отвечает на вопросы по базе знаний КНИТУ, опирается на найденные фрагменты и отказывается отвечать, если факта в базе нет.",
        [
            "собрать и очистить корпус текстов о КНИТУ;",
            "разбить документы на смысловые чанки и убрать почти-дубли;",
            "построить эмбеддинги и гибридный поиск (векторы + BM25);",
            "подключить генеративную модель и строгий промпт;",
            "проверить качество на контрольном наборе вопросов.",
        ],
        [
            "RAG (Retrieval-Augmented Generation) — схема, в которой генеративная модель получает не только вопрос, но и несколько найденных фрагментов базы знаний. Это снижает число выдумок и позволяет отвечать по закрытому корпусу без дообучения самой LLM.",
            "Поиск состоит из двух веток. Векторный поиск сравнивает эмбеддинги вопроса и чанка по косинусной близости; модель bge-m3 даёт 1024-мерные векторы. Лексический поиск BM25 учитывает точные совпадения слов и полезен для имён, телефонов и аббревиатур. Гибридная оценка в проекте имеет вид 0,62·cosine + 0,38·BM25 с бонусами за ключевые фразы.",
            "Генерация выполняется моделью gemma3:4b через Ollama. В системном промпте запрещено использовать знания вне контекста; если ответа нет, модель возвращает фиксированную фразу отказа. Temperature = 0, поэтому ответы стабильны.",
        ],
    )
    h2(doc, "Исходные данные и архитектура")
    p(doc, "Корпус собран из трёх текстовых источников: краткого описания кампуса, структурированной базы с вопросами и ответами и большой справки 2026 года с адресами, телефонами, институтами и общежитиями. После нарезки и дедупликации получилось 124 чанка; каждый чанк хранит источник, раздел, тип и порядковый номер.")
    table(doc, ["Источник", "Чанков", "Что внутри"], [
        ["about-knitu.txt", "10", "кампус, корпуса, столовая, магазин"],
        ["knitu_knowledge_base.txt", "71", "разделы и готовые пары «вопрос — ответ»"],
        ["KNITU_info.txt", "43", "адреса, телефоны, институты, общежития, поступление"],
        ["Итого", "124", "единый индекс"],
    ], "Таблица 1 — Состав корпуса", [5.5, 3, 9])
    figure(doc, ASSETS / "rag_pipeline.png", "Рисунок 1 — Конвейер RAG: от документов до ответа")
    p(doc, "Приложение работает по схеме: браузер → Flask → гибридный поиск в PostgreSQL/pgvector → промпт с контекстом → Ollama. Если PostgreSQL недоступен, предусмотрен локальный numpy-индекс; если недоступна Ollama, включается лексический режим и tiny-net fallback.")
    h2(doc, "Реализация")
    p(doc, "Нарезка выполняется в app/rag/corpus.py. Парсер учитывает два формата: разделы, разделённые линиями из символов «=», и нумерованные справки вида «1. …», «5.1. …». Дубли отбрасываются по Jaccard-близости четвёрок слов с порогом 0,82. Для пар «вопрос — ответ» лексический текст строится по вопросу и первым 140 символам ответа, иначе BM25 начинает ранжировать длинные списки выше точного вопроса.")
    code(doc, """def _search_text(chunk: dict) -> str:
    if chunk["kind"] == "qa":
        match = re.search(r"Вопрос:\\s*(.+?)\\nОтвет:\\s*(.+)", chunk["content"], re.S)
        if match:
            return f"{match.group(1)} {match.group(2)[:140]}"
    return f"{chunk['section']} {chunk['content']}\"""")
    p(doc, "Эмбеддинги считаются пакетами по 12 чанков и сохраняются в PostgreSQL с типом vector. Поиск возвращает top-5; итоговая оценка складывает семантическую и лексическую близость. В промпт попадают только выбранные фрагменты с заголовками разделов.")
    code(doc, """score = 0.62 * semantic + 0.38 * lexical
if any(phrase in query_norm and phrase in low for phrase in KEY_PHRASES):
    score += 0.06
""")
    h2(doc, "Результаты")
    p(doc, "Контрольный набор содержит 22 вопроса: 18 с ответом в базе и 4 вопроса вне базы (ректор, стоимость обучения, погода, чемпионат мира). Для известных вопросов проверялось наличие ожидаемого факта, для неизвестных — ровно фраза отказа без выдуманных данных.")
    table(doc, ["Система", "Правильно", "Комментарий"], [
        ["Старая нейросеть", "6 / 22", "путала вопросы, отдавала заголовок «БАЗА ЗНАНИЙ»"],
        ["Tiny MLP", "20 / 22", "ошибается на полном названии и приёмной комиссии"],
        ["RAG + gemma3:4b", "22 / 22", "на 4 вопросах вне базы — корректный отказ"],
    ], "Таблица 2 — Сравнение систем", [5.5, 3, 9])
    figure(doc, ASSETS / "rag_scores.png", "Рисунок 2 — Сравнение качества на 22 контрольных вопросах", width=14)
    p(doc, "Поиск проверялся отдельно: нужный чанк попал в top-3 на всех 18 вопросах, у которых есть ответ (hit@3 = 18/18). Это означает, что основные ошибки старой системы были связаны не с поиском, а с нарезкой корпуса, ранжированием и генерацией.")
    p(doc, "На Mac M4 с нативной Ollama поиск занимает доли секунды, генерация ответа — примерно 2–4 с. В Docker на CPU время растёт до 10–20 с, что является платой за переносимость.")
    h2(doc, "Вывод")
    p(doc, "В работе собрана полноценная RAG-система: корпус из 124 чанков, эмбеддинги bge-m3, гибридный поиск, строгий промпт и отказ при отсутствии факта. Система ответила правильно на 22 из 22 контрольных вопросов и обеспечила hit@3 = 18/18. По сравнению со старой нейросетью качество выросло с 6/22 до 22/22, а tiny-net остаётся быстрым офлайн-резервом.")
    h1(doc, "ПРИЛОЖЕНИЕ А. ОСНОВНОЙ КОД", page_break=True)
    p(doc, "Ниже приведены ключевые функции нарезки корпуса и гибридного поиска.")
    code(doc, """def build_chunks() -> list[dict]:
    config.ensure_dirs()
    chunks = []
    for path in sorted(config.RAW_DIR.glob("*.txt")):
        if path.name.startswith("about-"):
            parsed = _parse_about(path)
        else:
            raw = _clean(path.read_text(encoding="utf-8"))
            parts = [part for part in SECTION_RE.split(raw) if part.strip()]
            parsed = _parse_kb(path) if len(parts) >= 3 else _parse_numbered(path)
        chunks.extend(parsed)

    unique, seen = [], []
    for chunk in sorted(chunks, key=lambda item: (item["source"], item["ord"])):
        if len(chunk["content"]) < MIN_CHUNK:
            continue
        if _is_duplicate(chunk["content"], seen):
            continue
        seen.append(_shingles(chunk["content"]))
        unique.append(chunk)
    for order, chunk in enumerate(unique):
        chunk["ord"] = order
    return unique

def search(self, question: str, top_k: int = 5) -> list[dict]:
    self.ensure_index()
    query_vector = self.embedder.embed_one(question)
    vector_scores = self.store.vector_scores(query_vector)
    bm25_scores = self.bm25.scores(question)
    max_bm25 = max(bm25_scores) or 0.0
    ranked = []
    for index, chunk in enumerate(self.chunks):
        lexical = bm25_scores[index] / max_bm25 if max_bm25 else 0.0
        semantic = max(0.0, vector_scores.get(chunk["id"], 0.0))
        score = 0.62 * semantic + 0.38 * lexical
        ranked.append({**chunk, "score": score})
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked[:top_k]""", size=8)
    path = OUT / "ЛР2_RAG_Шайхутдинов.docx"
    doc.save(path)
    return path


def lab2() -> Path:
    doc = setup_document(f"{SHORT}, гр. {GROUP}")
    title_page(doc, "lab", "1", "Простая нейронная сеть для ответов на сообщения", "Машинное обучение")
    add_lab_intro(
        doc,
        "ЛАБОРАТОРНАЯ РАБОТА № 1\nПРОСТАЯ НЕЙРОННАЯ СЕТЬ ДЛЯ ОТВЕТОВ НА СООБЩЕНИЯ",
        "разработать простую нейронную сеть, которая по сообщению пользователя выбирает готовый ответ или отказывается отвечать, если уверенность низкая.",
        [
            "подготовить обучающую выборку из пар «вопрос — ответ»;",
            "добавить перефразировки и отрицательные примеры;",
            "реализовать признаки на хэшированных словах и символьных n-граммах;",
            "обучить MLP и подобрать порог уверенности;",
            "сравнить качество со старой нейросетью и RAG.",
        ],
        [
            "Классификатор работает не с сырым текстом, а с разреженным вектором признаков. Каждое слово, биграмма и символьная n-грамма отображаются в один из 4096 бакетов; хэширование позволяет обойтись без словаря и одинаково обрабатывать редкие слова и опечатки.",
            "Полученный вектор подаётся в полносвязную сеть 4096 → 256 → (число классов + 1). Скрытый слой использует ReLU, выход — softmax. Дополнительный класс «не знаю» обучается на отрицательных примерах: вопросах про ректора, цены, погоду, другие вузы и т.п.",
            "Обучение выполнено Adam с начальным шагом 0,008, batch = 32, 220 эпох; 15% выборки отложено для валидации. Веса сохраняются в data/index/knitu_net.npz, поэтому приложение не зависит от состояния Ollama.",
        ],
    )
    h2(doc, "Данные и архитектура")
    p(doc, "База содержит 41 готовую пару «вопрос — ответ» и 18 дополнительных пар, добавленных вручную. Для устойчивости к перефразировкам каждая пара повторяется восемь раз и дополняется вариантами с удалёнными словами. Отрицательные примеры (24 вопроса) дают класс отказа. Итоговая выборка — 733 примера, 43 содержательных класса и один класс отказа.")
    table(doc, ["Компонент", "Значение"], [
        ["Признаки", "4096 хэшированных бакетов: слова, биграммы, символьные 3–5-граммы"],
        ["Скрытый слой", "256 нейронов, ReLU"],
        ["Выход", "44 класса (43 ответа + отказ)"],
        ["Обучение", "Adam, lr = 0,008, batch = 32, 220 эпох"],
        ["Валидация", "15% стратифицированной выборки"],
        ["Порог отказа", "0,05 по softmax"],
    ], "Таблица 1 — Параметры модели", [6, 11])
    figure(doc, ASSETS / "tiny_net.png", "Рисунок 1 — Состав выборки и точность классификатора", width=15)
    h2(doc, "Реализация")
    p(doc, "Признаки считаются функцией features: для каждого слова добавляется знаковый хэш, для биграмм — вес 0,7, для символьных n-грамм — 0,35. Вектор нормируется по L2, поэтому длина вопроса почти не влияет на масштаб входа.")
    code(doc, """def _hash(feature: str) -> tuple[int, float]:
    digest = zlib.crc32(feature.encode("utf-8"))
    sign = 1.0 if not (digest & 0x80000000) else -1.0
    return digest % BUCKETS, sign

def features(text: str) -> np.ndarray:
    vector = np.zeros(BUCKETS, dtype=np.float32)
    words = tokens(text)
    for index, word in enumerate(words):
        slot, sign = _hash("w:" + word)
        vector[slot] += sign
        if index + 1 < len(words):
            slot, sign = _hash("b:" + word + "_" + words[index + 1])
            vector[slot] += 0.7 * sign
    return vector / (np.linalg.norm(vector) or 1.0)""")
    p(doc, "Обучение реализовано вручную на numpy: прямое распространение, softmax с label smoothing 0,05, обратное распространение и Adam. Такой вариант не тянет PyTorch в контейнер и обучается за секунды. Лучшая эпоха выбирается по accuracy на валидации, после чего веса сохраняются.")
    h2(doc, "Результаты")
    p(doc, "Проверка проводилась на тех же 22 вопросах, что и для RAG: 18 вопросов с фактом и 4 вопроса вне базы. Классификатор дал 20 правильных ответов из 22 (90,9%). Оба промаха — отказ там, где ответ в базе есть: «Полное название университета?» и «Где принимают документы?».")
    table(doc, ["Вопрос", "Ожидание", "Ответ сети", "Уверенность"], [
        ["Полное название университета?", "Казанский национальный …", "отказ", "0,238"],
        ["Где принимают документы?", "приёмная комиссия", "отказ", "0,086"],
        ["Кто ректор?", "отказ", "отказ", "0,977"],
        ["Какая погода завтра?", "отказ", "отказ", "0,875"],
    ], "Таблица 2 — Примеры уверенности на граничных вопросах", [5.2, 4.3, 4, 3])
    p(doc, "Ошибки связаны с тем, что вопросы про название и приёмную комиссию лексически пересекаются с длинными ответами, а классы в базе сильно неравномерны. Отрицательные примеры, наоборот, выучиваются уверенно: на вопросах вне базы вероятность отказа 0,87–0,98.")
    p(doc, "Главное преимущество модели — скорость и автономность: 733 примера обучаются за несколько секунд на CPU, веса занимают сотни килобайт, а ответ выдаётся без Ollama. По качеству она уступает RAG (20/22 против 22/22), но заметно превосходит старую сеть (6/22).")
    h2(doc, "Вывод")
    p(doc, "Разработана компактная MLP-сеть, которая по сообщению выбирает один из подготовленных ответов. Она использует хэшированные слова и символьные n-граммы, обучается за секунды и показывает 20/22 (90,9%) на контрольном наборе, корректно отказываясь от вопросов вне базы. В проекте сеть применяется как простой офлайн-ответчик и резерв, когда RAG недоступен.")
    h1(doc, "ПРИЛОЖЕНИЕ А. ОСНОВНОЙ КОД", page_break=True)
    p(doc, "Ниже приведены признаки и цикл обучения MLP.")
    code(doc, """def features(text: str) -> np.ndarray:
    vector = np.zeros(BUCKETS, dtype=np.float32)
    words = tokens(text)
    for index, word in enumerate(words):
        slot, sign = _hash("w:" + word)
        vector[slot] += sign
        if index + 1 < len(words):
            slot, sign = _hash("b:" + word + "_" + words[index + 1])
            vector[slot] += 0.7 * sign
    clean = normalize(text)
    for size in (3, 4, 5):
        for start in range(len(clean) - size + 1):
            slot, sign = _hash(f"c{size}:{clean[start:start+size]}")
            vector[slot] += 0.35 * sign
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm else vector

for epoch in range(epochs):
    rng.shuffle(train_idx)
    for start in range(0, len(train_idx), batch):
        idx = train_idx[start:start + batch]
        xb, yb = x[idx], y_array[idx]
        hidden = np.maximum(0.0, xb @ w1 + b1)
        probs = softmax(hidden @ w2 + b2)
        one_hot = np.zeros_like(probs)
        one_hot[np.arange(len(yb)), yb] = 1.0
        dlogits = (probs - one_hot) / len(yb)
        dhidden = (dlogits @ w2.T) * (hidden > 0)
        w2 -= rate * (hidden.T @ dlogits + 1e-4 * w2)
        b2 -= rate * dlogits.sum(axis=0)
        w1 -= rate * (xb.T @ dhidden + 1e-4 * w1)
        b1 -= rate * dhidden.sum(axis=0)""", size=8)
    path = OUT / "ЛР1_ПростаяНейросеть_Шайхутдинов.docx"
    doc.save(path)
    return path


def lab3() -> Path:
    doc = setup_document(f"{SHORT}, гр. {GROUP}")
    title_page(doc, "lab", "3", "Распознавание речи и озвучивание ответов", "Машинное обучение")
    add_lab_intro(
        doc,
        "ЛАБОРАТОРНАЯ РАБОТА № 3\nРАСПОЗНАВАНИЕ РЕЧИ И ОЗВУЧИВАНИЕ ОТВЕТОВ",
        "добавить в чат голосовой ввод: распознать русскую речь с микрофона, отправить текст в систему и озвучить полученный ответ.",
        [
            "подключить распознавание речи в браузере;",
            "настроить язык, промежуточные результаты и обработку ошибок;",
            "передать распознанный текст в существующий API;",
            "синтезировать ответ через Piper;",
            "измерить задержки и оценить ограничения.",
        ],
        [
            "Распознавание речи (ASR) переводит звук в текст. В браузере доступен Web Speech API: объект SpeechRecognition слушает микрофон, выделяет речь и возвращает гипотезы с промежуточными результатами. Для русской речи задаётся lang = ru-RU. API не требует собственной акустической модели в проекте, но зависит от браузера и может использовать облачный сервис.",
            "Синтез речи (TTS) решает обратную задачу. Piper — лёгкая нейросетевая модель VITS: текст нормализуется, разбивается на фонемы, акустическая модель генерирует mel-спектрограмму, вокодер превращает её в WAV. Модели занимают около 60 МБ на голос и работают на CPU.",
            "В интерфейсе распознанный текст попадает в поле ввода, после отправки уходит в /api/ask. Ответ показывается в чате и озвучивается: Piper создаёт WAV, а в режиме аватара тот же звук подаётся в Wav2Lip. Голосовой ввод и озвучка замыкают цикл «сказал — услышал».",
        ],
    )
    h2(doc, "Архитектура")
    figure(doc, ASSETS / "speech_pipeline.png", "Рисунок 1 — Конвейер распознавания речи и озвучивания ответа", width=15)
    p(doc, "Браузер отвечает за захват микрофона и распознавание. Сервер не хранит аудио: он получает уже готовый текст, поэтому распознавание можно заменить на Whisper или другой движок без изменения API. Озвучка, наоборот, выполняется на сервере: Piper работает офлайн, а голос выбирается в настройках.")
    table(doc, ["Компонент", "Технология", "Где работает"], [
        ["Захват звука", "getUserMedia через SpeechRecognition", "браузер"],
        ["Распознавание", "Web Speech API, ru-RU", "браузер"],
        ["Передача текста", "fetch JSON в /api/ask", "браузер → Flask"],
        ["Синтез речи", "Piper VITS", "Flask в Docker"],
        ["Формат", "WAV 22,05 кГц / WebM Opus", "сервер → браузер"],
        ["Воспроизведение", "HTMLAudio / video", "браузер"],
    ], "Таблица 1 — Компоненты голосового тракта", [4.5, 6.5, 4.5])
    h2(doc, "Реализация распознавания")
    p(doc, "Кнопка микрофона создаёт объект распознавания при каждом нажатии. Включены промежуточные результаты: текст появляется в поле ещё до окончания фразы. По завершении речи распознавание останавливается, а текст можно отправить как обычное сообщение.")
    code(doc, """const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
recognition = new SpeechRecognition();
recognition.lang = "ru-RU";
recognition.interimResults = true;
recognition.continuous = false;
recognition.onresult = (event) => {
  let text = "";
  for (let i = event.resultIndex; i < event.results.length; i += 1) {
    text += event.results[i][0].transcript;
  }
  textEl.value = text.trim();
};
recognition.onerror = (event) => {
  if (event.error === "not-allowed") toast("Дай доступ к микрофону");
};
recognition.start();""", size=8.5)
    p(doc, "Обработаны три состояния: браузер не поддерживает API, пользователь запретил доступ к микрофону, микрофон не запустился. В каждом случае показывается понятное сообщение, а интерфейс остаётся работоспособным: можно ввести вопрос текстом.")
    h2(doc, "Реализация озвучки")
    p(doc, "Piper загружает выбранную модель один раз и кэширует её в памяти. Текст ограничивается по длине, чтобы один запрос не занимал сервер надолго. Синтез возвращает WAV; для аватара он дополнительно переводится в 16 кГц и используется как звуковая дорожка WebM.")
    code(doc, """def _write_piper(text: str, out_wav: Path, name: str, length_scale=1.02):
    voice = _piper_voice(name)
    chunks = list(voice.synthesize(text, syn_config=SynthesisConfig(length_scale=length_scale)))
    rate = chunks[0].sample_rate
    pcm = np.concatenate([chunk.audio_float_array for chunk in chunks])
    with wave.open(str(out_wav), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())""", size=8.5)
    p(doc, "Доступны четыре встроенных голоса: Ирина, Руслан, Денис и Дмитрий. В настройках можно выбрать голос и загрузить свой образец; для образца измеряется медианная высота тона, выбирается ближайшая базовая модель и сохраняется профиль. Выбор применяется и к голосовому ответу, и к аватару.")
    h2(doc, "Результаты")
    p(doc, "Основной сценарий: пользователь нажимает микрофон, произносит вопрос, видит распознанный текст, отправляет его и слышит ответ. В режиме «Аватар» ответ дополнительно сопровождается движением рта; в обычном чате достаточно звука.")
    table(doc, ["Параметр", "Значение"], [
        ["Язык распознавания", "русский (ru-RU)"],
        ["Режим", "промежуточные результаты, одна фраза"],
        ["Встроенные голоса", "4 (Ирина, Руслан, Денис, Дмитрий)"],
        ["Свой голос", "профиль по образцу 3–30 с"],
        ["Синтез короткой фразы", "≈ 0,5–1 с"],
        ["Первый байт аудиопотока", "≈ 0,66 с"],
        ["Полный клип аватара", "≈ 6–8 с"],
    ], "Таблица 2 — Параметры и задержки", [7, 9])
    p(doc, "Распознавание зависит от браузера: Chrome и Safari по-разному работают с русской моделью, а в некоторых сборках Web Speech API обращается к облаку. Поэтому для полностью офлайн-сценария нужен отдельный ASR-модуль (Whisper/Vosk), который в текущую версию не входит.")
    p(doc, "Ошибки распознавания чаще всего возникают на именах, аббревиатурах и названиях институтов. Если распознанный текст искажён, пользователь может исправить его в поле ввода до отправки — это важное преимущество перед полностью автоматическим голосовым интерфейсом.")
    h2(doc, "Ограничения")
    p(doc, "Web Speech API не даёт гарантированной offline-работы и не позволяет тонко настроить акустическую модель. Piper хорошо читает текст, но не клонирует тембр: загруженный образец меняет высоту тона и выбор базового голоса. Для полноценного клонирования нужен XTTS/RVC, что выходит за рамки лабораторной.")
    h2(doc, "Вывод")
    p(doc, "В чат добавлен полный голосовой цикл: распознавание русской речи через Web Speech API, передача текста в существующий API, синтез ответа Piper и воспроизведение. Реализованы обработка ошибок, выбор из четырёх голосов и загрузка своего образца. Основное ограничение — зависимость распознавания от браузера; для офлайн-режима нужен отдельный ASR-модуль.")
    h1(doc, "ПРИЛОЖЕНИЕ А. ОСНОВНОЙ КОД", page_break=True)
    p(doc, "Ниже приведены распознавание речи и синтез через Piper.")
    code(doc, """const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let listening = false;

micBtn.addEventListener("click", () => {
  if (!SpeechRecognition) {
    toast("Браузер не умеет распознавать речь");
    return;
  }
  if (listening) {
    recognition?.stop();
    return;
  }
  recognition = new SpeechRecognition();
  recognition.lang = "ru-RU";
  recognition.interimResults = true;
  recognition.continuous = false;
  recognition.onresult = (event) => {
    let text = "";
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      text += event.results[i][0].transcript;
    }
    textEl.value = text.trim();
  };
  recognition.onend = () => {
    listening = false;
    micBtn.classList.remove("is-on");
  };
  recognition.start();
});""", size=8)
    code(doc, """def synthesize(text, out_wav, profile=None, voice_override=None):
    profile = profile if profile is not None else load_profile()
    voice_name = (profile or {}).get("voice") or voice_override or IRINA
    if not _model_path(voice_name).exists():
        voice_name = IRINA
    with tempfile.TemporaryDirectory(prefix="danon_tts_") as work:
        raw = Path(work) / "raw.wav"
        _write_piper(text, raw, voice_name)
        target_f0 = (profile or {}).get("f0")
        if target_f0:
            ratio = float(target_f0) / BASE_F0.get(voice_name, 180.0)
            if abs(ratio - 1.0) > 0.035:
                audio_tools.pitch_filter(raw, out_wav, ratio)
                return Path(out_wav)
        shutil.copyfile(raw, out_wav)
    return Path(out_wav)""", size=8)
    path = OUT / "ЛР3_Речь_Шайхутдинов.docx"
    doc.save(path)
    return path


def lab4() -> Path:
    doc = setup_document(f"{SHORT}, гр. {GROUP}")
    title_page(doc, "lab", "4", "Генеративный аватар: синтез речи и липсинк", "Машинное обучение")
    add_lab_intro(
        doc,
        "ЛАБОРАТОРНАЯ РАБОТА № 4\nГЕНЕРАТИВНЫЙ АВАТАР: СИНТЕЗ РЕЧИ И ЛИПСИНК",
        "собрать аватара, который озвучивает ответы системы, двигает ртом под звук и отображается в браузере без задержки на ожидание полного видео.",
        [
            "реализовать синтез русской речи через Piper;",
            "подготовить аудиопризнаки и кадры для Wav2Lip;",
            "добавить моргание и микродвижения камеры;",
            "отдавать видео потоком WebM;",
            "измерить задержку и оценить ограничения.",
        ],
        [
            "Аватар состоит из двух нейросетевых частей. Первая — синтез речи Piper: текст превращается в последовательность mel-спектрограмм, по которым акустическая модель генерирует WAV. Вторая — Wav2Lip: по кадрам лица и фрагментам mel-спектрограммы модель предсказывает область рта, согласованную со звуком.",
            "Wav2Lip работает с лицом 96×96. Кадр приводится к квадрату, нижняя половина маскируется, а на вход подаются два изображения — исходное и маскированное — вместе с mel-фрагментом 80×16. Выход модели — изображение 96×96, которое вклеивается в исходный кадр только в области рта, чтобы не портить всё лицо.",
            "Чтобы аватар не выглядел статичной фотографией, поверх кадров добавляются моргание и лёгкие микродвижения камеры. Голова при этом не деформируется: двигается весь кадр, а не лицо. Видео кодируется в WebM (VP8 + Opus) и отправляется в браузер по мере генерации, поэтому звук начинается раньше, чем готов весь клип.",
        ],
    )
    h2(doc, "Архитектура")
    figure(doc, ASSETS / "avatar_pipeline.png", "Рисунок 1 — Конвейер синтеза речи и липсинка")
    p(doc, "Серверная часть получает текст ответа, синтезирует WAV через Piper, переводит его в 16 кГц и режет на mel-фрагменты. Для каждого фрагмента Wav2Lip предсказывает кадр рта; затем выполняются моргание, микродвижения камеры и кодирование. Поток отдаётся как video/webm, а браузер проигрывает его через <video> без ожидания конца файла.")
    h2(doc, "Реализация")
    p(doc, "Синтез речи поддерживает четыре встроенных голоса Piper: Ирина, Руслан, Денис и Дмитрий. Пользователь может загрузить свой образец; сервер измеряет медианную высоту тона, выбирает ближайший базовый голос и сохраняет профиль. Выбранный голос используется во всех режимах.")
    code(doc, """def make_speech_wav(audio_path, out_path, fps=20):
    image = _load_avatar()
    face = detect_face(image)
    closed, eye_mask = _closed_eyes(image, face)
    crop, box = _crop(image, face)
    for index, mel in enumerate(chunks):
        pred = _predict(crop, mel)
        pred = _superres(pred)
        frame = composite(frame, pred, blend)
        frame = _blink(frame, closed, eye_mask, face, _blink_at(t))
        frame = _handheld(frame, t)
        frames.append(frame)""")
    p(doc, "Моргание реализовано через заранее подготовленную маску закрытых глаз: область глаза заполняется текстурой века, затем рисуется линия ресниц. Микродвижения камеры — это аффинное преобразование всего кадра с малым сдвигом, поворотом и зумом; лицо внутри не варпируется.")
    h2(doc, "Результаты")
    p(doc, "Измерения проводились на Mac M4, 16 ГБ, в Docker на CPU. Первый байт WebM-потока приходит примерно через 0,66 с после начала запроса; короткий клип на 3 секунды генерируется за 6–7 с, полный клип на 5 секунд — около 10 с. Поток стартует раньше, поэтому пользователь слышит ответ, не дожидаясь конца рендера.")
    table(doc, ["Параметр", "Значение"], [
        ["Встроенные голоса", "Ирина, Руслан, Денис, Дмитрий"],
        ["Свой голос", "профиль по образцу 3–30 с"],
        ["Модель рта", "Wav2Lip 96 ONNX + Real-ESRGAN"],
        ["Первый байт потока", "≈ 0,66 с"],
        ["Короткий клип (3 с)", "≈ 6,7 с"],
        ["Полный клип (5 с)", "≈ 10 с"],
        ["Формат", "WebM, VP8 + Opus"],
    ], "Таблица 1 — Параметры и задержки аватара", [7, 9])
    figure(doc, ASSETS / "avatar_frame.jpg", "Рисунок 2 — Кадр аватара в режиме ожидания", width=8)
    figure(doc, ASSETS / "avatar_latency.png", "Рисунок 3 — Задержки генерации и старта потока", width=14)
    h2(doc, "Ограничения")
    p(doc, "Загруженный образец не даёт полноценного клонирования: меняются высота тона и выбор базового голоса, но тембр и форманты остаются чужими. Для настоящего zero-shot-клонирования нужен XTTS-v2 или RVC — отдельный тяжёлый модуль, который на 16 ГБ работает медленно. Wav2Lip 96 даёт мягкую область рта, поэтому для качества дополнительно применяется ESRGAN.")
    h2(doc, "Вывод")
    p(doc, "Собран генеративный аватар, который озвучивает текст, двигает ртом, моргает и показывает лёгкие движения камеры. Реализован выбор из четырёх голосов и загрузка своего образца, а потоковая отдача WebM сокращает ожидание первого звука до 0,66 с. Основные ограничения — CPU-инференс и профильная, а не полноценная клонизация голоса.")
    h1(doc, "ПРИЛОЖЕНИЕ А. ОСНОВНОЙ КОД", page_break=True)
    p(doc, "Ниже приведён генератор кадров и потоковая отдача WebM.")
    code(doc, """def speech_frames(audio_path, wav16, fps=20, use_sr=True):
    image = _load_avatar()
    face = detect_face(image)
    closed, eye_mask = _closed_eyes(image, face)
    crop, (x1, y1, x2, y2) = _crop(image, face)
    audio_tools.to_wav(audio_path, wav16, sample_rate=16000, max_seconds=12)
    audio, rate = audio_tools.read_wav(wav16)
    chunks = _chunks(_mel(audio, rate), fps)
    blend = cv2.resize(_BLEND, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LINEAR)[..., None]
    for index, mel in enumerate(chunks):
        pred = _predict(crop, mel)
        if use_sr:
            pred = _superres(pred)
        pred = cv2.resize(pred, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LANCZOS4)
        frame = image.copy()
        region = frame[y1:y2, x1:x2].astype(np.float32)
        frame[y1:y2, x1:x2] = np.clip(region * (1 - blend) + pred * blend, 0, 255).astype(np.uint8)
        frame = _blink(frame, closed, eye_mask, face, _blink_at(index / fps))
        frame = _handheld(frame, index / fps)
        yield frame

def stream_webm(audio_path, fps=12):
    cmd = [FFMPEG, "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
           "-r", str(fps), "-i", "pipe:0", "-i", str(wav16),
           "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8",
           "-c:a", "libopus", "-f", "webm", "pipe:1"]""", size=8)
    path = OUT / "ЛР4_Аватар_Шайхутдинов.docx"
    doc.save(path)
    return path


def coursework() -> Path:
    doc = setup_document("Курсовой проект · Шайхутдинов Д.Р. · 831-73")
    title_page(doc, "course", None,
               "Разработка системы обнаружения запрещённых предметов на рентгеновских снимках багажа на основе нейросетевой модели YOLO",
               "Машинное обучение", break_after=False)
    h1(doc, "ЗАДАНИЕ НА КУРСОВОЙ ПРОЕКТ", center=True, page_break=True)
    p(doc, f"Студент: {NAME}, группа {GROUP}.")
    p(doc, "Тема: разработка системы обнаружения запрещённых предметов на рентгеновских снимках багажа на основе нейросетевой модели YOLO.")
    p(doc, "Исходные данные: датасет OPIXray (8885 снимков, 5 классов), модель YOLO11n, среда Docker, веб-интерфейс на Flask.")
    p(doc, "Содержание пояснительной записки: анализ предметной области; проектирование системы; реализация детектора и веб-интеграции; эксперименты и оценка качества; заключение; список источников; приложения.")
    p(doc, "Графический материал: архитектурная схема, примеры детекции, графики метрик, интерфейс вкладки «Курсовая».")
    p(doc, "")
    p(doc, "Руководитель: Ахметшин Д.А.", first=False)
    p(doc, "Дата выдачи: «____» ________________ 2026 г.", first=False)
    p(doc, "Подпись студента: ________________________", first=False)
    doc.add_page_break()
    h1(doc, "СОДЕРЖАНИЕ", center=True)
    contents = [
        "ВВЕДЕНИЕ",
        "1 АНАЛИЗ ПРЕДМЕТНОЙ ОБЛАСТИ И ПОСТАНОВКА ЗАДАЧИ",
        "1.1 Актуальность",
        "1.2 Обзор методов детекции",
        "1.3 Датасет OPIXray",
        "1.4 Требования к системе",
        "2 ПРОЕКТИРОВАНИЕ СИСТЕМЫ",
        "2.1 Архитектура",
        "2.2 Модель YOLO11n и экспорт в ONNX",
        "2.3 Серверная часть и API",
        "2.4 Веб-интерфейс",
        "2.5 Развёртывание в Docker",
        "2.6 Структура проекта",
        "2.7 Стек технологий",
        "2.8 Последовательность установки и запуска",
        "3 РЕАЛИЗАЦИЯ",
        "3.1 Подготовка данных",
        "3.2 Обучение и экспорт",
        "3.3 Инференс, letterbox и NMS",
        "3.4 Интеграция вкладки «Курсовая»",
        "3.5 Тестирование",
        "4 ЭКСПЕРИМЕНТЫ И РЕЗУЛЬТАТЫ",
        "4.1 Методика оценки",
        "4.2 Метрики на тестовой выборке",
        "4.3 Анализ ошибок",
        "4.4 Скорость работы",
        "4.5 Ограничения и перспективы",
        "ЗАКЛЮЧЕНИЕ",
        "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
        "ПРИЛОЖЕНИЕ А. ЛИСТИНГ ДЕТЕКТОРА",
        "ПРИЛОЖЕНИЕ Б. ЭКРАН И ПРИМЕРЫ",
    ]
    contents_pages = {
        "ВВЕДЕНИЕ": 4,
        "1 АНАЛИЗ ПРЕДМЕТНОЙ ОБЛАСТИ И ПОСТАНОВКА ЗАДАЧИ": 6,
        "1.1 Актуальность": 6,
        "1.2 Обзор методов детекции": 6,
        "1.3 Датасет OPIXray": 7,
        "1.4 Требования к системе": 8,
        "2 ПРОЕКТИРОВАНИЕ СИСТЕМЫ": 9,
        "2.1 Архитектура": 9,
        "2.2 Модель YOLO11n и экспорт в ONNX": 9,
        "2.3 Серверная часть и API": 10,
        "2.4 Веб-интерфейс": 10,
        "2.5 Развёртывание в Docker": 11,
        "2.6 Структура проекта": 11,
        "2.7 Стек технологий": 12,
        "2.8 Последовательность установки и запуска": 12,
        "3 РЕАЛИЗАЦИЯ": 14,
        "3.1 Подготовка данных": 14,
        "3.2 Обучение и экспорт": 14,
        "3.3 Инференс, letterbox и NMS": 14,
        "3.4 Интеграция вкладки «Курсовая»": 15,
        "3.5 Тестирование": 15,
        "4 ЭКСПЕРИМЕНТЫ И РЕЗУЛЬТАТЫ": 16,
        "4.1 Методика оценки": 16,
        "4.2 Метрики на тестовой выборке": 16,
        "4.3 Анализ ошибок": 17,
        "4.4 Скорость работы": 18,
        "4.5 Ограничения и перспективы": 19,
        "ЗАКЛЮЧЕНИЕ": 20,
        "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ": 21,
        "ПРИЛОЖЕНИЕ А. ЛИСТИНГ ДЕТЕКТОРА": 22,
        "ПРИЛОЖЕНИЕ Б. ЭКРАН И ПРИМЕРЫ": 23,
    }
    for item in contents:
        contents_line(doc, item, contents_pages[item])
    doc.add_page_break()

    h1(doc, "ВВЕДЕНИЕ")
    p(doc, "Досмотр багажа в аэропортах и на вокзалах остаётся задачей, где ошибка оператора дорога: усталость, спешка и большое число снимков повышают вероятность пропуска опасного предмета. Рентгеновский снимок показывает внутреннюю структуру багажа, но требует интерпретации: ножи, ножницы и мультитулы могут быть повёрнуты, перекрыты другими предметами и иметь низкий контраст.")
    p(doc, "Системы компьютерного зрения не заменяют оператора, а выполняют роль второго фильтра: выделяют подозрительные области, показывают класс и уверенность, помогают быстрее принять решение. Для небольшого учебного проекта важно не только обучить модель, но и довести её до работающего сервиса: загрузка снимка, инференс, отрисовка боксов, порог уверенности и понятный результат.")
    p(doc, "Актуальность работы связана с развитием лёгких детекторов. Современные модели семейства YOLO обеспечивают компромисс между качеством и скоростью и могут работать на CPU. Это позволяет развернуть прототип на обычном ноутбуке, без GPU и облака, что важно для учебного стенда и небольших организаций.")
    p(doc, "Цель работы — разработать систему обнаружения запрещённых предметов на рентгеновских снимках багажа на основе нейросетевой модели YOLO и встроить её в веб-интерфейс.")
    p(doc, "Задачи работы:")
    for item in [
        "изучить предметную область и существующие методы детекции;",
        "подготовить датасет OPIXray и разметку для обучения;",
        "обучить YOLO11n и экспортировать модель в ONNX;",
        "реализовать серверный инференс с letterbox и NMS;",
        "разработать веб-интерфейс загрузки и визуализации;",
        "оценить качество и скорость на тестовой выборке;",
        "проанализировать ошибки и сформулировать ограничения.",
    ]:
        bullet(doc, item)
    p(doc, "Объект исследования — процесс обнаружения запрещённых предметов на рентгеновских снимках. Предмет исследования — нейросетевой детектор и веб-сервис, который его использует.")
    p(doc, "Методы: анализ литературы, подготовка данных, обучение сверточной нейросети, ONNX-инференс, количественная оценка mAP/precision/recall, измерение времени и качественный анализ ошибок.")
    p(doc, "Практическая значимость: прототип можно запустить в Docker, он не требует GPU и может использоваться как демонстрационный стенд или основа для дальнейшей разработки. Работа состоит из введения, четырёх глав, заключения, списка источников и двух приложений.")

    h1(doc, "1 АНАЛИЗ ПРЕДМЕТНОЙ ОБЛАСТИ И ПОСТАНОВКА ЗАДАЧИ", page_break=True)
    h2(doc, "1.1 Актуальность")
    p(doc, "Рентгеновский контроль багажа — массовая операция: через один пункт досмотра проходят тысячи сумок в день. Оператор смотрит на экран и должен за секунды найти запрещённый предмет среди одежды, электроники, жидкостей и еды. Чем дольше смена, тем выше нагрузка и риск ошибки.")
    p(doc, "Автоматическая подсказка не принимает решение, а привлекает внимание к области. Если модель ошибается, оператор отбрасывает ложную рамку; если модель пропускает предмет, оператор всё равно должен его найти. Поэтому систему оценивают не только по accuracy, но и по recall при допустимом уровне ложных срабатываний.")
    p(doc, "Учебный проект полезен тем, что охватывает полный цикл: данные, обучение, экспорт, сервер, интерфейс и метрики. В отличие от ноутбука с одной ячейкой, здесь есть воспроизводимый Docker-стенд и реальный пользовательский сценарий.")
    p(doc, "Существующие технологии детекции объектов условно делятся на четыре группы: двухстадийные модели (R-CNN, Faster R-CNN), одностадийные (YOLO, SSD, RetinaNet), трансформерные (DETR) и классические методы компьютерного зрения на основе признаков и контуров. Двухстадийные модели дают аккуратные рамки, но медленнее; одностадийные — компромисс между скоростью и точностью; трансформерные требуют больше данных и вычислений. Для лёгкого CPU-прототипа выбрана YOLO11n, а подробное сравнение приведено в подразделе 1.2.")
    h2(doc, "1.2 Обзор методов детекции")
    p(doc, "Исторически детекция развивалась от ручных признаков к сверточным сетям. Двухстадийные модели (R-CNN, Faster R-CNN) сначала предлагают регионы, затем классифицируют их; они точны, но медленнее. Одностадийные модели (YOLO, SSD, RetinaNet) предсказывают рамки и классы за один проход и лучше подходят для интерактивного интерфейса.")
    p(doc, "YOLO рассматривает изображение как сетку и для каждой ячейки предсказывает несколько рамок. Современные версии используют anchor-free подход, декомпозицию на головы и мощный аугментационный pipeline. YOLO11n — самая лёгкая модель семейства, ориентированная на CPU и edge-устройства.")
    p(doc, "Для рентгеновских снимков важна специфика: цвет отражает материал, а не освещение. Поэтому агрессивные HSV-аугментации могут ухудшить результат, а геометрические преобразования и mosaic, наоборот, помогают. Перекрытия — главная сложность: предмет может быть частично закрыт другим объектом.")
    p(doc, "Альтернативы: Faster R-CNN даёт более точные рамки, но требует больше вычислений; DETR избавляется от NMS, но тяжелее и хуже сходится на малых данных; классические методы на основе контуров неприменимы из-за разнообразия форм и наложений. Для прототипа выбран YOLO11n.")
    h2(doc, "1.3 Датасет OPIXray")
    p(doc, "OPIXray — академический датасет рентгеновских снимков багажа, содержащий пять классов режущих предметов. Изображения имеют разрешение около 1225×954, разметка включает прямоугольные рамки и исходные названия классов. Датасет разбит на train и test; тестовая часть использована для оценки.")
    table(doc, ["Параметр", "Значение"], [
        ["Всего изображений", "8885"],
        ["Тестовых изображений", "1776"],
        ["Объектов в тесте", "1780"],
        ["Классов", "5"],
        ["Формат разметки", "COCO → YOLO"],
        ["Разрешение", "≈ 1225×954"],
    ], "Таблица 1 — Характеристики датасета", [7, 9])
    p(doc, "Классы неравномерны: больше всего мультитулов и складных ножей, меньше всего прямых ножей. Есть снимки с несколькими объектами и сильными перекрытиями. Это заранее предсказывает, что редкий класс будет иметь низкий recall.")
    h2(doc, "1.4 Требования к системе")
    p(doc, "Функциональные требования: загрузка изображения; выбор порога уверенности; детекция пяти классов; отрисовка боксов и подписей; вывод количества объектов и времени инференса; обработка ошибок; повторный анализ при изменении порога.")
    p(doc, "Нефункциональные требования: работа на CPU; время инференса не более 300 мс на снимок; отсутствие PyTorch в runtime; запуск в Docker; воспроизводимость; понятный интерфейс на русском языке.")
    p(doc, "Ограничения: модель не является медицинским или сертифицированным средством; она не заменяет оператора; датасет академический; качество на реальных снимках другого оборудования не гарантируется.")

    h1(doc, "2 ПРОЕКТИРОВАНИЕ СИСТЕМЫ", page_break=True)
    h2(doc, "2.1 Архитектура")
    p(doc, "Система состоит из трёх частей: модель YOLO11n в ONNX, серверный слой на Flask и веб-интерфейс. Браузер отправляет файл на /api/xray, сервер декодирует изображение, выполняет инференс и возвращает JSON. Интерфейс рисует боксы на canvas и показывает карточку результата.")
    figure(doc, ASSETS / "xray_pipeline.png", "Рисунок 1 — Архитектура обучения и инференса")
    p(doc, "Такое разделение позволяет тестировать модель независимо от интерфейса, а интерфейс — независимо от модели. ONNX Runtime не требует PyTorch, поэтому runtime-контейнер остаётся компактным. Flask выбран из-за простоты интеграции с существующим проектом; для высокой нагрузки его можно заменить на FastAPI/Gunicorn.")
    h2(doc, "2.2 Модель YOLO11n и экспорт в ONNX")
    p(doc, "В базовой конфигурации эксперимента заданы вход 640×640, 60 эпох и batch = 16. Использовались mosaic, масштабирование и горизонтальное отражение; HSV-аугментации отключены, чтобы не искажать цвет материала. Лучшая эпоха выбиралась по валидационной метрике, после чего веса экспортированы в ONNX без встроенного NMS.")
    p(doc, "Экспорт без NMS удобен тем, что позволяет менять порог и IoU на сервере без пересборки модели. Однако он требует собственной реализации NMS и аккуратного перевода координат из letterbox в исходный масштаб.")
    table(doc, ["Параметр", "Значение"], [
        ["Архитектура", "YOLO11n"],
        ["Вход", "640×640, RGB"],
        ["Эпох (конфигурация)", "60"],
        ["Batch", "16"],
        ["Аугментации", "mosaic, scale, fliplr; HSV off"],
        ["Формат runtime", "ONNX, 10 МБ"],
    ], "Таблица 2 — Параметры обучения", [6, 10])
    h2(doc, "2.3 Серверная часть и API")
    p(doc, "API содержит два основных маршрута: GET /api/health для проверки состояния и POST /api/xray для инференса. Второй принимает multipart-файл и параметр conf, возвращает threat_detected, num_detections, inference_ms, image_size и detections.")
    table(doc, ["Метод", "Путь", "Назначение"], [
        ["GET", "/api/health", "проверка модели и сервисов"],
        ["POST", "/api/xray", "детекция на загруженном снимке"],
        ["GET", "/xray", "страница вкладки «Курсовая»"],
        ["GET", "/api/avatar/...", "аватар (смежный модуль)"],
    ], "Таблица 3 — Основные маршруты", [2.5, 5, 8])
    p(doc, "Ошибки обрабатываются явно: 400 — нет файла или изображение не читается, 500 — ошибка модели, 503 — модель не загружена. Это упрощает диагностику и не показывает пользователю стектрейс.")
    h2(doc, "2.4 Веб-интерфейс")
    p(doc, "Интерфейс вкладки «Курсовая» содержит заголовок, Dropzone, ползунок порога, три готовых примера, canvas и карточку результата. После загрузки снимка показывается вердикт «Обнаружено» или «Чисто», количество объектов, время инференса и размер изображения.")
    p(doc, "Боксы рисуются на canvas в натуральных координатах, поэтому качество не зависит от масштаба CSS. Подпись класса и уверенности размещается над рамкой; если места сверху нет, подпись переносится внутрь. Список объектов дублирует информацию в текстовом виде для доступности.")
    h2(doc, "2.5 Развёртывание в Docker")
    p(doc, "Приложение собирается в Docker-образ на Python 3.12. В него входят Flask, OpenCV, ONNX Runtime, ffmpeg, Piper и Wav2Lip. Модель копируется в образ, данные монтируются томом. PostgreSQL и Ollama используются соседними сервисами.")
    p(doc, "Docker выбран для воспроизводимости: зависимости ONNX Runtime и OpenCV одинаковы на разных машинах, а запуск сводится к ./start.sh. На Mac контейнер работает на CPU, поэтому время инференса выше, чем на GPU, но для демонстрации достаточно.")

    h2(doc, "2.6 Структура проекта")
    p(doc, "Проект разделён на две папки: xray-detector — обучение, оценка и экспорт модели, и rag_lab — рабочее веб-приложение с вкладкой «Курсовая». Это разделение позволяет переобучать модель, не меняя интерфейс, и тестировать интерфейс независимо от весов.")
    code(doc, """xray-detector/
  data/opixray_yolo/       # датасет OPIXray в формате YOLO
  src/                     # train, evaluate, export, benchmark
  models/best.onnx         # экспортированная модель YOLO11n
  api/                     # отдельный FastAPI-сервис для проверки
  runs/                    # результаты обучения и оценки

rag_lab/
  app/xray.py              # ONNX-детектор: letterbox, NMS, JSON
  app/main.py              # Flask API /api/xray и страница /xray
  app/static/index.html    # вкладка «Курсовая»
  app/static/xray_samples/ # примеры снимков для демонстрации
  models/xray_best.onnx    # копия xray-detector/models/best.onnx
  reports/                 # отчёты и иллюстрации""")
    p(doc, "Связь между папками — односторонняя и выполняется через файл модели: после обучения или экспорта в xray-detector файл best.onnx копируется в rag_lab/models/xray_best.onnx. В рабочем приложении используется именно эта копия; HTTP-вызовы к автономному API xray-detector не выполняются, поэтому вкладка «Курсовая» продолжает работать, даже если отдельный API остановлен.")
    p(doc, "Если модель переобучена, копию нужно обновить вручную — иначе rag_lab продолжит использовать старый ONNX-файл. Именно поэтому в проекте зафиксированы два файла с одинаковым содержимым на момент подготовки работы.")

    h2(doc, "2.7 Стек технологий")
    p(doc, "В проекте используются следующие технологии:")
    for item in [
        "данные: OPIXray, исходная разметка COCO и её конвертация в формат YOLO;",
        "обучение: Python, Ultralytics, YOLO11n, PyTorch/MPS; экспорт в ONNX;",
        "инференс: ONNX Runtime (CPU), OpenCV, NumPy; letterbox и NMS;",
        "сервер: Flask и маршрут /api/xray; в xray-detector дополнительно есть автономный FastAPI-сервис;",
        "интерфейс: HTML5, CSS3, JavaScript, Canvas;",
        "инфраструктура: Docker, Docker Compose, скрипты ./start.sh и ./stop.sh;",
        "анализ: mAP@0,50, mAP@0,50–0,95, precision, recall и время инференса.",
    ]:
        bullet(doc, item)
    p(doc, "PyTorch используется только на этапе обучения и экспорта; в runtime-контейнере его нет. Модель занимает около 10 МБ, вход — 640×640, работает на CPU. PostgreSQL, Ollama, Piper и Wav2Lip относятся к соседним модулям rag_lab (RAG и аватар) и для работы X-ray-детектора не требуются.")

    h2(doc, "2.8 Последовательность установки и запуска")
    p(doc, "Последовательность развёртывания на компьютере:")
    for index, item in enumerate([
        "установить и запустить Docker Desktop;",
        "перейти в папку rag_lab и выполнить ./start.sh;",
        "дождаться статуса healthy и открыть http://127.0.0.1:3010;",
        "проверить вкладку «Курсовая» по адресу http://127.0.0.1:3010/xray;",
        "при необходимости остановить проект командой ./stop.sh.",
    ], 1):
        p(doc, f"{index}. {item}", first=False)
    code(doc, """cd /Users/daniil/Desktop/rag_lab
./start.sh

# приложение:        http://127.0.0.1:3010
# вкладка «Курсовая»: http://127.0.0.1:3010/xray
# проверка API:       http://127.0.0.1:3010/api/health
# остановка:          ./stop.sh""")
    p(doc, "Для переобучения модели используется отдельная папка xray-detector. После установки зависимостей и обучения обновлённый ONNX-файл копируется в рабочее приложение:")
    code(doc, """cd /Users/daniil/Desktop/xray-detector
make setup
make train-n
make export
cp models/best.onnx /Users/daniil/Desktop/rag_lab/models/xray_best.onnx

# после копирования перезапустить rag_lab
cd /Users/daniil/Desktop/rag_lab
./stop.sh
./start.sh""")
    p(doc, "Скрипт ./start.sh поднимает Docker-контейнеры и при необходимости запускает Ollama; для одной вкладки «Курсовая» Ollama не требуется, но для RAG и аватара — нужна. Если Docker Desktop не запущен, приложение не стартует, поэтому его проверяют первым шагом.")

    h1(doc, "3 РЕАЛИЗАЦИЯ", page_break=True)
    h2(doc, "3.1 Подготовка данных")
    p(doc, "Исходная разметка COCO содержит категории cargo_* и два общих класса knife_cutter/scissors. Для обучения использовались атрибуты original_label, которые дают пять целевых классов. Скрипт convert_opixray.py переводит рамки в формат YOLO, делит train на train/val и сохраняет data.yaml.")
    p(doc, "Проверялась целостность: число изображений, число объектов, отсутствие пустых файлов и неизвестных классов. Тестовая часть не участвовала в обучении. Для отладки использовался режим двух эпох.")
    h2(doc, "3.2 Обучение и экспорт")
    p(doc, "Обучение запускалось через Ultralytics на Mac MPS. При недоступности MPS включался CPU-фолбэк. После обучения лучшая модель экспортировалась командой yolo export format=onnx opset=12. Полученный файл проверялся через ONNX Runtime: вход 1×3×640×640, выход без NMS.")
    p(doc, "Экспорт в ONNX уменьшает runtime-зависимости: для инференса не нужен PyTorch и CUDA. Это важно для Docker-образа и для запуска на ноутбуке.")
    h2(doc, "3.3 Инференс, letterbox и NMS")
    p(doc, "Letterbox сохраняет пропорции: изображение масштабируется так, чтобы вписаться в квадрат, а поля заполняются серым. Координаты модели переводятся обратно по формуле (x − left) / r. Затем применяется NMS по классам: к координатам x добавляется 10000·class_id, чтобы рамки разных классов не считались пересекающимися.")
    code(doc, """x1 = ((out[:, 0] - out[:, 2] / 2) - left) / r
y1 = ((out[:, 1] - out[:, 3] / 2) - top) / r
x2 = ((out[:, 0] + out[:, 2] / 2) - left) / r
y2 = ((out[:, 1] + out[:, 3] / 2) - top) / r
idx = cv2.dnn.NMSBoxes(nms_boxes.tolist(), confs.tolist(), conf, iou)""")
    p(doc, "Порог уверенности вынесен в параметр запроса. При его изменении интерфейс повторяет запрос без повторной загрузки файла; это позволяет исследовать компромисс между полнотой и ложными тревогами.")
    h2(doc, "3.4 Интеграция вкладки «Курсовая»")
    p(doc, "Страница /xray отдаёт тот же index.html, а клиентский код переключает режим на xray. Загрузка файла идёт через fetch на /api/xray; ответ отображается на canvas. Готовые примеры позволяют показать работу без поиска снимка: два изображения с ножом и одно чистое.")
    p(doc, "Карточка результата показывает вердикт, число объектов, время и размер. Для чистого снимка вердикт «Чисто» и зелёный индикатор; для опасного — «Обнаружено» и красный. Список классов переводится на русский язык.")
    h2(doc, "3.5 Тестирование")
    p(doc, "Проверялись: загрузка JPEG/PNG, пустой файл, повреждённый файл, изменение порога, несколько объектов, чистый снимок, повторный анализ. Отдельно проверялось, что координаты боксов совпадают с исходным изображением при разных пропорциях.")
    p(doc, "Юнит-тесты проекта проверяют чанки RAG, BM25, tiny-net и аудиопризнаки; для X-ray добавлен интеграционный тест через HTTP. Ошибки модели фиксируются в логах, пользователь видит понятное сообщение.")

    h1(doc, "4 ЭКСПЕРИМЕНТЫ И РЕЗУЛЬТАТЫ", page_break=True)
    h2(doc, "4.1 Методика оценки")
    p(doc, "Оценка проведена на 1776 тестовых снимках OPIXray. Для AP использовался порог objectness 0,01, NMS IoU 0,45 и 101-точечная интерполяция PR-кривой. Precision и recall посчитаны при рабочем пороге 0,25 и IoU 0,5. Время измерялось на CPU без прогрева.")
    p(doc, "Метрики считались по каждому классу отдельно, затем усреднялись. Такой подход честнее общей accuracy: он показывает, что редкий класс может выпадать из качества.")
    h2(doc, "4.2 Метрики на тестовой выборке")
    table(doc, ["Класс", "AP@0,50", "AP@0,50–0,95", "Precision", "Recall"], [
        ["Folding_Knife", "0,736", "0,253", "0,758", "0,691"],
        ["Straight_Knife", "0,292", "0,090", "0,656", "0,170"],
        ["Scissor", "0,894", "0,356", "0,902", "0,851"],
        ["Utility_Knife", "0,538", "0,199", "0,738", "0,475"],
        ["Multi-tool_Knife", "0,783", "0,269", "0,857", "0,642"],
        ["Среднее", "0,649", "0,234", "0,812", "0,602"],
    ], "Таблица 4 — Метрики детектора", [5.8, 3, 3.3, 3, 2.5])
    figure(doc, ASSETS / "xray_ap.png", "Рисунок 2 — AP@0,50 по классам", width=14)
    figure(doc, ASSETS / "xray_pr_curves.png", "Рисунок 3 — PR-кривые", width=12)
    figure(doc, ASSETS / "xray_prf.png", "Рисунок 4 — Precision и recall при пороге 0,25", width=14)
    p(doc, "mAP@0,50 = 0,649 — приемлемый результат для лёгкой модели на CPU. mAP@0,50–0,95 = 0,234 заметно ниже: классы находятся, но рамки часто смещены. Это типично для мелких и перекрытых объектов.")
    h2(doc, "4.3 Анализ ошибок")
    p(doc, "Самый слабый класс — Straight_Knife: AP@0,50 = 0,292, recall = 0,170. Прямые ножи часто лежат вдоль ручек или границ сумки, имеют малую площадь и перекрываются. Модель либо не видит объект, либо относит его к Utility_Knife.")
    p(doc, "Utility_Knife также имеет невысокий recall (0,475): класс похож на Straight_Knife и Multi-tool_Knife, а в датасете меньше выраженных примеров. Ножницы, наоборот, имеют характерную форму и высокий AP@0,50 = 0,894.")
    p(doc, "Ложные срабатывания возникают на металлических предметах сложной формы: ручках, молниях, инструментах. Ложные пропуски — на перекрытиях и при низком контрасте. Для эксплуатации нужна калибровка порога под стоимость ошибок и дообучение на сложных примерах.")
    figure(doc, ASSETS / "xray_detected.jpg", "Рисунок 5 — Пример успешной детекции", width=15)
    h2(doc, "4.4 Скорость работы")
    p(doc, "Среднее время инференса — 155 мс на снимок (1776 снимков за 275 с) на CPU. Это позволяет обрабатывать около 6 кадров в секунду одним потоком; для интерактивной загрузки одного снимка задержка незаметна. На GPU время было бы меньше, но цель — работа без GPU.")
    p(doc, "Модель занимает около 10 МБ, runtime-контейнер не содержит PyTorch. Это упрощает развёртывание и снижает требования к памяти.")
    h2(doc, "4.5 Ограничения и перспективы")
    p(doc, "Ограничения: академический датасет; пять классов; слабая локализация; низкий recall на прямых ножах; нет калибровки уверенности; нет проверки на снимках другого оборудования; модель не сертифицирована.")
    p(doc, "Перспективы: дообучение на сложных и перекрытых примерах; добавление TTA и ансамбля; калибровка температуры и выбор порога по стоимости ошибок; explainability (Grad-CAM/EigenCAM); квантизация INT8; полноценная оценка на внешнем наборе; интеграция с базой инцидентов.")
    figure(doc, ASSETS / "xray_prf.png", "Рисунок 6 — Сравнение precision и recall по классам", width=14)

    h1(doc, "ЗАКЛЮЧЕНИЕ", page_break=True)
    p(doc, "В работе разработана система обнаружения запрещённых предметов на рентгеновских снимках багажа. Подготовлен датасет OPIXray, обучена модель YOLO11n, выполнены экспорт в ONNX и серверный инференс с letterbox и NMS. Система встроена в веб-интерфейс: пользователь загружает снимок, выбирает порог и получает боксы, классы и карточку результата.")
    p(doc, "На полной тестовой выборке получены mAP@0,50 = 0,649 и mAP@0,50–0,95 = 0,234. Лучше всего распознаются ножницы и мультитулы, хуже — прямые и канцелярские ножи. Среднее время инференса на CPU — 155 мс, модель занимает около 10 МБ и не требует PyTorch.")
    p(doc, "Цель работы достигнута, задачи выполнены. Главный вывод: лёгкая модель пригодна для демонстрационного прототипа и интерактивной подсказки, но для реальной эксплуатации нужны дообучение, калибровка порога, explainability и проверка на внешних данных. Работа создаёт основу для дальнейшего развития системы.")
    h1(doc, "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", page_break=True)
    sources = [
        "Redmon J., Divvala S., Girshick R., Farhadi A. You Only Look Once: Unified, Real-Time Object Detection // CVPR. — 2016. — P. 779–788.",
        "Ultralytics YOLO11 Documentation. — URL: https://docs.ultralytics.com (дата обращения: 08.12.2026).",
        "Wei Y. et al. OPIXray: A Benchmark for Occluded Prohibited Items Detection // IEEE Access. — 2020.",
        "ONNX Runtime Documentation. — URL: https://onnxruntime.ai/docs/ (дата обращения: 08.12.2026).",
        "Flask Documentation. — URL: https://flask.palletsprojects.com (дата обращения: 08.12.2026).",
        "Docker Documentation. — URL: https://docs.docker.com (дата обращения: 08.12.2026).",
        "OpenCV Documentation. — URL: https://docs.opencv.org (дата обращения: 08.12.2026).",
        "COCO Detection Evaluation. — URL: https://cocodataset.org/#detection-eval (дата обращения: 08.12.2026).",
        "ГОСТ 7.32-2017. Отчет о научно-исследовательской работе. Структура и правила оформления. — М.: Стандартинформ, 2017.",
        "ГОСТ 7.1-2003. Библиографическая запись. Библиографическое описание. — М.: ИПК Издательство стандартов, 2004.",
        "Положение КНИТУ П-1-10-2-18.03-01.2023 о курсовых проектах.",
        "Lin T.-Y. et al. Microsoft COCO: Common Objects in Context // ECCV. — 2014.",
        "Everingham M. et al. The PASCAL Visual Object Classes Challenge // IJCV. — 2010.",
        "Paszke A. et al. PyTorch: An Imperative Style, High-Performance Deep Learning Library // NeurIPS. — 2019.",
        "Kingma D. P., Ba J. Adam: A Method for Stochastic Optimization // ICLR. — 2015.",
    ]
    for i, src in enumerate(sources, 1):
        p(doc, f"{i}. {src}", first=False, size=12)

    h1(doc, "ПРИЛОЖЕНИЕ А. ЛИСТИНГ ДЕТЕКТОРА", page_break=True)
    p(doc, "Ниже приведён основной код инференса (сокращённо).")
    code(doc, """class Detector:
    def __init__(self, model_path):
        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        meta = self.session.get_modelmeta().custom_metadata_map
        self.names = ast.literal_eval(meta["names"])
        self.imgsz = ast.literal_eval(meta["imgsz"])[0]
        self.input_name = self.session.get_inputs()[0].name

    def predict(self, img, conf=0.25, iou=0.45):
        x, r, left, top = self._letterbox(img)
        out = self.session.run(None, {self.input_name: x})[0][0].T
        scores = out[:, 4:]
        cls, confs = scores.argmax(1), scores.max(1)
        keep = confs >= conf
        out, cls, confs = out[keep], cls[keep], confs[keep]
        ...
        idx = cv2.dnn.NMSBoxes(nms_boxes.tolist(), confs.tolist(), conf, iou)
        return [{"class": self.names[int(cls[i])],
                 "confidence": round(float(confs[i]), 4),
                 "bbox": [round(float(v), 1) for v in (x1[i], y1[i], x2[i], y2[i])]}
                for i in idx]""", size=8)
    h1(doc, "ПРИЛОЖЕНИЕ Б. ЭКРАН И ПРИМЕРЫ", page_break=True)
    p(doc, "Вкладка «Курсовая» позволяет загрузить снимок, выбрать готовый пример и изменить порог уверенности. После анализа показываются боксы, классы, количество объектов, время инференса и размер изображения.")
    figure(doc, ASSETS / "xray_detected.jpg", "Рисунок Б.1 — Пример детекции на снимке OPIXray", width=15)
    p(doc, "Запуск проекта:")
    code(doc, """./start.sh
# приложение: http://127.0.0.1:3010
# вкладка «Курсовая»: http://127.0.0.1:3010/xray
# остановка: ./stop.sh""", size=10)
    path = OUT / "Курсовой_проект_Xray_Шайхутдинов.docx"
    doc.save(path)
    return path


if __name__ == "__main__":
    paths = [lab2(), lab1(), lab3(), lab4(), coursework()]
    for path in paths:
        print(path, path.stat().st_size)
