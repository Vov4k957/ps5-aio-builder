# PS5LM v24.4-A · файлы для единого PKG

Оставьте основной GGUF Swift v2 IQ2_S и его PLE. Добавьте выбранные GGUF из таблиц прямо в `PPSA99575/models/` рядом с ними, без подпапок. Сохраните метку `ps5lm-pack.id` рядом с eboot.bin. Упакуйте всю папку PPSA99575 в один PKG. При изменении весов в уже использованной распаковке возьмите свежую метку из новой сборки или удалите старую метку перед упаковкой. Без метки файлы перечитываются при старте.

**Переименуйте совпадающие файлы до копирования.** У AgentionAI и mxxm-t совпадает имя Q8_0, у gufo и mxxm-t совпадает BF16. Добавьте к именам префикс автора. Разрешены другие названия с расширением .gguf. Одинаковое содержимое учитывается один раз в меню, каждая физическая копия занимает место в PKG.

Ссылки собраны по спискам файлов и карточкам авторов, для первых трёх LoRA указаны ревизии набора r1. У остальных ссылки на текущую ветку main могут меняться. Если автор переместил файл, откройте его список файлов в последнем столбце. Веса не входят в исходники. Новые варианты требуют приёмки на PS5.

## LoRA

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

### Дополнительные выпуски Pi-Agent для сравнения

