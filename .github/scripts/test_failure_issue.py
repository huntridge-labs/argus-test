"""Tests for failure_issue.py. A pretend GitHub keeps the issues in a list.

Run them with: python -m unittest discover .github/scripts
"""

import contextlib
import io
import json
import pathlib
import subprocess
import unittest
from unittest import mock

import failure_issue

REPO = "huntridge-labs/argus-test"


class PretendGitHub:
    def __init__(self, failed_jobs=1, assigning="works"):
        self.issues = []
        self.comments = []
        self.failed_jobs = failed_jobs
        self.assigning = assigning
        self.log = ""

    def gh(self, *args):
        if args[0] == "api" and "/issues?" in args[-1]:
            return json.dumps([[i for i in self.issues if i["open"]]])
        if args[0] == "api" and args[-1].startswith("assignees[]="):
            if self.assigning == "fails":
                raise subprocess.CalledProcessError(1, "gh", stderr="HTTP 403")
            issue = self.issues[int(args[3].split("/")[-2]) - 1]
            if self.assigning == "works":
                issue["assignees"].append({"login": args[-1].split("=")[1]})
            return json.dumps(issue)
        if args[0] == "api":
            jobs = [
                {"name": f"job {n} @main", "conclusion": "failure", "html_url": f"https://example.test/{n}"}
                for n in range(self.failed_jobs)
            ]
            jobs.append({"name": "fine", "conclusion": "success", "html_url": ""})
            return json.dumps([{"jobs": jobs[:20]}, {"jobs": jobs[20:]}])

        option = dict(zip(args, args[1:]))
        if args[1] == "create":
            number = len(self.issues) + 1
            self.issues.append(
                {
                    "number": number,
                    "title": option["--title"],
                    "body": option["--body"],
                    "open": True,
                    "assignees": [],
                }
            )
            return f"https://github.com/{REPO}/issues/{number}\n"
        issue = self.issues[int(args[2]) - 1]
        if args[1] == "edit":
            issue["body"] = option["--body"]
        if args[1] == "close":
            issue["open"] = False
            self.comments.append(option["--comment"])
        return ""

    def run_ends(self, conclusion, workflow="Argus Test Suite", date="2026-12-20"):
        env = {
            "GITHUB_REPOSITORY": REPO,
            "WORKFLOW": workflow,
            "CONCLUSION": conclusion,
            "RUN_ID": "1",
            "RUN_URL": f"https://example.test/run/{date}",
            "RUN_DATE": f"{date}T09:00:00Z",
        }
        log = io.StringIO()
        with mock.patch.object(failure_issue, "gh", self.gh), contextlib.redirect_stdout(log):
            failure_issue.main(env)
        self.log += log.getvalue()

    def open_titles(self):
        return [i["title"] for i in self.issues if i["open"]]


class FailureIssueTest(unittest.TestCase):
    def test_many_failed_jobs_open_one_issue(self):
        github = PretendGitHub(failed_jobs=31)
        github.run_ends("failure")

        self.assertEqual(github.open_titles(), ["Argus Test Suite is failing"])
        body = github.issues[0]["body"]
        self.assertIn("31 of 32 jobs failed", body)
        self.assertIn("and 21 more", body)

    def test_a_new_issue_is_assigned_once(self):
        github = PretendGitHub()
        github.run_ends("failure", date="2026-12-20")
        github.run_ends("failure", date="2026-12-27")

        self.assertEqual(github.issues[0]["assignees"], [{"login": failure_issue.ASSIGNEE}])
        self.assertNotIn("::warning::", github.log)

    def test_the_issue_still_opens_when_github_refuses_the_assignee(self):
        for refusal in ("fails", "is ignored"):
            with self.subTest(refusal):
                github = PretendGitHub(assigning=refusal)
                github.run_ends("failure")

                self.assertEqual(github.open_titles(), ["Argus Test Suite is failing"])
                self.assertEqual(github.issues[0]["assignees"], [])
                self.assertIn("::warning::", github.log)

    def test_the_next_failure_updates_the_same_issue(self):
        github = PretendGitHub()
        github.run_ends("failure", date="2026-12-20")
        github.run_ends("failure", date="2026-12-27")

        self.assertEqual(len(github.issues), 1)
        self.assertIn("2026-12-27", github.issues[0]["body"])

    def test_a_pass_closes_it_and_a_new_failure_opens_a_new_one(self):
        github = PretendGitHub()
        github.run_ends("failure")
        github.run_ends("success")
        self.assertEqual(github.open_titles(), [])
        self.assertEqual(len(github.comments), 1)

        github.run_ends("failure")
        self.assertEqual(len(github.issues), 2)

    def test_each_workflow_has_its_own_issue(self):
        github = PretendGitHub()
        github.run_ends("failure")
        github.run_ends("failure", workflow="Release check")
        github.run_ends("success", workflow="Release check")

        self.assertEqual(github.open_titles(), ["Argus Test Suite is failing"])

    def test_a_cancelled_run_or_a_first_pass_changes_nothing(self):
        github = PretendGitHub()
        github.run_ends("cancelled")
        github.run_ends("success")

        self.assertEqual(github.issues, [])

    def test_a_run_that_never_started_still_opens_an_issue(self):
        github = PretendGitHub(failed_jobs=0)
        github.run_ends("startup_failure")

        self.assertIn("may not have started", github.issues[0]["body"])

    def test_the_issue_links_to_a_heading_that_exists(self):
        top = pathlib.Path(__file__).parents[2]
        for workflow, guide in failure_issue.GUIDES.items():
            with self.subTest(workflow):
                github = PretendGitHub()
                github.run_ends("failure", workflow=workflow)

                self.assertIn(f"/blob/main/{guide})", github.issues[0]["body"])
                page, heading = guide.split("#")
                self.assertIn("## " + heading.replace("-", " "), (top / page).read_text().lower())

    def test_job_names_cannot_mention_people(self):
        github = PretendGitHub()
        github.run_ends("failure")

        self.assertIn("[`job 0 @main`]", github.issues[0]["body"])


if __name__ == "__main__":
    unittest.main()
