# Tool: rtk (tool-rtk)

PreToolUse-хук переписывает read-only exec-команды через [rtk](https://github.com/rtk-ai/rtk)
— прокси, сокращающий вывод CLI (git, файловые команды) для экономии токенов.
Редакция `rtk-oss` (Apache-2.0); бинарь ставится и обновляется из меню `Devin →`
(одно подтверждение, проверка SHA-256 ассета релиза).

- Подменяются только команды из белого списка read-only — `git status/diff/
  log/show/blame/rev-parse/describe/ls-files`, `ls`, `tree`, `grep`, `rg`,
  `cat`, `head`, `tail`, `wc`, `jq`, `find` (без `-exec`/`-delete`),
  `dotnet test`, `cd`, `pwd`, `echo`, `printf`, `true`, `date`, `uname` —
  и только если КАЖДЫЙ сегмент цепочки (`&&`, `||`, `;`, `|`) в списке.
  Белый список обязателен: Devin проверяет права по уже подменённой команде
  (`Exec` — prefix match), и `rtk git push` обходил бы deny `Exec(git push)`.
- Хук не выставляет `permissionDecision` — allow/ask/deny проекта работают
  как обычно.
- Нет `rtk`/`jq` или ошибка — команда выполняется как есть; хук никогда
  не блокирует сессию.
- Пин версии — `pinnedVersion` в `catalog.json`; статус бинаря, установка и
  удаление — в меню `Devin →`.
