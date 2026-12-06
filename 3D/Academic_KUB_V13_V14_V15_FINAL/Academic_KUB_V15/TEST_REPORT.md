# Отчёт проверок V13–V15

| Проверка | Результат |
|---|---|
| HTTP сервер, выдача HTML и Demo Replay через `/api/tasks` | PASS |
| 4 демо-сценария, валидация шагов, retrieval | PASS |
| Live-оркестратор с подставным ответом: retry, возврат на доработку | PASS |
| Ограничение попыток при невалидном JSON | PASS |
| GLB runtime: 97 клипов, конечные трансформации, крыша исключена | PASS |
| GLB demo: один клип, конечные трансформации, крыша исключена | PASS |
| 40 комбинаций агент/зона и переход по лестнице | PASS |
| JS-логика: 4 сценария, по 5 шагов, итоговый документ, отсутствие предупреждений маршрутов | PASS (DOM/WebGL тестовые заглушки) |
| Переключение окон, день/ночь, V12 demo | PASS (состояние UI, заглушки) |
| Проверка синтаксиса JavaScript и Python | PASS |
| Визуальный запуск браузера | BLOCKED: net::ERR_BLOCKED_BY_ADMINISTRATOR (политика Chromium) |
| npm install / Three.js | BLOCKED: сеть недоступна (EAI_AGAIN) |
| Реальный API LLM | NOT RUN: нет ключа и модели |
| Blender, FPS, физические коллизии | NOT RUN: требуется проверка на ноутбуке |

Повтор тестов из корня: `python tests/test_backend.py`, `node tests/model_test.mjs`, `node tests/nav_test.mjs`, `node tests/ui_logic_test.mjs`. Для опционального визуального browser_smoke.py нужны Playwright и Chromium (измените путь к исполняемому файлу под свою ОС). Тесты JS с заглушками не проверяют визуальную корректность GLSL или реальное GPU-исполнение.
