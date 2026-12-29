# Evidence

All results are from one PC on 28 and 29 December 2026.

## Linux, one part slowed down at a time

Model: gemma-3-4b-it Q4_K_M, all layers on the card, llama.cpp with Vulkan (RADV NAVI22). Three questions per run, and the processor answered all three correctly as a control.

| Setting | Correct |
|---|---|
| Everything at the lowest clocks (4 runs) | 3/3 each time |
| Normal | 0/3 |
| Core slow, memory normal | 3/3 |
| Core normal, memory slow | 0/3 |

## Windows, stock clocks

| Test | Card | Processor |
|---|---|---|
| koboldcpp, Qwen3-Coder-30B | 0/3 | 3/3 |
| koboldcpp, Qwen2.5-Coder-7B | 0/3 | 3/3 |
| koboldcpp, Gemma 3 4B | 0/3 | 3/3 |
| LM Studio, Gemma 3 4B, two Vulkan runtimes | 0/3 | 3/3 |

Typical output:

```
]); ]); ]); ]); ]); ]); ]);
total total total total total total
```

With some driver features turned off, the output became random words in many languages instead. On some runs the engine did not answer at all (`Model Warmup Failed! (code:-3)`).

## Windows, lower core clock

Qwen3-Coder-30B Q4_K_M, koboldcpp, batch size 512:

| Max frequency | 22 tokens | 5,802 tokens | 14,136 tokens |
|---|---|---|---|
| 1500 MHz | Correct, 1 s | Correct, 137 s | Correct, 485 s |
| 1900 MHz | Correct, 1 s | Correct, 127 s | Correct, 433 s |
| 2048 MHz | Correct, 1 s | Correct, 129 s | Correct, 438 s |

## Memory test

10 GB tested for about five minutes. The number of rounds varied a lot between runs, and the reason is not known. Compare the last two rows, which did almost the same amount of work.

| Date and time | Max frequency | Rounds | Wrong words |
|---|---|---|---|
| 28 Dec 00:12 | Stock | 2275 | 549 |
| 28 Dec 20:45 | Stock | 16 | 12 |
| 29 Dec 14:46 | Stock | 2809 | 652 |
| 29 Dec 18:15 | Stock | 359 | 10 |
| **29 Dec 21:47** | **1900 MHz** | **360** | **0** |

Copying to and from the card, and the arithmetic check, showed no errors in any completed run.

### What the errors look like

The test writes one pattern per round. Rounds use these patterns in turn: random, random inverted, `55555555`, `aaaaaaaa`, one single bit.

```
wrote aaaaaaaa read 55555555      <- 55555555 was the pattern of the round before
wrote 40000000 read aaaaaaaa      <- aaaaaaaa was the pattern of the round before
wrote 52d6781a read 00100000      <- a single bit was the pattern of the round before
```

Most logged errors return old data instead of flipping bits. That looks like a lost write, not a worn-out memory cell. It also fits the Linux result, where slowing the memory did not help.

## Speed settings

Qwen3-Coder-30B Q4_K_M, `--gpulayers 99 --contextsize 16384 --flashattention`, 5,815-token prompt and an answer of about 150 words. All answers were correct.

| `--moecpu` | `--batchsize` | Reading | Writing | Total |
|---|---|---|---|---|
| 40 | 512 | 47.1 tok/s | 16.0 tok/s | 136 s |
| 40 | 1024 | 69.2 tok/s | 14.7 tok/s | 98 s |
| **40** | **2048** | **93.0 tok/s** | 12.9 tok/s | **78 s** |
| 36 | 1024 | 73.7 tok/s | 14.7 tok/s | 93 s |

With `--moecpu 30 --batchsize 2048`, reading rose to 110 tok/s, but writing fell to about 2.5 tok/s in a short test. The card's memory was probably full.
