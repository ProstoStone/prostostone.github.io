"""Run with python3 scripts/build_map_indexes.py after updating the two data blocks in map/index.html.

The interactive map is authoritative for the nodes, descriptions, connections and links.
The source guides are maintained separately in map/ai_guide_{ru,en}.txt.
"""
from pathlib import Path
import json
import re
from html import escape as h

DIR = Path(__file__).resolve().parents[1] / 'map'
HOME = 'https://prostostone.github.io/map/'
WORKS = 'https://prostostone.github.io/Monophenomenalism/'
ESSAYS = 'https://prostostone.github.io/yavlenie/'
PROJECTS = 'https://prostostone.github.io/'
ROOT_INDEX = 'https://prostostone.github.io/llms.txt'
HTML = (DIR / 'index.html').read_text(encoding='utf-8')


def data_block(element_id):
    block = re.search(r'<script id="' + element_id + r'" type="application/json">(.*?)</script>', HTML, re.S)
    return json.loads(block[1])


def write(path, content):
    path = DIR / path
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(content, encoding='utf-8')


def english_graph(ru, en):
    nodes = []
    for n in ru['nodes']:
        text = en['nodes'][n['id']]
        for field in ('title', 'short', 'tag', 'summary', 'notes', 'paragraphs'):
            if field in n and field not in text:
                raise ValueError(f'Missing English {field} in {n["id"]}')
        nodes.append({**n, **text, 'ru': n['page'], 'page': n['en']})
    edges = [[a, b, en['edges'][a + '>' + b], kind] for a, b, _, kind in ru['edges']]
    return {'nodes': nodes, 'edges': edges, 'theses': en['theses']}


RU = data_block('data')
EN = english_graph(RU, data_block('data-en'))
GROUPS = {
    'core': ('Понятия', 'Concepts', '#71e2d4'),
    'work': ('Работы и руководство', 'Works and reading guide', '#ffd290'),
    'area': ('Темы модели', 'Model topics', '#94bfff'),
    'essay': ('Статьи', 'Articles', '#c8abff'),
    'compare': ('Сопоставления', 'Comparisons', '#ffa695'),
    'detail': ('Разделы и примеры', 'Sections and examples', '#b6c6e8'),
}


