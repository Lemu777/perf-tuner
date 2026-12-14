# 性能台账 — <项目/函数名>

基线命令: `<cmd>`（rounds=N, warmup=N, 固定输入=<描述>）
机器环境: <CPU/负载说明，基线与对比须同环境>

## Round 0 — 基线

| 项 | 值 |
|---|---|
| median | <s> |
| p95 / stdev | <s> / <s> |
| profile 热点 top3 (tottime) | <函数:秒> |
| 行为验证 | 基线即真值，无需 |

## Round N — <改动一句话>

- 假设: <改什么机制，预期收益量级>
- 结果: median <s>，speedup <x>x（噪声带 ±<y>%）
- 判定: IMPROVED / NO-CHANGE(回滚) / REGRESSED(回滚)
- 验证: verify.py <K>/<K> 用例一致（浮点容差 <若有，注明原因>）
- profile 变化: <热点函数 tottime 前→后>

## 收敛判定

连续 2 轮 IMPROVED 且 <5% → 停止。最终版本 = 台账中 median 最小且 verify 全过的一轮。
