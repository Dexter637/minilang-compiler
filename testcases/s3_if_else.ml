// 简单-03：if / else if 链，以及 bool 变量作条件
int main() {
    int n = 42;
    if (n < 0) print("negative");
    else if (n == 0) print("zero");
    else if (n < 10) print("small");
    else print("large");

    bool flag = n > 40;
    if (flag) print("flag is true");
    else print("flag is false");
    return 0;
}