# Unity Gamedev — базовые правила (devin-gamedev-harness)

Общие правила для Unity-проектов; проектные `AGENTS.md` дополняют,
не заменяют его.

## Контекст сессии

- В начале работы читать `docs/ProjectConfig.yaml`
  (engine/pipeline/UI/architecture_pattern/dev mode), `AGENTS.md` и
  design-доки; отсутствие — не блокер.

## Unity CLI

- Сначала `unity status`: при `ready` — `unity command`, не правкой
  YAML; нет Editor — batch (`unity run`/`unity build`), затем проверка
  в живом Editor. Скиллы: `unity-cli`, `unity-cli-live-workflow`.
- Проект определяется по `ProjectSettings/ProjectVersion.txt`; при
  неоднозначности — `--project-path`.

## C# и конфигурация

- C#-стиль — скилл `unity-csharp-style`, читать перед записью `.cs`.
- Настраиваемые константы поведения — в SO-настройки, не `const`
  (скилл `unity-so-architecture`); структурные — `const`.

## Unity — обязательные правила

Нарушение — баг, а не стиль:

- Поля для Inspector — только `[SerializeField] private` (+ public
  read-only property); публичные поля не выставлять.
- `GetComponent`, `FindObjectOfType`, `GameObject.Find` внутри
  `Update`/`FixedUpdate`/`LateUpdate` запрещены — ссылки кэшировать в
  `Awake`/`Start`.
- Только New Input System (`InputAction`, `PlayerInput`); legacy
  `Input.GetKey*`/`Input.GetAxis*` не использовать.
- Фиче-код — внутри `.asmdef` (скилл `unity-feature-scaffold`); на
  ScriptableObject — `[CreateAssetMenu]`.
- `.meta`-файлы не создавать, не править и не удалять — генерирует Unity.
- Unity API — только из main thread; обращения из фоновых потоков
  запрещены.
- Async: Unity 6 `Awaitable`; при `lib-unitask` — `UniTask`.
- Visual Scripting для логики не использовать; Shader/VFX Graph —
  допустимы.

## Git

- Коммиты без трейлеров и подписей инструментов — только содержательное
  описание на русском.

## Проверки

- Не заявлять о проверках без реального выполнения; вывод длительных
  прогонов — в `Logs/` (gitignored).
- `Debug.isDebugBuild` истинно и в Editor — для player-only диагностики
  `&& !Application.isEditor`.
- Внешние факты помечать `[VERIFIED: источник]` /
  `[UNVERIFIED: training data]`; непроверенное — не факт.