| Модуль | Скачать GGUF | Автор |
|---|---|---|
| Pi-Agent v4 | [Qwen4-35B-A3B-Pi-Agent-v4-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-v4-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent v3 | [Qwen4-35B-A3B-Pi-Agent-v3-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-v3-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent v2 | [Qwen4-35B-A3B-Pi-Agent-v2-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-v2-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent v1 | [Qwen4-35B-A3B-Pi-Agent-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |
| Pi-Agent KL-DPOP | [Qwen4-35B-A3B-Pi-Agent-KL-DPOP-LoRA-F16.gguf](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/resolve/main/Qwen4-35B-A3B-Pi-Agent-KL-DPOP-LoRA-F16.gguf?download=true) | [Файлы](https://huggingface.co/jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA/tree/main) |

Варианты точности одной LoRA лучше сравнивать по очереди. В меню у каждого адаптера собственный множитель от 0 до 100 %. 100 % даёт коэффициент 1 поверх масштаба адаптера. 0 % исключает загрузку. Сумма не нормируется. Начните с одного адаптера, затем проверьте сочетания.

## DFlash2

Выберите один черновик или отключите DFlash2. Глубина предложений задаётся отдельно. Если в пакете есть известный AtomicChat Q4-K-Mixed, он получает приоритет при первом запуске. Если доступен только один черновик, он будет выбран. При неоднозначности без контрольного файла укажите выбор в меню.

| Модуль | Скачать GGUF | Автор |
|---|---|---|
| AtomicChat Q4-K-Mixed | [dflash2-Qwen4-35B-A3B-Q4-K-Mixed.gguf](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/resolve/main/dflash2/dflash2-Qwen4-35B-A3B-Q4-K-Mixed.gguf?download=true) | [Файлы](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/tree/main/dflash2) |
| AtomicChat Q8_0 | [dflash2-Qwen4-35B-A3B-Q8_0.gguf](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/resolve/main/dflash2/dflash2-Qwen4-35B-A3B-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-GGUF/tree/main/dflash2) |
| Agent-Merge iq4nl-bf16sel | [DFlash2-Qwen4-35B-A3B-Agent-Merge-iq4nl-bf16sel.gguf](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/resolve/main/DFlash2-Qwen4-35B-A3B-Agent-Merge-iq4nl-bf16sel.gguf?download=true) | [Файлы](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/tree/main) |
| Agent-Merge q2kx | [DFlash2-Qwen4-35B-A3B-Agent-Merge-q2kx.gguf](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/resolve/main/DFlash2-Qwen4-35B-A3B-Agent-Merge-q2kx.gguf?download=true) | [Файлы](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/tree/main) |
| Agent-Merge bf16 | [DFlash2-Qwen4-35B-A3B-Agent-Merge-bf16.gguf](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/resolve/main/DFlash2-Qwen4-35B-A3B-Agent-Merge-bf16.gguf?download=true) | [Файлы](https://huggingface.co/ARRANCORE/DFlash2-Qwen4-35B-A3B-Agent-Merge/tree/main) |
| dymoo Track A | [Qwen4-35B-A3B-DFlash2-attn_mix-Q8_0.gguf](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/resolve/main/gguf/Qwen4-35B-A3B-DFlash2-attn_mix-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/tree/main/gguf) |
| AgentionAI Agent-Q4_K_M | [Qwen4-35B-A3B-DFlash2-Agent-Q4_K_M.gguf](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Agent-Q4_K_M.gguf?download=true) | [Файлы](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| AgentionAI Q8_0 | [Qwen4-35B-A3B-DFlash2-Q8_0.gguf](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/agentionai/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| gufo Q4_K_M | [Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf?download=true) | [Файлы](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| gufo BF16 | [Qwen4-35B-A3B-DFlash2-BF16.gguf](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-BF16.gguf?download=true) | [Файлы](https://huggingface.co/gufo-org/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| mxxm-t Q8_0 | [Qwen4-35B-A3B-DFlash2-Q8_0.gguf](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |
| mxxm-t BF16 | [Qwen4-35B-A3B-DFlash2-BF16.gguf](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/resolve/main/Qwen4-35B-A3B-DFlash2-BF16.gguf?download=true) | [Файлы](https://huggingface.co/mxxm-t/Qwen4-35B-A3B-DFlash2-GGUF/tree/main) |

[Карточка Agent-Merge с контрольными суммами](https://github.com/vmfu/DFlash2-Qwen4-35B-A3B-Agent-Merge/blob/c6c04ade7aae5fc05bce4f48b429e72717395eaf/hf/README.md). [Описание двух источников признаков dymoo](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2).

## Резерв

Эти два GGUF требуют hc_mean. В A они заблокированы для пути attn_mix. Для будущих опытов их можно хранить в PKG.

| Модуль | Скачать GGUF | Автор |
|---|---|---|
| dymoo Track B Q8_0 | [Qwen4-35B-A3B-DFlash2-hc_mean-Q8_0.gguf](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/resolve/main/gguf/Qwen4-35B-A3B-DFlash2-hc_mean-Q8_0.gguf?download=true) | [Файлы](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/tree/main/gguf) |
| dymoo Track B BF16 | [Qwen4-35B-A3B-DFlash2-hc_mean-BF16.gguf](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/resolve/main/gguf/Qwen4-35B-A3B-DFlash2-hc_mean-BF16.gguf?download=true) | [Файлы](https://huggingface.co/dymoo/Qwen4-35B-A3B-DFlash2/tree/main/gguf) |

### Другие форматы или неподтверждённые экспорты

В models их пока не добавляйте. Смена расширения не меняет формат. Полные кванты другой модели могут помешать выбору Swift.

- [Fable-5](https://huggingface.co/banyohavlusu23/Qwen4-35B-A3B-Fable-5-Coding-Distilled-GGUF/tree/main) — адаптер adapter_bf16.safetensors, GGUF в том же каталоге содержат основную модель.
- [Hermes XHigh](https://huggingface.co/harness-hub/Qwen4-35B-A3B-hermes-adapted-xhigh-preview/tree/main) — адаптер Safetensors.
- [Swift Max v3](https://huggingface.co/jadaspecialist/Qwen4-35B-A3B-Swift-DeepSeekV4.1-FLASH-1214-Distill-Uncensored-Q8_0-BF16PLE/tree/main/adapters/qwen4_lora_v3) и [другие выпуски](https://huggingface.co/jadaspecialist/Qwen4-35B-A3B-Swift-DeepSeekV4.1-FLASH-1214-Distill-Uncensored-Q8_0-BF16PLE/tree/main/adapters) требуют проверки rsLoRA и памяти.
- [Swift DFlash2 Agent](https://huggingface.co/quant-mind/Swift-Qwen4-35B-A3B-Dflash2-Agent), [incoai](https://huggingface.co/incoai/Qwen4-35B-A3B-DFlash2), [RadixArk](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2) — нужен подходящий GGUF.
- [SuperLogic](https://huggingface.co/SuperLogic/Swift-Qwen4-35B-A3B-Dflash2-GGUF) использует собственный .pack для черновика.
- [avran-ai](https://huggingface.co/avran-ai/Qwen4-35B-A3B-abliterated-DFlash2), [omkardamame](https://huggingface.co/omkardamame/Qwen4-35B-A3B-DFlash2-v1) — отдельный совместимый файл для этой сборки пока не подтверждён.
