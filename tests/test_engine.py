import json,unittest
from pathlib import Path
from homeprint.engine import evaluate
class Tests(unittest.TestCase):
 def test_thursday(self):
  c=json.loads(Path('examples/config.json').read_text()); m=evaluate(c,'2026-12-31','older_child',[{'id':'1','title':'Viola lesson','start':'2026-12-31T10:00:00-05:00'}]); self.assertEqual(sum(x['text']=='Bring viola' for x in m['items']),1); self.assertTrue(any(x.get('ready_by')=='09:30' for x in m['items']))
 def test_other_child(self):
  c=json.loads(Path('examples/config.json').read_text()); self.assertFalse(any(x['text']=='Bring viola' for x in evaluate(c,'2026-12-31','younger_child',[])['items']))
