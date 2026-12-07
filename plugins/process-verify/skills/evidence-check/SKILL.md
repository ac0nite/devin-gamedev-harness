---
name: evidence-check
description: >
  Использовать, когда изменение затрагивает то, что видит игрок — UI,
  сцены, камеру, VFX, ощущения от геймплея. Гейт: запустить игру/сцену,
  осмотреть, сохранить скриншот. Парсинг-проверка и зелёные тесты — не
  запуск. Триггеры: перед закрытием визуальных историй и "проверь что
  выглядит".
activation:
  class: enforced
  priority: 65
  task_types: [ui, implementation, testing]
  packages: []
  namespaces: []
  path_patterns:
    - "Assets/**/*.uxml"
    - "Assets/**/*.unity"
    - "Assets/**/*.prefab"
  symbols: []
  conflicts: []
  negative_triggers: []
  guidance:
    - "Видимое игроком не закрывается без запуска и осмотра: Play Mode/сцена/скриншот — /process-verify:evidence-check. Парсинг YAML и зелёные тесты — не запуск."
---

# Evidence Check

Всё, что видит игрок, не закрывается без запуска и осмотра. «Собралось»,
«тесты зелёные», «YAML сцены валиден» — не доказательство. Это единственный
гейт, который не ослабляется при минимальном процессе.

## Минимальный гейт

1. Запустить реально: Play Mode через `unity command`, точечную сцену или
   билд — не «мысленно просимулировать».
2. Посмотреть на состояние, соответствующее изменению: экран, анимация,
   спавн, счётчики, переходы.
3. Сохранить скриншот: `Logs/<stage>-<what>.png` (Logs gitignored) или
   в QA-каталог проекта, если он ведётся.
4. Ссылку на эвиденс — в запись `.devin/workflow-log.md`.

## Ловушки Unity (проверено на практике)

- `unity command capture game_view --source screen --output-path Logs/<name>.png`
  в Play Mode захватывает и ScreenSpaceOverlay uGUI — workaround через
  `ScreenCapture.CaptureScreenshot` не нужен. Но: Editor в фоне без
  Run In Background отдаёт последний отрисованный кадр (проверять, что
  frame count растёт), залоченная сессия — однотонный кадр без ошибки,
  а `--source camera` рисует overlay-UI только на URP/HDRP.
- Объекты, созданные через eval, не помечают сцену dirty — сохранять через
  `EditorSceneManager.MarkSceneDirty` + `SaveScene`; иначе save_all такую
  сцену молча пропустит.
- Скриншот окна Player на macOS: сначала `open -a <app>` (фокус и смена
  space), затем `screencapture -x`.

## Осмотр

Для UI прогонять чеклист из скилла `unity-ui-ux-checklist` (плагин ui-ux):
размеры под максимальные значения, anchors/safe area, missing sprites —
типовые дефекты, невидимые в коде.
