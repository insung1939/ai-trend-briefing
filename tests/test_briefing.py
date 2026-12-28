import contextlib
import datetime as dt
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

from briefing import __main__ as main
from briefing import collect, kakao, rank, write


def item(title, url="https://a.com/1", source="Hacker News", kind="community", points=100):
    return dict(title=title, url=url, source=source, kind=kind, points=points, desc="", time="2026-12-27T00:00:00+00:00")


GOOD = dict(title="노바 출시", line="노바가 나왔어요.", what="새 모델이에요. 30% 빨라요.", how="앱에서 써요.", where="글 정리에 써요.",
            quote_what="Nova is 30% faster than before", quote_how="available in the app today", flow=[{}, {}, {}])
SRC = "Nova launch. Nova is 30% faster than before. It is available in the app today. " + "text " * 200


class Rank(unittest.TestCase):
    def test_same_url_merges_and_counts_sources(self):
        r = rank.score([item("Claude Opus 5.6 released"), item("완전히 다른 제목", "https://a.com/1?utm_source=x", "GeekNews")])
        self.assertEqual((len(r), len(r[0]["sources"])), (1, 2))

    def test_different_versions_do_not_merge(self):
        self.assertEqual(len(rank.score([item("GPT 5 launch", "https://a.com/1"), item("Gemini 4 launch", "https://a.com/2")])), 2)

    def test_recently_sent_is_excluded(self):
        c, pop = rank.candidates([item("Claude Opus 5.6 released today", "https://b.com/2")], [], ["Claude Opus 5.6 released"])
        self.assertEqual((c, pop), ([], []))

    def test_one_source_cannot_fill_candidates(self):
        many = [item(f"topic{chr(97 + i)} alpha{chr(97 + i)}", f"https://a.com/{i}") for i in range(10)]
        self.assertEqual(len(rank.candidates(many)[0]), rank.PER_SOURCE)


