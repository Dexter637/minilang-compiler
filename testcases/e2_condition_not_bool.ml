// 错误-02：条件必须是 bool，int 不能直接当条件（无隐式转换）
int main() {
    if (1) print("oops");
    return 0;
}