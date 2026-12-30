"""The issues of the private repository. They hold the page "Snow now" and the alerts."""

import itertools
from collections.abc import Mapping

from snow_watch import Stop
from snow_watch.web import ask


class Issues:
    def __init__(self, environment: Mapping[str, str]):
        def value(name: str) -> str:
            if not environment.get(name):
                raise Stop(f"the variable {name} is empty")
            return environment[name]

        self.api = value("GITHUB_API_URL").rstrip("/")
        self.repository = value("GITHUB_REPOSITORY")
        self.owner = value("GITHUB_REPOSITORY_OWNER")
        self.headers = {"Authorization": "Bearer " + value("GITHUB_TOKEN"),
                        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}

    def ask(self, method: str, path: str, body: object = None) -> object:
        return ask("GitHub", self.api + path, method, body, self.headers)

    def all(self) -> list[dict]:
        """Reads all issues, open and closed, the oldest first.

        In this order a new issue comes at the end, so it moves no other one to a page that
        was already read. GitHub's search is not used, because it can be late.
        """
        found: list[dict] = []
        for number in itertools.count(1):
            page = self.ask("GET", f"/repos/{self.repository}/issues?state=all&sort=created&direction=asc"
                                   f"&per_page=100&page={number}")
            if not isinstance(page, list):  # An alert that this run does not see would come twice.
                raise Stop("GitHub gave no list of issues")
            if not page:
                break
            found += page
        return [issue for issue in found if "pull_request" not in issue]  # For GitHub, these are issues too.

    def create(self, title: str, body: str, for_owner: bool = False) -> dict:
        """Makes an issue. With `for_owner`, it is assigned to the owner, so GitHub notifies them.

        GitHub leaves out an assignee that it does not accept, and says nothing. Nobody would
        then hear of the alert, so that stops the run.
        """
        issue = self.ask("POST", f"/repos/{self.repository}/issues",
                         {"title": title, "body": body, "assignees": [self.owner] if for_owner else []})
        if for_owner and self.owner.lower() not in [person["login"].lower() for person in issue["assignees"]]:
            raise Stop(f"GitHub made issue {issue['number']}, but did not assign it to {self.owner}")
        return issue

    def rewrite(self, number: int, title: str, body: str) -> None:
        """Replaces the text of an issue, and opens it when it is closed."""
        self.ask("PATCH", f"/repos/{self.repository}/issues/{number}",
                 {"title": title, "body": body, "state": "open"})

    def pin(self, node_id: str) -> None:
        """Pins an issue, when it is not pinned yet. Only GraphQL can do that."""
        issue = self.graphql("query($id: ID!) { node(id: $id) { ... on Issue { isPinned } } }", node_id)
        if not issue["node"]["isPinned"]:
            self.graphql("mutation($id: ID!) { pinIssue(input: {issueId: $id}) { issue { isPinned } } }", node_id)

    def graphql(self, query: str, node_id: str) -> dict:
        answer = self.ask("POST", "/graphql", {"query": query, "variables": {"id": node_id}})
        if answer.get("errors"):  # GraphQL sends an error with status 200.
            raise Stop("GitHub cannot pin the page: " + "; ".join(e["message"] for e in answer["errors"]))
        return answer["data"]
