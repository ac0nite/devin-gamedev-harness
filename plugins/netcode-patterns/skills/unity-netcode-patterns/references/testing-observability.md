# Тестирование и наблюдаемость

## Эмуляция сети — обязательный инструмент

Код без эмуляции «работает на localhost» и разваливается в проде.
Инжектируемые параметры:

- latency (фиксированная и распределённая), jitter (вариация),
- packet loss % (равномерный и burst), duplication, reorder,
- bandwidth cap (bytes/s), MTU-фрагментация.

Инструменты: clumsy/netsim (Windows), Network Link Conditioner (macOS/iOS),
`tc`/`netem` (Linux), Unity Multiplayer Tools package (runtime-эмуляция
в Editor для Transport), встроенные средства Mirror (Latency Simulation
transport) / Photon (PhotonNetwork conditions). Тестировать матрицу:
0 ms → 50/100/150/250 ms × loss 0/1/5/10% × jitter 0/±30 ms.

## Метрики

| Метрика | Зачем |
|---|---|
| RTT, jitter, loss % | Базовое качество канала, per client |
| Tick time server (p50/p99) | Успевает ли симуляция в тик — главный сигнал перегрузки |
| Bytes/s per client, snapshot size | Соблюдение bandwidth budget |
| Prediction-error rate | Детекция расхождения клиентской и серверной симуляции |
| Interp-buffer depth / underrun | Настройка буфера; underruns → увеличить |
| Resend rate, queue depth | Деградация надёжных каналов |

Собирать per-connection и в агрегате; выводить в debug overlay и лог.

## Тестовые подходы

- **Локальные мульти-инстансы**: 2+ клиента на одной машине или ParrelSync-
  подход; проверяет корректность, но не сеть — не заменяет эмуляцию.
- **EditMode-тесты симуляции**: чистая доменная sim без транспорта —
  фид-инпуты, проверка состояния; воспроизводимые сценарии reconciliation
  на поддельных фасадах транспорта.
- **Соук-тесты**: боты шлём инпут-штормы/флуд, часы под нагрузкой.
- **Divergence-тесты** (для lockstep/rollback): одинаковые инпуты → хеши
  состояний на разных процессах/машинах/ОС должны совпадать.

## Отладочные оверлеи

- HUD: RTT, loss, tick, snapshot age, buffered inputs, prediction errors.
- Визуализация сущностей: server-state vs predicted vs interpolated —
  три цвета/призрака одновременно сразу показывают рассинхрон слоёв.
- Timeline-лог сетевых событий (спавн, коррекции, reconnect) с тик-метками.

## Правило верификации

Новую сетевую фичу проверять на худшем заявленном профиле сети
(например, 200 ms + 5% loss), а не на идеальном — иначе она «работает».
