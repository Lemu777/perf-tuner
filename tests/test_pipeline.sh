#!/usr/bin/env bash
# perf-tuner 全链自测: 正向(基线/对比/差分) + 负向(回归/崩溃/超时/畸形输入) + 裁判自验
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
S="$HERE/scripts"; E="$HERE/examples"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); echo "ok  - $1"; }
bad() { FAIL=$((FAIL+1)); echo "FAIL - $1"; }

# 1 语法
for f in "$S"/bench.py "$S"/verify.py "$E"/slow_demo.py "$E"/optimized_demo.py; do
  python3 -m py_compile "$f" && ok "py_compile $(basename "$f")" || bad "py_compile $(basename "$f")"
done

# 2 基线: 慢版 primes
python3 "$S/bench.py" --cmd "python3 $E/slow_demo.py primes 12000" --rounds 5 --warmup 1 --save "$TMP/base_primes.json" > "$TMP/b2.log" 2>&1
R=$?; [ $R -eq 0 ] && ok "bench 基线 exit 0" || bad "bench 基线 exit=$R"
grep -q '"median"' "$TMP/base_primes.json" && ok "基线 JSON 含 median" || bad "基线 JSON 缺 median"

# 3 对比: 快版应 IMPROVED; --json 含 verdict/speedup; --save 同用写新基线
python3 "$S/bench.py" --cmd "python3 $E/optimized_demo.py primes 12000" --rounds 5 --warmup 1 --compare "$TMP/base_primes.json" --json --save "$TMP/new_base.json" > "$TMP/b3.json" 2>&1
R=$?; [ $R -eq 0 ] && ok "bench 对比 exit 0" || bad "bench 对比 exit=$R"
grep -q '"verdict": "IMPROVED"' "$TMP/b3.json" && ok "primes 判定 IMPROVED(--json)" || bad "primes 未 IMPROVED: $(head -c 300 "$TMP/b3.json")"
python3 -c "import json;d=json.load(open('$TMP/b3.json'));exit(0 if d['speedup']>1.5 else 1)" && ok "primes speedup>1.5" || bad "primes speedup 未超 1.5"
[ -f "$TMP/new_base.json" ] && ok "compare+save 写出新基线" || bad "compare+save 未写文件"

# 4 verify: 功能无损 3/3
python3 "$S/verify.py" --orig "python3 $E/slow_demo.py" --new "python3 $E/optimized_demo.py" --cases "$E/cases.json" > "$TMP/v4.log" 2>&1
R=$?; [ $R -eq 0 ] && ok "verify 全同 exit 0" || bad "verify 全同 exit=$R"
grep -q '3/3 用例行为一致' "$TMP/v4.log" && ok "verify 3/3" || bad "verify 非 3/3: $(cat "$TMP/v4.log")"

# 5 负向: 篡改版(fib 结果+1) 必须被抓
sed 's/^        print(fib(n))$/        print(fib(n)+1)/' "$E/optimized_demo.py" > "$TMP/broken_demo.py"
python3 "$S/verify.py" --orig "python3 $E/slow_demo.py" --new "python3 $TMP/broken_demo.py" --cases "$E/cases.json" > "$TMP/v5.log" 2>&1
R=$?; [ $R -eq 1 ] && ok "verify 抓住篡改 exit 1" || bad "verify 未抓篡改 exit=$R"
grep -q 'FAIL fib_30' "$TMP/v5.log" && ok "篡改定位到 fib_30" || bad "未定位 fib_30"

# 6 负向: REGRESSED exit 1
python3 "$S/bench.py" --cmd "python3 $E/optimized_demo.py primes 12000" --rounds 5 --warmup 1 --save "$TMP/fast.json" > /dev/null 2>&1
python3 "$S/bench.py" --cmd "python3 $E/slow_demo.py primes 12000" --rounds 5 --warmup 1 --compare "$TMP/fast.json" > "$TMP/b6.log" 2>&1
R=$?; [ $R -eq 1 ] && ok "REGRESSED exit 1" || bad "REGRESSED 未报 exit 1 (got $R)"
grep -q 'REGRESSED' "$TMP/b6.log" && ok "判定 REGRESSED" || bad "未判 REGRESSED"

# 7 负向: compare 路径被测崩溃 → 禁止 IMPROVED, exit 1
python3 "$S/bench.py" --cmd "false" --rounds 3 --warmup 0 --compare "$TMP/base_primes.json" > "$TMP/b7.log" 2>&1
R=$?; [ $R -eq 1 ] && ok "compare+崩溃 exit 1" || bad "compare+崩溃 exit=$R"
grep -q 'IMPROVED' "$TMP/b7.log" && bad "崩溃竟判 IMPROVED" || ok "崩溃未判 IMPROVED"

# 8 负向: 超时 → 干净报错 exit 1, 无 traceback
python3 "$S/bench.py" --cmd "sleep 3" --timeout 1 --rounds 3 --warmup 0 > "$TMP/b8.log" 2>&1
R=$?; [ $R -eq 1 ] && ok "超时 exit 1" || bad "超时 exit=$R"
grep -q 'Traceback' "$TMP/b8.log" && bad "超时漏 traceback" || ok "超时无 traceback"

