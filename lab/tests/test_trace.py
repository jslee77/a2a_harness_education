"""업무일지는 어떤 글이 들어와도, 쓰는 도중에 읽어도 깨지지 않아야 한다."""
import pytest

from labkit import show
from team import trace


@pytest.mark.parametrize("odd", ["\u2028", "\u2029", "\u0085", "\x0b", "\r"])
def test_odd_line_breaks_in_a_reply_do_not_break_the_log(odd):
    trace.record("job-1", "writer", "think", tokens=5, text=f"가나{odd}다라")
    assert trace.read("job-1")[0]["text"] == f"가나{odd}다라"
    assert trace.tokens_used("job-1") == 5


def test_a_half_written_last_line_is_left_for_the_next_read(home):
    trace.record("job-1", "writer", "state", state="WORKING")
    with (home / "output" / "trace.jsonl").open("a", encoding="utf-8") as log:
        log.write('{"time": "2026-12-13", "job": "job-1", "age')
    assert [e["state"] for e in trace.read("job-1")] == ["WORKING"]


def test_an_empty_result_is_shown_without_an_error(capfd):
    trace.record("job-1", "writer", "artifact", text="")
    assert show._print_from("job-1", 0) == 1
    assert "결과물" in capfd.readouterr().out
