// 陷阱-01：除零是运行时陷阱（编译能过，执行才报错，已产生的输出要保留）
int main() {
    print("before trap");
    int x = 1 / 0;
    print(x);
    return 0;
}