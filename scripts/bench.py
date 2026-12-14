#!/usr/bin/env python3
"""bench.py — 进程级基准测试：预热 + 多轮计时，报中位数/p95/方差。

用法:
  bench.py --cmd "python3 slow.py n 20000" --rounds 7 --warmup 2 --save base.json
  bench.py --cmd "python3 fast.py n 20000" --compare base.json
  (--save 与 --compare 可同用: 先对比基线, 再把本次测量存为新基线)

退出码: 0 正常/对比无回归或提升; 1 对比检测到回归、被测非零退出或超时; 2 用法错误
(命令为空、无法 spawn、基线文件缺失/格式非法)。
判定: speedup = base_median/cur_median; 相对噪声带 = 2*max(sd_base/med_base, sd_cur/med_cur)。
  speedup > 1+带 → IMPROVED; < 1-带 → REGRESSED; 其余 → NO-CHANGE(不得声称提升)。
"""
import argparse
import json
import shlex
import statistics
import subprocess
import sys
import time

REQ_KEYS = ("median", "stdev", "min", "p95", "rounds", "bad_exit")


def die(msg, code):
    print(msg, file=sys.stderr)
    sys.exit(code)


def run_once(cmd, timeout):
    t0 = time.perf_counter()
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        die(f"timeout: 命令超过 {timeout}s 未完成 — 结果不可采信", 1)
    except OSError as e:
        die(f"cannot spawn: {e}", 2)
    return time.perf_counter() - t0, r.returncode


def measure(cmd, warmup, rounds, timeout):
    for _ in range(warmup):
        run_once(cmd, timeout)
    times, bad_rc = [], 0
    for _ in range(rounds):
        dt, rc = run_once(cmd, timeout)
        if rc != 0:
            bad_rc += 1
        times.append(dt)
    times.sort()
    med = statistics.median(times)
    p95_idx = max(0, min(rounds - 1, -(-int(rounds * 95) // 100) - 1))
    return {
        "cmd": " ".join(cmd),
        "rounds": rounds,
        "warmup": warmup,
        "median": med,
        "min": times[0],
        "p95": times[p95_idx],
        "stdev": statistics.stdev(times) if rounds > 1 else 0.0,
        "times": [round(t, 6) for t in times],
        "bad_exit": bad_rc,
    }


def fmt(res):
    return (f"median={res['median']:.4f}s min={res['min']:.4f}s "
            f"p95={res['p95']:.4f}s sd={res['stdev']:.4f} "
            f"rounds={res['rounds']} bad_exit={res['bad_exit']}")


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_baseline(path):
    try:
        with open(path, encoding="utf-8") as f:
            base = json.load(f)
        for k in REQ_KEYS:
            v = base[k]
            if k in ("rounds", "bad_exit"):
                int(v)
            else:
                v = float(v)
                if v != v or v in (float("inf"), float("-inf")):
                    raise ValueError(f"{k} not finite")
        if float(base["median"]) <= 0:
            raise ValueError("median must be > 0")
    except (OSError, json.JSONDecodeError, KeyError, TypeError,
            ValueError) as e:
        die(f"baseline invalid: {e}", 2)
    return base


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cmd", required=True, help="被测命令(字符串)")
    ap.add_argument("--rounds", type=int, default=7)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--timeout", type=float, default=600.0)
    ap.add_argument("--save", help="本次测量存为 JSON(可与 --compare 同用)")
    ap.add_argument("--compare", help="与此 JSON 基线对比")
    ap.add_argument("--json", action="store_true", help="机器可读输出")
    args = ap.parse_args()
    if args.rounds < 3:
        die("rounds 至少 3(否则无法估噪声)", 2)
    if args.warmup < 0 or args.timeout <= 0:
        die("warmup>=0 且 timeout>0", 2)
    cmd = shlex.split(args.cmd)
    if not cmd:
        die("空命令", 2)

    cur = measure(cmd, args.warmup, args.rounds, args.timeout)
    if cur["bad_exit"] > 0:
        die(f"被测程序 {cur['bad_exit']}/{args.rounds} 轮非零退出 — "
            "崩溃的快毫无意义, 先修正确性", 1)

    if args.compare:
        base = load_baseline(args.compare)
        speedup = base["median"] / cur["median"]
        noise = 2 * max(base["stdev"] / base["median"],
                        cur["stdev"] / cur["median"])
        if speedup > 1.0 + noise:
            verdict, code = "IMPROVED", 0
        elif speedup < 1.0 - noise:
            verdict, code = "REGRESSED", 1
        else:
            verdict, code = "NO-CHANGE", 0
        out = {
            "cmd": cur["cmd"], "base_cmd": base.get("cmd", "?"),
            "base_median": base["median"], "cur_median": cur["median"],
            "speedup": round(speedup, 3), "noise_band": round(noise, 3),
            "verdict": verdict, "cur": cur,
        }
        if args.json:
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            print(f"base : {fmt(base)}")
            print(f"cur  : {fmt(cur)}")
            print(f"speedup={speedup:.3f}x  noise_band=±{noise*100:.1f}%  "
                  f"verdict={verdict}")
        if args.save:
            save_json(args.save, cur)
        return code

    if args.json:
        print(json.dumps(cur, ensure_ascii=False, indent=2))
    else:
        print(fmt(cur))
    if args.save:
        save_json(args.save, cur)
    return 0


if __name__ == "__main__":
    sys.exit(main())
