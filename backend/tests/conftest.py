import pytest
from app.database import get_db
from app.main import app


@pytest.fixture(autouse=True)
def _restaurar_db_por_modulo(request):
    override = getattr(request.module, "override_get_db", None)
    if override is not None:
        app.dependency_overrides[get_db] = override
    yield
