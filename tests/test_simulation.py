import unittest
from datetime import date
from homeprint.simulation import simulate
class Simulation(unittest.TestCase):
    def test_next_saturday(self):
        c={'recipients':{'a':'Alex','b':'Bob'},'groups':{},'rules':[{'id':'daily','outputs':[{'text':'Brush teeth'}]},{'id':'sat','condition':{'type':'weekday','days':[5]},'outputs':[{'text':'Laundry'}]}]}
        result=simulate(c,'sat',today=date(2026,12,28))
        self.assertIn('January 02, 2027',result['message'])
        self.assertEqual(result['html'].count('Brush teeth'),2)
        self.assertEqual(result['html'].count('Laundry'),2)
    def test_disabled(self):
        c={'recipients':{'a':'Alex'},'rules':[{'id':'x','enabled':False,'outputs':[]}]}
        self.assertIn('No matching',simulate(c,'x')['message'])
