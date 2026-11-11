// 复杂-03：短路求值（含被跳过一侧的除零），左侧字面量常量与函数调用两种形态
bool noisy(int x) {
    print(x);
    return true;
}

int main() {
    bool a = false && noisy(1);   // 右侧不执行，不会打印 1
    print(a);
    bool b = true || noisy(2);    // 右侧不执行，不会打印 2
    print(b);
    bool c = true && noisy(3);    // 右侧执行，打印 3
    print(c);
    bool d = false || noisy(4);   // 右侧执行，打印 4
    print(d);

    print(false && (1 / 0 == 0));  // 短路，右侧除零不执行
    print(true || (1 / 0 == 0));   // 短路，右侧除零不执行
    return 0;
}