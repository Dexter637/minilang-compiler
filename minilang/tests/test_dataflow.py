import unittest
from minilang.dataflow import analyze_liveness, solve
from minilang.tac import BasicBlock, FunctionIR, Instruction, Terminator
from minilang.typesys import Type


class DataflowTests(unittest.TestCase):
    def test_liveness_reaches_fixed_point_on_loop(self):
        blocks=(
            BasicBlock(0,(Instruction('CONST',0,(1,),Type.INT),),Terminator('JUMP',(1,)),(),(1,)),
            BasicBlock(1,(Instruction('ADD',1,(0,2),Type.INT),),Terminator('BRANCH',(1,1,2)),(0,1),(1,2)),
            BasicBlock(2,(),Terminator('RETURN',(0,3)),(1,),(3,)),
            BasicBlock(3,(),Terminator('UNREACHABLE'),(2,),()),
        )
        fn=FunctionIR(0,'main',Type.INT,(),(),blocks,0,3,(Type.INT,Type.INT,Type.INT))
        result=analyze_liveness(fn)
        self.assertEqual(result.live_in[1],frozenset({0,2}))
        self.assertIn(0,result.live_out[0])

    def test_generic_forward_solver_converges_on_diamond_and_cycle(self):
        blocks=(
            BasicBlock(0,(),Terminator('BRANCH',(0,1,2)),(),(1,2)),
            BasicBlock(1,(),Terminator('JUMP',(3,)),(0,),(3,)),
            BasicBlock(2,(),Terminator('JUMP',(3,)),(0,),(3,)),
            BasicBlock(3,(),Terminator('BRANCH',(0,3,4)),(1,2,3),(3,4)),
            BasicBlock(4,(),Terminator('UNREACHABLE'),(3,),()),
        )
        fn=FunctionIR(0,'main',Type.VOID,(),(),blocks,0,4,())
        result=solve(fn,direction='forward',boundary=frozenset(),initial=frozenset(),
                     meet=lambda xs:frozenset().union(*xs),transfer=lambda b,x:x|{b.id})
        self.assertEqual(result.out_values[3],frozenset({0,1,2,3}))
        backward=solve(fn,direction='backward',boundary=frozenset(),initial=frozenset(),
                       meet=lambda xs:frozenset().union(*xs),transfer=lambda b,x:x|{b.id})
        self.assertEqual(backward.in_values[0],frozenset(range(5)))


if __name__=='__main__': unittest.main()