def text_index(graph, en):
    nodes, edges = graph['nodes'], graph['edges']
    lookup = {n['id']: n for n in nodes}
    if en:
        intro = f"""# Semantic map · Monophenomenalism
Roman Dudnikov · English · {len(nodes)} nodes · {len(edges)} connections

## Graph data license
The map graph data - {len(nodes)} nodes, their titles and descriptions, {len(edges)} connections and their explanations, plus their JSON and TXT representations - are dedicated to the public domain under CC0 1.0 Universal: https://creativecommons.org/publicdomain/zero/1.0/
You may copy, modify, distribute and use these data, including commercially, without asking permission or providing attribution. A source link is welcome but not required.
This applies only to the map graph data. It does not apply to the three official philosophical works, articles on the Phenomenon website, software code, interface, design or fonts.

Interactive map - {HOME}en.html
Text version - {HOME}text/en/
Guide to sources and interpretation - {HOME}ai_guide_en.txt
Graph data - {HOME}map-data-en.json
Russian index - {HOME}llms.txt

## Reading the map
A node links to its source when the text is published. A node ID also opens its entry directly, for example {HOME}en.html#node=p6.6
The starting commitment and the limits of justification within experiencing have different roles. The full works supply the author’s wording. The entries and thematic connections on the map summarize and interpret those works. Arrows aid navigation. Distance, direction and path length do not establish causation, chronology or proof.

## Official editions
- Monophenomenalism (starting position) - {WORKS}monophenomenalism_en.txt
- Model of the Phenomenon (research tool) - {WORKS}model_en.txt
- Working Map (reading guide to the two works) - {WORKS}working_map_en.txt
- Full editions and PDFs - {WORKS}index.html#en
- Source index - {WORKS}llms.txt

## Supplementary texts
- Phenomenon - {ESSAYS}en/
- Article guide - {ESSAYS}en/ai_guide.txt
- Catalogue - {ESSAYS}en/catalog.json
Starting Again is an article draft represented here by a summary.

## All projects
- Project catalogue - {PROJECTS}en/
- Whole-project machine index - {ROOT_INDEX}

## Concepts, works and model topics"""
    else:
        intro = f"""# Карта смыслов - монофеноменализм
Автор карты и оригинальных философских работ - Роман Дудников.
Русская версия · {len(nodes)} узлов · {len(edges)} связей

## Лицензия данных карты
Данные графа карты - {len(nodes)} узлов, их названия и описания, {len(edges)} связей и пояснения к ним, а также их JSON- и TXT-представления - доступны по CC0 1.0 Universal: https://creativecommons.org/publicdomain/zero/1.0/
Их можно свободно копировать, изменять, распространять и использовать, в том числе в коммерческих целях, без запроса разрешения и без обязательного указания авторства. Указание источника приветствуется, но не обязательно.
Эта лицензия относится только к данным графа карты. Она не распространяется на три официальные философские работы, статьи сайта «Явление», программный код, интерфейс, дизайн и шрифты.

Интерактивная карта - {HOME}
Текстовая версия - {HOME}text/
Инструкция для ИИ - {HOME}ai_guide_ru.txt
Структурированные данные - {HOME}map-data.json
English map - {HOME}en.html
English index - {HOME}llms-en.txt
English guide - {HOME}ai_guide_en.txt

## Статус карты
Карта связывает понятия, разделы исходных работ, части «Рабочей карты» и дополнительные тексты. Карточка узла открывается по его идентификатору, например {HOME}#node=p6.6

Расположение узлов, расстояния и размеры условны. Линии показывают связи между понятиями и текстами. Кратчайший путь указывает число переходов. По нему нельзя установить последовательность событий, причинность или логическое следование. Источником точных цитат, определений и положений автора служат полные тексты работ.

## Официальные издания
- «Монофеноменализм» (исходная позиция) - {WORKS}monophenomenalism_ru.txt
- «Модель явления» (инструмент исследования) - {WORKS}model_ru.txt
- «Рабочая карта» (руководство по чтению обеих работ) - {WORKS}working_map_ru.txt
- Издания и PDF - {WORKS}index.html
- Указатель первоисточников - {WORKS}llms.txt

## Дополнительные пояснения
- Сайт «Явление» - {ESSAYS}
- Инструкция для ИИ на «Явлении» - {ESSAYS}ai_guide.txt
- Каталог статей - {ESSAYS}catalog.json
Узел «Начнём сначала» относится к черновику статьи.

## Все проекты
- Каталог проектов - {PROJECTS}
- Общий машинный указатель - {ROOT_INDEX}

## Центральные понятия, работы и темы модели"""
    lines = [intro]
    for n in nodes:
        if n['g'] in ('core', 'work', 'area'):
            lines.append(f"- {n['title']} - {n['summary'].splitlines()[0]}")
            if n['page']:
                lines.append('  ' + n['page'])
    lines += ['', '## ' + ('Node index' if en else 'Полный каталог узлов') + f' ({len(nodes)})']
    for n in nodes:
        lines.append(f"- [{n['id']}] {n['title']} - {n['tag']}")
        lines.extend('  ' + p for p in n['summary'].splitlines() if p)
        if n['page']:
            lines += ['  RU: ' + n.get('ru', n['page']), '  EN: ' + n['en']]
    lines += ['', '## ' + ('Connections' if en else 'Пояснения к связям') + f' ({len(edges)})']
    lines += [('У одной пары узлов могут быть разные связи. Отсылка автора (reference) направлена от первого указанного пункта ко второму. Тематическая связь (reading) предложена в карте. Структурная связь (section) показывает место раздела в работе.' if not en else
               'Two nodes can have more than one connection. An author’s cross-reference (reference) leads from the first section listed to the second. A thematic connection (reading) is proposed by the map. A structural connection (section) locates a section within a work.'), '']
    for a, b, desc, kind in edges:
        lines.append(f"- {lookup[a]['title']} → {lookup[b]['title']} [{kind}]: {desc}")
    return '\n'.join(lines) + '\n'


