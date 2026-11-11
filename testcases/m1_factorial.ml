// 中等-01：递归求阶乘 与 循环求阶乘 对照
int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int factorial_loop(int n) {
    int result = 1;
    int i = 2;
    while (i <= n) {
        result = result * i;
        i = i + 1;
    }
    return result;
}

int main() {
    print(factorial(10));
    print(factorial_loop(10));
    print(factorial(0));
    return 0;
}