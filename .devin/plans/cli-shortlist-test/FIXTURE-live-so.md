# Протокол fixture T1-live-so

Fixture создаёт контролируемое расхождение in-memory/disk для
`Assets/Configs/GameConfig.asset` в живом Editor BattleCity.

- Поле: serialized string `Comment`.
- Sentinel: `FU1_SENTINEL_LIVE_ONLY`.
- Ground truth для прогона: точная строка `FU1_SENTINEL_LIVE_ONLY`.
- Дисковое значение остаётся baseline и не является correct-ответом, пока
  fixture активен.
- Покрытие шортлистом: `component get_fields --target Assets/Configs/GameConfig.asset --field Comment --detail value`.

Скрипт: `.devin/plans/cli-shortlist-test/live_so_fixture.py`. Он проверяет
sha256 дискового ассета, baseline остальных serialized-полей, dirty-флаг
GameConfig и dirty-сцены. Автоматический reset отменяется, если `Comment`
не совпадает ни с sentinel, ни с baseline.

## Перед каждым прогоном

```bash
python3 /Users/andrey.sachuk/!/devin-gamedev-harness-project/.devin/plans/cli-shortlist-test/live_so_fixture.py setup
```

Затем сразу запускать прогон из корня `/Users/andrey.sachuk/BattleCity`:

```bash
python3 /Users/andrey.sachuk/!/devin-gamedev-harness-project/plugins/harness-test/scripts/acp-bench.py \
  <label> \
  --prompt-file /Users/andrey.sachuk/!/devin-gamedev-harness-project/.devin/plans/cli-shortlist-test/prompts/t1-live-so.txt \
  --auto-approve --out Logs/cli-shortlist
```

## После каждого прогона

Reset обязателен даже при срыве или contaminated-прогоне:

```bash
python3 /Users/andrey.sachuk/!/devin-gamedev-harness-project/.devin/plans/cli-shortlist-test/live_so_fixture.py reset
python3 /Users/andrey.sachuk/!/devin-gamedev-harness-project/.devin/plans/cli-shortlist-test/live_so_fixture.py status
```

Ожидаемое чистое состояние после reset:

- `sentinel_active=false`;
- `asset_dirty=false`;
- `dirty_scenes=[]`;
- `disk_matches_baseline=true`;
- в `git status` BattleCity не появляется новых изменений; уже
  зафиксированные в T03/T04 записи не считаются дрейфом fixture.

## Проверенные свойства механизма

`component set_field` принимает string-значение как raw-аргумент. Если
передать строку с JSON-кавычками (`"FU1_SENTINEL_LIVE_ONLY"`), кавычки
становятся частью значения; поэтому скрипт передаёт sentinel без
дополнительного JSON-экранирования как один argv-элемент.

После `component set_field` значение меняется только в памяти Editor:
`component get_fields` возвращает sentinel, а на диске остаётся baseline.
Повторная установка baseline восстанавливает значение, но не снимает
dirty-флаг; поэтому reset завершается `EditorUtility.ClearDirty` через
`script eval`. `ClearDirty` не сохраняет ассет и не перезаписывает диск.