def directory(graph, en):
    def tr(ru, english):
        return english if en else ru

    lang = tr('ru', 'en')
    suffix = tr('', '-en')
    url = HOME + tr('text/', 'text/en/')
    other = HOME + tr('text/en/', 'text/')
    interactive = HOME + tr('', 'en.html')
    works = WORKS + tr('index.html', 'index.html#en')
    essays = ESSAYS + tr('', 'en/')
    title = tr('Карта смыслов', 'Semantic map')
    topic = tr('Монофеноменализм', 'Monophenomenalism')
    author = tr('Роман Дудников', 'Roman Dudnikov')
    lead = tr('Заголовки опубликованных работ ведут к исходным текстам. Ссылка «На карте» открывает соответствующий узел и его связи.',
              'Titles of published works link to their source texts. “On the map” opens the corresponding node and its connections.')
    about = tr('«Монофеноменализм» излагает исходную позицию. «Модель явления» предлагает инструмент исследования. «Рабочая карта» помогает читать обе работы. На сайте «Явление» собраны дополнительные статьи и сопоставления.',
               'Monophenomenalism presents the starting position. Model of the Phenomenon offers a research tool. The Working Map guides the reading of both works. Phenomenon provides supplementary articles and comparisons.')
    note = tr('Описания узлов передают содержание разделов в сокращении. Источником цитат служит текст соответствующей работы. Линии показывают связи между темами. Длина пути показывает число переходов, по ней нельзя судить о причинности или логическом следовании.',
              'The entries summarize the sections. The original works are the sources for quotations. Lines connect topics. Path length counts steps and does not establish a causal or logical relationship.')
    nodes = graph['nodes']
    by_id = {n['id']: n for n in nodes}
    contents, sections = [], []
    arrow = '<svg class="arrow" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 13L13 3M4 3H13V12"/></svg>'
    for group, labels in GROUPS.items():
        name, color = labels[en], labels[2]
        items = [n for n in nodes if n['g'] == group]
        contents.append(f'<a href="#{group}">{name} <span>{len(items)}</span></a>')
        sections.append(f'<section id="{group}" style="--accent:{color}"><h2>{name} <a href="#top" aria-label="{tr("Наверх","Back to top")}">↑</a></h2>')
        if group == 'detail':
            by_area = dict.fromkeys(n['area'] for n in items)
            sections.append('<nav>' + ''.join(f'<a href="#area-{a}">{h(by_id[a]["short"])}</a>' for a in by_area) + '</nav>')
        last = None
        for n in items:
            key = n['id']
            if group == 'detail' and n['area'] != last:
                last = n['area']
                sections.append(f'<h3 id="area-{last}">{h(by_id[last]["title"])}</h3>')
            label = h(n['title'])
            level = 4 if group == 'detail' else 3
            if n['page']:
                label = f'<a href="{h(n["page"])}">{label}&nbsp;{arrow}</a>'
            summary = ''.join(f'<p>{h(p)}</p>' for p in n['summary'].splitlines() if p)
            sections.append(f'''<article id="node-{key}">
<div class="tag">{h(n["tag"])}</div>
<h{level}>{label}</h{level}>
{summary}
<a class="locate" href="{interactive}#node={key}">{tr("На карте","On the map")} <span aria-hidden="true">→</span></a></article>''')
        sections.append('</section>')
    return f'''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{topic} · {title} · {tr('Текстовая версия','Text version')} · {author}</title>
<meta name="description" content="{h(about)}">
<meta name="author" content="{author}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="ru" href="{HOME}text/">
<link rel="alternate" hreflang="en" href="{HOME}text/en/">
<link rel="alternate" hreflang="x-default" href="{HOME}text/">
<link rel="alternate" type="text/plain" href="{HOME}llms{suffix}.txt" title="{tr('Каталог связей','Connection index')}">
<link rel="alternate" type="application/json" href="{HOME}map-data{suffix}.json" title="{tr('Данные карты','Graph data')}">
<link rel="help" href="{HOME}ai_guide_{lang}.txt">
<link rel="icon" href="/favicon.png">
<link rel="stylesheet" href="{HOME}text/reading.css">
</head>
<body id="top">
<header>
<a href="{interactive}"><svg viewBox="0 0 42 42" aria-hidden="true">{''.join(f'<ellipse cx="21" cy="21" rx="8" ry="19" transform="rotate({a} 21 21)"/>' for a in range(0,180,18))}</svg>{tr('К интерактивной карте','Open interactive map')}</a>
<a class="lang" href="{other}" lang="{tr('en','ru')}" aria-label="{tr('Switch to English','Переключить на русский')}">{tr('EN','RU')}</a>
</header>
<main>
<div class="byline">{topic} · {author}</div>
<h1>{title}</h1>
<p class="lead">{lead}</p>
<nav class="contents" aria-label="{tr('Оглавление','Contents')}">{''.join(contents)}</nav>
<details><summary>{tr('Об источниках и связях','About the sources and connections')}</summary>
<p>{about}</p><p>{note}</p>
<nav><a href="{works}">{tr('Официальные работы','Official works')} {arrow}</a><a href="{essays}">{tr('«Явление»','Phenomenon')} {arrow}</a></nav></details>
{chr(10).join(sections)}
</main>
<footer><a href="#top">{tr('Наверх','Back to top')} ↑</a>
<nav><a href="{HOME}ai_guide_{lang}.txt">{tr('Инструкция для ИИ','AI guide')}</a>
<a href="{HOME}llms{suffix}.txt">{tr('Узлы и связи','Nodes and connections')} (TXT)</a>
<a href="{HOME}map-data{suffix}.json">{tr('Данные','Data')} (JSON)</a>
<a href="{PROJECTS + ('en/' if en else '')}">{tr('Все проекты','All projects')}</a></nav></footer>
</body></html>
'''


for lang, data in [('ru', RU), ('en', EN)]:
    is_en = lang == 'en'
    suffix = '-en' if is_en else ''
    write(f'map-data{suffix}.json', json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    write(f'llms{suffix}.txt', text_index(data, is_en))
    write('text/en/index.html' if is_en else 'text/index.html', directory(data, is_en))

