// 中等-02：互递归（is_even 调 is_odd，is_odd 调 is_even），并且 is_odd 定义在后
bool is_even(int n) {
    if (n == 0) return true;
    return is_odd(n - 1);
}

bool is_odd(int n) {
    if (n == 0) return false;
    return is_even(n - 1);
}

int main() {
    print(is_even(10));
    print(is_odd(10));
    print(is_even(7));
    print(is_odd(7));
    return 0;
}