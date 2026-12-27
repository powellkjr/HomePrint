import unittest, json
from pathlib import Path
from homeprint.recipients import change,name,enabled,view
class Recipients(unittest.TestCase):
    def setUp(self): self.c=json.loads(Path('examples/config.json').read_text())
    def test_edit(self):
        change(self.c,{'op':['recipient'],'id':['older_child'],'name':['New name'],'groups':['all_children']})
        self.assertEqual(name(self.c,'older_child'),'New name'); self.assertFalse(enabled(self.c,'older_child')); self.assertIn('New name',view(self.c))
    def test_delete_guard(self):
        with self.assertRaises(ValueError): change(self.c,{'op':['delete_recipient'],'id':['older_child']})
    def test_group(self):
        change(self.c,{'op':['group'],'id':['new_group'],'new':['1'],'members':['older_child']}); self.assertEqual(self.c['groups']['new_group'],['older_child'])
