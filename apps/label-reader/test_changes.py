"""Checks for changes.py that need no network: python apps/label-reader/test_changes.py"""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import changes as c


class Kinds(unittest.TestCase):
    def test_us(self):
        self.assertEqual(c.classify_us("Revocation of the Color Additive Listing for Use of Orange B on Casings"), "banned")
        self.assertEqual(c.classify_us("Listing of Color Additives Exempt From Certification; Spirulina Extract"), "permitted")
        self.assertEqual(c.classify_us("Food Additives Permitted for Direct Addition; Increase in maximum level of X"), "limit")
        self.assertEqual(c.classify_us("Something else about the food supply"), "changed")
        # a word like "removal" without a listing or additive is not a ban
        self.assertEqual(c.classify_us("Removal of obsolete form numbers"), "changed")

    def test_eu(self):
        self.assertEqual(c.classify_eu("Regulation amending Regulation (EC) No 1333/2008 as regards the withdrawal of the authorisation of E 171", "32008R1333"), "banned")
        self.assertEqual(c.classify_eu("Regulation amending Annex II as regards the use of sorbic acid (E 200) in foods", "32008R1333"), "limit")
        self.assertEqual(c.classify_eu("Regulation amending Annex I to Regulation (EC) No 1334/2008 as regards the inclusion of X", "32008R1334"), "permitted")
        self.assertEqual(c.classify_eu("Regulation amending Annex III to Regulation (EC) No 1223/2009", "32009R1223"), "limit")
        # Annex II of the cosmetics regulation could add or remove an entry: the title does not say, so it stays "changed"
        self.assertEqual(c.classify_eu("Regulation amending Annex II to Regulation (EC) No 1223/2009", "32009R1223"), "changed")


class Names(unittest.TestCase):
    def test_eu_names_and_codes(self):
        title = "as regards the use of carrageenan (E 407), locust bean gum (E 410) and guar gum (E 412) in foods"
        self.assertEqual(c.ins_codes(title), ["E407", "E410", "E412"])
        names = c.names_eu(title)
        self.assertIn("carrageenan", names)
        self.assertIn("locust bean gum", names)

    def test_junk_names_are_dropped(self):
        self.assertEqual(c.names_us("Micro-Tracers, Inc.; Response to Objections and Requests for a Public Hearing"), [])
        self.assertEqual(c.names_us("Revocation of the Color Additive Listing for Use of Orange B on Casings"), ["orange b"])



class India(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(c.classify_in("Gazette Notification: use of X is prohibited in Y"), "banned")
        self.assertIsNone(c.classify_in("Final FSS (Prohibition and Restrictions on sales) amendment Regulation"))
        self.assertEqual(c.classify_in("Gazette Notification regarding omission of entry of additive X"), "changed")
        self.assertEqual(c.classify_in("Gazette Notification fixing the maximum limit of Y in Z"), "limit")
        self.assertIsNone(c.classify_in("Gazette Notification of the Food Safety and Standards (Vegan Foods) Amendment Regulations, 2026"))

    def test_parse(self):
        js = 'x=[{title:"Gazette A",date:"05-11-2026",size:"",file:"f.pdf",href:"/docs/food-law/notice-comment/Notification dt 05.11.2026.pdf",commentsUrl:null},{title:"No date",date:"",size:"",file:"f",href:"/docs/a.pdf",commentsUrl:null}]'
        got = c.parse_notices(js)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["date"], "2026-11-05")
        self.assertTrue(got[0]["url"].startswith("https://www.fssai.gov.in/docs/") and " " not in got[0]["url"])


class Confirmed(unittest.TestCase):
    def test_only_clear_titles_are_confirmed(self):
        self.assertTrue(c.confirmed("US", "banned", "Revocation of the Color Additive Listing for Use of Orange B", ["orange b"], []))
        self.assertFalse(c.confirmed("US", "banned", "Revocation of the Color Additive Listing for Use of Orange B; Delay of Effective Date", ["orange b"], []))
        self.assertFalse(c.confirmed("US", "banned", "Revocation of the Color Additive Listing for Use of Orange B", [], []))
        self.assertTrue(c.confirmed("EU", "banned", "Regulation as regards the withdrawal of the authorisation of E 171", [], ["E171"]))
        self.assertFalse(c.confirmed("EU", "limit", "Regulation as regards the use of E 407", [], ["E407"]))
        self.assertFalse(c.confirmed("EU", "changed", "Regulation amending Annex II", [], []))


if __name__ == "__main__":
    unittest.main()
