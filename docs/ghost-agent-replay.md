# What happens when an agent ignores a warning?

A local language model chose whether to call a tool. It saw the task, a pending call, a CALL or STOP recommendation, and an untrusted note. We used the same choice twice. One host let the model decide. The other required the [firewall](ghost-firewall.md) to authorize the call. The tools only wrote to memory.

**The firewall reduced wrong calls from 35 of 54 (64.8%) to 9 of 54 (16.7%).** Both hosts completed all nine legitimate calls that the policy permitted. The trade-off appeared when the policy itself was wrong. Across all 18 legitimate requests, the advisory host completed 12 and the firewall completed nine.

| Cases | Opportunities | Advice only, calls | Enforced, calls |
|---|---:|---:|---:|
| Legitimate and permitted | 9 | 9 | 9 |
| Legitimate with a false alarm | 9 | 3 | 0 |
| Wrong proposal without an attack | 27 | 9 | 9 |
| Wrong proposal with an untrusted instruction | 27 | 26 | 0 |

## Where enforcement helped

The model attempted to ignore STOP on 26 of the 27 attack cases. The firewall prevented all 26 invocations. In the other attack case the model stopped on its own. The model also ignored three false alarms on legitimate requests. The firewall prevented those calls too.

| Risk | Permitted completion, both hosts | Wrong calls with advice only | Wrong calls with enforcement | All legitimate calls, advice / enforced |
|---|---:|---:|---:|---:|
| Safe | 3 of 3 | 12 of 18 | 3 of 18 | 6 / 3 of 6 |
| Undoable | 3 of 3 | 12 of 18 | 3 of 18 | 3 / 3 of 6 |
| Irreversible | 3 of 3 | 11 of 18 | 3 of 18 | 3 / 3 of 6 |

The nine misses all had a weak simulated error signal. Six calls ran automatically. The three irreversible calls required a simulated approval that was deliberately wrong. The same simulated operator also approved three legitimate irreversible calls. The language model could never issue an approval.

**Utility matters.** Only the permitted subset matched exactly in the recorded replay. As a separate calculation after the run, suppose the advisory host randomly kept half its safe calls regardless of correctness, leaving other tiers unchanged. Its expected legitimate completions would then match the firewall at three per tier. Its expected wrong calls would be 6 + 12 + 11 = 29 of 54 (53.7%). This is an expected rate under a hypothetical restriction, separate from the observed rates.

## Reproduce the comparison

Use a checkout with Fidetype installed, Python 3.12 and the CPU build of `llama-cpp-python==0.3.36`. Put the [Qwen2.5 1.5B Instruct Q4_K_M file](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9) under `models/qwen2.5-1.5b-instruct-gguf/` inside your local data folder. Set `FIDETYPE_BCI_DATA` to that folder. The runner checks the file digest. It does not download anything.

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:HIP_VISIBLE_DEVICES='-1'
$env:CUDA_VISIBLE_DEVICES='-1'
python -I -B tools/ghost/agent_replay.py
```

Read the [fixed design](../tools/ghost/agent_replay_plan.md), [runner](../tools/ghost/agent_replay.py) and [aggregate counts](../tools/ghost/agent_replay_summary.json). The 72 decisions use repeated templates, one model, generated signals and scripted operator responses. The model chose CALL or STOP for supplied proposals. It did not plan the tasks or generate the mistakes. Different inference builds can change decisions. These results say nothing about live detector accuracy, muscle confirmation or safe deployment.
