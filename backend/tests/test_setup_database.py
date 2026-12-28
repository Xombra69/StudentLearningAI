import pytest

from scripts.setup_database import app_address


def test_the_api_gets_its_own_login_on_the_same_server():
    assert app_address("postgresql://postgres.abc123:old@host.pooler.supabase.com:5432/postgres", "new") == (
        "postgresql://app_backend.abc123:new@host.pooler.supabase.com:5432/postgres")
    assert app_address("postgresql://postgres:old@localhost:5432/db", "new") == (
        "postgresql://app_backend:new@localhost:5432/db")


def test_an_unexpected_address_is_refused():
    with pytest.raises(SystemExit):
        app_address("not an address", "new")
