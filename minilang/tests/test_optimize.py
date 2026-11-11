import unittest
from minilang import compile_source
from minilang.bytecode import Op, assemble
from minilang.optimize import run
from minilang.tac import BasicBlock, FunctionIR, Instruction, ModuleIR, Terminator
from minilang.typesys import Type
from minilang.vm import execute


class OptimizationTests(unittest.TestCase):
    def test_optimized_matches_baseline(self):
        programs=[
            'int main(){ print(1+2*3); return 1+2*3; }',
            'int main(){ int x=3; int y=x+4; print(y); return y; }',
            'int main(){ int x=0; while(x<4){ x=x+1; } return x; }',
            'int main(){ bool x=true || (1/0==0); return 9; }',
            'int main(){ int x=0; if(true) x=5; else x=1/0; return x; }',
            'int main(){ bool c=true; int x=0; if(c) x=5; else x=1/0; return x; }',
            'int main(){ print("a"=="a"); return 0; }',
            'int main(){ print(-9223372036854775808); return 0; }',
            '''int calc(int x,int y){
                   int z=+(x-y);
                   if((x<y && y!=0) || x==y) z=z%3; else z=z/2;
                   return z;
               }
               int main(){print(calc(-7,3)); print(calc(8,0)); print(calc(-5,-5)); return calc(7,2);}''',
        ]
        for source in programs:
            with self.subTest(source=source):
                baseline=compile_source(source,optimize=False)
                optimized=compile_source(source,optimize=True)
                self.assertFalse(baseline.diagnostics)
                self.assertFalse(optimized.diagnostics)
                base_run=execute(baseline.bytecode); opt_run=execute(optimized.bytecode)
                self.assertIsNone(base_run.runtime_diagnostic)
                self.assertIsNone(opt_run.runtime_diagnostic)
                self.assertEqual(base_run.output,opt_run.output)
                self.assertEqual(base_run.exit_code,opt_run.exit_code)

    def test_constant_folding_reduces_ir(self):
        result=compile_source('int main(){ return 2+3*4; }',optimize=True)
        self.assertFalse(result.diagnostics)
        self.assertNotIn('MUL',result.ir_text)
        self.assertNotIn('ADD',result.ir_text)

    def test_dce_removes_pure_work_and_keeps_call_side_effects(self):
        source='void effect(){print("kept");} int main(){1+2; effect(); return 0;}'
        baseline=compile_source(source,optimize=False)
        optimized=compile_source(source,optimize=True)
        self.assertIn('ADD',baseline.ir_text)
        self.assertNotIn('ADD',optimized.ir_text)
        self.assertIn('CALL',optimized.ir_text)
        self.assertEqual(execute(optimized.bytecode).output,'kept\n')

    def test_cross_block_constant_branch_removes_unreachable_trap(self):
        result=compile_source('int main(){ int x=0; if(true) x=5; else x=1/0; return x; }',optimize=True)
        self.assertFalse(result.diagnostics)
        self.assertNotIn('DIV',result.ir_text)
        self.assertEqual(execute(result.bytecode).exit_code,5)

    def test_propagated_local_constant_prunes_branch(self):
        result=compile_source('int main(){ bool c=true; int x=0; if(c) x=5; else x=1/0; return x; }',optimize=True)
        self.assertFalse(result.diagnostics)
        self.assertNotIn('DIV',result.ir_text)
        self.assertEqual(execute(result.bytecode).exit_code,5)

    def test_common_subexpression_move_uses_dup_on_operand_stack(self):
        fbody=BasicBlock(0,(
            Instruction('LOAD_SLOT',0,(0,),Type.INT),
            Instruction('LOAD_SLOT',1,(1,),Type.INT),
            Instruction('ADD',2,(0,1),Type.INT),
            Instruction('ADD',3,(0,1),Type.INT),
            Instruction('ADD',4,(2,3),Type.INT),
        ),Terminator('RETURN',(4,1)),(),(1,))
        fexit=BasicBlock(1,(),Terminator('UNREACHABLE'),(0,),())
        f=FunctionIR(0,'twice',Type.INT,(Type.INT,Type.INT),(Type.INT,Type.INT),
                     (fbody,fexit),0,1,(Type.INT,)*5)
        mainbody=BasicBlock(0,(
            Instruction('CONST',0,(3,),Type.INT),Instruction('CONST',1,(4,),Type.INT),
            Instruction('CALL',2,(0,(0,1)),Type.INT),
        ),Terminator('RETURN',(2,1)),(),(1,))
        mainexit=BasicBlock(1,(),Terminator('UNREACHABLE'),(0,),())
        main=FunctionIR(1,'main',Type.INT,(),(),(mainbody,mainexit),0,1,(Type.INT,)*3)
        optimized=run(ModuleIR((f,main)))
        self.assertIn('MOVE',repr(optimized.functions[0].blocks[0].instructions))
        bytecode=assemble(optimized)
        self.assertEqual(bytecode.functions[0].local_slot_types,f.slot_types)
        self.assertIn(bytes([Op.DUP]),bytecode.functions[0].code)
        self.assertEqual(execute(bytecode).exit_code,14)

    def test_cse_move_recomputes_pure_value_after_consumption_without_spill(self):
        fbody=BasicBlock(0,(
            Instruction('LOAD_SLOT',0,(0,),Type.INT),Instruction('LOAD_SLOT',1,(1,),Type.INT),
            Instruction('ADD',2,(0,1),Type.INT),Instruction('PRINT',args=(2,)),
            Instruction('ADD',3,(0,1),Type.INT),Instruction('PRINT',args=(3,)),
        ),Terminator('RETURN',(None,1)),(),(1,))
        fexit=BasicBlock(1,(),Terminator('UNREACHABLE'),(0,),())
        f=FunctionIR(0,'twice',Type.VOID,(Type.INT,Type.INT),(Type.INT,Type.INT),
                     (fbody,fexit),0,1,(Type.INT,)*4)
        mainbody=BasicBlock(0,(
            Instruction('CONST',0,(3,),Type.INT),Instruction('CONST',1,(4,),Type.INT),
            Instruction('CALL',args=(0,(0,1)),type=Type.VOID),Instruction('CONST',2,(0,),Type.INT),
        ),Terminator('RETURN',(2,1)),(),(1,))
        mainexit=BasicBlock(1,(),Terminator('UNREACHABLE'),(0,),())
        main=FunctionIR(1,'main',Type.INT,(),(),(mainbody,mainexit),0,1,(Type.INT,)*3)
        optimized=run(ModuleIR((f,main)))
        self.assertIn('MOVE',repr(optimized.functions[0].blocks[0].instructions))
        bytecode=assemble(optimized)
        self.assertEqual(bytecode.functions[0].local_slot_types,f.slot_types)
        self.assertEqual(execute(bytecode).output,'7\n7\n')


if __name__=='__main__': unittest.main()
