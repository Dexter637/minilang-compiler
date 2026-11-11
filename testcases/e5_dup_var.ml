// 错误-05：同一作用域重复声明同名局部变量
int main() {
    int x = 1;
    int x = 2;
    print(x);
    return 0;
}