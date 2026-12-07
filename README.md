# Ski Resorts

Как различается цена взрослого дневного ски-пасса у курортов одной страны с разной длиной трасс? Проект по эконометрике первого семестра. **Сдача — в четверг, 10 декабря 2026 года.** К сдаче нужны код и презентация для защиты на 5–7 минут.

[Открытые задачи](https://github.com/incRED1bl/Ski-Resorts/issues) · [Как отправить изменения](CONTRIBUTING.md)

## Кто что делает

| Участник | Задачи |
| --- | --- |
| Тим · `incRED1bl` | [Сформулировать гипотезу и записать модель](https://github.com/incRED1bl/Ski-Resorts/issues/3), [оценить МНК и интерпретировать коэффициент](https://github.com/incRED1bl/Ski-Resorts/issues/5) |
| Лев · `Levonidor` | [Подготовить выборку](https://github.com/incRED1bl/Ski-Resorts/issues/2), [проверить устойчивость результата](https://github.com/incRED1bl/Ski-Resorts/issues/7) |
| Федя · `Perf0rator4` | [Построить график и описать выборку](https://github.com/incRED1bl/Ski-Resorts/issues/4), [проверить предпосылки и стандартные ошибки](https://github.com/incRED1bl/Ski-Resorts/issues/6) |
| Даня · `bani2016up` | [Собрать воспроизводимый запуск](https://github.com/incRED1bl/Ski-Resorts/issues/8), [свести слайды и провести репетицию со всей командой](https://github.com/incRED1bl/Ski-Resorts/issues/9) |

## Данные и рабочая модель

В основной таблице Maven Analytics 499 курортов. Одна строка соответствует одному курорту. Исходные CSV и словарь полей лежат в репозитории. [Источник](https://mavenanalytics.io/data-playground/ski-resorts) · [Единицы измерения и проверка исходных данных](data/README.md)

Сравним простую регрессию логарифма цены на логарифм общей длины трасс с моделью, которая учитывает перепад высот и различия между странами. Главный коэффициент — эластичность цены по длине трасс при заданных контролях. На защите обсудим, какие дополнительные предпосылки потребовались бы для причинного вывода.

## Запуск

Установи [uv](https://docs.astral.sh/uv/) и выполни команды из корня репозитория.

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run python -m unittest discover -s tests -v
```

Тесты проверяют исходные данные и расчёт стандартной ошибки HC3 на примере с известным ответом. Команду для воспроизведения итоговых таблиц и графиков добавим в [задаче #8](https://github.com/incRED1bl/Ski-Resorts/issues/8).
