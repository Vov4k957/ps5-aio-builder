# PS5LM v24.4-A · файлы для единого PKG

Начиная со сборки №61 название приложения и ZIP содержат номер запуска GitHub Actions. У №61 версия содержимого `01.012.000`, у №62 — `01.013.000`. Повторная сборка того же запуска повышает последнюю группу и получает суффикс `.r2`, `.r3` и далее. Идентификаторы приложения остаются прежними. Возможность установки поверх прежнего PKG проверяется отдельно.

Для [Swift Packed v1](PACKED.md) положите в `PPSA99575/models/` одну первую часть из `packed-v1` на выбор, IQ2_S или IQ4_XS, и исходную вторую часть PLE. Файл PLE с `IQ2_S` в имени подходит обоим вариантам. Старую первую часть и папку `experts` в новый комплект не включайте. Для отката сохраните прежний комплект отдельно.

Добавьте выбранные GGUF из таблиц прямо в `PPSA99575/models/` рядом с ними, без подпапок. Сохраните метку `ps5lm-pack.id` рядом с eboot.bin. Упакуйте всю папку PPSA99575 в один PKG. При изменении весов в уже использованной распаковке возьмите свежую метку из новой сборки или удалите старую метку перед упаковкой. Без метки файлы перечитываются при старте.

**Переименуйте совпадающие файлы до копирования.** У AgentionAI и mxxm-t совпадает имя Q8_0, у gufo и mxxm-t совпадает BF16. Добавьте к именам префикс автора. Разрешены другие названия с расширением .gguf. Одинаковое содержимое учитывается один раз в меню, каждая физическая копия занимает место в PKG.

Ссылки собраны по спискам файлов и карточкам авторов, для первых трёх LoRA указаны ревизии набора r1. У остальных ссылки на текущую ветку main могут меняться. Если автор переместил файл, откройте его список файлов в последнем столбце. Веса не входят в исходники. Новые варианты требуют приёмки на PS5.

## Tencent DSpine2 b8 · отдельный черновик после №51

[Инструкция и приёмка](DSPINE2.md). Сконвертированный GGUF Q8_0 весит 662,3 МБ. В профиле S24 выберите `draft244` по идентификатору `d7f67b592062`. Используется по явному выбору, одновременно с DFlash2 не работает. Поддержка на консоли ожидает приёмки.

## Конвертации PS5LM от 21 декабря 2026

**Скачайте шесть ZIP до 20 января 2027 года.** Для загрузки из GitHub Actions войдите в GitHub. Внутри девять GGUF общим объёмом 4,132 ГБ. Извлеките только файлы с расширением `.gguf`. Полные контрольные суммы есть в SHA256SUMS каждого архива. Исходные версии и состав указаны в manifest.json. Экспорт завершён, приёмка на PS5 ещё впереди.

