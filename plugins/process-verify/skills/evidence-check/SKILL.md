---
name: evidence-check
description: >
  Use when a change affects anything the player sees — UI, scenes, camera,
  VFX, gameplay feel. The gate: run the game/scene, look at it, keep
  screenshot evidence. A parse check or green tests are not a run.
  Trigger before closing visual stories or on "проверь что выглядит".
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
