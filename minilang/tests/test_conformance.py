import unittest
from minilang import compile_source
from minilang.vm import execute


class ConformanceTests(unittest.TestCase):
    def assert_both_modes(self,source,expected_output,expected_exit):
        results=[]
        for optimize in (False,True):
            compiled=compile_source(source,optimize=optimize)
            self.assertFalse(compiled.diagnostics,compiled.diagnostics)
            result=execute(compiled.bytecode)
            self.assertIsNone(result.runtime_diagnostic)
            results.append((result.output,result.exit_code))
        self.assertEqual(results[0],(expected_output,expected_exit))
        self.assertEqual(results[1],results[0])

    def test_mutual_recursion_shadowing_string_equality_and_bool_output(self):
        source='''
bool even(int n) { if (n == 0) return true; return odd(n - 1); }
bool odd(int n) { if (n == 0) return false; return even(n - 1); }
int main() {
    int value = 8;
    { string value = "mini"; print(value == "mini"); }
    print(even(value));
    return 6;
}
'''
        self.assert_both_modes(source,'true\ntrue\n',6)

    def test_while_condition_repeats_and_void_fallthrough_returns_zero(self):
        source='''
void report(int count) { int i = 0; while (i < count) { print(i); i = i + 1; } }
void main() { report(3); }
'''
        self.assert_both_modes(source,'0\n1\n2\n',0)

    def test_short_circuit_skips_runtime_traps_in_both_modes(self):
        source='''
int main() {
    bool left = false && (1 / 0 == 0);
    bool right = true || (1 % 0 == 0);
    print(left); print(right); return 0;
}
'''
        self.assert_both_modes(source,'false\ntrue\n',0)

    def test_nested_short_circuit_preserves_values_across_cfg_joins(self):
        source='''
bool compare(bool a, bool b, bool c, bool d) {
    return (a && b) == (c || d);
}
int main() { print(compare(false, true, false, true)); return 0; }
'''
        self.assert_both_modes(source,'false\n',0)

    def test_signed_overflow_division_and_remainder_rules(self):
        source='''
int main() {
    print(9223372036854775807 + 1);
    print(-7 / 3); print(7 / -3);
    print(-7 % 3); print(7 % -3); print(-7 % -3);
    print(-9223372036854775808 % -1);
    return 0;
}
'''
        self.assert_both_modes(source,
            '-9223372036854775808\n-2\n-2\n-1\n1\n-1\n0\n',0)
        self.assert_both_modes(
            'int main(){ if (-9223372036854775808 % -1 == 0) return 0; }','',0)

    def test_comparisons_unary_operators_and_string_scalar_equality(self):
        source='''
bool same(string left, string right) { return left == right; }
int main() {
    int a = 2; int b = 3;
    print(a < b); print(a <= b); print(a > b); print(a >= b);
    print(a == b); print(a != b);
    print(+(-7)); print(-(-7)); print(!false);
    print(same("", "")); print(same("é", "e"));
    return 0;
}
'''
        self.assert_both_modes(source,
            'true\ntrue\nfalse\nfalse\nfalse\ntrue\n-7\n7\ntrue\ntrue\nfalse\n',0)


if __name__=='__main__': unittest.main()
