"""Offline checks for every 0.4.8.1 profile entry point."""
import ast
import pathlib
import sys
import types
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import profiles
tree = ast.parse((ROOT/"default.py").read_text())
nodes = [n for n in tree.body if isinstance(n,ast.FunctionDef)
         and n.name in ("setup_wizard","manage_profiles_dialog","open_profile_home")]
code = compile(ast.Module(body=nodes,type_ignores=[]),"default.py","exec")

class UI(unittest.TestCase):
    def setUp(self):
        self.selection=0
        self.calls=[]
        self.rows=[{"id":"main","name":"Hlavní"},{"id":"a","name":"Druhý"}]
        self.dialog=types.SimpleNamespace(select=self.select,ok=lambda *a: self.calls.append(("error",a)))
        self.ns=dict(xbmcgui=types.SimpleNamespace(Dialog=lambda:self.dialog),
                     profiles=types.SimpleNamespace(load=lambda _:{"profiles":self.rows,"active":"main"},MAX_PROFILES=8),
                     _profile_root=lambda:"unused",ACTIVE_PROFILE="main",
                     change_profile=lambda *a,**kw: self.calls.append((a,kw)) or True,
                     ADDON=types.SimpleNamespace(openSettings=lambda:self.calls.append("settings")),
                     check_sources=lambda: self.calls.append("check"),
                     show_help=lambda:self.calls.append("help"),
                     setup_path=lambda:"setup",atomic_json=lambda *a:self.calls.append("done"))
        exec(code,self.ns)
    def select(self,title,labels,**kw):
        self.labels=labels
        return self.selection
    def test_select_existing(self):
        self.selection=1
        self.assertTrue(self.ns["manage_profiles_dialog"]())
        self.assertEqual(self.calls,[(({"viewer":"a"},),{"navigate":False})])
        self.assertIn("aktivní",self.labels[0])
    def test_create(self):
        self.selection=2
        self.assertTrue(self.ns["manage_profiles_dialog"]())
        self.assertEqual(self.calls,[(({},),{"create":True,"navigate":False})])
    def test_cancel_or_active(self):
        for i in (-1,0):
            self.selection=i
            self.assertFalse(self.ns["manage_profiles_dialog"]())
        self.assertEqual(self.calls,[])
    def test_wizard(self):
        self.selection=2
        self.ns["manage_profiles_dialog"]=lambda:True
        self.assertEqual(self.ns["setup_wizard"](),"profile_changed")
        self.assertIn("Rodinné profily",self.labels[2])
        self.selection=3
        self.ns["setup_wizard"]()
        self.selection=4
        self.ns["setup_wizard"]()
        self.assertEqual(self.calls,["help","done"])
    def test_settings_xml_and_strings(self):
        cat=ET.parse(ROOT/"resources/settings.xml").find(".//category[@id='profiles']")
        self.assertIsNotNone(cat)
        action=cat.find(".//setting[@id='profile_manage']")
        self.assertIn("action=profile_manage",action.findtext("data"))
        self.assertEqual(action.findtext("control/close"),"true")
        for lng in ("cs_cz","en_gb"):
            po=(ROOT/"resources/language"/("resource.language."+lng)/"strings.po").read_text()
            for id in range(30055,30059):
                self.assertEqual(po.count('msgctxt "#%d"'%id),1)
    def test_native_action_allowed_no_viewer(self):
        self.assertTrue(profiles.route_allowed("abc",None,"profile_manage"))
        self.assertTrue(profiles.route_allowed("abc",None,"check_sources"))
        self.assertFalse(profiles.route_allowed("abc",None,"profile_switch"))
        self.assertFalse(profiles.route_allowed("abc","main","profile_manage"))
    def test_bundled_documentation_matches_release(self):
        import xml.etree.ElementTree as ET
        version = ET.parse(ROOT / "addon.xml").getroot().get("version")
        if tuple(map(int, version.split("."))) < (0, 5, 2, 5):
            self.skipTest("Unified guides introduced in 0.5.2.5")
        help_text = (ROOT / "resources/help_cs.txt").read_text(encoding="utf-8")
        readme = (ROOT / "README.txt").read_text(encoding="utf-8")
        self.assertIn(version, help_text.splitlines()[0])
        self.assertTrue(readme.startswith(help_text))
        self.assertNotRegex(help_text, r"\bRC\b")
        self.assertIn("Fronta stahování", help_text)

    def test_help(self):
        content=(ROOT/"resources/help_cs.txt").read_text()
        self.assertIn("Rodinné profily",content)
        self.assertIn("Průvodci nastavením",content)
        self.assertIn("automatické věkové hodnocení není součástí této beta funkce",content)

if __name__=="__main__":
    unittest.main()
