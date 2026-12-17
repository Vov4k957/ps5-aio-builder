# PS5LM V22

The normal build uses 0109 and fast FTP. Keep Q8_0 routing, the original Min P, a random seed, XHigh and the ABBA hint comparison for the first run. The old controller profile migrates without changing the model or the KV settings. Changing the precision or model invalidates old cache identities. The streaming digest reads the installed GGUF files once on load. Check identity22 complete and ms before comparing startup times.

## Calibration

The menu entry «Профиль весов» controls sampling. The default stats writes quant-v22.tsv in /data/PS5LM. Off disables this collection. The optional Shadow Router probe also enables statistics. Sample additionally writes importance-v22.bin, forces ordinary recording and synchronizes a sparse sample of isolated matrix dispatches. Timing includes CPU submission and synchronization. This path perturbs performance. Compare throughput with stats under an otherwise identical workload. The file limits are 64 and 128 MiB per run plus one previous file each. Collect both from the same run after release. Treat the derived activation statistics as private.

No transcript or raw activation series is exported. A one-row sum of squares still reveals activation magnitudes. Use a representative non-sensitive calibration corpus. Verify quant22 and importance22 in app.log, including dropped, unmapped, ok and the run ID. A missing row is unobserved, never zero importance.

From a directory containing offline copies, use python3 analyze.py stats INPUT_DIR NEW_DIR. The analyzer checks the run ID, counts and record lengths. It merges sums of squares by matrix, original routed expert, phase and role. It emits summary.json and, for sampled runs, moments.jsonl. These are calibration measurements on the current weights. Repeat the calibration on source weights before making a final mixed-precision model. The JSON is not a llama-quantize imatrix.

| Record | Fields after tag |
| --- | --- |
| W | GGUF file index, offset, tensor, stored type, four extents, bytes |
| D | Loaded tensor, effective type, four extents, bytes, synthetic |
| S | Synthetic destination, source, source and destination types, scale |
| G | Layer, group, projection, expert tensor, type, bytes per expert, slots |
| P, M | Fingerprint and compute profile, then selected settings |
| R | Task, role, context, cached, evaluated, generated, reasoning, repeated and total eight-token blocks, slot µs, proposed and accepted drafts, seed, Min P, sampled largest free block |
| T | Task, fingerprint, role, sampling enabled, timestamp |
| L | Task, phase, layer, group, calls, routes, hits, misses, evictions, logical read bytes, read µs, CPU fills, planning µs, shadow predicted, matched, actual and scan µs |
| E | Task, phase, layer, first expert index, 32 route counts |
| K | Task, phase, weight, format, backend, last observed shader, input dimensions 1 and 2, isolated µs, preparation µs |

Phases 1–4 correspond to prefill, decode, verification and draft. Phase 0 is unassigned. Roles 1–5 correspond to chat, recall, extract, generation and side requests. Check python3 analyze.py roles app.log for totals and missing records. Draft bins use a repeated prefix as a proxy. The classifier does not judge correctness.

Sampling selects F32 inputs of named weight matrices up to 16384 channels. Expert statistics require an unambiguous original route and valid active slot. The zero-miss prefix is excluded. Read bytes are logical expert requests, not physical NAND traffic. GPU timestamps and energy counters are not available here.

## Paired checks on the console

Use the same model, seed, prompt, context, DFlash depth and menu values. Change one option per run. Compare Q8_0 with F16 routing, default Min P with 0, and verification hints on with off. Check memory peaks and errors alongside speed and completed work. Keep identical prompts for replay comparisons, including after SSD restore. Check kpool22 in check mode before trying on. Shadow probe scores predictions without prefetching speculative experts. Adaptive reasoning is opt-in. The existing reasoning control remains available.

python3 analyze.py kv 3000 creates a deterministic retrieval fixture on stdout only. Send only the text field when explicitly testing, keep expected offline. Measure rendered length, leave response space and compare exact retrieval at five depths under the two KV profiles. No benchmark or model request runs in CI.
