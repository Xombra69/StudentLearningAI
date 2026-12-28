from scripts import ai_usage
from tests.database import root


def test_usage_report(sid, capsys):
    ai_usage.main()
    assert "No AI use" in capsys.readouterr().out
    for kind, calls, tokens_in, tokens_out in (("quiz", 1, 5000, 2000), ("quiz", 1, 5000, 2000),
                                               ("files", 0, 0, 0)):
        root("INSERT INTO app.agent_runs (institution_id, user_id, kind, outcome, seconds, calls, "
             "input_tokens, output_tokens) SELECT institution_id, id, %s, 'finished', 2, %s, %s, %s "
             "FROM app.users WHERE id = %s", (kind, calls, tokens_in, tokens_out, sid))
    ai_usage.main()
    report = capsys.readouterr().out
    assert "0.0065" in report and "0.0130" in report and "files" not in report
