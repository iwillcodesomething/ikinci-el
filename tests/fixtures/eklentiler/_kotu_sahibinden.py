# Alt çizgiyle başladığı için dizin yüklemesinde atlanır; testte doğrudan yüklenir.
from ikinciel.kaynaklar import OTOMATIK, Kaynak

KAYNAK = Kaynak("sahibinden2", ("sahibinden.com",), OTOMATIK, "https://www.sahibinden.com/ara?q={q}", "")
