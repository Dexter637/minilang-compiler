import io
import unittest
from dataclasses import replace
from unittest.mock import patch
from minilang.lexer import lex
from minilang.parser import parse
from minilang.sema import analyze
from minilang.lowering import lower
from minilang.bytecode import assemble, serialize, deserialize
from minilang.verifier import verify
from minilang.vm import execute
from minilang.bytecode import Op, BytecodeError, BytecodeLimitError, BytecodeProgram, BytecodeFunction, Constant, Type, deserialize
from minilang.verifier import verify
from minilang import compile_source
from minilang.tac import BasicBlock, FunctionIR, Instruction, ModuleIR, Terminator


def compile_ir(source):
    p=parse(lex(source).tokens)
    s=analyze(p.program)
    if s.diagnostics: raise AssertionError(s.diagnostics)
    return lower(s.typed_program)


class BackendTests(unittest.TestCase):
    def test_roundtrip_verify_and_recursion(self):
        ir=compile_ir('int fact(int n){ if(n<=1) return 1; return n*fact(n-1); } int main(){ print(fact(5)); return fact(5); }')
        bc=assemble(ir)
        self.assertTrue(verify(bc).valid,verify(bc).errors)
        decoded=deserialize(serialize(bc))
        self.assertEqual(decoded,bc)
        output=io.StringIO(); result=execute(decoded,output=output)
        self.assertEqual(result.output,'120\n'); self.assertEqual(result.exit_code,120)

    def test_short_circuit_and_signed_arithmetic(self):
        ir=compile_ir('int main(){ bool b=false && (1/0==0); print(-7/3); print(-7%3); return 1; }')
        result=execute(assemble(ir))
        self.assertIsNone(result.runtime_diagnostic)
        self.assertEqual(result.output,'-2\n-1\n')
        self.assertEqual(result.exit_code,1)

    def test_runtime_division_by_zero(self):
        for expression in ('1/0','1%0'):
            with self.subTest(expression=expression):
                result=execute(assemble(compile_ir(f'int main(){{ return {expression}; }}')))
                self.assertEqual(result.runtime_diagnostic.code,'E_DIV_ZERO')
                self.assertFalse(result.runtime_diagnostic.source_location_available)
                self.assertIsNone(result.runtime_diagnostic.source_location)

    def test_optimizer_preserves_unused_trapping_division_and_remainder(self):
        for expression in ('1/0','1%0'):
            with self.subTest(expression=expression):
                result=compile_source(f'int main(){{ {expression}; return 0; }}',optimize=True)
                self.assertFalse(result.diagnostics)
                self.assertEqual(execute(result.bytecode).runtime_diagnostic.code,'E_DIV_ZERO')

    def test_call_argument_order_and_void_output(self):
        compiled=compile_source('int pack(int a,int b){return a*10+b;} void main(){print(pack(3,4)); print(false);}')
        self.assertFalse(compiled.diagnostics)
        result=execute(compiled.bytecode)
        self.assertEqual(result.output,'34\nfalse\n')

    def test_public_compile_api(self):
        result=compile_source('int main(){ return 7; }')
        self.assertFalse(result.diagnostics)
        self.assertIsNotNone(result.bytecode)
        self.assertEqual(execute(result.bytecode).exit_code,7)

    def test_verifier_rejects_invalid_branch_target(self):
        bc=assemble(compile_ir('int main(){ bool c=true; if(c) return 0; else return 1; }'))
        fn=bc.functions[-1]
        code=bytearray(fn.code)
        jump=code.index(int(Op.JUMP_IF_FALSE))
        code[jump+1:jump+5]=(0xffffffff).to_bytes(4,'little')
        invalid=replace(bc,functions=bc.functions[:-1]+(replace(fn,code=bytes(code)),))
        self.assertFalse(verify(invalid).valid)

    def test_verifier_rejects_bad_constant_slot_and_function_references(self):
        name=Constant(Type.STRING,'main')
        bad_constant=BytecodeProgram((name,),(
            BytecodeFunction('main',Type.INT,(),(),bytes([Op.CONST,1,0,0,0,Op.RETURN,1]),1),))
        bad_slot=BytecodeProgram((name,),(
            BytecodeFunction('main',Type.INT,(),(),bytes([Op.LOAD_LOCAL,0,0,Op.RETURN,1]),1),))
        bad_function=BytecodeProgram((name,),(
            BytecodeFunction('main',Type.INT,(),(),bytes([Op.CALL,1,0,0,Op.RETURN,1]),1),))
        for program,fragment in ((bad_constant,'constant index out of range'),
                                 (bad_slot,'local slot out of range'),
                                 (bad_function,'invalid call target')):
            with self.subTest(fragment=fragment):
                checked=verify(program)
                self.assertFalse(checked.valid)
                self.assertTrue(any(fragment in error for error in checked.errors),checked.errors)

        from minilang.bytecode import serialize
        valid=assemble(compile_ir('int main(){return 0;}'))
        encoded=bytearray(serialize(valid))
        pos=16
        for constant in valid.constants:
            if constant.type is Type.STRING: pos+=5+len(constant.value.encode('utf-8'))
            elif constant.type is Type.INT: pos+=9
            elif constant.type is Type.BOOL: pos+=2
        encoded[pos+4]=0  # invalid function return type tag
        with self.assertRaises(BytecodeError): deserialize(bytes(encoded))

    def test_verifier_rejects_truncation_uninitialized_and_stack_mismatch(self):
        name=Constant(Type.STRING,'main')
        truncated=BytecodeProgram((name,), (BytecodeFunction('main',Type.INT,(),(),bytes([Op.CONST]),10),))
        self.assertFalse(verify(truncated).valid)
        uninit=BytecodeProgram((name,), (BytecodeFunction('main',Type.INT,(),(Type.INT,),bytes([Op.LOAD_LOCAL,0,0,Op.RETURN,1]),1),))
        self.assertFalse(verify(uninit).valid)
        mismatch=BytecodeProgram((name,Constant(Type.BOOL,True)), (BytecodeFunction('main',Type.INT,(),(),bytes([Op.CONST,1,0,0,0,Op.ADD,Op.RETURN,1]),2),))
        self.assertFalse(verify(mismatch).valid)

        # The false path reaches RETURN with an empty stack, while the true
        # path pushes one integer first; both paths join at offset 20.
        join_code=bytes([Op.CONST,2,0,0,0,Op.JUMP_IF_FALSE,20,0,0,0,
                         Op.CONST,1,0,0,0,Op.JUMP,20,0,0,0,Op.RETURN,1])
        join_mismatch=BytecodeProgram((name,Constant(Type.INT,9),Constant(Type.BOOL,True)),
            (BytecodeFunction('main',Type.INT,(),(),join_code,1),))
        checked=verify(join_mismatch)
        self.assertFalse(checked.valid)
        self.assertTrue(any('incompatible stack at join' in error for error in checked.errors),checked.errors)

    def test_deserializer_rejects_trailing_bytes(self):
        bc=assemble(compile_ir('int main(){ return 0; }'))
        with self.assertRaises(BytecodeError): deserialize(__import__('minilang.bytecode',fromlist=['serialize']).serialize(bc)+b'x')

    def test_deserializer_rejects_bad_utf8_and_truncated_constant_lengths(self):
        header=b'MLBC'+bytes([1,0,0,0,0,0,0,0,1,0,0,0])
        with self.assertRaises(BytecodeError): deserialize(header+b'\x03\x01\x00\x00\x00\xff')
        with self.assertRaises(BytecodeError): deserialize(header+b'\x03\x08\x00')

    def test_serializer_rejects_malformed_in_memory_models(self):
        bad_models=(
            object(),
            BytecodeProgram([],()),
            BytecodeProgram((),[]),
            BytecodeProgram((Constant(Type.INT,1<<63),),()),
            BytecodeProgram((Constant(Type.BOOL,1),),()),
            BytecodeProgram((Constant(Type.STRING,'\ud800'),),()),
            BytecodeProgram((),(),version=2),
            BytecodeProgram((Constant(Type.STRING,'main'),),
                (BytecodeFunction('main',Type.INT,(),(Type.VOID,),b'\x17\x00',1),)),
            BytecodeProgram((Constant(Type.STRING,'main'),),
                (BytecodeFunction('main',Type.INT,(),(),b'\x17\x00',-1),)),
            BytecodeProgram((Constant(Type.STRING,'main'),),
                (BytecodeFunction('main',Type.INT,(),(),b'\x17\x00',65536),)),
            BytecodeProgram((Constant(Type.STRING,'main'),),
                (BytecodeFunction('main',Type.INT,[],(),b'\x17\x00',1),)),
            BytecodeProgram((Constant(Type.STRING,'main'),),
                (BytecodeFunction('main',Type.INT,(),[],b'\x17\x00',1),)),
        )
        for model in bad_models:
            with self.subTest(model=model), self.assertRaises(BytecodeError): serialize(model)

    def test_code_length_limit_is_checked_before_appending(self):
        from minilang.bytecode import _check_code_size, _check_stack_limit
        self.assertIsNone(_check_code_size(0xffffffff-1,1))
        with self.assertRaises(BytecodeLimitError): _check_code_size(0xffffffff,1)
        self.assertIsNone(_check_stack_limit('main',65535))
        with self.assertRaises(BytecodeLimitError): _check_stack_limit('main',65536)

    def test_verifier_and_vm_reject_malformed_in_memory_record_shapes(self):
        malformed=(
            BytecodeProgram((object(),),()),
            BytecodeProgram((),(object(),)),
            BytecodeProgram((),(BytecodeFunction('main',Type.INT,(),(),b'\x17\x00',0),)),
            BytecodeProgram((Constant(Type.STRING,'main'),),
                (BytecodeFunction([],Type.INT,(),(),b'\x17\x00',1),)),
            BytecodeProgram((Constant(Type.STRING,'main'),),
                (BytecodeFunction('main',Type.INT,[],[],bytearray(b'\x17\x00'),1),)),
        )
        for program in malformed:
            with self.subTest(program=program):
                checked=verify(program)
                self.assertFalse(checked.valid)
                self.assertEqual(execute(program).runtime_diagnostic.code,'E_INVALID_BYTECODE')

    def test_deserializer_rejects_every_truncated_prefix_and_oversized_count(self):
        valid=serialize(assemble(compile_ir('int main(){print("ok"); return 0;}')))
        for end in range(len(valid)):
            with self.subTest(prefix_length=end), self.assertRaises(BytecodeError):
                deserialize(valid[:end])
        header=b'MLBC'+__import__('struct').pack('<HHII',1,0,65536,0)
        with self.assertRaises(BytecodeError): deserialize(header)
        header=b'MLBC'+__import__('struct').pack('<HHII',1,0,0,0xffffffff)
        with self.assertRaises(BytecodeError): deserialize(header)
        with self.assertRaises(BytecodeError): deserialize(bytearray(valid))
        huge_count=b'MLBC'+bytes([1,0,0,0,0,0,0,0,255,255,255,255])
        with self.assertRaises(BytecodeError): deserialize(huge_count)

    def test_deserializer_rejects_corrupt_version_flags_tags_and_name_index(self):
        model=BytecodeProgram((Constant(Type.STRING,'main'),Constant(Type.INT,0)),
            (BytecodeFunction('main',Type.INT,(),(),bytes([Op.CONST,1,0,0,0,Op.RETURN,1]),1),))
        raw=serialize(model); fn_offset=16+9+9
        mutations=[]
        version=bytearray(raw); version[4:6]=b'\x02\x00'; mutations.append(version)
        flags=bytearray(raw); flags[6:8]=b'\x01\x00'; mutations.append(flags)
        name=bytearray(raw); name[fn_offset:fn_offset+4]=b'\xff\xff\xff\xff'; mutations.append(name)
        return_type=bytearray(raw); return_type[fn_offset+4]=0; mutations.append(return_type)
        bad_bool=BytecodeProgram((Constant(Type.STRING,'main'),Constant(Type.BOOL,True)),
            (BytecodeFunction('main',Type.INT,(),(),bytes([Op.RETURN,0]),0),))
        bool_data=bytearray(serialize(bad_bool)); bool_data[16+9+1]=2; mutations.append(bool_data)
        for mutation in mutations:
            with self.subTest(mutation=bytes(mutation)), self.assertRaises(BytecodeError):
                deserialize(bytes(mutation))
        for left in range(4):
            for right in range(left+1,4):
                combined=bytearray(raw)
                for source in (mutations[left],mutations[right]):
                    for offset,(before,after) in enumerate(zip(raw,source)):
                        if before!=after: combined[offset]=after
                with self.subTest(left=left,right=right), self.assertRaises(BytecodeError):
                    deserialize(bytes(combined))

    def test_single_bit_container_mutations_never_leak_decoder_errors(self):
        raw=serialize(assemble(compile_ir('int main(){return 3;}')))
        for offset in range(len(raw)):
            for bit in range(8):
                mutated=bytearray(raw); mutated[offset]^=1<<bit
                try:
                    decoded=deserialize(bytes(mutated))
                except BytecodeError:
                    continue
                checked=verify(decoded)
                self.assertIsInstance(checked.valid,bool)

    def test_verifier_reports_peak_operand_stack(self):
        compiled=compile_source('int main(){return 2+3;}',optimize=False)
        self.assertEqual(compiled.bytecode.functions[-1].max_operand_stack,2)

    def test_int64_overflow_wraps_and_division_overflow_traps(self):
        wrapped=execute(assemble(compile_ir('int main(){ return 9223372036854775807+1; }')))
        self.assertEqual(wrapped.exit_code,-(1<<63))
        trapped=execute(assemble(compile_ir('int main(){ return -9223372036854775808/-1; }')))
        self.assertEqual(trapped.runtime_diagnostic.code,'E_ARITH_OVERFLOW')
        compiled=compile_source('int main(){ return -9223372036854775808/-1; }',optimize=True)
        self.assertFalse(compiled.diagnostics)
        self.assertEqual(execute(compiled.bytecode).runtime_diagnostic.code,'E_ARITH_OVERFLOW')

    def test_infinite_loop_nonvoid_compiles_without_optimization(self):
        compiled=compile_source('int main(){ while(true) {} }',optimize=False)
        self.assertFalse(compiled.diagnostics)
        result=execute(compiled.bytecode,step_limit=30)
        self.assertEqual(result.runtime_diagnostic.code,'E_STEP_LIMIT')

    def test_constant_true_loop_executes_its_body(self):
        compiled=compile_source('int main(){ while(true) { return 3; } }',optimize=False)
        self.assertFalse(compiled.diagnostics)
        self.assertEqual(execute(compiled.bytecode).exit_code,3)

    def test_ir_assembler_maps_expression_temporaries_to_operand_stack(self):
        source='int main(){ return 1+2*3; }'
        compiled=compile_source(source,optimize=False)
        self.assertFalse(compiled.diagnostics)
        fn_ir=compiled.ir.functions[-1]
        slots=compiled.bytecode.functions[-1].local_slot_types
        self.assertEqual(slots,fn_ir.slot_types)
        self.assertGreater(compiled.bytecode.functions[-1].max_operand_stack,0)
        self.assertEqual(execute(compiled.bytecode).exit_code,7)
        ir=compile_ir(source)
        via_ir=assemble(ir)
        self.assertEqual(via_ir.functions[-1].local_slot_types,slots)

    def test_assembler_maps_more_than_u16_registers_to_operand_stack(self):
        count=65536
        instructions=[]
        for reg in range(count-1):
            instructions.append(Instruction('CONST',reg,(1,),Type.INT))
            instructions.append(Instruction('PRINT',args=(reg,)))
        instructions.append(Instruction('CONST',count-1,(2,),Type.INT))
        block=BasicBlock(0,tuple(instructions),Terminator('RETURN',(count-1,)))
        fn=FunctionIR(0,'main',Type.INT,(),(),(block,),0,0,(Type.INT,)*count)
        bytecode=assemble(ModuleIR((fn,)))
        self.assertEqual(bytecode.functions[0].local_slot_types,())
        self.assertEqual(bytecode.functions[0].max_operand_stack,1)

    def test_repeated_binary_operand_uses_dup_without_spill_slots(self):
        block=BasicBlock(0,(
            Instruction('CONST',0,(6,),Type.INT),
            Instruction('MUL',1,(0,0),Type.INT),
        ),Terminator('RETURN',(1,)))
        fn=FunctionIR(0,'main',Type.INT,(),(),(block,),0,0,(Type.INT,Type.INT))
        bytecode=assemble(ModuleIR((fn,)))
        self.assertEqual(bytecode.functions[0].local_slot_types,())
        self.assertIn(bytes([Op.DUP]),bytecode.functions[0].code)
        self.assertEqual(bytecode.functions[0].max_operand_stack,2)
        self.assertEqual(execute(bytecode).exit_code,36)

    def test_repeated_call_arguments_duplicate_stack_value_without_spills(self):
        callee_block=BasicBlock(0,(Instruction('LOAD_SLOT',0,(0,),Type.INT),),
                                Terminator('RETURN',(0,)))
        callee=FunctionIR(0,'first',Type.INT,(Type.INT,)*3,(Type.INT,)*3,
                          (callee_block,),0,0,(Type.INT,))
        main_block=BasicBlock(0,(
            Instruction('CONST',0,(7,),Type.INT),
            Instruction('CALL',1,(0,(0,0,0)),Type.INT),
        ),Terminator('RETURN',(1,)))
        main=FunctionIR(1,'main',Type.INT,(),(),(main_block,),0,0,(Type.INT,Type.INT))
        bytecode=assemble(ModuleIR((callee,main)))
        self.assertEqual(bytecode.functions[0].local_slot_types,(Type.INT,)*3)
        self.assertEqual(bytecode.functions[1].local_slot_types,())
        self.assertEqual(bytecode.functions[1].code.count(bytes([Op.DUP])),2)
        self.assertEqual(execute(bytecode).exit_code,7)

    def test_non_stackable_repeated_register_uses_fall_back_to_spill_slots(self):
        instructions=(
            Instruction('CONST',0,(3,),Type.INT),Instruction('CONST',1,(4,),Type.INT),
            Instruction('ADD',2,(0,1),Type.INT),Instruction('ADD',3,(0,1),Type.INT),
            Instruction('ADD',4,(2,3),Type.INT),
        )
        block=BasicBlock(0,instructions,Terminator('RETURN',(4,)))
        fn=FunctionIR(0,'main',Type.INT,(),(),(block,),0,0,(Type.INT,)*5)
        bytecode=assemble(ModuleIR((fn,)))
        self.assertGreater(len(bytecode.functions[0].local_slot_types),0)
        self.assertEqual(execute(bytecode).exit_code,14)

    def test_recomputation_respects_intervening_local_store(self):
        instructions=(
            Instruction('CONST',0,(3,),Type.INT),Instruction('STORE_SLOT',args=(0,0)),
            Instruction('LOAD_SLOT',1,(0,),Type.INT),Instruction('CONST',2,(4,),Type.INT),
            Instruction('ADD',3,(1,2),Type.INT),Instruction('CONST',4,(9,),Type.INT),
            Instruction('STORE_SLOT',args=(0,4)),Instruction('PRINT',args=(3,)),
            Instruction('MOVE',5,(3,),Type.INT),
        )
        block=BasicBlock(0,instructions,Terminator('RETURN',(5,)))
        fn=FunctionIR(0,'main',Type.INT,(),(Type.INT,),(block,),0,0,(Type.INT,)*6)
        bytecode=assemble(ModuleIR((fn,)))
        self.assertGreater(len(bytecode.functions[0].local_slot_types),1)
        result=execute(bytecode)
        self.assertEqual(result.output,'7\n')
        self.assertEqual(result.exit_code,7)

    def test_reachable_tac_trap_is_not_encoded_as_successful_return(self):
        first=BasicBlock(0,(
            Instruction('CONST',0,(1,),Type.INT),Instruction('CONST',1,(2,),Type.INT),
            Instruction('ADD',2,(0,1),Type.INT),Instruction('ADD',3,(0,1),Type.INT),
        ),Terminator('JUMP',(1,)),successors=(1,))
        trap=BasicBlock(1,(),Terminator('TRAP',('failure',)),predecessors=(0,))
        fn=FunctionIR(0,'main',Type.INT,(),(),(first,trap),0,1,(Type.INT,)*4)
        with self.assertRaisesRegex(BytecodeError,'TRAP terminators'):
            assemble(ModuleIR((fn,)))

    def test_compile_api_assembles_the_returned_optimized_ir(self):
        from dataclasses import replace
        from minilang.bytecode import serialize
        compiled=compile_source('int main(){ bool c=true; if(c) return 5; else return 1/0; }')
        self.assertFalse(compiled.diagnostics)
        from_ir=assemble(replace(compiled.ir,typed_program=None))
        self.assertEqual(serialize(compiled.bytecode),serialize(from_ir))
        self.assertEqual(execute(compiled.bytecode).exit_code,5)

    def test_compile_api_distinguishes_bytecode_limits_from_backend_errors(self):
        with patch('minilang.api.assemble',side_effect=BytecodeLimitError('slot limit')):
            limited=compile_source('int main(){return 0;}','limit.ml')
        self.assertEqual(limited.diagnostics[0].code,'E_BYTECODE_LIMIT')
        self.assertEqual(limited.diagnostics[0].filename,'limit.ml')
        with patch('minilang.api.assemble',side_effect=BytecodeError('invalid TAC')):
            broken=compile_source('int main(){return 0;}','broken.ml')
        self.assertEqual(broken.diagnostics[0].code,'E_BYTECODE_INTERNAL')

    def test_optimized_ir_bytecode_respects_opt_out(self):
        optimized=compile_source('int main(){ return 2+3*4; }',optimize=True)
        baseline=compile_source('int main(){ return 2+3*4; }',optimize=False)
        self.assertNotEqual(optimized.bytecode.functions[-1].code,baseline.bytecode.functions[-1].code)
        self.assertEqual(execute(optimized.bytecode).exit_code,execute(baseline.bytecode).exit_code)

    def test_compile_bytecode_is_deterministic(self):
        source='int main(){ print("stable"); return 0; }'
        first=compile_source(source,filename='stable.ml')
        second=compile_source(source,filename='stable.ml')
        self.assertEqual(serialize(first.bytecode),serialize(second.bytecode))

if __name__=='__main__': unittest.main()
