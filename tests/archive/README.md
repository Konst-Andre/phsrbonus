# Архів примірок
Джерела нижче збережені без змін для історії розробки, але не є активними тестами фінальної версії. Вони розраховані на тодішню структуру файлів і review-query/події; запускати їх із поточного дерева не потрібно. Не повертати у продакшен debug hooks заради архівних перевірок.

- `ignition-r12.py`, `dense-handoff-r13.py`: альтернативні URL-профілі розпалювання та сценарій Cinema.
- `lens-geometry.py`, `station-replay.py`: службовий replay із примірки.
- `ui-motion.py`: тестовий сервер з ін'єкцією трьох експериментальних UI-пресетів.
- `indicator-handoff-r14.py`, `indicator-gas-r15.py`: історичні копії (профілі з URL). В активному `tests/` ці перевірки тепер тестують лише прийнятий Natural, без URL override.

Перевірки актуальної поведінки — в активних тестах, зокрема `tests/release.py`.

- `tooling/preview-corner-r9.py`: старий генератор XS-діагностики для приватної примірки, який модифікував index. Не запускати в каталозі релізу.
- `plan-range-r11.py`: старий synthetic visualViewport і жорсткий 1.8s paint deadline. В headless WebKit і прийнятий R30, і реліз викликають точний 350ms таймер, але RAF-рендер відкладено до ~4.2s. Активний `tests/range-feedback.py` перевіряє справжні поля, видимий тост і відсутність застарілого результату, без підміни visualViewport.
- `mini-motion.py`: історичний synthetic visualViewport + ручне паузування/seek WAAPI. Chromium 4/4 проходить, а headless WebKit зависає без assertion до 360s runner timeout. Це не доказ збою нативної клавіатури. Підтримуваний реальний цикл фокусу/згасання/передачі результату охоплюють `tests/optical-handoff.py`, `tests/release.py`, `tests/indicator-handoff-r14.py` та `tests/indicator-gas-r15.py`.
