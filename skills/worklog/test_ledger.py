"""Tests for ledger.py: transcripts, prices and the hook."""
import io
import json
import unittest

import ledger
import page
import worklog
from testkit import Base, session


class Ledger(Base):
    def transcript(self, lines, name="t1"):
        folder = ledger.PROJECTS / "proj"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name}.jsonl"
        path.write_text("".join(json.dumps(d) + "\n" for d in lines))
        return path

    def test_a_review_skill_or_slash_command_marks_a_review(self):
        def lines(text, tool=None):
            reply = {"type": "assistant", "timestamp": "2026-11-01T09:01:00Z", "message": {
                "id": "m1", "model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 1},
                "content": [tool] if tool else [{"type": "text", "text": "ok"}]}}
            return [{"type": "user", "timestamp": "2026-11-01T09:00:00Z", "cwd": "/x",
                     "message": {"role": "user", "content": text}}, reply]
        skill = {"type": "tool_use", "name": "Skill", "input": {"skill": "pr-review"}}
        shell = {"type": "tool_use", "name": "Bash", "input": {"command": "gh pr review 12 --approve"}}
        found = [ledger.Session(self.transcript(t, f"t{i}")).result()["review"] for i, t in enumerate(
            [lines("<command-name>/pr-review</command-name> 12"), lines("review 12", skill), lines("go on", shell),
             lines("/pr-review-ish")])]
        self.assertEqual(found, [True, True, True, False])

    def test_a_transcript_gives_prompts_interrupts_errors_and_active_time(self):
        def user(t, content, **more):
            return {"type": "user", "timestamp": t, "cwd": "/x", "message": {"role": "user", "content": content}, **more}

        def reply(t, n):
            return {"type": "assistant", "timestamp": t, "message": {"id": f"m{n}", "model": "claude-opus-5-5",
                    "content": [{"type": "text", "text": "ok"}], "usage": {"input_tokens": 10, "output_tokens": 5}}}
        api_error = {"type": "assistant", "timestamp": "2026-11-01T10:01:30Z", "message": {
            "id": "m3", "model": "<synthetic>", "content": [{"type": "text", "text": "API Error: Connection lost"}],
            "usage": {"input_tokens": 0, "output_tokens": 0}}}
        path = self.transcript([
            user("2026-11-01T08:59:30Z", "<command-name>/clear</command-name>"),
            user("2026-11-01T09:00:00Z", "Fix ABC-1 please"), reply("2026-11-01T09:01:00Z", 1),
            user("2026-11-01T09:02:00Z", [{"type": "tool_result", "is_error": True, "content": "denied"}]),
            user("2026-11-01T09:03:00Z", [{"type": "text", "text": "[Request interrupted by user]"}]),
            user("2026-11-01T10:00:30Z", "This session is being continued... [Request interrupted by user]",
                 isCompactSummary=True),
            user("2026-11-01T10:01:00Z", "try again"), api_error, user("2026-11-01T10:01:40Z", "once more"),
            reply("2026-11-01T10:02:00Z", 2)])
        row = ledger.Session(path).result()
        self.assertEqual((row["prompts"], row["interrupts"], row["errors"]), (3, 1, 1))
        self.assertEqual((row["active"], row["prompt"], row["keys"]), (5.0, "Fix ABC-1 please", ["ABC-1"]))
        self.assertEqual((list(row["models"]), row["context"]["avg"]), (["Opus"], 10))

    def test_a_transcript_gives_lines_model_switches_pauses_and_late_replies(self):
        def reply(t, n, model, size, *tools):
            return {"type": "assistant", "timestamp": t, "message": {
                "id": f"m{n}", "model": model, "content": [{"type": "tool_use", "name": a, "input": i}
                                                            for a, i in tools] or [{"type": "text", "text": "ok"}],
                "usage": {"input_tokens": size, "output_tokens": 5}}}
        edit = ("Edit", {"old_string": "a\nb", "new_string": "a\nb\nc"})
        write = ("Write", {"content": "x\ny\nz\n"})
        path = self.transcript([
            reply("2026-11-01T09:00:00Z", 1, "claude-opus-5-5", 50_000, edit, write),
            reply("2026-11-01T09:01:00Z", 2, "claude-sonnet-5-5", 160_000),
            reply("2026-11-01T11:00:00Z", 3, "claude-sonnet-5-5", 210_000),
            reply("2026-11-01T11:01:00Z", 4, "claude-sonnet-5-5", 100_000)])
        row = ledger.Session(path).result()
        self.assertEqual((row["edits"], row["lines"], row["switches"], row["pauses"]), (True, [6, 2], 1, 1))
        self.assertEqual(row["context"],
                         {"peak": 210_000, "avg": 130_000, "compactions": 0, "replies": 4, "over200": 1})
        self.assertEqual(row["tokens_by_model"]["Sonnet"], {"in": 470_000, "out": 15, "read": 0, "write": 0})

    def test_a_shell_command_that_writes_a_file_counts_as_an_edit(self):
        def ran(command):
            path = self.transcript([{"type": "assistant", "timestamp": "2026-11-01T09:01:00Z", "cwd": "/x", "message": {
                "id": "m1", "model": "claude-opus-5-5", "usage": {"input_tokens": 10, "output_tokens": 5},
                "content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}]}}])
            return ledger.Session(path).result()["edits"]
        for command in ("sed -i '' s/a/b/ x", "cat > x <<EOF", "python3 -c 'Path(1).write_text(2)'", "git commit -m x"):
            self.assertTrue(ran(command), command)
        for command in ("cat x", "echo hi >&2; cat >&2 x", "git log", "open('x')", "ls | sort"):
            self.assertFalse(ran(command), command)

    def test_refresh_keeps_one_row_per_session(self):
        rows = [session(1, cost=1.0), session(1, cost=2.0), session(2)]
        ledger.LEDGER.write_text("".join(json.dumps(r) + "\n" for r in rows))
        found = ledger.refresh()
        self.assertEqual(sorted((r["id"], r["cost"]) for r in found), [("s1", 2.0), ("s2", 1.0)])
        self.assertEqual(len(ledger.LEDGER.read_text().splitlines()), 2)

    def test_prices_come_from_models_json_and_an_unlisted_model_is_priced_as_the_default(self):
        usage = {"input_tokens": 1_000_000, "output_tokens": 1_000_000, "cache_read_input_tokens": 1_000_000,
                 "cache_creation_input_tokens": 1_000_000, "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000}}
        self.assertAlmostEqual(ledger.price({**usage, "model": "claude-sonnet-5-5-20261101"}), 2 + 10 + 0.10 + 4)
        self.assertAlmostEqual(ledger.price({**usage, "model": "claude-opus-5-5", "speed": "fast"}), 8 + 40 + 0.40 + 16)
        self.assertAlmostEqual(ledger.price({**usage, "model": "claude-new-9"}),
                               ledger.price({**usage, "model": "claude-opus-5-5"}))
        self.assertEqual((ledger.name("claude-sonnet-5-5"), ledger.name("claude-haiku-5-5")), ("Sonnet", "Haiku"))
        self.assertTrue(all(map(ledger.listed, ("claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"))))

    def test_haiku_costs_more_once_its_prompt_is_over_100k_tokens(self):
        usage = {"model": "claude-haiku-5-5", "input_tokens": 60_000, "cache_read_input_tokens": 40_000,
                 "output_tokens": 200_000}  # the output is not part of the prompt
        self.assertAlmostEqual(ledger.price(usage), 0.006 + 0.0004 + 0.10)
        self.assertAlmostEqual(ledger.price({**usage, "input_tokens": 60_001}), 0.030 + 0.0020 + 0.50, places=5)

    def test_the_headline_flags_a_cost_guessed_for_an_unlisted_model(self):
        def reply(model):  # $4 at Opus prices
            return {"type": "assistant", "timestamp": "2026-11-05T09:00:00Z", "cwd": "/x", "message": {
                "id": "m1", "model": model, "content": [], "usage": {"input_tokens": 1_000_000, "output_tokens": 0}}}
        self.transcript([reply("claude-new-9")], "s1")
        self.transcript([reply("claude-opus-5-6")], "s2")
        self.assertEqual(page.Page(self.collect([])).headline()[-1], (
            "$8.00", "at API list prices, $4.00 of it guessed: models.json has no prices for claude-new-9"))
        ledger.CLAUDE_STATE.write_text(json.dumps({"projects": {"/x": {"lastSessionId": "s1", "lastModelUsage": {
            "claude-new-9": {"costUSD": 5.0, "inputTokens": 1_000_000}}}}}))  # Claude Code's own figure: no guess
        self.assertEqual(page.Page(self.collect([])).headline()[-1], ("$9.00", "at API list prices"))

    def test_claude_codes_figures_win_unless_they_count_less(self):
        reply = {"type": "assistant", "timestamp": "2026-11-01T09:00:00Z", "cwd": "/x",
                 "message": {"id": "m1", "model": "claude-opus-5-5", "content": [],
                             "usage": {"input_tokens": 100_000, "output_tokens": 0}}}  # $0.40 at list prices
        self.transcript([reply, {**reply, "isSidechain": True, "message": {**reply["message"], "id": "m2"}}], "s1")
        self.transcript([reply], "s2")

        def use(usd, tokens):
            return {"costUSD": usd, "inputTokens": tokens, "outputTokens": 0, "cacheReadInputTokens": 0,
                    "cacheCreationInputTokens": 0}
        state = {"projects": {"/a": {"lastSessionId": "s1", "lastModelUsage": {
            "claude-opus-5-5": use(1.0, 250_000), "claude-haiku-5-5": use(0.01, 100)}},
            "/b": {"lastSessionId": "s2", "lastModelUsage": {"claude-opus-5-5": use(0.1, 25_000)}}}}
        ledger.CLAUDE_STATE.write_text(json.dumps(state))
        found = {r["id"]: r for r in ledger.refresh()}
        s1 = found["s1"]
        self.assertEqual((s1["cost"], s1["models"]), (1.01, {"Opus": 1.0, "Background": 0.01}))
        self.assertEqual((s1["tokens_by_model"]["Opus"]["in"], s1["subagent_cost"]), (250_000, 0.505))
        self.assertEqual((found["s2"]["cost"], "measured" in found["s2"]), (0.4, False))
        ledger.CLAUDE_STATE.write_text("{}")  # the next session in that folder replaced it; the ledger keeps it
        self.assertEqual({r["id"]: r["cost"] for r in ledger.refresh()}, {"s1": 1.01, "s2": 0.4})

    def test_the_hook_records_claude_codes_figures(self):
        reply = {"type": "assistant", "timestamp": "2026-11-01T09:00:00Z", "cwd": "/x",
                 "message": {"id": "m1", "model": "claude-opus-5-5", "content": [],
                             "usage": {"input_tokens": 100_000, "output_tokens": 0}}}
        ledger.CLAUDE_STATE.write_text(json.dumps({"projects": {"/a": {"lastSessionId": "s1", "lastModelUsage": {
            "claude-opus-5-5": {"costUSD": 0.5, "inputTokens": 125_000}}}}}))
        path = self.transcript([reply], "s1")
        self.patch(worklog.os, fork=lambda: 0, setsid=lambda: None)  # what runs detached runs here
        self.patch(worklog.sys, stdin=io.StringIO(json.dumps({"transcript_path": str(path)})))
        worklog.record([])
        row = json.loads(ledger.LEDGER.read_text())
        self.assertEqual((row["cost"], row["tokens_by_model"]["Opus"]["in"]), (0.5, 125_000))


if __name__ == "__main__":
    unittest.main()
