import unittest
from src.data.providers import TsetmcProvider

class MarketWatchNormalizationTests(unittest.TestCase):
    def test_known_envelope(self):
        payload={"marketwatch":[{"insCode":"123","lVal18AFC":"ABC"}]}
        self.assertEqual(len(TsetmcProvider._market_watch_rows(payload)),1)
    def test_actual_tsetmc_lva_lvc_schema(self):
        payload={"marketwatch":[{"insCode":"59046324684454732","lva":"نمادآزمایشی","lvc":"شرح نماد"}]}
        rows=TsetmcProvider._market_watch_rows(payload)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["lva"],"نمادآزمایشی")

    def test_nested_envelope(self):
        payload={"data":{"result":{"items":[{"instrumentID":"456","shortName":"XYZ"}]}}}
        rows=TsetmcProvider._market_watch_rows(payload)
        self.assertEqual(rows[0]["instrumentID"],"456")
    def test_rejects_rows_without_stable_identity(self):
        self.assertEqual(TsetmcProvider._market_watch_rows({"items":[{"symbol":"ABC"}]}),[])
    def test_deduplicates_by_instrument_code(self):
        row={"insCode":"123","lVal18AFC":"ABC"}
        self.assertEqual(len(TsetmcProvider._market_watch_rows([row,row.copy()])),1)

if __name__ == "__main__": unittest.main()
