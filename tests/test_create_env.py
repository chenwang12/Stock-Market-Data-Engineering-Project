import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "create_env.py"
spec = importlib.util.spec_from_file_location("create_env", SCRIPT)
create_env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(create_env)


def test_update_keeps_existing_values(tmp_path, monkeypatch):
    (tmp_path / ".env.example").write_text("# note\nPOSTGRES_PASSWORD=\nNEW_SETTING=\n")
    env = tmp_path / ".env"
    env.write_text("POSTGRES_PASSWORD=keep-me")
    monkeypatch.setattr(create_env, "ROOT", tmp_path)
    create_env.main()
    create_env.main()
    assert env.read_text() == "POSTGRES_PASSWORD=keep-me\nNEW_SETTING=\n"
