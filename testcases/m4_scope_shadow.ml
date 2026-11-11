// 中等-04：嵌套作用域与变量遮蔽（内层同名变量遮蔽外层，退出块后外层值恢复）
int main() {
    int x = 1;
    print(x);
    {
        int x = 2;
        print(x);
        {
            int x = 3;
            print(x);
        }
        print(x);
    }
    print(x);
    return 0;
}