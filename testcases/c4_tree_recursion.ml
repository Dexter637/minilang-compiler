// 复杂-04：树形递归 fib、双递归 ackermann（含函数内多次自调用与嵌套调用作实参）
int fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}

int ackermann(int m, int n) {
    if (m == 0) return n + 1;
    if (n == 0) return ackermann(m - 1, 1);
    return ackermann(m - 1, ackermann(m, n - 1));
}

int main() {
    print(fib(20));
    print(fib(0));
    print(ackermann(2, 3));
    return 0;
}