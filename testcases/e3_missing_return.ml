// 错误-03：非 void 函数存在未返回的路径
int pick(int n) {
    if (n > 0) return 1;
}

int main() {
    print(pick(1));
    return 0;
}