| Скачать ZIP | GGUF и первые 12 знаков SHA-256 | МБ весов | Ревизия источника |
|---|---|---:|---|
| [Swift Agent](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50820259438/artifacts/17444793836) | `DFlash2-Q8_0.gguf` · `b361a8ea4df5`<br>`DFlash2-BF16.gguf` · `cc86fd8e54e0` | 1232,6 | [5dcb1836](https://huggingface.co/quant-mind/Swift-Qwen4-35B-A3B-Dflash2-Agent/tree/5dcb183664c91f07c2ceeab8190d1a47d80e19f3) |
| [Fable-5](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50820259438/artifacts/17445777067) | `LoRA-F16.gguf` · `52713f1f176c` | 100,3 | [bc7cb792](https://huggingface.co/banyohavlusu23/Qwen4-35B-A3B-Fable-5-Coding-Distilled-GGUF/tree/bc7cb792152134294667bfa476e4144360b59ab1) |
| [omkardamame v1](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50820259438/artifacts/17446840044) | `DFlash2-Q8_0.gguf` · `70c26f37db6e`<br>`DFlash2-BF16.gguf` · `24713fd93fce` | 1232,6 | [f5d4c480](https://huggingface.co/omkardamame/Qwen4-35B-A3B-DFlash2-v1/tree/f5d4c4809f8dd1afffdd0db4c2d8cf56771888f7) |
| [omkardamame v3](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50820259438/artifacts/17445564751) | `DFlash2-Q8_0.gguf` · `bb4f3dca9eb4`<br>`DFlash2-BF16.gguf` · `644708e0a3eb` | 1232,6 | [4c7e1c7a](https://huggingface.co/omkardamame/Qwen4-35B-A3B-DFlash2-v3/tree/4c7e1c7a86dfa934d8f7b74081807740d4adf964) |
| [Swift Max v3 dense](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50820259438/artifacts/17445688133) | `LoRA-F16.gguf` · `a3c0311e68a1` | 100,3 | [de691d2f](https://huggingface.co/jadaspecialist/Qwen4-35B-A3B-Swift-DeepSeekV4.1-FLASH-1214-Distill-Uncensored-Q8_0-BF16PLE/tree/de691d2fb8ccf0af95b69162cb1acb23b4c04309) |
| [SuperLogic / RadixArk](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50821853881/artifacts/17446023252) | `DFlash2-Q4_0.gguf` · `09f24bef58f8` | 233,6 | [64cb1214](https://huggingface.co/SuperLogic/Swift-Qwen4-35B-A3B-Dflash2-GGUF/tree/64cb1214972738ae2c7e7bbd0cb9d23dc94334f4) |

- **Swift Agent, omkardamame v1 / v3**. Каждый ZIP содержит Q8_0 и BF16 одного черновика. Оба файла можно положить в PKG. Включайте один. Для первой серии используйте Q8_0, для сопоставления качества — BF16. Оба выпущены из исходных Safetensors со словарём Qwen4.
- **Fable-5**. Отдельная LoRA из adapter_bf16.safetensors. Все 250 пар сведены к 220 парам Swift с учётом объединённой матрицы QKV и Z. При исходном ранге 32 использован коэффициент 1,0. Автор не указывает alpha в карточке. Влияние нужно подобрать на PS5. Другие GGUF в исходном репозитории содержат полные модели.
- **Swift Max v3 dense**. Экспериментальная часть rsLoRA. Оставлены 220 пар для внимания, GDN и общего эксперта. 160 тензоров маршрутизируемых экспертов исключены из этого экспорта. При 100 % учтено 64 / √32, второй раз поправку не применяйте. Полная версия и [другие выпуски автора](https://huggingface.co/jadaspecialist/Qwen4-35B-A3B-Swift-DeepSeekV4.1-FLASH-1214-Distill-Uncensored-Q8_0-BF16PLE/tree/main/adapters) остаются отдельным направлением.
- **SuperLogic**. В исходном пакете указан RadixArk. 81 тензор из DF2P перенесён в GGUF с исходными блоками Q4_0 и данными F32. Структура и параметры сопоставлены с экспортом incoai, от него взяты поля GGUF и словарь. Веса взяты только из SuperLogic. Отдельно проверить словарь и маску на PS5. Движок Flash2, суффиксный поиск и его основная модель в файл не входят.

[Пять заданий](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50820259438) · [DF2P](https://github.com/Vov4k957/ps5-aio-builder/actions/runs/50821853881) · [исходники конвертации](../gguf244/) · [отдельный процесс экспорта](../../workflows/ps5lm-modules.yml)

## LoRA

При первом запуске Swift и после смены состава модулей PS5LM выбирает **Pi XHigh F16 на 100%**, если в пакете есть совместимый `qwen4-35b-a3b-pi-xhigh-f16.gguf`. Адаптер определяется по SHA-256. Если он отсутствует или заблокирован, другая LoRA автоматически не включается. При прежнем составе пакета сохраняется ручной выбор, в том числе отключение LoRA. Для контрольного прогона без адаптеров явно обнулите все веса LoRA.

| Модуль | Скачать GGUF | Автор |
|---|---|---|
| Anti-Loop | [qwen4-anti-loop.gguf](https://huggingface.co/TheBigBlockPC/qwen4-anti-loop/resolve/65c37f45f877ab6c4483e4726027b7a0733cc404/qwen4-anti-loop.gguf?download=true) | [Файлы](https://huggingface.co/TheBigBlockPC/qwen4-anti-loop/tree/65c37f45f877ab6c4483e4726027b7a0733cc404) |
| FreeHand F16 | [Qwen4-35B-A3B-FreeHand-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-FreeHand-LoRA/resolve/8e6d8a19985c68de671ac0021d7009d1adc6c3ef/Qwen4-35B-A3B-FreeHand-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-FreeHand-LoRA/tree/8e6d8a19985c68de671ac0021d7009d1adc6c3ef) |
| Pi Step 070 | [adapter.gguf](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Pi-LoRA/resolve/583dc980699a3b981e9e07844b97bc9cf90e97c2/adapter.gguf?download=true) | [Файлы](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Pi-LoRA/tree/583dc980699a3b981e9e07844b97bc9cf90e97c2) |
| OMP v3 F16 | [Qwen4-35B-A3B-omp-v3-lora-f16.gguf](https://huggingface.co/wolfiesch/Qwen4-35B-A3B-omp-v3-lora/resolve/main/Qwen4-35B-A3B-omp-v3-lora-f16.gguf?download=true) | [Файлы](https://huggingface.co/wolfiesch/Qwen4-35B-A3B-omp-v3-lora/tree/main) |
| Epik v2 Q8_0 | [Qwen4-35B-A3B-Epik-v2-LoRA-Q8_0.gguf](https://huggingface.co/Hxwvr/Qwen4-35B-A3B-Epik-LoRA/resolve/main/Qwen4-35B-A3B-Epik-v2-LoRA-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/Hxwvr/Qwen4-35B-A3B-Epik-LoRA/tree/main) |
| Harness fused F32 | [adapter_model_fused.gguf](https://huggingface.co/krisclarkdev/qwen4-35b-a3b-harness-lora/resolve/main/adapter_model_fused.gguf?download=true) | [Файлы](https://huggingface.co/krisclarkdev/qwen4-35b-a3b-harness-lora/tree/main) |
| Harness fused Q8_0 | [adapter_model_fused_q8_0.gguf](https://huggingface.co/krisclarkdev/qwen4-35b-a3b-harness-lora/resolve/main/adapter_model_fused_q8_0.gguf?download=true) | [Файлы](https://huggingface.co/krisclarkdev/qwen4-35b-a3b-harness-lora/tree/main) |
| Harness fused Q4_0 | [adapter_model_fused_q4_0.gguf](https://huggingface.co/krisclarkdev/qwen4-35b-a3b-harness-lora/resolve/main/adapter_model_fused_q4_0.gguf?download=true) | [Файлы](https://huggingface.co/krisclarkdev/qwen4-35b-a3b-harness-lora/tree/main) |
| Pi-Agent v5 | [Qwen4-35B-A3B-Pi-Agent-v5-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-v5-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| AntiSlop v2 | [Qwen4-35B-A3B-AntiSlop-v2.gguf](https://huggingface.co/Sypher760/Qwen4-35B-A3B-AntiSlop-LoRA/resolve/main/Qwen4-35B-A3B-AntiSlop-v2.gguf?download=true) | [Файлы](https://huggingface.co/Sypher760/Qwen4-35B-A3B-AntiSlop-LoRA/tree/main) |

### Адаптеры для агентов

| Модуль | Скачать GGUF | Автор |
|---|---|---|
| Hermes XHigh F16 | [qwen4-35b-a3b-hermes-xhigh-f16.gguf](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/resolve/main/qwen4-35b-a3b-hermes-xhigh-f16.gguf?download=true) | [Файлы](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/tree/main) |
| Hermes XHigh F32 | [Qwen4-35B-A3B-hermes-adapted-xhigh-LoRA.gguf](https://huggingface.co/ponzles/Qwen4-35B-A3B-hermes-adapted-xhigh-LoRA-GGUF-preview/resolve/main/Qwen4-35B-A3B-hermes-adapted-xhigh-LoRA.gguf?download=true) | [Файлы](https://huggingface.co/ponzles/Qwen4-35B-A3B-hermes-adapted-xhigh-LoRA-GGUF-preview/tree/main) |
| Codex XHigh F16 | [qwen4-35b-a3b-codex-xhigh-f16.gguf](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/resolve/main/qwen4-35b-a3b-codex-xhigh-f16.gguf?download=true) | [Файлы](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/tree/main) |
| OpenCode XHigh F16 | [qwen4-35b-a3b-opencode-xhigh-f16.gguf](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/resolve/main/qwen4-35b-a3b-opencode-xhigh-f16.gguf?download=true) | [Файлы](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/tree/main) |
| Pi All Efforts F16 | [qwen4-35b-a3b-pi-all-efforts-f16.gguf](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/resolve/main/qwen4-35b-a3b-pi-all-efforts-f16.gguf?download=true) | [Файлы](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/tree/main) |
| Pi XHigh F16 | [qwen4-35b-a3b-pi-xhigh-f16.gguf](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/resolve/main/qwen4-35b-a3b-pi-xhigh-f16.gguf?download=true) | [Файлы](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/tree/main) |
| OMP XHigh F16 | [qwen4-35b-a3b-omp-xhigh-f16.gguf](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/resolve/main/qwen4-35b-a3b-omp-xhigh-f16.gguf?download=true) | [Файлы](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/tree/main) |
| DSH XHigh F16 | [qwen4-35b-a3b-dsh-xhigh-f16.gguf](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/resolve/main/qwen4-35b-a3b-dsh-xhigh-f16.gguf?download=true) | [Файлы](https://huggingface.co/verycoololiver/Qwen4-35B-A3B-Agent-LoRA-GGUF/tree/main) |

Hermes XHigh F16 и F32 сравнивайте по отдельности. Выигрыш автора в другом клиенте не переносится автоматически на Qwen Code.

### Дополнительные выпуски Pi-Agent для сравнения

Файл без номера версии указывает на v5. Загружайте один экземпляр v5. Для проверки отдельной v1 понадобится подтверждённая ревизия с другими весами.

| Модуль | Скачать GGUF | Автор |
|---|---|---|
| Pi-Agent v4 | [Qwen4-35B-A3B-Pi-Agent-v4-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-v4-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent v3 | [Qwen4-35B-A3B-Pi-Agent-v3-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-v3-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent v2 | [Qwen4-35B-A3B-Pi-Agent-v2-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-v2-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent без номера · дубль v5 | [Qwen4-35B-A3B-Pi-Agent-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent KL-DPOP | [Qwen4-35B-A3B-Pi-Agent-KL-DPOP-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-KL-DPOP-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |

Варианты точности одной LoRA лучше сравнивать по очереди. В меню у каждого адаптера свой вес от 0 до 200 %. Значение 0 % исключает загрузку, 100 % сохраняет исходный масштаб адаптера, 125 % умножает его на 1,25, 200 % удваивает. Сумма не нормируется. Начните с одного адаптера, затем проверьте сочетания.

## DFlash2

Выберите один черновик или отключите DFlash2. Глубина предложений задаётся отдельно. При включённом DFlash2 для Pi XHigh по умолчанию выбирается AgentionAI Agent Q4_K_M в режиме Auto. Если этой пары нет, приоритет получает AtomicChat Q4-K-Mixed. Если доступен только один черновик, он будет выбран. При неоднозначности без контрольного файла укажите выбор в меню.

| Модуль | Скачать GGUF | Автор |
|---|---|---|
| AtomicChat Q4-K-Mixed | [dflash2-Qwen4-35B-A3B-Q4-K-Mixed.gguf](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/resolve/main/dflash2/dflash2-Qwen4-35B-A3B-Q4-K-Mixed.gguf?download=true) | [Файлы](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/tree/main/dflash2) |
| AtomicChat Q8_0 | [dflash2-Qwen4-35B-A3B-Q8_0.gguf](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/resolve/main/dflash2/dflash2-Qwen4-35B-A3B-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/tree/main/dflash2) |
| Agent-Merge iq4nl-bf16sel | [DFlash2-Qwen4-35B-A3B-Agent-Merge-iq4nl-bf16sel.gguf](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/resolve/main/DFlash2-Qwen4-35B-A3B-Agent-Merge-iq4nl-bf16sel.gguf?download=true) | [Файлы](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/tree/main) |
| Agent-Merge q2kx | [DFlash2-Qwen4-35B-A3B-Agent-Merge-q2kx.gguf](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/resolve/main/DFlash2-Qwen4-35B-A3B-Agent-Merge-q2kx.gguf?download=true) | [Файлы](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/tree/main) |
| Agent-Merge bf16 | [DFlash2-Qwen4-35B-A3B-Agent-Merge-bf16.gguf](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/resolve/main/DFlash2-Qwen4-35B-A3B-Agent-Merge-bf16.gguf?download=true) | [Файлы](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/tree/main) |
| dymoo Track A | [Qwen4-35B-A3B-DFlash2-attn_mix-Q8_0.gguf](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/resolve/main/gguf/Qwen4-35B-A3B-DFlash2-attn_mix-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/tree/main/gguf) |
| AgentionAI Agent-Q4_K_M | [Qwen4-35B-A3B-DFlash2-Agent-Q4_K_M.gguf](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Agent-Q4_K_M.gguf?download=true) | [Файлы](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| AgentionAI Q8_0 · RadixArk, базовый вариант | [Qwen4-35B-A3B-DFlash2-Q8_0.gguf](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| gufo Q4_K_M | [Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf?download=true) | [Файлы](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| gufo BF16 | [Qwen4-35B-A3B-DFlash2-BF16.gguf](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-BF16.gguf?download=true) | [Файлы](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| mxxm-t Q8_0 | [Qwen4-35B-A3B-DFlash2-Q8_0.gguf](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| mxxm-t BF16 | [Qwen4-35B-A3B-DFlash2-BF16.gguf](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-BF16.gguf?download=true) | [Файлы](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| dymoo Track A BF16 | [Qwen4-35B-A3B-DFlash2-attn_mix-BF16.gguf](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/resolve/main/gguf/Qwen4-35B-A3B-DFlash2-attn_mix-BF16.gguf?download=true) | [Файлы](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/tree/main/gguf) |
| incoai Q4_K_M | [incoai-dflash2-Qwen4-35B-A3B-Q4_K_M.gguf](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/resolve/7e270957d5d36ccf73e4fce9814a2575bc881e23/incoai-dflash2-Qwen4-35B-A3B-Q4_K_M.gguf?download=true) | [Файлы](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/tree/7e270957d5d36ccf73e4fce9814a2575bc881e23) |
| incoai Q6_K | [incoai-dflash2-Qwen4-35B-A3B-Q6_K.gguf](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/resolve/7e270957d5d36ccf73e4fce9814a2575bc881e23/incoai-dflash2-Qwen4-35B-A3B-Q6_K.gguf?download=true) | [Файлы](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/tree/7e270957d5d36ccf73e4fce9814a2575bc881e23) |
| incoai Q8_0 | [incoai-dflash2-Qwen4-35B-A3B-Q8_0.gguf](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/resolve/7e270957d5d36ccf73e4fce9814a2575bc881e23/incoai-dflash2-Qwen4-35B-A3B-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/tree/7e270957d5d36ccf73e4fce9814a2575bc881e23) |
| incoai BF16 | [incoai-dflash2-Qwen4-35B-A3B-BF16.gguf](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/resolve/7e270957d5d36ccf73e4fce9814a2575bc881e23/incoai-dflash2-Qwen4-35B-A3B-BF16.gguf?download=true) | [Файлы](https://huggingface.co/foobarbif/incoai-Qwen4-35B-A3B-DFlash2-GGUF/tree/7e270957d5d36ccf73e4fce9814a2575bc881e23) |
| avran-ai Q4_K_M | [Qwen4-35B-A3B-abliterated-DFlash2-Q4_K_M.gguf](https://huggingface.co/avran-ai/Qwen4-35B-A3B-abliterated-DFlash2/resolve/main/Qwen4-35B-A3B-abliterated-DFlash2-Q4_K_M.gguf?download=true) | [Файлы](https://huggingface.co/avran-ai/Qwen4-35B-A3B-abliterated-DFlash2/tree/main) |
| avran-ai BF16 | [Qwen4-35B-A3B-abliterated-DFlash2-BF16.gguf](https://huggingface.co/avran-ai/Qwen4-35B-A3B-abliterated-DFlash2/resolve/main/Qwen4-35B-A3B-abliterated-DFlash2-BF16.gguf?download=true) | [Файлы](https://huggingface.co/avran-ai/Qwen4-35B-A3B-abliterated-DFlash2/tree/main) |
| dymoo Track B Q8_0 | [Qwen4-35B-A3B-DFlash2-hc_mean-Q8_0.gguf](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/resolve/main/gguf/Qwen4-35B-A3B-DFlash2-hc_mean-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/tree/main/gguf) |
| dymoo Track B BF16 | [Qwen4-35B-A3B-DFlash2-hc_mean-BF16.gguf](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/resolve/main/gguf/Qwen4-35B-A3B-DFlash2-hc_mean-BF16.gguf?download=true) | [Файлы](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/tree/main/gguf) |

[Карточка Agent-Merge с контрольными суммами](https://github.com/vmfu/DFlash2-Qwen4-35B-A3B-Agent-Merge/blob/c6c04ade7aae5fc05bce4f48b429e72717395eaf/hf/README.md). [Описание двух источников признаков dymoo](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2).

### Источник признаков DFlash2

- Для dymoo Track B нужен `hc_mean`. Для Track A и контрольного AtomicChat используется `attn_mix`. Метка gufo `hc_mixed` соответствует смешанному входу внимания. Причинная маска берётся из метаданных отдельно.
- Автовыбор использует явные поля GGUF и известные SHA-256. Если подсказок нет, применяется прежний `attn_mix` с отметкой `default`. Неверный источник может снизить долю принятых токенов. Режим меняется через [S24](README.md).
- [gufo](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF) и наш SuperLogic — варианты [RadixArk](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2). Для avran-ai автор использовал другую целевую модель Huihui. Испытать отдельно на Swift v2. [Описание и исходные ссылки avran-ai](https://abliteration.org/models/avran-ai/Qwen4-35B-A3B-abliterated-DFlash2). Прямую загрузку этих двух файлов подтвердить не удалось.
- Полные модели, ZIP, Safetensors, исходный .pack и файлы из папок с другими движками в models не кладите. Оставьте единственную базу Swift v2 с её PLE.
