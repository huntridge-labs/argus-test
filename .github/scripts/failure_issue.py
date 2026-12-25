"""Keep one open issue per failing workflow. Close it when the workflow passes.

Run by .github/workflows/failure-issue.yml, which sets the variables read in main().
"""

import json
import os
import subprocess

ASSIGNEE = "eFAILution"  # New issues go to this GitHub login, so GitHub notifies them.
SHOWN = 10
FAILED = {"failure", "timed_out", "startup_failure"}
GUIDES = {
    "Argus Test Suite": "README.md#when-a-check-goes-red",
    "Release check": "tests/release/README.md#when-it-goes-red",
}


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def fetch(path, key=None):
    """Every page of a GitHub list, as one list."""
    pages = json.loads(gh("api", "--paginate", "--slurp", path))
    return [item for page in pages for item in (page[key] if key else page)]


def marker(workflow):
    return f"<!-- failure-issue: {workflow} -->"


def find_issue(repo, workflow):
    """The number of this workflow's open issue, or None.

    Only looks at issues this bot opened, so nobody else can stand in for one.
    """
    path = f"repos/{repo}/issues?state=open&creator=github-actions%5Bbot%5D&per_page=100"
    for issue in fetch(path):
        if marker(workflow) in (issue["body"] or "") and "pull_request" not in issue:
            return str(issue["number"])
    return None


def write_body(repo, workflow, run_url, date, jobs):
    failed = [job for job in jobs if job["conclusion"] in FAILED]
    lines = [f"The last run failed on {date}. [Open the run]({run_url})", ""]
    if failed:
        lines += [f"{len(failed)} of {len(jobs)} jobs failed:", ""]
        # Backticks stop GitHub from reading "@main" in a job name as a person.
        lines += [f"- [`{job['name'].replace('`', '')}`]({job['html_url']})" for job in failed[:SHOWN]]
        if len(failed) > SHOWN:
            lines += [f"- and {len(failed) - SHOWN} more"]
    else:
        lines += ["No job reported a failure, so the run may not have started."]
    if workflow in GUIDES:
        lines += ["", f"[What to do next](https://github.com/{repo}/blob/main/{GUIDES[workflow]})"]
    lines += ["", "This issue updates after each automatic run and closes itself when one passes.", "", marker(workflow)]
    return "\n".join(lines)


def assign(repo, issue):
    """Give the issue to ASSIGNEE. A refusal only warns, because the issue is already open."""
    path = f"repos/{repo}/issues/{issue}/assignees"
    try:
        answer = json.loads(gh("api", "--method", "POST", path, "-f", f"assignees[]={ASSIGNEE}"))
        # GitHub can answer "fine" and still leave out someone it won't assign.
        assigned = ASSIGNEE.lower() in [person["login"].lower() for person in answer["assignees"]]
    except subprocess.CalledProcessError as error:
        print(error.stderr)
        assigned = False
    if not assigned:
        print(f"::warning::Issue {issue} is open, but GitHub did not assign it to {ASSIGNEE}.")


def main(env=os.environ):
    repo, workflow, run_url = env["GITHUB_REPOSITORY"], env["WORKFLOW"], env["RUN_URL"]
    issue = find_issue(repo, workflow)

    if env["CONCLUSION"] == "success":
        if issue:
            gh("issue", "close", issue, "--repo", repo, "--comment", f"Passing again: {run_url}")
        return

    if env["CONCLUSION"] not in FAILED:
        return  # Cancelled or skipped runs say nothing either way.

    jobs = fetch(f"repos/{repo}/actions/runs/{env['RUN_ID']}/jobs?per_page=100", key="jobs")
    body = write_body(repo, workflow, run_url, env["RUN_DATE"][:10], jobs)
    if issue:
        gh("issue", "edit", issue, "--repo", repo, "--body", body)
    else:
        url = gh("issue", "create", "--repo", repo, "--title", f"{workflow} is failing", "--body", body)
        assign(repo, url.strip().rsplit("/", 1)[-1])


if __name__ == "__main__":
    main()
