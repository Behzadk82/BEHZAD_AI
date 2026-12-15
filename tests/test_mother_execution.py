import unittest
from src.indicators.mother_execution import calculate, IndicatorInputError

class MotherExecutionTests(unittest.TestCase):
    def setUp(self):
        self.close=[10,11,12,11,13,14,13,15,16,15,17,18,17,19,20,19,21,22,23,24,25,24,26,27,28,29,30,31,32,33]
        self.high=[x+1 for x in self.close]
        self.low=[x-1 for x in self.close]
        self.volume=[1000+i*10 for i in range(len(self.close))]
        self.data={"close":self.close,"high":self.high,"low":self.low,"volume":self.volume}

    def test_sma(self):
        r=calculate("SMA",self.data,period=5)
        self.assertAlmostEqual(r[4],11.4)

    def test_ema(self):
        r=calculate("EMA",self.data,period=5)
        self.assertIsNotNone(r[-1])

    def test_wma(self):
        self.assertIsNotNone(calculate("WMA",self.data,period=5)[-1])

    def test_rsi_bounds(self):
        r=calculate("RSI",self.data,period=5)
        self.assertTrue(all(x is None or 0<=x<=100 for x in r))

    def test_macd_structure(self):
        r=calculate("MACD",self.data)
        self.assertEqual(set(r),{"macd","signal","histogram"})

    def test_bollinger_structure(self):
        r=calculate("BOLLINGER",self.data,period=5)
        self.assertEqual(set(r),{"middle","upper","lower","bandwidth"})

    def test_atr_nonnegative(self):
        r=calculate("ATR",self.data,period=5)
        self.assertTrue(all(x is None or x>=0 for x in r))

    def test_obv(self):
        r=calculate("OBV",self.data)
        self.assertEqual(len(r),len(self.close))

    def test_mfi_bounds(self):
        r=calculate("MFI",self.data,period=5)
        self.assertTrue(all(x is None or 0<=x<=100 for x in r))

    def test_vwap(self):
        r=calculate("VWAP",self.data)
        self.assertIsNotNone(r[-1])

    def test_adx_structure(self):
        r=calculate("ADX",self.data,period=5)
        self.assertEqual(set(r),{"plus_di","minus_di","adx"})

    def test_unsupported_indicator_rejected(self):
        with self.assertRaises(IndicatorInputError):
            calculate("DOM",self.data)

    def test_nan_rejected(self):
        bad=dict(self.data)
        bad["close"]=self.close[:-1]+[float("nan")]
        with self.assertRaises(IndicatorInputError):
            calculate("SMA",bad)

    def test_negative_volume_rejected(self):
        bad=dict(self.data)
        bad["volume"]=self.volume[:-1]+[-1]
        with self.assertRaises(IndicatorInputError):
            calculate("OBV",bad)

    def test_length_mismatch_rejected(self):
        bad=dict(self.data)
        bad["volume"]=self.volume[:-1]
        with self.assertRaises(IndicatorInputError):
            calculate("OBV",bad)

if __name__=="__main__":
    unittest.main()
