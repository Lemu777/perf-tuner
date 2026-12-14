#!/usr/bin/env python3
"""慢版演示程序: 三个函数各埋一类典型性能缺陷。

用法: python3 slow_demo.py <primes|search|fib> <n>
输出: 单行结果(功能正确, 只是慢)。
"""
import sys


def count_primes(n):
    count = 0
    for k in range(2, n):
        prime = True
        for d in range(2, k):
            if k % d == 0:
                prime = False
                break
        if prime:
            count += 1
    return count


def list_search(n):
    data = list(range(n))
    hits = 0
    targets = range(0, n, max(1, n // 40))
    for _ in range(30):
        for t in targets:
            if t in data:
                hits += 1
    return hits


def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("primes", "search", "fib"):
        print("usage: slow_demo.py <primes|search|fib> <n>", file=sys.stderr)
        return 2
    n = int(sys.argv[2])
    if sys.argv[1] == "primes":
        print(count_primes(n))
    elif sys.argv[1] == "search":
        print(list_search(n))
    else:
        print(fib(n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
