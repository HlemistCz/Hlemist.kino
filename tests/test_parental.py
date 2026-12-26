"""Offline child-mode control and routing regression tests."""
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

class Parental(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=self.temp.name
        self.pin="814392"
        self.child=profiles.create(self.root,"Dítě",profiles.MAIN,child=True,pin=self.pin)
    def approve(self,src="webshare://Example123"):
        profiles.add_approval(self.root,profiles.MAIN,self.child,"Vhodný pořad",src,self.pin)
        return profiles.approvals(self.root,self.child)[-1]["id"]
    def enter(self):
        profiles.switch(self.root,self.child,profiles.MAIN)
    def test_hash_and_salt(self):
        raw=(Path(self.root)/"hk-profiles.json").read_text()
        self.assertNotIn(self.pin,raw)
        state=json.loads(raw)
        self.assertTrue(parental.valid_record(state["parent_pin"]))
        self.assertNotEqual(parental.make_pin(self.pin)["digest"],state["parent_pin"]["digest"])
    def test_exit_wrong_then_correct(self):
        self.enter()
        with self.assertRaises(ValueError):
            profiles.switch(self.root,profiles.MAIN,self.child,pin="000000")
        self.assertEqual(profiles.active(self.root),self.child)
        profiles.switch(self.root,profiles.MAIN,self.child,pin=self.pin)
        self.assertEqual(profiles.active(self.root),profiles.MAIN)
    def test_persistent_rate_limit(self):
        self.enter()
        for _ in range(5):
            with self.assertRaises(ValueError):
                profiles.switch(self.root,profiles.MAIN,self.child,pin="000000")
        self.assertGreater(profiles.load(self.root)["parent_pin"]["locked_until"],0)
        with self.assertRaises(ValueError):
            profiles.switch(self.root,profiles.MAIN,self.child,pin=self.pin)
        self.assertEqual(profiles.active(self.root),self.child)
    def test_new_child_empty_and_existing_main_preserved(self):
        f=Path(self.root)/"history.json"
        f.write_text("[]")
        self.assertEqual(profiles.approvals(self.root,self.child),[])
        self.assertTrue(f.exists())
        self.enter()
        self.assertNotEqual(profiles.personal_path(self.root,self.child,"history.json"),str(f))
    def test_allow_only_stable_source(self):
        for src in ("https://example.invalid/video","webshare://a?token=123","webshare://x|Cookie=secret","hellspy://x/y","file:///tmp/x"):
            self.assertFalse(parental.source_allowed(src))
        self.assertTrue(parental.source_allowed("webshare://Example123"))
        self.assertTrue(parental.source_allowed("hellspy://123/ABC4"))
    def test_child_cannot_create_or_approve_or_remove(self):
        approved=self.approve()
        self.enter()
        for f,args in [
            (profiles.create,(self.root,"Parent",self.child)),
            (profiles.add_approval,(self.root,self.child,self.child,"x","webshare://Other123",self.pin)),
            (profiles.remove_approval,(self.root,self.child,self.child,approved,self.pin))]:
            with self.assertRaises(ValueError): f(*args)
    def test_approval_scope(self):
        approved=self.approve()
        other=profiles.create(self.root,"Druhé",profiles.MAIN,child=True,pin=self.pin)
        profiles.switch(self.root,other,profiles.MAIN)
        with self.assertRaises(ValueError):
            profiles.approved_play(self.root,other,approved)
    def test_revoke(self):
        approved=self.approve()
        profiles.remove_approval(self.root,profiles.MAIN,self.child,approved,self.pin)
        self.enter()
        with self.assertRaises(ValueError):
            profiles.approved_play(self.root,self.child,approved)
    def test_raw_route_blocked_and_approval_only(self):
        approved=self.approve()
        self.enter()
        t=ast.parse((ROOT/"default.py").read_text())
        nodes=[n for n in t.body if isinstance(n,ast.FunctionDef) and n.name=="child_dispatch"]
        calls=[]
        xbmcplugin=types.SimpleNamespace(setResolvedUrl=lambda *a:calls.append(("resolved",a[1])),
            endOfDirectory=lambda *a,**k:calls.append(("directory",k)))
        ns=dict(profiles=profiles,parental=parental,ACTIVE_PROFILE=self.child,_profile_root=lambda:self.root,
                xbmcplugin=xbmcplugin,xbmcgui=types.SimpleNamespace(ListItem=lambda:None),HANDLE=1,
                play_item=lambda p,child=False:calls.append(("play",p,child)))
        exec(compile(ast.Module(body=nodes,type_ignores=[]),"default.py","exec"),ns)
        dispatch=ns["child_dispatch"]
        for action in ("play","search","series_search","settings","profile_manage","profile_switch","kids_create","kids_approve","kids_manage","continue","watched","history","mylist","result_filter","probe","check_sources","info","featured","setup_menu","tv_episodes"):
            dispatch({"action":action,"_viewer":self.child,"src":"webshare://FORGED"})
        self.assertFalse(any(c[0]=="play" for c in calls))
        calls.clear()
        dispatch({"action":"kids_play","_viewer":self.child,"approved":approved,
                  "src":"webshare://FORGED","name":"FORGED","q":"FORGED","next_q":"FORGED"})
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0][1]["src"],"webshare://Example123")
        self.assertEqual(calls[0][1]["section"],"kids")
        self.assertNotIn("next_q",calls[0][1])
        self.assertTrue(calls[0][2])
    def test_corrupted_parent_config_fails_closed(self):
        file=Path(self.root)/"hk-profiles.json"
        state=json.loads(file.read_text())
        del state["parent_pin"]
        file.write_text(json.dumps(state))
        with self.assertRaises(ValueError): profiles.load(self.root)
    def test_child_to_child_needs_pin(self):
        other=profiles.create(self.root,"Druhé",profiles.MAIN,child=True,pin=self.pin)
        self.enter()
        with self.assertRaises(ValueError): profiles.switch(self.root,other,self.child)
    def test_no_unknown_route(self):
        for action in ("","home","kids_play","kids_exit"):
            self.assertTrue(parental.child_route(action))
        self.assertFalse(parental.child_route("profile_manage"))
        self.assertFalse(parental.child_route("unknown"))

if __name__=="__main__":
    unittest.main()
