// 简单-05：字符串相等（含空串、中文、转义）
int main() {
    print("abc" == "abc");
    print("abc" == "abd");
    print("" == "");
    print("中文" == "中文");
    print("tab\there" == "tab\there");
    print("abc" != "abd");
    return 0;
}