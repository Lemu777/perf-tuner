#!/usr/bin/env python3
"""verify.py — 功能无损差分: 优化前后同输入, 逐用例比 stdout 字节/exit code。

用法:
  verify.py --orig "python3 slow.py" --new "python3 fast.py" --cases cases.json

cases.json: [{"name":"...", "argv":["strings","20000"], "stdin":""}, ...]
  完整命令 = <orig/new> + argv, stdin 原样喂入。

退出码: 0 全部一致; 1 存在行为差异(含超时); 2 用法错误(命令无法 spawn、
cases 缺失/格式非法/argv 或 stdin 类型错)。
默认按原始字节严格比较(非法 UTF-8 不折叠); --float-tol T 时, 字节不等再按
空白切 token, 数字 token 用相对容差 T 重比(须显式声明, ≤0.01; ±inf/nan 不参与容差)。
"""
import argparse
import json
import math
import shlex
import subprocess
import sys


def die(msg, code):
    print(msg, file=sys.stderr)
    sys.exit(code)


def num_like(tok):
    try:
        float(tok)
        return True
    except ValueError:
        return False


def close_tokens(a, b, tol):
    ta, tb = a.split(), b.split()
    if len(ta) != len(tb):
        return False
    for x, y in zip(ta, tb):
        if x == y:
            continue
        if num_like(x) and num_like(y):
            fx, fy = float(x), float(y)
            if (math.isfinite(fx) and math.isfinite(fy)
                    and abs(fx - fy) <= tol * max(abs(fx), abs(fy), 1e-300)):
                continue
        return False
    return True


def run(side_cmd, argv, stdin, timeout):
    cmd = side_cmd + list(argv)
    try:
        r = subprocess.run(cmd, input=stdin.encode("utf-8", "surrogatepass"),
                           capture_output=True, timeout=timeout)
    except OSError as e:
        die(f"cannot spawn ({' '.join(cmd)[:80]}): {e}", 2)
    return r.stdout, r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True, help="基线命令(字符串)")
    ap.add_argument("--new", required=True, help="优化后命令(字符串)")
    ap.add_argument("--cases", required=True, help="用例 JSON 路径")
    ap.add_argument("--float-tol", type=float, default=0.0)
    ap.add_argument("--timeout", type=float, default=600.0)
    args = ap.parse_args()
    if args.float_tol < 0 or args.float_tol > 0.01:
        die("float-tol 须在 [0, 0.01] 内(功能无损不是近似)", 2)
    try:
        with open(args.cases, encoding="utf-8") as f:
            cases = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        die(f"cannot load cases: {e}", 2)
    if not isinstance(cases, list) or not cases:
        die("cases 必须是非空数组", 2)
    for c in cases:
        if not isinstance(c, dict):
            die("每个用例必须是对象 {name,argv,stdin}", 2)
        argv = c.get("argv", [])
        if not isinstance(argv, list) or not all(isinstance(a, str)
                                                 for a in argv):
            die(f"argv 必须全为字符串: {c.get('name', '?')}", 2)
        if not isinstance(c.get("stdin", ""), str):
            die(f"stdin 必须为字符串: {c.get('name', '?')}", 2)
    names = [c.get("name", "") for c in cases]
    if len(set(names)) != len(names):
        die("用例 name 重复", 2)

    orig_cmd, new_cmd = shlex.split(args.orig), shlex.split(args.new)
    diffs = 0
    for c in cases:
        argv, stdin = c.get("argv", []), c.get("stdin", "")
        name = c.get("name", "?")
        try:
            o_raw, o_rc = run(orig_cmd, argv, stdin, args.timeout)
            n_raw, n_rc = run(new_cmd, argv, stdin, args.timeout)
        except subprocess.TimeoutExpired:
            print(f"FAIL {name}: timeout", file=sys.stderr)
            diffs += 1
            continue
        same = o_raw == n_raw and o_rc == n_rc
        if not same and args.float_tol > 0 and o_rc == n_rc:
            same = close_tokens(o_raw.decode("utf-8", "replace"),
                                n_raw.decode("utf-8", "replace"),
                                args.float_tol)
        if same:
            print(f"PASS {name}")
        else:
            diffs += 1
            if o_rc != n_rc:
                print(f"FAIL {name}: rc {o_rc}->{n_rc}", file=sys.stderr)
            if o_raw != n_raw:
                print(f"FAIL {name}: stdout differs", file=sys.stderr)
                print(f"  orig={o_raw[:200]!r}", file=sys.stderr)
                print(f"  new ={n_raw[:200]!r}", file=sys.stderr)
    if diffs:
        print(f"\n{diffs}/{len(cases)} 用例行为不一致 — 优化不成立",
              file=sys.stderr)
        return 1
    print(f"\n{len(cases)}/{len(cases)} 用例行为一致 — 功能无损")
    return 0


if __name__ == "__main__":
    sys.exit(main())
