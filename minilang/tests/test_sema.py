import unittest
from minilang.lexer import lex
from minilang.parser import parse
from minilang.sema import analyze
from minilang.lowering import lower
from minilang.cfg import format_ir, validate


def check(source):
    parsed=parse(lex(source).tokens)
    if parsed.program is None: return parsed.diagnostics
    return analyze(parsed.program).diagnostics


class SemanticTests(unittest.TestCase):
    def test_forward_call_and_recursion(self):
        self.assertFalse(check('int even(int n){ if(n==0) return 1; return odd(n-1); } int odd(int n){ if(n==0) return 0; return even(n-1); } int main(){ return even(4); }'))

    def test_branch_definite_assignment(self):
        self.assertFalse(check('int main(){ int x; if(true) x=1; else x=2; return x; }'))
        self.assertIn('E_UNINITIALIZED', [d.code for d in check('int main(){ int x; bool c=true; if(c) x=1; return x; }')])

    def test_loop_body_does_not_establish_definite_assignment(self):
        self.assertIn('E_UNINITIALIZED',[d.code for d in check('int main(){ int x; while(false) x=1; return x; }')])
        self.assertIn('E_UNINITIALIZED',[d.code for d in check('int main(){ int x; bool c=true; while(c) x=1; return x; }')])

    def test_scope_shadow_and_redeclaration(self):
        self.assertFalse(check('int main(){ int x=1; { bool x=true; } return x; }'))
        self.assertIn('E_DUP_VARIABLE', [d.code for d in check('int main(){ int x=1; int x=2; return x; }')])

    def test_types_and_missing_return(self):
        self.assertIn('E_CONDITION_TYPE', [d.code for d in check('int main(){ if(1) return 0; return 1; }')])
        self.assertIn('E_MISSING_RETURN', [d.code for d in check('int main(){ if(false) return 1; }')])

    def test_required_name_call_and_type_diagnostics(self):
        cases=(
            ('int f(){return 1;} int f(){return 2;} int main(){return 0;}', 'E_DUP_FUNCTION'),
            ('int main(){return missing;}', 'E_UNRESOLVED_NAME'),
            ('int main(){return absent();}', 'E_UNRESOLVED_FUNCTION'),
            ('int f(int x){return x;} int main(){return f();}', 'E_CALL_ARITY'),
            ('int f(bool x){return 1;} int main(){return f(2);}', 'E_CALL_TYPE'),
            ('int main(){return true==1;}', 'E_OPERAND_TYPE'),
            ('int main(){return;}', 'E_RETURN_TYPE'),
            ('void main(){return 1;}', 'E_RETURN_TYPE'),
        )
        for source,code in cases:
            with self.subTest(code=code,source=source):
                self.assertIn(code,[d.code for d in check(source)])

    def test_semantic_analysis_accumulates_errors_across_functions(self):
        diagnostics=check('int f(){return missing_a;} int main(){return missing_b;}')
        self.assertEqual([d.code for d in diagnostics],['E_UNRESOLVED_NAME','E_UNRESOLVED_NAME'])

    def test_parameter_count_boundary_is_encoded_without_truncation(self):
        from minilang import compile_source
        from minilang.bytecode import deserialize, serialize
        from minilang.vm import execute
        params=','.join(f'int p{i}' for i in range(255))
        args=','.join(str(i) for i in range(255))
        valid=compile_source(f'int f({params}){{return p254;}} int main(){{return f({args});}}')
        self.assertFalse(valid.diagnostics,valid.diagnostics)
        self.assertEqual(len(valid.bytecode.functions[0].param_types),255)
        self.assertEqual(execute(deserialize(serialize(valid.bytecode))).exit_code,254)
        too_many=','.join(f'int p{i}' for i in range(256))
        rejected=compile_source(f'int f({too_many}){{return p255;}} int main(){{return 0;}}')
        self.assertIn('E_PARAM_LIMIT',[d.code for d in rejected.diagnostics])

    def test_local_slot_limit_boundary_and_overflow(self):
        from minilang import compile_source
        from minilang.bytecode import deserialize, serialize
        valid_source='int main(){'+''.join(f'int v{i};' for i in range(65535))+'return 0;}'
        valid=compile_source(valid_source,optimize=False)
        self.assertFalse(valid.diagnostics,valid.diagnostics[:2])
        decoded=deserialize(serialize(valid.bytecode))
        self.assertEqual(len(decoded.functions[-1].local_slot_types),65535)
        invalid_source='int main(){'+''.join(f'int v{i};' for i in range(65536))+'return 0;}'
        invalid=compile_source(invalid_source,optimize=False)
        self.assertIn('E_SLOT_LIMIT',[d.code for d in invalid.diagnostics])

    def test_function_table_limit_and_last_valid_index(self):
        from minilang import ast_nodes as A
        from minilang.source import Span
        span=Span(0,0,1,1,1,1)
        main=A.FunctionDecl(span,'main','int',(),A.Block(span,(A.ReturnStmt(span,A.IntLiteral(span,0)),)))
        empty=A.Block(span,())
        valid_functions=(main,)+tuple(A.FunctionDecl(span,f'f{i}','void',(),empty) for i in range(65534))
        valid=analyze(A.Program(span,valid_functions))
        self.assertFalse(valid.diagnostics,valid.diagnostics[:2])
        self.assertEqual(valid.typed_program.function_table[-1].function_index,65534)
        too_many=valid_functions+(A.FunctionDecl(span,'too_many','void',(),empty),)
        rejected=analyze(A.Program(span,too_many))
        self.assertIn('E_FUNCTION_LIMIT',[d.code for d in rejected.diagnostics])

    def test_int64_min_direct_operand(self):
        self.assertFalse(check('int main(){ return -9223372036854775808; }'))
        self.assertIn('E_INT_RANGE', [d.code for d in check('int main(){ return 9223372036854775808; }')])
        self.assertIn('E_INT_RANGE', [d.code for d in check('int main(){ return -(9223372036854775808); }')])

    def test_short_circuit_definite_assignment(self):
        self.assertFalse(check('int main(){ bool x; bool y=false && x; return 0; }'))
        self.assertIn('E_UNINITIALIZED',[d.code for d in check('int main(){ bool x; bool y=true && x; return 0; }')])
        self.assertFalse(check('int main(){ bool x; bool y=true || x; return 0; }'))

    def test_unreachable_reads_and_infinite_loop_return(self):
        self.assertFalse(check('int main(){ int x; if(false) return x; return 0; }'))
        self.assertFalse(check('int main(){ while(true) { return 3; } }'))
        self.assertFalse(check('int main(){ if(1<2) return 3; }'))
        self.assertFalse(check('int main(){ while(3*2==6) {} }'))
        self.assertIn('E_MISSING_RETURN',[d.code for d in check('int main(){ if(1/0==0) return 3; }')])
        self.assertIn('E_MISSING_RETURN',[d.code for d in check('int main(){ bool c=true; while(c) return 3; }')])

    def test_lowering_builds_valid_cfg_and_short_circuit(self):
        source='int main(){ bool b=false && (1/0==0); if(b) return 1; else return 0; }'
        parsed=parse(lex(source).tokens)
        typed=analyze(parsed.program)
        self.assertFalse(typed.diagnostics)
        ir=lower(typed.typed_program)
        validate(ir)
        rendered=format_ir(ir)
        self.assertIn('BRANCH',rendered)
        self.assertIn('DIV',rendered)


if __name__ == '__main__': unittest.main()
