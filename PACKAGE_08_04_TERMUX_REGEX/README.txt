PACKAGE_08_04_TERMUX_REGEX

NLTK requires the regex module at import time. This installer checks for
Termux's native python-regex package, installs it only if available in the
configured repositories, then verifies regex + NLTK + tokenizer functions.
It does not compile native source or modify SQLite.

Run from Download:
unzip -o PACKAGE_08_04_TERMUX_REGEX.zip -d BEHZAD_AI
cd BEHZAD_AI
bash PACKAGE_08_04_TERMUX_REGEX/install_stage08_package04_termux_regex.sh

If python-regex is absent from configured Termux repositories, the script
stops safely and records no false PASS.
