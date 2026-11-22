# Source: tool-rtk

`vendor/install.sh` — дословная копия установочного скрипта rtk из
релизного тега v1.2.0:

- Источник: https://github.com/rtk-ai/rtk/blob/v1.2.0/install.sh
- Тег: v1.2.0 (релиз 2026-11-08)
- SHA-256 исходного файла: `85ae798116fa0dda42a627333b36903b71291785c7395ad3634f8419f7adaeb5`
- Локальные правки: нет
- Лицензия: Apache-2.0 — `vendor/LICENSE` (копия `LICENSE` репозитория rtk)

Скрипт вызывается Editor-кодом пакета с `RTK_VERSION=<pinnedVersion>`
и `RTK_EDITION=oss`; из сети скачиваются только ассет релиза и
`checksums.txt` — сам скрипт из сети не подтягивается.

`hooks/rtk-wrap.sh` — собственная адаптация официального хука Claude
(`hooks/claude/rtk-rewrite.sh` того же тега): тот же протокол кодов
`rtk rewrite`, но:

- без `permissionDecision` — решения о правах остаются за Devin;
- белый список read-only команд с проверкой каждого сегмента цепочки —
  обязателен, потому что Devin проверяет права по УЖЕ подменённой
  команде (`Exec` — prefix match): без списка `rtk git push` обходил бы
  deny `Exec(git push)` (подтверждено deny-тестом T08 2026-11-23, см.
  `.devin/plans/token-budget/RESULTS.md`); список по плану T08
  (`git status/diff/log/show`, `ls`, `tree`, `grep`, `find`,
  `dotnet test`) расширен командами того же read-only класса, которые
  rtk умеет сжимать (`rg`, `cat`, `head`, `tail`, `wc`, `jq`) и
  безопасными служебными словами цепочек (`cd`, `pwd`, `echo`,
  `printf`, `true`, `date`, `uname`) плюс read-only подкомандами git из
  permissionsBaseline (`blame`, `rev-parse`, `describe`, `ls-files`);
- поиск rtk по абсолютным путям и подстановка shell-quoted абсолютного
  пути в каждый переписанный сегмент — PATH сессии Devin может не
  содержать `~/.local/bin`, а путь к бинарю может содержать пробелы;
- `find` с `-exec`/`-execdir`/`-ok`/`-okdir`/`-delete`/`-fls`/`-fprint`/
  `-fprint0`/`-fprintf` не подменяется — такой find не read-only (rtk
  переписывает его без разбора, проверено на `find -exec rm`);
- команды с `>`/`<`/`<(`/`>(` (любой редирект или подстановка процесса)
  и git-сегменты с `-o`/`--output[=*]` не подменяются — пишут в файл.

Текущий пин версии бинаря — `pinnedVersion` в `catalog.json`; факт
проверен 2026-11-23: свежий стабильный тег `v1.2.1` (2026-11-19) моложе
7 дней, поэтому пин остался `v1.2.0`. `audit.py freshness` может
показывать `OUTDATED` для tool-rtk — пин намеренно отстаёт от апстрима
по правилу «не моложе 7 дней» (свежий тег берётся только после
выдержки), это ожидаемое поведение, не регрессия.
