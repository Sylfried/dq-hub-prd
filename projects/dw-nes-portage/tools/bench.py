"""Run the game without a window and measure the speed of the emulation.

    python tools/bench.py <rom> [--frames N] [--no-idle-skip] [--no-jit] [--png FRAME:FILE ...] [--press FRAME:BUTTON ...]

Prints, for the whole run: emulated frames per second (60 = real time), CPU instructions per frame, the share of cycles the game spent
waiting for the next frame (skipped with the idle skip), the time to draw a picture, and the PPU writes made during the visible part of a
frame. A picture is written (PNG) for every --png FRAME:FILE; --press FRAME:BUTTON holds a button (a, b, select, start, up, down, left,
right) for 5 frames from FRAME. --no-jit: the instructions one by one (no compiled block, dw_pc/core/jit.py).
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dw_pc import rom as rom_file  # noqa: E402
from dw_pc.core import nes as console  # noqa: E402
from dw_pc.game import install_idle_skip  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rom")
    parser.add_argument("--frames", type=int, default=1200)
    parser.add_argument("--no-idle-skip", action="store_true")
    parser.add_argument("--no-jit", action="store_true")
    parser.add_argument("--png", action="append", default=[])
    parser.add_argument("--press", action="append", default=[])
    args = parser.parse_args()

    game = rom_file.load(args.rom)
    print(f"ROM: {game.version}, mapper {game.mapper}, PRG {len(game.prg) // 1024} KB, CHR {len(game.chr) // 1024} KB, battery {game.battery}")
    machine = console.NES(game)
    compiler = machine.cpu.jit
    if args.no_jit:
        machine.cpu.jit = None
    stats = {"skipped": 0, "instructions": 0}
    if not args.no_idle_skip:
        install_idle_skip(machine, stats)

    pictures = {int(f): out for f, out in (p.split(":", 1) for p in args.png)}
    presses = {}
    for p in args.press:
        frame, button = p.split(":")
        for f in range(int(frame), int(frame) + 5):
            presses[f] = presses.get(f, 0) | getattr(console, button.upper())
    render_time = [0.0, 0]

    def on_vblank():
        if machine.frame in pictures:
            from PIL import Image
            start = time.perf_counter()
            picture = machine.ppu.render()
            render_time[0] += time.perf_counter() - start
            render_time[1] += 1
            Image.fromarray(picture).resize((512, 480), Image.NEAREST).save(pictures[machine.frame])
    machine.on_vblank = on_vblank

    # Count instructions by wrapping the opcode table (only in a second, slower pass would it change the timing: done once here).
    counter = [0]
    ops = machine.cpu.ops
    def counted(handler):
        def run():
            counter[0] += 1
            return handler()
        return run
    counting_ops = [counted(h) for h in ops]

    start_cycles = machine.cpu.cycles
    start = time.perf_counter()
    for frame in range(args.frames):
        machine.buttons = presses.get(frame, 0)
        machine.run_frame()
    elapsed = time.perf_counter() - start - render_time[0]
    cycles = machine.cpu.cycles - start_cycles

    # Second short pass with the counting table (each instruction one by one), to know the instructions per frame without slowing the
    # timed run.
    machine.cpu.ops[:] = counting_ops
    machine.cpu.jit = None
    sample = min(300, args.frames)
    for frame in range(sample):
        machine.run_frame()
    machine.cpu.ops[:] = ops
    machine.cpu.jit = None if args.no_jit else compiler

    fps = args.frames / elapsed
    print(f"{args.frames} frames in {elapsed:.2f} s: {fps:.0f} frames/s ({fps / 60:.1f}x real time)")
    print(f"cycles waiting for the next frame: {100 * stats['skipped'] / cycles:.0f}%" if not args.no_idle_skip else "idle skip off")
    print(f"instructions executed per frame (last {sample} frames): {counter[0] / sample:.0f}")
    if render_time[1]:
        print(f"picture: {1000 * render_time[0] / render_time[1]:.1f} ms each")
    print(f"PPU writes during the visible part of a frame: {machine.ppu.mid_frame_writes}")


if __name__ == "__main__":
    main()
