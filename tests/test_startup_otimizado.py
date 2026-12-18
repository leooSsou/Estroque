import asyncio
from pathlib import Path
from types import SimpleNamespace

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.infrastructure.database import seed as seed_module
from src.infrastructure.database.models import Base, LojaModel, TenantModel, UsuarioModel
from src.infrastructure.security.password import gerar_hash_senha, verificar_senha
from src.infrastructure.web import main as main_module


def _criar_sessao_sqlite_isolada(tmp_path: Path):
    db_path = tmp_path / "startup_test.db"
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(autocommit=False, autoflush=False, bind=engine)


def test_seed_cria_dados_iniciais_em_banco_vazio(tmp_path, monkeypatch):
    engine, session_local = _criar_sessao_sqlite_isolada(tmp_path)
    monkeypatch.setattr(seed_module, "SessionLocal", session_local)

    try:
        seed_module.seed()

        with session_local() as db:
            db.info["ignore_tenant_filter"] = True
            assert db.query(TenantModel).count() == 1
            assert db.query(LojaModel).count() == 1
            usuarios = {u.email: u for u in db.query(UsuarioModel).all()}
            assert set(usuarios.keys()) == {"dono@estroque.com.br", "admin@estroque.app"}
            assert verificar_senha("senha123", usuarios["dono@estroque.com.br"].senha_hash)
            assert verificar_senha("admin123", usuarios["admin@estroque.app"].senha_hash)
            assert usuarios["dono@estroque.com.br"].loja_atribuida_id is None
            assert usuarios["admin@estroque.app"].loja_atribuida_id is None
    finally:
        engine.dispose()


def test_seed_fast_path_nao_recalcula_hash_e_preserva_senha_alterada(tmp_path, monkeypatch):
    engine, session_local = _criar_sessao_sqlite_isolada(tmp_path)
    monkeypatch.setattr(seed_module, "SessionLocal", session_local)

    try:
        seed_module.seed()

        nova_senha_hash = gerar_hash_senha("nova_senha_cliente")
        with session_local() as db:
            db.info["ignore_tenant_filter"] = True
            dono = db.query(UsuarioModel).filter_by(email="dono@estroque.com.br").first()
            dono.senha_hash = nova_senha_hash
            db.commit()

        chamadas_hash = []

        def _spy_hash(senha: str) -> str:
            chamadas_hash.append(senha)
            return gerar_hash_senha(senha)

        monkeypatch.setattr(seed_module, "gerar_hash_senha", _spy_hash)

        seed_module.seed()

        assert chamadas_hash == []
        with session_local() as db:
            db.info["ignore_tenant_filter"] = True
            dono = db.query(UsuarioModel).filter_by(email="dono@estroque.com.br").first()
            assert verificar_senha("nova_senha_cliente", dono.senha_hash)
    finally:
        engine.dispose()


def test_seed_forcar_reset_senha_regrava_senha_padrao(tmp_path, monkeypatch):
    engine, session_local = _criar_sessao_sqlite_isolada(tmp_path)
    monkeypatch.setattr(seed_module, "SessionLocal", session_local)

    try:
        seed_module.seed()

        with session_local() as db:
            db.info["ignore_tenant_filter"] = True
            dono = db.query(UsuarioModel).filter_by(email="dono@estroque.com.br").first()
            dono.senha_hash = gerar_hash_senha("outra_senha")
            db.commit()

        seed_module.seed(forcar_reset_senha=True)

        with session_local() as db:
            db.info["ignore_tenant_filter"] = True
            dono = db.query(UsuarioModel).filter_by(email="dono@estroque.com.br").first()
            assert verificar_senha("senha123", dono.senha_hash)
    finally:
        engine.dispose()


def test_banco_esta_na_revisao_head(tmp_path, monkeypatch):
    import src.infrastructure.database.session as session_module

    root_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(root_dir / "alembic.ini"))
    head_rev = ScriptDirectory.from_config(alembic_cfg).get_current_head()
    assert head_rev is not None

    engine = create_engine(f"sqlite:///{tmp_path / 'alembic_check.db'}")
    monkeypatch.setattr(session_module, "engine", engine)

    try:
        # Sem tabela alembic_version
        assert main_module._banco_esta_na_revisao_head(alembic_cfg) is False

        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('revisao_antiga')"))
        assert main_module._banco_esta_na_revisao_head(alembic_cfg) is False

        with engine.begin() as conn:
            conn.execute(
                text("UPDATE alembic_version SET version_num = :rev"),
                {"rev": head_rev},
            )
        assert main_module._banco_esta_na_revisao_head(alembic_cfg) is True
    finally:
        engine.dispose()


def test_lifespan_postgresql_pula_upgrade_e_auto_heal_quando_na_head(monkeypatch):
    import alembic.command as alembic_command

    import src.infrastructure.database.session as session_module

    monkeypatch.setenv("TESTING", "False")
    fake_engine = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))
    monkeypatch.setattr(session_module, "engine", fake_engine)

    eventos: list[str] = []

    monkeypatch.setattr(main_module, "_banco_esta_na_revisao_head", lambda _cfg: True)
    monkeypatch.setattr(alembic_command, "upgrade", lambda _cfg, _rev: eventos.append("upgrade"))
    monkeypatch.setattr(main_module, "auto_heal_schema", lambda: eventos.append("auto_heal"))
    monkeypatch.setattr(seed_module, "seed", lambda: eventos.append("seed"))

    async def _executar():
        async with main_module.lifespan(main_module.app):
            pass

    asyncio.run(_executar())
    assert eventos == ["seed"]

    eventos.clear()
    monkeypatch.setattr(main_module, "_banco_esta_na_revisao_head", lambda _cfg: False)
    asyncio.run(_executar())
    assert eventos == ["upgrade", "auto_heal", "seed"]


def test_entrypoint_nao_duplica_alembic_nem_seed():
    root_dir = Path(__file__).resolve().parents[1]
    conteudo = (root_dir / "entrypoint.sh").read_text(encoding="utf-8")
    comandos_ativos = [
        linha.strip()
        for linha in conteudo.splitlines()
        if linha.strip() and not linha.strip().startswith("#")
    ]
    texto_ativo = "\n".join(comandos_ativos)

    assert "alembic upgrade head" not in texto_ativo
    assert "src.infrastructure.database.seed" not in texto_ativo
    assert 'REDIS_HOST="memory"' in texto_ativo
    assert "exec uvicorn src.infrastructure.web.main:app" in texto_ativo