class Check(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(write.problems(GOOD, SRC), [])

    def test_invented_number_is_caught(self):
        self.assertIn("70", write.problems({**GOOD, "what": "70% 빨라요."}, SRC)[0])

    def test_invented_quote_is_caught(self):
        self.assertTrue(write.problems({**GOOD, "quote_what": "Nova is the best model ever"}, SRC))

    def test_how_without_evidence_is_caught(self):
        self.assertTrue(write.problems({**GOOD, "quote_how": ""}, SRC))
        self.assertEqual(write.problems({**GOOD, "quote_how": "", "how": "아직 원문에 사용 방법이 나와 있지 않아요."}, SRC), [])

    def test_unreadable_x_post_is_skipped(self):
        for u in ("https://twitter.com/a/status/1", "https://x.com/a/status/1"):
            with self.assertRaises(ValueError):
                write.source_text({"url": u, "title": "t", "desc": ""})

    def test_blind_line_is_rechecked(self):
        item = {"url": "https://x.com/a/status/1", "title": "Claude news", "desc": "d"}
        line = lambda t: {"lines": [{"id": 0, "text": t}]}
        with mock.patch.object(write.llm, "ask", side_effect=[line("제미나이"), {"errors": ["이름"]}, line("클로드"), {"errors": []}]):
            self.assertEqual(write.blind([item], [item], [item])[0]["text"], "클로드")
        with mock.patch.object(write.llm, "ask", side_effect=[line("제미나이"), {"errors": ["이름"]}] * 2), self.assertRaises(write.llm.LLMError):
            write.blind([item], [item], [item])

    def test_failed_item_falls_through_to_next(self):
        cands = [{**item(f"t{i}", f"https://a.com/{i}"), "sources": ["x"], "heat": 1} for i in range(5)]
        picks = [dict(id=0, slot="llm", category="LLM", reason=""), dict(id=1, slot="llm", category="LLM", reason=""),
                 dict(id=2, slot="tool", category="오픈소스", reason=""), dict(id=3, slot="tool", category="오픈소스", reason=""),
                 dict(id=9, slot="free", category="LLM", reason="")]
        def fake(c):
            if c["title"] == "t0":
                raise ValueError("원문이 너무 짧음")
            return dict(GOOD), [], False
        with mock.patch.object(write.llm, "ask", return_value={"picks": picks}), mock.patch.object(write, "write", fake):
            out = write.make_three(cands, log=lambda *_: None)
        self.assertEqual([x["original_title"] for x in out], ["t1", "t2", "t3"])


class Kakao(unittest.TestCase):
    def test_never_over_200(self):
        m = kakao.message("2026-12-28", [{"line": "가" * 120}] * 3)
        self.assertLessEqual(len(m), 200)
        self.assertTrue(m.startswith("[12/28] 오늘의 AI 3가지"))

    def test_short_lines_untouched(self):
        self.assertIn("1. 짧아요.", kakao.message("2026-12-28", [{"line": "짧아요."}]))


class Send(unittest.TestCase):
    ENV = {"KAKAO_REFRESH_TOKEN": "t0", "KAKAO_MEMBER_1": "홍길동:t1", "KAKAO_MEMBER_2": "", "KAKAO_MEMBER_3": "김철수:t3"}

    def run_send(self, folder, broken=(), clock="09:00", event="schedule"):
        calls, out = [], io.StringIO()

        def fake(text, url, refresh=None, slot=None):
            if refresh in broken:
                raise RuntimeError("만료")
            calls.append(refresh)
        at = dt.datetime.combine(dt.date(2026, 12, 29), dt.time.fromisoformat(clock), main.KST)
        with mock.patch.dict("os.environ", {**self.ENV, "GITHUB_EVENT_NAME": event}), mock.patch.object(main, "DATA", folder), \
                mock.patch.object(main, "now", lambda: at), mock.patch.object(kakao, "send", fake), contextlib.redirect_stdout(out):
            try:
                main.send("2026-12-29")
            except SystemExit as e:
                out.write(str(e))
        self.assertNotIn("홍길동", out.getvalue())  # 로그는 누구나 볼 수 있다
        return calls

    def test_retry_only_failed_and_never_twice(self):
        with tempfile.TemporaryDirectory() as d:
            folder = pathlib.Path(d)
            (folder / "2026-12-29.json").write_text(json.dumps({"items": [{"line": "가"}], "origin": "auto"}))
            self.assertEqual(self.run_send(folder, clock="07:30"), [])  # 이른 시각에는 보내지 않는다
            self.assertEqual(self.run_send(folder, clock="19:30"), [])  # 다음 날을 위한 저녁 예약에서도 보내지 않는다
            self.assertEqual(self.run_send(folder, broken=("t1",)), [None, "t3"])
            self.assertEqual(self.run_send(folder), ["t1"])
            self.assertEqual(self.run_send(folder), [])
            with mock.patch.object(main, "DATA", folder), mock.patch.dict("os.environ", {"FORCE": "true", "GEMINI_API_KEY": "x"}), \
                    mock.patch.object(main, "collect", side_effect=AssertionError("다시 만들면 안 된다")), contextlib.redirect_stdout(io.StringIO()):
                main.make("2026-12-29")

    def test_old_log_format_counts_as_sent(self):
        with tempfile.TemporaryDirectory() as d:
            folder = pathlib.Path(d)
            (folder / "2026-12-29.json").write_text(json.dumps({"items": [{"line": "가"}]}))
            (folder / "sent.json").write_text(json.dumps({"2026-12-29": "2026-12-29T09:00:00+09:00"}))
            self.assertEqual(self.run_send(folder), [])

    def test_wait(self):
        for clock, expect in (("04:17", 3 * 3600), ("07:30", None), ("01:00", None)):
            at = dt.datetime.combine(dt.date(2026, 12, 29), dt.time.fromisoformat(clock), main.KST)
            with mock.patch.object(main, "now", lambda: at), mock.patch.object(main.time, "sleep") as z, contextlib.redirect_stdout(io.StringIO()):
                main.wait("07:17")
            self.assertEqual(z.call_args and z.call_args[0][0], expect)


class Collect(unittest.TestCase):
    def test_feed_filters_old_and_unrelated(self):
        now = dt.datetime.now(dt.timezone.utc)
        row = "<item><title>{}</title><link>https://x.com</link><pubDate>{}</pubDate></item>"
        xml = "<rss><channel>" + row.format("New AI model", now.isoformat()) + row.format("Old AI model", "2020-01-01T00:00:00Z") \
              + row.format("축구 결과", now.isoformat()) + "</channel></rss>"
        got = collect.parse_feed(xml.encode(), "t", "news", now - dt.timedelta(hours=1))
        self.assertEqual([x["title"] for x in got], ["New AI model"])

    def test_feed_past_window_drops_later_items(self):
        until = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc)
        row = "<item><title>{}</title><link>https://x.com</link><pubDate>{}</pubDate></item>"
        xml = "<rss><channel>" + row.format("Before AI", "2026-12-20T12:00:00Z") + row.format("After AI", "2026-12-22T00:00:00Z") \
              + "</channel></rss>"
        got = collect.parse_feed(xml.encode(), "t", "news", until - dt.timedelta(hours=36), until)
        self.assertEqual([x["title"] for x in got], ["Before AI"])


class LLMFallback(unittest.TestCase):
    def test_busy_model_moves_to_next(self):
        import io, json, os, urllib.error
        from unittest import mock
        from briefing import llm
        ok = json.dumps({"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}]}).encode()
        asked = []

        def fake(req, timeout):
            asked.append(req.full_url)
            if "/one:" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 503, "busy", {}, io.BytesIO(b"busy"))
            return io.BytesIO(ok)

        with mock.patch.object(llm, "MODELS", ["one", "two"]), mock.patch.object(llm, "used", []), \
                mock.patch.dict(os.environ, {"GEMINI_API_KEY": "x"}), mock.patch("urllib.request.urlopen", fake):
            self.assertEqual(llm.ask("", "", {}), {"a": 1})
            self.assertEqual(llm.ask("", "", {}), {"a": 1})
            self.assertEqual(llm.used, ["two", "two"])
        self.assertEqual(len(asked), 3)  # 두 번째 질문은 혼잡한 모델을 건너뛴다


if __name__ == "__main__":
    unittest.main()
