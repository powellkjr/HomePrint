import unittest
from homeprint.missions import change, view
from homeprint.importer import plan
from homeprint.preview_page import controls
class Preview34(unittest.TestCase):
    def setUp(self):self.c={'recipients':{'a':'A'},'rules':[],'missions':{'morning':'Morning','night':'Night','extra':'Extra'}}
    def test_delete(self):
        f={'op':['delete'],'id':['extra']}
        self.assertNotIn('extra',change(self.c,f)['missions'])
        with self.assertRaises(ValueError):change(self.c,f,{'cal':{'missions':['extra']}})
        with self.assertRaises(ValueError):change(self.c,{'op':['delete'],'id':['morning']})
        self.assertIn('Delete',view(self.c))
    def test_bulk(self):
        p={'schema_version':'1.0','type':'homeprint_package','tickets':[{'id':'one','title':'Clean','estimate_minutes':15},{'id':'two','title':'Read','estimate_minutes':20}]}
        c,_=plan(self.c,p);self.assertEqual(len(c['tickets']),2);self.assertEqual(c['tickets'][1]['estimate_minutes'],20)
    def test_controls(self):
        h=controls(self.c,'2026-12-27','','');self.assertIn('/preview-fragment',h);self.assertIn('NEXT',h)
