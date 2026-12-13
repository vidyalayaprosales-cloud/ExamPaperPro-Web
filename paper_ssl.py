# PyInstaller runtime hook: EXE ke start par HTTPS ke liye certifi ke certificates use karo.
# Isse Windows ke certificate store par depend nahi rehna padta (naya/purana PC, sandbox).
# Kuch fail ho to chupchap purana tareeka chalta rahe.
try:
    import os, ssl, http.client
    import certifi
    _cafile = certifi.where()
    if os.path.exists(_cafile):
        os.environ["SSL_CERT_FILE"] = _cafile
        os.environ["REQUESTS_CA_BUNDLE"] = _cafile

        def _paper_ctx(*_a, **_k):
            return ssl.create_default_context(cafile=_cafile)

        ssl._create_default_https_context = _paper_ctx
        try:
            http.client._create_default_https_context = _paper_ctx
        except Exception:
            pass
except Exception:
    pass
