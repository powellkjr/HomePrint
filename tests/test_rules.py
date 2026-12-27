import unittest,json
from pathlib import Path
from homeprint.rules import change,validate,view
class Rules(unittest.TestCase):
    def setUp(self):self.c=json.loads(Path('examples/config.json').read_text())
    def test_existing(self):validate(self.c);self.assertIn('Visual rule editor',view(self.c))
    def test_add(self):
        r={'id':'new','condition':{'all':[{'type':'weekday','days':[3]},{'not':{'type':'calendar','contains':'holiday'}}]},'outputs':[{'text':'Test'}]}
        n=change(self.c,{'rule':[json.dumps(r)]});self.assertEqual(n['rules'][-1],r);self.assertNotEqual(n,self.c)
    def test_cycle(self):
        with self.assertRaises(ValueError):change(self.c,{'rule':[json.dumps({'id':'new','trigger_rules':['new']})]})
