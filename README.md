# RX 6700 XT prints garbage in local LLMs: diagnosis and fix

My Radeon RX 6700 XT (gfx1031) ran local models at normal speed but answered with garbage: `]); ]); ]);`, `total total total`, `,,,,,,`. The same model files gave correct answers on the CPU.

**The cause on my card was the GPU core clock.** The core made rare errors at its stock clock. Lowering the maximum frequency to 1900 MHz fixed it. It was not ROCm, not Vulkan, not the driver version and not the model.

> [!NOTE]
> This is one card, investigated in detail. Garbage output can have other causes, so run the checks below before you assume yours is the same.

## Quick fix

In **AMD Software: Adrenalin Edition** on Windows:

1. Open **Performance → Tuning**.
2. Under **Manual Tuning**, choose **Custom**.
3. Turn on **GPU Tuning**, then **Advanced Control**.
4. Set **Max Frequency** to **1500 MHz**. Leave voltage, VRAM, fan and power alone.
5. Click **Apply Changes**.
6. Ask the model something you can check, such as `What is 17*3?`

If the answers are now correct, raise the clock in steps and test again each time (see [Find your highest stable clock](#find-your-highest-stable-clock)).

The setting can be lost after a driver update or a crash. If the garbage comes back, check it first.

## Do you have the same problem?

| Sign | My card |
|---|---|
| Output is one token repeated, or random words | Yes |
| Tokens per second look normal | Yes |
| The same model file is correct on the CPU | Yes |
| Different models and programs fail too | Yes: Qwen, Gemma; koboldcpp, LM Studio |
| It fails under both Windows and Linux | Yes |
| **It becomes correct at a low core clock** | **Yes. This is the deciding test** |

**Speed proves nothing.** Benchmarks reported healthy numbers while every answer was garbage. Read the output.

## How the cause was found

The deciding test ran on a live Ubuntu USB stick with the open source RADV driver. It slowed down one part of the card at a time:

| Core clock | Memory clock | Correct answers |
|---|---|---|
| Normal | Normal | 0 / 3 |
| **Lowest** | Normal | **3 / 3** |
| Normal | Lowest | 0 / 3 |

A different operating system and driver ruled out Windows. Only the core clock changed the result.

A memory test on Windows agreed, with almost the same number of rounds each time:

| Max frequency | Rounds | Wrong words |
|---|---|---|
| Stock | 359 | 10 |
| 1900 MHz | 360 | **0** |

In most of the logged errors, the card returned the value from the *previous* round, as if a write had been lost. A handful of bad words among billions is enough to ruin a language model's output.

Full results are in [docs/evidence.md](docs/evidence.md).

## Test your own card

You need Python 3.8 or newer. No packages are required.

### 1. Check the answers

Start your model server, then run:

```
python tools/ask_test.py --url http://localhost:1234/v1
```

This works with any OpenAI-compatible server, including koboldcpp, LM Studio and llama-server. It sends small and large prompts and checks what comes back. Add `--small-only` for a quick run, or if your context is smaller than 16k tokens.

### 2. Check the card's memory

Close games and AI programs, then run:

```
python tools/vram_test.py
```

It takes about five minutes and uses the OpenCL that comes with the graphics driver.

### 3. Find the part that fails (Linux)

A live USB stick is enough. Start your model server and run `ask_test.py` after each of these:

```
sudo bash tools/linux_clocks.sh normal
sudo bash tools/linux_clocks.sh core-slow
sudo bash tools/linux_clocks.sh memory-slow
```

| Correct only with | Likely cause |
|---|---|
| `core-slow` | The core clock, as on my card |
| `memory-slow` | The card's memory |
| Neither | Something else: driver, software or a harder fault |

The clock settings are temporary and disappear after a reboot.

## Find your highest stable clock

1. Start at 1500 MHz and run both tests.
2. Raise the maximum by 100 to 200 MHz and run both again.
3. At the first failure, go back to the last clock that passed, then 100 MHz lower for safety.

A higher clock may not be worth it. On my PC, reading a 14,136-token prompt took:

| Max frequency | Time | Answers |
|---|---|---|
| 1500 MHz | 485 s | Correct |
| **1900 MHz** | 433 s | Correct |
| 2048 MHz | 438 s | Correct |

I kept 1900 MHz because it also passed the memory test, which I did not run at 2048.

## Bonus: read long prompts twice as fast

These settings are for Qwen3-Coder-30B (Q4_K_M) in koboldcpp 1.127.1, with 40 MoE layers on the CPU. The only change was `--batchsize`:

| Batch size | Reading | Writing | 5,815-token prompt plus answer |
|---|---|---|---|
| 512 (default) | 47 tok/s | 16.0 tok/s | 136 s |
| 1024 | 69 tok/s | 14.7 tok/s | 98 s |
| **2048** | **93 tok/s** | 12.9 tok/s | **78 s** |

```
koboldcpp.exe --model MODEL.gguf --usevulkan --gpulayers 99 --moecpu 40 --contextsize 16384 --flashattention --batchsize 2048 --port 1234
```

Writing gets slightly slower, so very long answers gain less.

## What did not help

- Changing the AMD driver, including removing mixed driver versions (26.11.2 and a newer one)
- ROCm builds, replacement gfx1031 libraries and `HSA_OVERRIDE_GFX_VERSION=10.3.0`
- An older koboldcpp build, and LM Studio instead of koboldcpp
- Turning off flash attention, integer dot product, fp16, async, fusion or host-visible VRAM
- Clearing the Vulkan shader cache
- Other models and quantizations

## Limits of this fix

- **It is a workaround.** A healthy card should run at its stock clock. I have not found out whether the chip, the card's power circuit or the power supply is at fault.
- **Check the power first.** Reseat the card and use a separate power cable for each connector. If the card is still under warranty, the test reports are useful evidence.
- **Passing a test is not a guarantee.** Rare errors can need a longer run, for example `--minutes 20`.

## Test system

| | |
|---|---|
| Card | Radeon RX 6700 XT 12 GB (Navi 22, gfx1031), made by MSI |
| Windows | Windows 11, AMD Adrenalin 26.11.2 |
| Linux | Ubuntu live USB, kernel 7.0, RADV |
| Software | koboldcpp 1.127.1, LM Studio, llama.cpp (Vulkan) |

## Contributing

Did this work on your card, or not? Please open an issue with your card model, the highest clock that passed, and the output of both tests.

## License

[MIT](LICENSE). Use the tools and settings at your own risk.
