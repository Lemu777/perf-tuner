# perf-tuner

测量驱动的性能调优 skill：**profile 没指着的热点不碰；落在噪声带的提升不算提升；差分不过的优化不成立。**

## 五步管线

1. **基线** — `bench.py` 预热 + 多轮计时，报中位数/p95/方差
2. **定位** — cProfile tottime 找真实热点，不猜测
3. **单点优化** — 一次一处，改前写假设
4. **功能无损** — `verify.py` 同用例集逐字节比 stdout/exit code
5. **棘轮迭代** — 对比基线报 speedup + 噪声带判定，连续 2 轮 <5% 提升即停

## 快速上手

```bash
python3 scripts/bench.py --cmd "python3 slow.py primes 12000" --rounds 7 --warmup 2 --save base.json
python3 -m cProfile -s tottime slow.py primes 12000        # 看热点
python3 scripts/verify.py --orig "python3 slow.py" --new "python3 fast.py" --cases cases.json
python3 scripts/bench.py --cmd "python3 fast.py primes 12000" --rounds 7 --warmup 2 --compare base.json
# verdict=IMPROVED (speedup=3.2x, 噪声带 ±6%)
```

## 设计要点

- **噪声带判定**：`speedup > 1 + 2·max(sdᵦ/medᵦ, sd_c/med_c)` 才算 IMPROVED；带内一律 NO-CHANGE，杜绝把抖动当提升。
- **崩溃即无效**：被测程序任一轮非零退出或超时，结果直接作废（exit 1），绝不判 IMPROVED。
- **差分即门禁**：优化前后输出不一致 = 优化不成立，无论多快；浮点重排须显式 `--float-tol ≤0.01`（±inf/nan 不参与容差）。
- **字节级严格**：stdout 按原始字节比较，非法 UTF-8 不折叠；退出码 0/1/2 三态契约可进 CI。
- **零依赖**：纯 Python 标准库。

## 目录

```
scripts/bench.py     基线/对比基准（中位数、噪声带、speedup）
scripts/verify.py    功能无损差分（严格逐字节，可选浮点容差）
references/method.md 测量方法论、cProfile 解读、优化收益排序、何时不该优化
templates/ledger.md  性能台账模板（假设→结果→判定→验证→收敛）
examples/            完整演示：3 类埋雷 → 逐点优化 → 全链对比
tests/test_pipeline.sh  21 项自测（正向 + 负向 + 裁判自验）
```

## License

MIT