# 9 负向: 用法错 exit 2(空命令/rounds<3/缺基线/畸形基线/cases 缺失)
python3 "$S/bench.py" --cmd "" >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "空命令 exit 2" || bad "空命令 exit=$R"
python3 "$S/bench.py" --cmd "true" --rounds 2 >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "rounds<3 exit 2" || bad "rounds<3 exit=$R"
python3 "$S/bench.py" --cmd "true" --compare "$TMP/no_such.json" >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "缺基线文件 exit 2" || bad "缺基线 exit=$R"
printf '{"median":"abc","stdev":0}' > "$TMP/badstr.json"
python3 "$S/bench.py" --cmd "true" --compare "$TMP/badstr.json" >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "基线 median 非数 exit 2" || bad "median 非数 exit=$R"
printf '{"median":0,"stdev":0,"min":0,"p95":0,"rounds":3,"bad_exit":0}' > "$TMP/zeromed.json"
python3 "$S/bench.py" --cmd "true" --compare "$TMP/zeromed.json" >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "基线 median=0 exit 2" || bad "median=0 exit=$R"
python3 "$S/verify.py" --orig "true" --new "true" --cases "$TMP/no_such.json" >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "cases 文件缺失 exit 2" || bad "cases 缺失 exit=$R"

# 10 负向: verify 畸形 cases(argv 数字/元素非对象) exit 2
printf '[{"name":"x","argv":[1],"stdin":""}]' > "$TMP/c_num.json"
python3 "$S/verify.py" --orig "true" --new "true" --cases "$TMP/c_num.json" >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "argv 数字 exit 2" || bad "argv 数字 exit=$R"
printf '[["x"]]' > "$TMP/c_arr.json"
python3 "$S/verify.py" --orig "true" --new "true" --cases "$TMP/c_arr.json" >/dev/null 2>&1; R=$?
[ $R -eq 2 ] && ok "用例非对象 exit 2" || bad "用例非对象 exit=$R"

# 11 裁判自验: 非 UTF-8 不同字节必须 FAIL(不被 U+FFFD 折叠)
printf '[{"name":"bin","argv":[],"stdin":""}]' > "$TMP/c_bin.json"
python3 -c 'import sys; sys.stdout.buffer.write(b"\xff\n")' > "$TMP/o1.py.in"
printf 'import sys\nsys.stdout.buffer.write(b"\\xff\\n")\n' > "$TMP/o1.py"
printf 'import sys\nsys.stdout.buffer.write(b"\\xfe\\n")\n' > "$TMP/o2.py"
python3 "$S/verify.py" --orig "python3 $TMP/o1.py" --new "python3 $TMP/o2.py" --cases "$TMP/c_bin.json" >/dev/null 2>&1; R=$?
[ $R -eq 1 ] && ok "非 UTF-8 不同字节判 FAIL" || bad "非 UTF-8 折叠 exit=$R"

# 12 裁判自验: float-tol 下 ±inf 不参与容差
printf '[{"name":"f","argv":["b"],"stdin":""}]' > "$TMP/c_f.json"
printf 'import sys\nprint(float("inf") if sys.argv[1]=="b" else 1.0)\n' > "$TMP/i1.py"
printf 'import sys\nprint(float("-inf") if sys.argv[1]=="b" else 1.0)\n' > "$TMP/i2.py"
python3 "$S/verify.py" --orig "python3 $TMP/i1.py" --new "python3 $TMP/i2.py" --cases "$TMP/c_f.json" --float-tol 0.001 >/dev/null 2>&1; R=$?
[ $R -eq 1 ] && ok "inf vs -inf 判 FAIL" || bad "inf 判等 exit=$R"

# 13 裁判自验: 浮点容差路径(1.0001 vs 1.0002)
printf 'import sys\nprint(1.0001 if sys.argv[1]=="b" else 1.0)\n' > "$TMP/fa.py"
printf 'import sys\nprint(1.0002 if sys.argv[1]=="b" else 1.0)\n' > "$TMP/fb.py"
python3 "$S/verify.py" --orig "python3 $TMP/fa.py" --new "python3 $TMP/fb.py" --cases "$TMP/c_f.json" >/dev/null 2>&1; R=$?
[ $R -eq 1 ] && ok "浮点默认严格抓差异" || bad "默认容差未抓差异 exit=$R"
python3 "$S/verify.py" --orig "python3 $TMP/fa.py" --new "python3 $TMP/fb.py" --cases "$TMP/c_f.json" --float-tol 0.001 >/dev/null 2>&1; R=$?
[ $R -eq 0 ] && ok "float-tol 0.001 放行微差" || bad "float-tol 未放行 exit=$R"

# 14 负向: 被测崩溃 bench exit 1
python3 "$S/bench.py" --cmd "false" --rounds 3 --warmup 0 >/dev/null 2>&1; R=$?
[ $R -eq 1 ] && ok "被测崩溃 bench exit 1" || bad "被测崩溃 exit=$R"

echo "----------------------------------------"
echo "PASS=$PASS FAIL=$FAIL"
[ $FAIL -eq 0 ]
