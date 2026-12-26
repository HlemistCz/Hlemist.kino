"""Offline regression tests for profile administration and retention."""
import ast
import json
from pathlib import Path
import tempfile
import sys
import types
import unittest

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import profiles, parental

class Administration(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=self.temp.name
        self.a=profiles.create(self.root,"Divák",profiles.MAIN)

    def test_rename_keeps_id_and_data(self):
        f=Path(profiles.personal_path(self.root,self.a,"history.json"))
        f.write_text('[{"q":"test"}]')
        profiles.rename(self.root,profiles.MAIN,self.a,"Marek")
        self.assertEqual(profiles.load(self.root)["profiles"][1]["name"],"Marek")
        self.assertEqual(f.read_text(),'[{"q":"test"}]')

    def test_invalid_duplicate_name(self):
        for name in ("Hlavní","[COLOR red]","", "x"*25):
            with self.assertRaises(ValueError):
                profiles.rename(self.root,profiles.MAIN,self.a,name)

    def test_archive_and_restore_same_id(self):
        f=Path(profiles.personal_path(self.root,self.a,"mylist.json"))
        f.write_text('[{"title":"Test"}]')
        profiles.archive(self.root,profiles.MAIN,self.a)
        self.assertEqual(len(profiles.load(self.root)["profiles"]),1)
        self.assertTrue(f.exists())
        with self.assertRaises(ValueError):
            profiles.switch(self.root,self.a,profiles.MAIN)
        profiles.restore(self.root,profiles.MAIN,self.a)
        self.assertEqual(profiles.personal_path(self.root,self.a,"mylist.json"),str(f))
        self.assertEqual(f.read_text(),'[{"title":"Test"}]')

    def test_cannot_archive_main_or_active(self):
        with self.assertRaises(ValueError): profiles.archive(self.root,profiles.MAIN,profiles.MAIN)
        profiles.switch(self.root,self.a,profiles.MAIN)
        with self.assertRaises(ValueError): profiles.archive(self.root,self.a,self.a)
        with self.assertRaises(ValueError): profiles.archive(self.root,self.a,profiles.MAIN)

    def test_duplicate_archived_name_reserved(self):
        profiles.archive(self.root,profiles.MAIN,self.a)
        with self.assertRaises(ValueError): profiles.create(self.root,"DIVÁK",profiles.MAIN)

    def test_restore_with_full_list(self):
        profiles.archive(self.root,profiles.MAIN,self.a)
        for i in range(profiles.MAX_PROFILES-1):
            profiles.create(self.root,"User%d"%i,profiles.MAIN)
        with self.assertRaises(ValueError): profiles.restore(self.root,profiles.MAIN,self.a)
        self.assertEqual(profiles.load(self.root)["archived"][0]["id"],self.a)

    def test_child_archive_requires_pin_and_preserves_approvals(self):
        pin="817392"
        child=profiles.create(self.root,"Dítě",profiles.MAIN,child=True,pin=pin)
        profiles.add_approval(self.root,profiles.MAIN,child,"Film","webshare://Example1",pin)
        with self.assertRaises(ValueError): profiles.archive(self.root,profiles.MAIN,child,"000000")
        profiles.archive(self.root,profiles.MAIN,child,pin)
        self.assertTrue(profiles.load(self.root)["archived"][0]["child"])
        profiles.restore(self.root,profiles.MAIN,child,pin)
        self.assertEqual(profiles.approvals(self.root,child)[0]["src"],"webshare://Example1")

    def test_change_pin_replaces_old(self):
        old,new="817392","763821"
        child=profiles.create(self.root,"Dítě",profiles.MAIN,child=True,pin=old)
        with self.assertRaises(ValueError): profiles.change_pin(self.root,profiles.MAIN,"000000",new)
        profiles.change_pin(self.root,profiles.MAIN,old,new)
        profiles.switch(self.root,child,profiles.MAIN)
        with self.assertRaises(ValueError): profiles.switch(self.root,profiles.MAIN,child,old)
        profiles.switch(self.root,profiles.MAIN,child,new)
        raw=(Path(self.root)/"hk-profiles.json").read_text()
        self.assertNotIn(old,raw)
        self.assertNotIn(new,raw)

    def test_child_cannot_manage(self):
        pin="817392"
        child=profiles.create(self.root,"Dítě",profiles.MAIN,child=True,pin=pin)
        profiles.switch(self.root,child,profiles.MAIN)
        for func,args in [(profiles.rename,(self.root,child,self.a,"X",pin)),
                          (profiles.archive,(self.root,child,self.a,pin)),
                          (profiles.restore,(self.root,child,self.a,pin)),
                          (profiles.change_pin,(self.root,child,pin,"999999"))]:
            with self.assertRaises(ValueError): func(*args)
        self.assertFalse(parental.child_route("profile_admin"))

    def test_corrupt_archive_fails_closed(self):
        profiles.archive(self.root,profiles.MAIN,self.a)
        state=profiles.load(self.root)
        state["archived"].append(state["profiles"][0])
        (Path(self.root)/"hk-profiles.json").write_text(json.dumps(state))
        with self.assertRaises(ValueError): profiles.load(self.root)

    def test_native_dialog_admin_entry(self):
        tree=ast.parse((ROOT/"default.py").read_text())
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="manage_profiles_dialog"]
        result=[]
        dlg=types.SimpleNamespace(select=lambda title,labels,**kw:labels.index("Správa profilů a PINu"))
        ns=dict(xbmcgui=types.SimpleNamespace(Dialog=lambda:dlg),profiles=profiles,
                _profile_root=lambda:self.root,ACTIVE_PROFILE=profiles.MAIN,profile_admin_dialog=lambda:result.append(True))
        exec(compile(ast.Module(body=nodes,type_ignores=[]),"default.py","exec"),ns)
        self.assertFalse(ns["manage_profiles_dialog"]())
        self.assertEqual(result,[True])

if __name__=="__main__":
    unittest.main()
