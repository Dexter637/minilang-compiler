// 中等-05：打印 30 以内的质数并计数（嵌套 while + bool 函数 + if 内提前 return）
bool is_prime(int n) {
    if (n < 2) return false;
    int d = 2;
    while (d * d <= n) {
        if (n % d == 0) return false;
        d = d + 1;
    }
    return true;
}

int main() {
    int n = 2;
    int count = 0;
    while (n < 30) {
        if (is_prime(n)) {
            print(n);
            count = count + 1;
        }
        n = n + 1;
    }
    print(count);
    return 0;
}