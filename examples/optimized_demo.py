#!/usr/bin/env python3
"""快版演示程序: 与 slow_demo.py 逐字节同输出, 每函数改一处机制。

primes : 试除到 k-1 O(n^2) → 只试除到 sqrt(k) O(n^1.5)
search : list 的 `in` O(n) → set 的 `in` O(1)
fib    : 指数重复递归 → 迭代 O(n)
"""
import sys


def count_primes(n):
    count = 0
    for k in range(2, n):
        prime = True
        d = 2
        while d * d <= k:
            if k % d == 0:
                prime = False
                break
            d += 1
        if prime:
            count += 1
    return count


def list_search(n):
    data = set(range(n))
    hits = 0
    targets = range(0, n, max(1, n // 40))
    for _ in range(30):
        for t in targets:
            if t in data:
                hits += 1
    return hits


def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("primes", "search", "fib"):
        print("usage: optimized_demo.py <primes|search|fib> <n>",
              file=sys.stderr)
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
