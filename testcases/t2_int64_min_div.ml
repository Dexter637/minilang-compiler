// 陷阱-02：INT64_MIN / -1 是溢出陷阱（与 INT64_MIN % -1 == 0 形成对照）
int main() {
    print("before trap");
    int x = -9223372036854775808 / -1;
    print(x);
    return 0;
}