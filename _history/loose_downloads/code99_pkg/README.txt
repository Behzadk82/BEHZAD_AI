CODE 99 - BEHZAD_AI Stage 02 Batch 2

Run from the BEHZAD_AI project root:
python ../code99_pkg/INSTALL_CODE99.py

Maps five existing, executable indicator implementations to their exact mother-catalog references:
Elder Ray Index -> ELDER_RAY
Relative Momentum Index -> RMI
Keltner Channels -> KELTNER
Donchian Channels -> DONCHIAN
Standard Deviation -> ROLLING_STD (rolling population standard deviation)

No database changes, migrations, synthetic data, or trading signals.
Keltner implementation consumes caller-supplied EMA and ATR series; it does not infer them.
