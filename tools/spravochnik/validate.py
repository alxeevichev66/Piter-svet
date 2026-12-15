#!/usr/bin/env python3
"""Проверка целостности нормативного справочника. Только стандартная библиотека Python."""
from __future__ import annotations
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "spravochnik"
DATA = ROOT / "tools" / "spravochnik"

TRANSLIT = dict(zip(
    "абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
    ["a","b","v","g","d","e","e","zh","z","i","y","k","l","m","n","o","p","r","s","t","u","f","h","ts","ch","sh","shch","","y","","e","yu","ya"]
))

def slugify(value: str) -> str:
    value = "".join(TRANSLIT.get(c, c) for c in value.lower())
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")

def load(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

def require(condition: bool, message: str, errors: list[str]):
    if not condition:
        errors.append(message)

def main() -> int:
    errors: list[str] = []
    sections = load("sections.json")["sections"]
    articles = load("articles.json")["articles"]
    documents = load("documents.json")["documents"]
    requirements = load("requirements.json")["requirements"]
    topic_map = load("topic-document-map.json")["topics"]

    topic_rows = [(section, topic) for section in sections for topic in section["items"]]
    topic_numbers = [topic["number"] for _, topic in topic_rows]
    article_numbers = [article["subsection"] for article in articles]
    doc_ids = [doc["id"] for doc in documents]
    doc_id_set = set(doc_ids)
    requirement_ids = {item["id"] for item in requirements}

    require(len(sections) == 11, f"Ожидалось 11 разделов, найдено {len(sections)}", errors)
    require(len(topic_rows) == 102, f"Ожидалось 102 подраздела, найдено {len(topic_rows)}", errors)
    require(len(set(topic_numbers)) == len(topic_numbers), "Повторяются номера подразделов", errors)
    require(len(set(doc_ids)) == len(doc_ids), "Повторяются ID документов", errors)
    require(len(requirement_ids) == len(requirements), "Повторяются ID требований", errors)
    require(len(set(article_numbers)) == len(article_numbers), "Повторяются записи статей", errors)
    require(set(topic_numbers) == set(article_numbers), "Состав articles.json не совпадает с sections.json", errors)

    article_by_number = {article["subsection"]: article for article in articles}
    for section, topic in topic_rows:
        number = topic["number"]
        article = article_by_number.get(number)
        require(article is not None, f"{number}: нет записи статьи", errors)
        if article:
            require(article["title"] == topic["title"], f"{number}: название статьи не совпадает с оглавлением", errors)
            for ref in article.get("document_ids", []):
                require(ref in doc_id_set, f"{number}: неизвестный document_id {ref}", errors)
            for ref in article.get("requirements", []):
                require(ref in requirement_ids, f"{number}: неизвестный requirement_id {ref}", errors)
        page = BASE / "temy" / slugify(topic["slug"]) / "index.html"
        require(page.is_file(), f"{number}: отсутствует страница {page.relative_to(ROOT)}", errors)
        if page.is_file():
            html = page.read_text(encoding="utf-8")
            require(f'<h1 class="h2">{topic["title"]}</h1>' in html, f"{number}: H1 не совпадает с оглавлением", errors)
            require('rel="canonical"' in html, f"{number}: отсутствует canonical", errors)
            require("/spravochnik/assets/spravochnik.css" in html, f"{number}: не подключён отдельный CSS", errors)

    for section in sections:
        page = BASE / "razdely" / slugify(section["slug"]) / "index.html"
        require(page.is_file(), f"Раздел {section['number']}: отсутствует страница", errors)

    for doc in documents:
        require(bool(doc.get("official_url")), f"{doc['id']}: нет official_url", errors)
        require(doc.get("status") in {"действует","действует с изменениями","заменён","отменён","утратил силу","проект","требует проверки"}, f"{doc['id']}: неизвестный статус", errors)
        for change in doc.get("changes", []):
            effective = change.get("effective_from")
            if effective:
                try:
                    date.fromisoformat(effective)
                except ValueError:
                    errors.append(f"{doc['id']}: неверная дата изменения {effective}")

    for item in requirements:
        require(item.get("document_id") in doc_id_set, f"{item.get('id')}: ссылка на неизвестный документ", errors)
        require(bool(item.get("clause")) and bool(item.get("quote")), f"{item.get('id')}: нет пункта или выдержки", errors)

    for item in topic_map:
        for ref in item.get("document_ids", []):
            require(ref in doc_id_set, f"Карта {item.get('topic')}: неизвестный document_id {ref}", errors)
        for ref in item.get("requirement_ids", []):
            require(ref in requirement_ids, f"Карта {item.get('topic')}: неизвестный requirement_id {ref}", errors)

    root_index = BASE / "index.html"
    require(root_index.is_file(), "Нет главной страницы справочника", errors)
    if root_index.is_file():
        root_html = root_index.read_text(encoding="utf-8")
        require(root_html.count("data-ref-item") == 102, "В дереве главной страницы должно быть 102 темы", errors)
        require("/spravochnik/dokumenty/" in root_html, "На главной странице нет ссылки на нормативную библиотеку", errors)

    for required in [
        BASE / "assets" / "spravochnik.css",
        BASE / "assets" / "spravochnik.js",
        BASE / "dokumenty" / "index.html",
    ]:
        require(required.is_file(), f"Отсутствует обязательный ресурс {required.relative_to(ROOT)}", errors)

    html_files = list(BASE.rglob("*.html"))
    for page in html_files:
        source = page.read_text(encoding="utf-8")
        for href in re.findall(r'href="(/spravochnik/[^"#?]+/?)"', source):
            target = ROOT / href.lstrip("/")
            if href.endswith("/"):
                target = target / "index.html"
            require(target.is_file(), f"Битая внутренняя ссылка {href} в {page.relative_to(ROOT)}", errors)

    if errors:
        print("ОШИБКИ:")
        for error in errors:
            print(" -", error)
        print(f"Всего ошибок: {len(errors)}")
        return 1

    print("Проверка структуры пройдена.")
    print(f"Разделов: {len(sections)}; подразделов: {len(topic_rows)}; страниц справочника: {len(html_files)}; документов: {len(documents)}; записей требований: {len(requirements)}; тем в карте документов: {len(topic_map)}.")
    print("Структурная проверка не заменяет юридическую и техническую проверку содержания.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
