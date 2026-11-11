// 简单-04：while 累加 1..5，返回值即进程退出码
int main() {
    int i = 1;
    int sum = 0;
    while (i <= 5) {
        sum = sum + i;
        i = i + 1;
    }
    print(sum);
    return sum;
}