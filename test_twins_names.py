"""Regression checks for twins.py and functions that have a name of their own.

  python -I -m unittest discover -s tools -p test_twins_names.py

a function without eight hex digits in its symbol was taken for a file's static initializer: its
source was tried unchanged, and a twin that matched it was written under the parent's name. a
free function with a name now hands on its source under the twin's placeholder, a member of a
named class hands on nothing, a static initializer works as before. the sources are made up, in a
temporary folder: no compiler and no game's files. FIX tests fail on the code before the change;
PINNED tests hold what must stay.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
import twins


class Names(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        p = patch.object(config, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)

    def make(self, symbol, text, where="DllA:0x00000100", d_values=(), todo=("DllA", 0x200, [])):
        (self.root / "a.cpp").write_text(text, encoding="utf-8")
        module, _, off = where.rpartition(":")
        parent = {"symbol": symbol, "source": "a.cpp", "where": where}
        return twins.candidate(parent, (module or "code.bin", int(off, 16), list(d_values)), todo)

    def test_fix_named_function_gets_the_twins_own_placeholder_and_values(self):
        c = self.make("ScrCmd_GetDay", '#include "types.h"\nu32 f_DllA_00000010(u32);\nu32 ScrCmd_GetDay();\n\n'
                      "//! DllA:0x00000100 ScrCmd_GetDay\nu32 ScrCmd_GetDay() {\n    return f_DllA_00000010(5);\n}\n",
                      d_values=[0x10, 5], todo=("DllA", 0x200, [0x20, 7]))
        self.assertEqual(c[2:4], ("DllA:0x00000200", "f_DllA_00000200"))
        self.assertFalse(c[6])
        self.assertIn("u32 f_DllA_00000200() {\n    return f_DllA_00000020(7);", c[5])
        self.assertIn("u32 f_DllA_00000200();", c[4])
        self.assertNotIn("ScrCmd", "".join(c[4]) + c[5])

    def test_fix_identical_twin_does_not_take_the_name(self):
        c = self.make("ScrCmd_End", "//! DllA:0x00000100 ScrCmd_End\nu32 ScrCmd_End() { return 0; }\n")
        self.assertEqual(c[3], "f_DllA_00000200")
        self.assertIn("u32 f_DllA_00000200()", c[5])

    def test_fix_name_with_an_address_in_it(self):
        c = self.make("ScrCmd_Get_00051BA4", "//! DllA:0x00000100 ScrCmd_Get_00051BA4\nu32 ScrCmd_Get_00051BA4() { return 0; }\n")
        self.assertIn("u32 f_DllA_00000200()", c[5])

    def test_fix_class_after_a_struct(self):
        self.assertIsNone(self.make("f_DllA_00000100", "//! DllA:0x00000100 f_DllA_00000100\nstruct S { int a; };\n"
                                    "void app::Scene::f_DllA_00000100() {}\n"))

    def test_fix_mangled_free_function(self):
        c = self.make("_Z4StepPv", "//! 0x00000100 _Z4StepPv\nvoid Step(void* p) { sub_00000010(p); }\n",
                      where="0x00000100", d_values=[0x10], todo=("code.bin", 0x200, [0x30]))
        self.assertEqual(c[3], "sub_00000200")
        self.assertIn("void sub_00000200(void* p) { sub_00000030(p); }", c[5])

    def test_fix_member_of_a_named_class_hands_on_nothing(self):
        for symbol, line in (("5field10RailSystemD0Ev", "field::RailSystem::~RailSystem() {}"),
                             ("_ZN5field10RailSystem4StepEv", "void field::RailSystem::Step() {}"),
                             ("Step", "void field::RailSystem::Step() {}"),
                             ("_Z4StepIiEvT_", "template <> void Step<int>(int) {}")):
            self.assertIsNone(self.make(symbol, f"//! DllA:0x00000100 {symbol}\n{line}\n"), symbol)

    def test_fix_named_function_between_the_executable_and_a_module(self):
        self.assertIsNone(self.make("ScrCmd_End", "//! DllA:0x00000100 ScrCmd_End\nu32 ScrCmd_End() { return 0; }\n",
                                    todo=("code.bin", 0x200, [])))

    def test_fix_placeholder_member_of_a_named_class_hands_on_nothing(self):
        text = "//! DllA:0x00000100 {0}\nvoid app::Scene::f_DllA_00000100() {{}}\n"
        symbol = "_ZN3app5Scene15f_DllA_00000100Ev"
        self.assertIsNone(self.make(symbol, text.format(symbol)))
        self.assertIsNone(self.make("f_DllA_00000100", text.format("f_DllA_00000100")))
        self.assertIsNone(self.make(symbol, f"//! DllA:0x00000100 {symbol}\nvoid f_DllA_00000100() {{}}\n"))

    def test_pinned_placeholder_member_of_an_unknown_class(self):
        c = self.make("f_DllA_00000100", "//! DllA:0x00000100 f_DllA_00000100\nvoid Unk_A::f_DllA_00000100() {}\n")
        self.assertIn("void Unk_A::f_DllA_00000200() {}", c[5])

    def test_pinned_placeholder_parent(self):
        c = self.make("f_DllA_00000100", "//! DllA:0x00000100 f_DllA_00000100\nu32 f_DllA_00000100() { return 5; }\n",
                      d_values=[5], todo=("DllB", 0x200, [6]))
        self.assertEqual(c[3], "f_DllB_00000200")
        self.assertIn("u32 f_DllB_00000200() { return 6; }", c[5])

    def test_fix_values_that_disagree(self):
        self.assertIsNone(self.make("ScrCmd_End", "//! DllA:0x00000100 ScrCmd_End\nu32 ScrCmd_End() { return 5; }\n",
                                    d_values=[5, 5], todo=("DllA", 0x200, [6, 7])))

    def test_pinned_static_initializer_keeps_its_symbol_and_source(self):
        c = self.make("__sti__", '#include "a.h"\n//! 0x00000100 __sti__\nstatic A a(5);\n', where="0x00000100",
                      d_values=[5], todo=("DllA", 0x200, [6]))
        self.assertEqual((c[3], c[6]), ("__sti__", True))
        self.assertIn("static A a(5);", c[5])


if __name__ == "__main__":
    unittest.main()
