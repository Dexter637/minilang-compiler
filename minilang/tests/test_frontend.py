import unittest
from minilang.lexer import lex
from minilang.parser import parse
from minilang.tokens import TokenKind as K


class LexerTests(unittest.TestCase):
    def test_every_token_kind_is_lexed(self):
        source='int bool string void true false if else while return name 12 "x" ( ) { } , ; = == ! != < <= > >= + - * / % && ||'
        result=lex(source)
        self.assertFalse(result.diagnostics)
        self.assertEqual({t.kind for t in result.tokens},set(K))

    def test_operators_comments_and_spans(self):
        result = lex('int x=1; // hi\n x != 2 && true;')
        self.assertFalse(result.diagnostics)
        self.assertEqual(result.tokens[0].span.start_line, 1)
        self.assertIn(K.NE, [t.kind for t in result.tokens])
        self.assertIn(K.AND_AND, [t.kind for t in result.tokens])

    def test_line_and_block_comments_and_unterminated_block(self):
        result=lex('/* block\n comment */ int // line\n main(){}')
        self.assertFalse(result.diagnostics)
        self.assertEqual([t.kind for t in result.tokens[:4]],[K.INT,K.IDENT,K.LPAREN,K.RPAREN])
        broken=lex('int main(){} /* never closed','comment.ml')
        self.assertEqual(broken.diagnostics[0].code,'E_UNTERMINATED_COMMENT')
        self.assertEqual(broken.diagnostics[0].filename,'comment.ml')

    def test_string_escapes_and_int64_min_magnitude(self):
        result = lex(r'"a\n\t\\\"" 9223372036854775808')
        self.assertFalse(result.diagnostics)
        self.assertEqual(result.tokens[0].value, 'a\n\t\\"')
        self.assertEqual(result.tokens[1].value, 1 << 63)

    def test_every_string_escape_and_empty_string(self):
        source='"'+r'\\'+r'\"'+r'\n'+r'\r'+r'\t'+'" ""'
        result=lex(source)
        self.assertFalse(result.diagnostics)
        self.assertEqual(result.tokens[0].value,'\\"\n\r\t')
        self.assertEqual(result.tokens[1].value,'')

    def test_unterminated_string_and_invalid_character(self):
        self.assertEqual(lex('"line\nbreak').diagnostics[0].code,'E_UNTERMINATED_STRING')
        self.assertEqual(lex('@').diagnostics[0].code,'E_INVALID_CHAR')

    def test_string_rejects_non_scalar_surrogate(self):
        result=lex('"'+chr(0xd800)+'"','surrogate.ml')
        self.assertEqual(result.diagnostics[0].code,'E_INVALID_STRING')
        self.assertEqual(result.diagnostics[0].filename,'surrogate.ml')
        from minilang import compile_source
        compiled=compile_source('void main(){print("'+chr(0xd800)+'");}')
        self.assertEqual(compiled.diagnostics[0].code,'E_INVALID_STRING')

    def test_bad_escape_is_diagnostic(self):
        self.assertEqual(lex(r'"\q"').diagnostics[0].code, "E_INVALID_ESCAPE")

    def test_extremely_long_integer_is_diagnostic_not_host_exception(self):
        result=lex('9'*10000,'large.ml')
        self.assertEqual(result.diagnostics[0].code,'E_INT_RANGE')
        self.assertEqual(result.diagnostics[0].filename,'large.ml')


class ParserTests(unittest.TestCase):
    def test_pratt_precedence_and_recursive_calls(self):
        result = parse(lex('int f(int n){ return n + 2 * f(n-1); } void main(){}').tokens)
        self.assertFalse(result.diagnostics)
        self.assertEqual(len(result.program.functions), 2)

    def test_missing_semicolon_reports_error(self):
        result = parse(lex('void main(){ int x=1 }').tokens)
        self.assertTrue(result.diagnostics)

    def test_compile_diagnostic_keeps_filename_and_span(self):
        from minilang import compile_source
        result=compile_source('int main(){ return missing; }','sample.ml')
        self.assertTrue(result.diagnostics)
        self.assertEqual(result.diagnostics[0].filename,'sample.ml')
        self.assertIsNotNone(result.diagnostics[0].span)

    def test_typed_program_retains_immutable_source_map(self):
        from minilang import compile_source
        result=compile_source('int main(){return 0;}','unit.ml')
        self.assertEqual(result.typed_program.source_map.filename,'unit.ml')
        self.assertEqual(result.typed_program.source_map.source,'int main(){return 0;}')
        with self.assertRaises(TypeError): result.typed_program.expression_types[0]='int'

    def test_parser_accepts_empty_or_missing_eof_token_stream(self):
        from minilang.parser import parse
        self.assertIsNotNone(parse(()).program)
        tokens=lex('void main(){}').tokens[:-1]
        self.assertEqual(len(parse(tokens).program.functions),1)

    def test_parser_recovers_after_malformed_top_level_declaration(self):
        result=parse(lex('int ( ) {} void main(){}').tokens)
        self.assertIsNone(result.program)
        self.assertTrue(result.diagnostics)
        self.assertEqual(result.diagnostics[0].code,'E_PARSE_EXPECTED')

    def test_pratt_precedence_and_left_associativity(self):
        from minilang.ast_nodes import BinaryExpr, ReturnStmt
        program=parse(lex('int main(){return 1+2*3-4/2;}').tokens).program
        expr=program.functions[0].body.statements[0].value
        self.assertIsInstance(expr,BinaryExpr); self.assertEqual(expr.op,'-')
        self.assertEqual(expr.left.op,'+')
        self.assertEqual(expr.left.right.op,'*')
        self.assertEqual(expr.right.op,'/')
        chained=parse(lex('int main(){return 10-3-2;}').tokens).program.functions[0].body.statements[0].value
        self.assertEqual(chained.op,'-'); self.assertEqual(chained.left.op,'-')

    def test_chained_comparisons_fail_semantic_type_check(self):
        from minilang.sema import analyze
        program=parse(lex('int main(){int a=1; int b=2; int c=3; if(a<b<c) return 1; return 0;}').tokens).program
        result=analyze(program)
        self.assertIn('E_OPERAND_TYPE',[d.code for d in result.diagnostics])


if __name__ == '__main__': unittest.main()
