"""Safe diagnostic summaries; never include arbitrary exception messages."""
import urllib.error

class FastShareLoginError(RuntimeError):
    messages = {
        "search": "Vyhledávání vrátilo chybu nebo neplatnou odpověď. Zkus to později.",
        "missing": "Doplň jméno a heslo v Nastavení zdrojů.",
        "session": "Chybí přihlašovací relace. Ověř účet FastShare v Nastavení zdrojů.",
        "network": "Spojení při přihlášení selhalo. Zkus to později.",
        "response": "Neplatná odpověď při přihlášení. Zkus to později.",
        "limited": "Příliš mnoho požadavků. Zkus to za několik minut.",
    }

    def __init__(self, code):
        self.code = code
        super().__init__(self.messages[code])


def safe_error(exc):
    if isinstance(exc, FastShareLoginError):
        return FastShareLoginError.messages[exc.code]
    if isinstance(exc, urllib.error.HTTPError):
        return "HTTP %d" % exc.code if isinstance(exc.code, int) else "HTTP chyba"
    if isinstance(exc, TimeoutError):
        return "Vypršel časový limit"
    if isinstance(exc, urllib.error.URLError):
        return "Síťové spojení selhalo"
    return "Operace selhala (%s)" % type(exc).__name__
