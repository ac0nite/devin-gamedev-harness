# Source: style-lean

Адаптация `DietrichGebert/ponytail`:

- Источник: https://github.com/DietrichGebert/ponytail
- Пин: тег `v5.3.3`, коммит `7801d061243d7b753bad0e0b3c057cd250b11755`
- Лицензия: MIT, © DietrichGebert 2026.

Взято: лесенка минимального полного изменения, завершённость изменения,
bug-fix протокол, `shortcut:`-маркер и debt-ledger, прозрачность пропусков,
never-cut список, требование маленького теста/self-check для нетривиальной
логики.

Изменено под harness/Unity: ступень stdlib/platform заменена на Unity/engine
API и уже подключённые пакеты; добавлен hot-path гейт против аллокаций ради
краткости; never-cut расширен обязательными правилами `unity-baseline` и
harness-процессами; тексты написаны заново на русском.

Не взято: сессионная персона через SessionStart-инжект, уровни
lite/full/ultra и mode-tracking, ultra-оспаривание запроса, инжект правил в
сабагентов, band UI, Node-хуки, статуслайн и маркетинговые числа бенчмарка.

Формат находок из `ponytail-review`/`ponytail-audit` переносится не здесь,
а точечно в `process-verify` по `.devin/plans/style-lean/SPEC.md` (L6).
