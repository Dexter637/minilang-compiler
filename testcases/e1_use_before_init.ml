// 错误-01：使用未初始化的局部变量，应报确定赋值错误（编译期，不是运行时）
int main() {
    int x;
    print(x);
    return 0;
}