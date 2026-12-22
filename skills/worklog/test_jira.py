"""Tests for jira.py against a made-up Jira."""
import unittest

import jira
from testkit import Base


class JiraApi(unittest.TestCase):
    patch = Base.patch  # Base.setUp stubs the functions these tests call

    def test_issue_and_a_search_over_two_pages(self):
        answers = {
            "/rest/api/3/issue/ABC-2?fields=summary,issuetype,parent,labels": {"fields": {
                "summary": "Fix", "issuetype": {"name": "Sub-task", "subtask": True}, "parent": {"key": "ABC-1"},
                "labels": ["backend", "non-personal-data", "q4"]}},
            None: {"issues": [{"key": "ABC-1", "fields": {"summary": "Export", "issuetype": {"name": "Story"},
                                                          "labels": ["non-personal-data", "backend"]}}],
                   "nextPageToken": "t2", "isLast": False},
            "t2": {"issues": [{"key": "ABC-3", "fields": {"summary": "Import", "issuetype": {"name": "Bug"},
                                                          "labels": ["non-personal-data"]}},
                              {"key": "ABC-4", "fields": {"summary": "Customer", "issuetype": {"name": "Bug"},
                                                          "labels": ["backend"]}}],  # Jira returned it anyway
                   "isLast": True}}
        sent = []

        def call(path, body=None):
            sent.append(dict(body) if body else path)
            return answers[body.get("nextPageToken") if body else path]
        self.patch(jira, call=call)
        self.assertEqual(jira.issue("ABC-2"), {"summary": "Fix", "type": "Sub-task", "subtask": True, "parent": "ABC-1"})
        self.assertEqual(jira.updated("2026-11-01", "2026-11-30"),
                         {"ABC-1": {"summary": "Export", "type": "Story"}, "ABC-3": {"summary": "Import", "type": "Bug"}})
        self.assertEqual(sent[1]["jql"], 'assignee = currentUser() AND labels = "non-personal-data" AND '
                                         'updated >= "2026-11-01" AND updated < "2026-12-01"')

    def test_an_issue_without_the_label_gives_nothing_but_refused(self):
        def call(path, body=None):
            labels = {"ABC-5": ["backend", "personal-data"], "ABC-6": [], "ABC-7": None}[path.split("/")[-1][:5]]
            return {"fields": {"summary": "Mail to Jane Doe", "issuetype": {"name": "Story"},
                               "parent": {"key": "ABC-9"}, "labels": labels}}
        self.patch(jira, call=call)
        for key in ("ABC-5", "ABC-6", "ABC-7"):
            self.assertEqual(jira.issue(key), {"refused": True})

    def test_a_missing_setting_is_named(self):
        self.patch(jira, settings={"jira_url": "https://x.atlassian.net", "jira_email": ""})
        with self.assertRaisesRegex(KeyError, "jira_email"):
            jira.issue("ABC-1")


if __name__ == "__main__":
    unittest.main()
