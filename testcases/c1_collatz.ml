// 复杂-01：考拉兹（Collatz）步数，while + if/else + 取余判奇偶
int collatz_length(int n) {
    int steps = 0;
    while (n != 1) {
        if (n % 2 == 0) n = n / 2;
        else n = 3 * n + 1;
        steps = steps + 1;
    }
    return steps;
}

int main() {
    print(collatz_length(27));
    print(collatz_length(1));
    print(collatz_length(97));
    return 0;
}