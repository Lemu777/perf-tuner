---
name: perf-tuner
description: 测量驱动的性能调优五步管线：bench.py 建立多轮中位数基线（预热+噪声带判定）→ cProfile 定位真实热点 → 单点优化（先写假设）→ verify.py 功能无损差分（逐字节比 stdout/exit code）→ 棘轮台账迭代至收敛（连续 2 轮提升 <5% 即停）。当用户要求优化程序性能、加速慢代码、分析瓶颈、benchmark 对比、验证优化不改变行为时使用。不用于未测量先猜测的盲改，不为 <5% 收益牺牲可读性。
display_name: Perf Tuner
visibility: public
author: Lemu777
homepage: https://github.com/Lemu777/perf-tuner
repository: https://github.com/Lemu777/perf-tuner
version: 1.0.0
---

# Perf Tuner — 测量驱动的性能调优管线

核心纪律：**profile 没指着的热点不碰；落在噪声带的提升不算提升；差分不过的优化不成立。**

## 管线五步（每步产物都要落台账）

1. **基线**：`scripts/bench.py --cmd "<原版命令>" --rounds 7 --warmup 2 --save baseline.json`
   - 固定输入、同机同负载；bad_exit≠0 先修正确性再谈性能。
   - 顺手跑 `python3 -m cProfile -s tottime <原版>` 记热点 top3。

2. **定位**：读 cProfile tottime（自身耗时）找叶子热点；库函数则沿 cumtime 回溯调用方。
   - 常见真瓶颈：O(n²) 算法、list 线性查找、重复计算、逐行 I/O。
   - 反例警示：字符串 `+=`、print 等在近版 CPython 常已被优化——猜的未必是瓶颈。

3. **单点优化**：一次只改一处。改前在台账写假设（机制+预期收益），改完立测。
   - 收益从大到小：算法复杂度 → 数据结构 → 消除重复计算 → 批量 I/O → 移出循环不变量 → 微优化。

4. **功能无损**：`scripts/verify.py --orig "<原版>" --new "<新版>" --cases cases.json`
   - 同用例集逐字节比 stdout+exit code；浮点容差须显式 `--float-tol`（≤0.01）并在台账注明理由。
   - 失败即回滚，无论多快。

5. **棘轮迭代**：`scripts/bench.py --cmd "<新版>" --compare baseline.json`
   - IMPROVED（超出噪声带）→ 更新基线，回到第 3 步。
   - NO-CHANGE → 回滚或换方向，不计数。
   - REGRESSED → 回滚，台账记因。
   - 收敛：连续 2 轮 IMPROVED 且 <5% → 停止。

## 工具速查

| 命令 | 用途 | 退出码 |
|---|---|---|
| `bench.py --cmd C --save f.json` | 建基线（中位数/p95/方差） | 0 正常; 1 被测崩溃/超时; 2 用法错 |
| `bench.py --cmd C --compare f.json` | 对比基线，报 speedup+噪声带判定 | 0 无回归; 1 REGRESSED/被测崩溃或超时; 2 用法错(含基线非法) |
| `bench.py` 同用 `--compare`+`--save` | 对比后把本次测量存为新基线（棘轮更新一步到位） | 同 compare |
| `verify.py --orig A --new B --cases c.json` | 功能无损差分（字节级严格） | 0 全同; 1 有差异(含超时); 2 用法错(含 spawn 失败/用例非法) |
| `--json`（bench） | 机器可读输出（含完整轮次数据） | — |

噪声带判定：`speedup > 1 + 2·max(sdᵦ/medᵦ, sd_c/med_c)` → IMPROVED；`< 1 − 带` → REGRESSED；其余 NO-CHANGE。

## 深入阅读

- [references/method.md](references/method.md)：测量方法论（为何中位数/预热/固定输入）、cProfile 解读、优化手法收益排序、何时不该优化。
- [templates/ledger.md](templates/ledger.md)：性能台账模板（假设→结果→判定→验证→profile 变化）。
- [examples/](examples/)：完整走通的演示——slow_demo.py（3 类埋雷）→ 逐点优化 → optimized_demo.py，含 cases.json 与全链自测。

## 完整示例（examples/，可复现）

```bash
cd examples
python3 ../scripts/bench.py --cmd "python3 slow_demo.py primes 12000" --rounds 5 --save /tmp/base1.json
python3 ../scripts/verify.py --orig "python3 slow_demo.py" --new "python3 optimized_demo.py" --cases cases.json
python3 ../scripts/bench.py --cmd "python3 optimized_demo.py primes 12000" --rounds 5 --compare /tmp/base1.json
# 预期: verify 3/3 一致; compare IMPROVED (≈3x)
```
