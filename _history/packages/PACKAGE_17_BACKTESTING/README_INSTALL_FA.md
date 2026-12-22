# نصب بسته ۱۷
`unzip -o PACKAGE_17_BACKTESTING.zip -d .`
`python PACKAGE_17_BACKTESTING/INSTALL_PACKAGE_17.py`
`python -m pytest tests/test_stage17_backtesting.py -q`
در ریشه پروژه اجرا شود. داده نمونه تست فقط fixture اعتبارسنجی است و داده بازار واقعی محسوب نمی‌شود.
