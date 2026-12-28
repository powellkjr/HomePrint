import unittest
from homeprint import locations, importer
class LocationGroups(unittest.TestCase):
    def test_migration_and_crud(self):
        c={'recipients':{},'rules':[],'locations':{'house':{'name':'House'},'kitchen':{'name':'Kitchen','kind':'room','parent':'house'}}}
        c=locations.migrate(c)
        self.assertEqual(c['location_groups']['legacy_house']['members'],['kitchen'])
        self.assertNotIn('parent',c['locations']['kitchen'])
        c=locations.change(c,{'op':['group'],'name':['Downstairs'],'members':['kitchen']})
        self.assertEqual(len(c['location_groups']),2)
        with self.assertRaises(ValueError):locations.change(c,{'op':['delete'],'id':['kitchen']})
        self.assertEqual(importer.export(c)['location_groups'],c['location_groups'])
        self.assertEqual(locations.view(c).count('<form class="panel"'),2)
        self.assertEqual(locations.migrate(c),c)
