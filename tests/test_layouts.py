import unittest
from homeprint import layouts, recipients
from homeprint.templates import receipt,preview
from homeprint.pdfprint import make_pdf
class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.c={'recipients':{'a':{'name':'A','layout':{'icon_mm':16,'position':'above','show_text':False}},'b':'B'},'rules':[]}
        self.m={'title':'Morning','recipient':'a','items':[{'type':'task','text':'Make your bed','checkbox':True,'icons':['bed']},{'type':'event','text':'Class','time':'09:00','icons':['calendar']},{'type':'task','text':'Unknown task','icons':[]}]}
    def test_layout_isolated(self):
        self.assertEqual(layouts.for_document(self.c,self.m)['icon_mm'],16)
        self.assertEqual(layouts.for_document(self.c,dict(self.m,recipient='b')),layouts.DEFAULT)
        self.assertEqual(layouts.for_document(self.c,dict(self.m,atomic=True)),layouts.DEFAULT)
    def test_picture_mode_keeps_essential_text(self):
        r=receipt(self.m,self.c); rows={x['index']:x for x in r['rows']}
        self.assertEqual(rows[0]['lines'],[])
        self.assertIn('Class',rows[1]['lines'][0])
        self.assertIn('Unknown task',rows[2]['lines'][0])
        self.assertIn('layout-above',preview(self.m,self.c))
    def test_pdf_mixed_layouts(self):
        self.assertTrue(make_pdf([self.m,dict(self.m,recipient='b')],self.c).startswith(b'%PDF'))
    def test_validation(self):
        for value in ({'icon_mm':100},{'show_text':'false'},{'position':'bad'}):
            with self.assertRaises(ValueError):layouts.normalize(value)
    def test_editor(self):
        self.assertIn('layout-sample',recipients.view(self.c))
        self.assertIn('/layouts.js',recipients.view(self.c))
