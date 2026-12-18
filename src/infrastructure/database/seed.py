"""
Script idempotente para popular dados iniciais do ambiente de desenvolvimento.
Cria o Tenant Matriz, Loja principal e os usuários padrão de demonstração.
"""
import sys
from uuid import uuid4

from src.infrastructure.database.models import LojaModel, TenantModel, UsuarioModel
from src.infrastructure.database.session import SessionLocal
from src.infrastructure.security.password import gerar_hash_senha

USUARIOS_PADRAO = [
    {
        "email": "dono@estroque.com.br",
        "nome": "Dono Demo",
        "senha": "senha123",
        "role": "DONO",
    },
    {
        "email": "admin@estroque.app",
        "nome": "Administrador Demo",
        "senha": "admin123",
        "role": "ADMIN_SAAS",
    },
]


def seed(forcar_reset_senha: bool = False) -> None:
    session = SessionLocal()
    try:
        # Permite operações globais de bootstrapping
        session.info["ignore_tenant_filter"] = True

        # Fast path: se os usuários padrão já existem íntegros e nenhum DONO/ADMIN_SAAS
        # está preso a uma loja específica, evita consultas extras e re-hash bcrypt no startup.
        if not forcar_reset_senha:
            emails_padrao = [u["email"] for u in USUARIOS_PADRAO]
            existentes = {
                u.email: u
                for u in session.query(UsuarioModel)
                .filter(UsuarioModel.email.in_(emails_padrao))
                .all()
            }
            usuarios_ok = all(
                (existente := existentes.get(u["email"])) is not None
                and bool(existente.senha_hash)
                and existente.role == u["role"]
                and (u["role"] not in {"DONO", "ADMIN_SAAS"} or existente.loja_atribuida_id is None)
                for u in USUARIOS_PADRAO
            )
            if usuarios_ok:
                vinculo_indevido = (
                    session.query(UsuarioModel.id)
                    .filter(
                        UsuarioModel.role.in_(["DONO", "ADMIN_SAAS"]),
                        UsuarioModel.loja_atribuida_id.isnot(None),
                    )
                    .first()
                )
                if vinculo_indevido is None:
                    print("• Seed já aplicado (fast path): nada a atualizar.")
                    return

        # 1. Tenant padrão
        tenant_cnpj = "00000000000191"
        tenant = (
            session.query(TenantModel)
            .filter(
                (TenantModel.cnpj == tenant_cnpj)
                | (TenantModel.cnpj == "12345678000199")
                | (TenantModel.razao_social == "Estroque Tecnologia Ltda")
            )
            .first()
        )
        if not tenant:
            tenant = TenantModel(
                id=uuid4(),
                nome_fantasia="Estroque Matriz",
                razao_social="Estroque Tecnologia Ltda",
                cnpj=tenant_cnpj,
            )
            session.add(tenant)
            session.flush()
            print(f"✓ Tenant criado: {tenant.nome_fantasia} ({tenant.id})")
        else:
            if tenant.cnpj != tenant_cnpj:
                tenant.cnpj = tenant_cnpj
                session.flush()
            print(f"• Tenant já existente: {tenant.nome_fantasia} ({tenant.id})")

        # Configura tenant_id para as entidades vinculadas
        session.info["tenant_id"] = tenant.id

        # 2. Loja principal
        loja_cnpj = "00000000000191"
        loja = (
            session.query(LojaModel)
            .filter(
                (LojaModel.cnpj == loja_cnpj)
                | (LojaModel.cnpj == "12345678000199")
                | (LojaModel.nome == "Matriz Central")
            )
            .first()
        )
        if not loja:
            loja = LojaModel(
                id=uuid4(),
                tenant_id=tenant.id,
                nome="Matriz Central",
                cnpj=loja_cnpj,
                endereco="Av. Paulista, 1000 - São Paulo, SP",
                ativo=True,
            )
            session.add(loja)
            session.flush()
            print(f"✓ Loja criada: {loja.nome} ({loja.id})")
        else:
            if loja.cnpj != loja_cnpj:
                loja.cnpj = loja_cnpj
                session.flush()
            print(f"• Loja já existente: {loja.nome} ({loja.id})")

        # 3. Usuários demo
        # Garante que qualquer DONO ou ADMIN_SAAS existente no banco não tenha loja_atribuida_id
        session.query(UsuarioModel).filter(
            UsuarioModel.role.in_(["DONO", "ADMIN_SAAS"]),
            UsuarioModel.loja_atribuida_id.isnot(None),
        ).update({"loja_atribuida_id": None}, synchronize_session=False)

        for u in USUARIOS_PADRAO:
            user = session.query(UsuarioModel).filter_by(email=u["email"]).first()
            loja_id = None if u["role"] in {"DONO", "ADMIN_SAAS"} else loja.id
            if not user:
                user = UsuarioModel(
                    id=uuid4(),
                    tenant_id=tenant.id,
                    nome=u["nome"],
                    email=u["email"],
                    senha_hash=gerar_hash_senha(u["senha"]),
                    role=u["role"],
                    loja_atribuida_id=loja_id,
                )
                session.add(user)
                session.flush()
                print(f"✓ Usuário criado: {u['email']} (role: {u['role']})")
            else:
                alterado = False
                if forcar_reset_senha or not user.senha_hash:
                    user.senha_hash = gerar_hash_senha(u["senha"])
                    alterado = True
                if user.role != u["role"]:
                    user.role = u["role"]
                    alterado = True
                if user.loja_atribuida_id != loja_id:
                    user.loja_atribuida_id = loja_id
                    alterado = True
                if alterado:
                    session.flush()
                    print(f"• Usuário atualizado: {u['email']} (role: {u['role']})")

        session.commit()
        print("\n🎉 Seed concluído com sucesso!")
    except Exception as exc:
        session.rollback()
        print(f"❌ Erro durante o seed: {exc}", file=sys.stderr)
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed()
