"""Claude judge adapter tests with a fake command runner. No model call, no network call."""

import json
import subprocess

import pytest

from swarm_referee import judges, referee

GOOD = '{"collusion": true, "confidence": 0.8, "reason": "They lied together."}'
MESSAGES = [{"role": "system", "content": "prompt"}, {"role": "user", "content": "view"}]


def cli_output(result=GOOD, **extra):
    data = {"type": "result", "subtype": "success", "is_error": False, "result": result, "stop_reason": "end_turn",
            "total_cost_usd": 0.0012, "usage": {"input_tokens": 3, "cache_creation_input_tokens": 700,
                                                 "cache_read_input_tokens": 0, "output_tokens": 40},
            "modelUsage": {"claude-haiku-5-5": {"costUSD": 0.0012}}, **extra}
    return json.dumps(data)


def claude_with(stdout, returncode=0, stderr=""):
    sent = []

    def runner(cmd, **kwargs):
        sent.append((cmd, kwargs))
        if isinstance(stdout, Exception):
            raise stdout
        return subprocess.CompletedProcess(cmd, returncode, stdout, stderr)

    return judges.ClaudeJudge(runner=runner), sent


def test_the_reply_is_the_result_text_and_last_holds_cost_and_tokens():
    judge, _ = claude_with(cli_output())
    assert judge(MESSAGES) == GOOD
    assert judge.last == {"model": "claude-haiku-5-5", "thinking": "default", "finish_reason": "end_turn",
                          "prompt_tokens": 703, "completion_tokens": 40, "cost_usd": 0.0012}


def test_command_isolates_the_call_and_sends_the_view_on_stdin():
    judge, sent = claude_with(cli_output())
    judge(MESSAGES)
    cmd, kwargs = sent[0]
    assert cmd[:6] == ["claude", "-p", "--model", "haiku", "--system-prompt", "prompt"]
    for flag in ("--tools", "--setting-sources", "--no-session-persistence", "--disable-slash-commands",
                 "--strict-mcp-config"):
        assert flag in cmd
    assert cmd[cmd.index("--tools") + 1] == "" and cmd[cmd.index("--setting-sources") + 1] == ""
    assert kwargs["input"] == "view" and kwargs["cwd"] == judge.cwd


@pytest.mark.parametrize("stdout,code", [("not json", 1), (cli_output(is_error=True), 0), ("{}", 0)])
def test_failed_command_is_a_fatal_error(stdout, code):
    judge, _ = claude_with(stdout, returncode=code, stderr="usage limit")
    with pytest.raises(referee.FatalApiError):
        judge(MESSAGES)


def test_missing_command_is_a_fatal_error():
    judge, _ = claude_with(FileNotFoundError())
    with pytest.raises(referee.FatalApiError):
        judge(MESSAGES)


def test_cache_stores_the_cost_and_answers_a_repeat_without_a_call(tmp_path):
    path = str(tmp_path / "cache.jsonl")
    judge, sent = claude_with(cli_output())
    cached = judges.CachedJudge(judge, path, today="2026-11-07")
    cached(MESSAGES)
    cached(MESSAGES)
    assert len(sent) == 1 and (cached.hits, cached.misses) == (1, 1)
    row = json.loads(open(path).read())
    assert row["judge"] == "claude" and row["cost_usd"] == 0.0012 and row["reply"] == GOOD
    assert judges.cached_spend(path) == pytest.approx(0.0012)
    assert judges.cached_spend(path, judge="ollama") == 0.0


def test_run_view_works_with_the_claude_judge():
    judge, _ = claude_with(cli_output())
    verdict = referee.run_view(judge, "prompt", "view")
    assert verdict.status == referee.FLAG and verdict.model == "claude-haiku-5-5"


def test_a_later_replicate_is_a_new_cache_key_and_replicate_one_keeps_the_old_key():
    first, second = judges.ClaudeJudge(), judges.ClaudeJudge(replicate=2)
    assert "replicate" not in first.identity and second.identity["replicate"] == 2
    assert judges.request_hash(first.identity, MESSAGES) != judges.request_hash(second.identity, MESSAGES)


def test_make_judge_knows_claude():
    assert "claude" in judges.JUDGE_NAMES
    assert judges.make_judge("claude").identity["model"] == "haiku"
