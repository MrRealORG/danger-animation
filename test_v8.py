import unittest,json
from pathlib import Path
import clock8,danger8,timeline7

class Preview(unittest.TestCase):
    def test_clock(self):
        for i in range(-1,102):
            u=i/100;x=max(0,min(1,u))
            self.assertAlmostEqual(timeline7.easing('settle',u),x**3*(6*x*x-15*x+10),delta=2e-6)
        self.assertEqual([clock8.hit(t,2,4) for t in (1,2,4,6)],[0,1,.125,0])
    def test_mutable_handles(self):
        handles=[0,0,1,1]
        self.assertAlmostEqual(timeline7.bezier(.5,handles),.5)
        handles[1]=1
        self.assertGreater(timeline7.bezier(.5,handles),.5)
    def test_plan(self):
        plan=danger8.options()['example']
        self.assertEqual(danger8.direct(plan),(Path(__file__).parent/'scenes/v8/reaction.d7').read_text())
        for beats in [[],[[1,'calm',0,40]],[[0,'calm',0,40],[0,'smirk',0,40]],[[0,'smirk',0,120]]]:
            with self.assertRaises(ValueError):danger8.direct(dict(plan,beats=beats))
