import csv, unittest, tempfile, statistics
from pathlib import Path
from math import dist, log10
from algorithms import rssi_core as e
from scripts import reference

class Verification(unittest.TestCase):
    def test_geometry(self):
        self.assertEqual(e.xyz(0,0,0),(6378137.,0.,0.))
        self.assertAlmostEqual(dist(e.xyz(68,20,0),e.xyz(68,20,27000)),27000,5)
    def test_profile(self):
        for t,h in [(0,0),(5400,27000),(10800,27000),(12600,0)]:
            self.assertAlmostEqual(reference.flight(t)[2],h,5)
    def test_rejections(self):
        r,_=reference.simulate('straight',0)
        self.assertEqual(e.fit(r,True)[0],'axis_track')
        self.assertEqual(e.fit(r[:7],False)[0],'warmup')
    def test_ideal(self):
        r,q=reference.simulate('calibrated',0)
        ideal=[(*v[:5],-60-20*log10(dist(e.xyz(*v[2:5]),e.ground(q))/1000),1) for v in r]
        a=e.fit(ideal,False)
        self.assertEqual(a,e.fit(ideal,True))
        self.assertLess(dist(a[1],q),50)
        self.assertAlmostEqual(a[2],-60,2)
    def test_csv(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.csv'
            for data in ['S,0,68,21,1,nan,1','S,0,68,21,1,-85,0','S,0,68,21,1,-85,1\nS,0,68,21,1,-86,1']:
                p.write_text(','.join(e.FIELDS)+'\n'+data)
                with self.assertRaises(ValueError):
                    e.load_rows(p)
    def test_repeat(self):
        self.assertEqual(reference.simulate('mismatch',7),reference.simulate('mismatch',7))
    def test_window(self):
        r,_=reference.simulate('calibrated',0)
        result=list(e.replay({'S1':r[:10]},8))
        self.assertEqual(len(result),20)
        self.assertEqual(result[-1][2],8)
        self.assertEqual(result[-1][1],r[9][1])

if __name__=='__main__':
    unittest.main()
