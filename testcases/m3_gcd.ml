// 中等-03：欧几里得算法求最大公约数（while + 取余，循环内声明局部变量）
int gcd(int a, int b) {
    while (b != 0) {
        int t = a % b;
        a = b;
        b = t;
    }
    return a;
}

int main() {
    print(gcd(1071, 462));
    print(gcd(270, 192));
    print(gcd(17, 5));
    return 0;
}