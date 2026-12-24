from sqlmodel import SQLModel, Session, create_engine, select

from app.demo import retire_public_demo_password, seed_demo
from app.models import Organization
from app.security import hash_password, verify_password

PUBLIC = "fictional-demo-account-disabled"


def _session(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'demo.db'}")
    SQLModel.metadata.create_all(engine)
    return Session(engine)


def test_seeded_accounts_do_not_accept_the_former_public_password(tmp_path):
    with _session(tmp_path) as session:
        seed_demo(session, tmp_path / "uploads")
        organizations = session.exec(select(Organization)).all()
        assert organizations
        assert not any(verify_password(PUBLIC, o.password_hash) for o in organizations)


def test_accounts_seeded_before_are_repaired_and_others_are_left_alone(tmp_path):
    with _session(tmp_path) as session:
        for slug, password in (("fictional-demo-br", PUBLIC), ("fictional-demo-my-shelter", "their own password"),
                               ("real-shelter", PUBLIC)):
            session.add(Organization(slug=slug, name=slug, city="c", country="c", email=f"{slug}@example.invalid",
                                     password_hash=hash_password(password)))
        session.commit()
        assert retire_public_demo_password(session) == 1
        assert retire_public_demo_password(session) == 0
        stored = {o.slug: o.password_hash for o in session.exec(select(Organization)).all()}
        assert not verify_password(PUBLIC, stored["fictional-demo-br"])
        assert verify_password("their own password", stored["fictional-demo-my-shelter"])
        assert verify_password(PUBLIC, stored["real-shelter"])
