import unittest, queue, threading, tempfile, zipfile, json
from pathlib import Path
from studio import experiment as e
from studio import mission
from scripts import reference

class Checks(unittest.TestCase):
    def run_model(self,cfg):
        q=queue.Queue()
        e.work(cfg,False,q,threading.Event())
        kind,d=list(q.queue)[-1]
        self.assertEqual(kind,'done',d if kind=='error' else '')
        return d

    def test_profiles(self):
        for name,profile in mission.profiles().items():
            cfg=dict(profile,parameters=e.DEFAULT|profile['parameters'],methods=[],track='BX profile',radio='Log distance')
            d=self.run_model(cfg)
            self.assertFalse(d['records'])
            self.assertTrue(d['rows'])
            self.assertGreater(max(r[3] for r in d['frames']),25)
            self.assertAlmostEqual(d['systems']['Power']['Energy budget · Wh'][-1],
                d['frames'][-1][0]*19.2/3600,3)
            for vals in d['systems'].values():
                for v in vals.values(): self.assertEqual(len(v),len(d['frames']))

    def test_outage(self):
        p=e.DEFAULT|dict(linkStart=120.,linkTime=600.)
        f=e.scenario(p,'Analytic','Log distance')[0]
        a=mission.datalink(f,p)
        b=mission.datalink(f,p|dict(linkTime=0))
        self.assertEqual(a['Recorded · MB'],b['Recorded · MB'])
        self.assertGreater(max(a['E-link queue · kB']),max(b['E-link queue · kB']))
        self.assertEqual(a['E-link queue · kB'][-1],0)

    def test_import_and_export(self):
        sample=(e.echo.BASE/'examples/calibrated-00.csv').read_text()
        cfg=dict(parameters=e.DEFAULT|dict(window=32),csv=sample,station='S1',methods=['WLS'],track='Analytic',radio='Log distance',schema=1)
        d=self.run_model(cfg)
        self.assertEqual(list(e.summary(d))[0][1],22)
        self.assertTrue(all(r[-2] is None for r in d['records']))
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'archive.zip'
            e.save(out,d)
            with zipfile.ZipFile(out) as z:
                self.assertIsNone(z.testzip())
                self.assertNotIn("report.html", z.namelist())
                for key in ['studio/mission.py','studio/display.py','studio/web/hardware.js','studio/assets/land.geojson','subsystems.json']:
                    self.assertIn(key,z.namelist())
                self.assertEqual(json.loads(z.read('subsystems.json')),d['systems'])

    def test_legacy(self):
        old={k:v for k,v in e.DEFAULT.items() if k not in {x[0] for x in mission.SETTINGS}}
        self.assertEqual(e.validate(old),e.DEFAULT)
        for label,case in zip(e.PRESETS,['calibrated','inverted','mismatch','straight']):
            rows=e.scenario(e.DEFAULT|e.PRESETS[label],'Analytic','Log distance')[1]
            ref=reference.simulate(case,0)[0]
            self.assertEqual(len(rows),len(ref))
            for a,b in zip(rows,ref):
                for i,j in zip(a[1:],b[1:]): self.assertAlmostEqual(i,j,6)

if __name__=='__main__':unittest.main()
