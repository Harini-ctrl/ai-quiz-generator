"""Turn learning material into quizzes, mind maps and a chat tutor."""

import sys

if sys.platform == "win32":
    # Trust what Windows trusts: company networks often add their own certificate.
    import truststore

    truststore.inject_into_ssl()
