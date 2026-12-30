"""Stands in for GitHub's issues. It keeps them in memory, and answers as the real API does."""

from unittest import mock

ENVIRONMENT = {"GITHUB_TOKEN": "secret", "GITHUB_API_URL": "https://api.example",
               "GITHUB_REPOSITORY": "someone/private", "GITHUB_REPOSITORY_OWNER": "Someone"}


class FakeGitHub:
    def __init__(self, test):
        self.issues = []
        self.pinned = set()
        self.calls = []
        self.assignable = {"someone"}
        self.events = {}  # The events of each issue, by its number.
        self.graphql_error = None
        patch = mock.patch("snow_watch.issues.ask", self.ask)
        patch.start()
        test.addCleanup(patch.stop)

    def add(self, body, title="", **more):
        number = len(self.issues) + 1
        self.issues.append({"number": number, "node_id": f"I_{number}", "title": title, "body": body,
                            "state": "open", "assignees": [], **more})
        return self.issues[-1]

    def assign(self, issue, names):
        """As in GitHub, a name that cannot be assigned is left out, and each other one makes an event."""
        for person in [{"login": name} for name in names if name.lower() in self.assignable]:
            issue["assignees"] = [*issue["assignees"], person]
            self.events.setdefault(issue["number"], []).append({"event": "assigned", "assignee": person})

    def notifications(self):
        """The numbers of the issues that the owner was told of, one for each time."""
        return [number for number, events in self.events.items() for event in events if event["event"] == "assigned"]

    def changes(self):
        """The calls that change something."""
        return [(method, path) for method, path, body in self.calls
                if method != "GET" and not str((body or {}).get("query")).startswith("query")]

    def ask(self, service, url, method="GET", body=None, headers=None):
        assert headers["Authorization"] == "Bearer secret"
        path = url.removeprefix("https://api.example")
        self.calls.append((method, path, body))
        issues = "/repos/someone/private/issues"
        if method == "GET" and path.startswith(issues + "?"):
            wanted = dict(pair.split("=") for pair in path.partition("?")[2].split("&"))
            assert wanted["sort"] == "created", "an issue can move to another page while a run reads"
            found = [i for i in self.issues if wanted.get("state") == "all" or i["state"] == "open"]
            if wanted.get("direction") != "asc":
                found.reverse()
            size, page = int(wanted.get("per_page", 30)), int(wanted.get("page", 1))
            return [dict(issue) for issue in found[size * (page - 1):size * page]]
        if method == "POST" and path == issues:
            issue = self.add(body["body"], body["title"])
            self.assign(issue, body.get("assignees", []))
            return dict(issue)
        if method == "POST" and path.endswith("/assignees"):
            issue = self.issues[int(path.split("/")[-2]) - 1]
            self.assign(issue, body["assignees"])
            return dict(issue)
        if method == "GET" and path.endswith("/events?per_page=100"):
            return self.events.get(int(path.split("/")[-2]), [])
        if method == "PATCH" and path.startswith(issues + "/"):
            issue = self.issues[int(path.rpartition("/")[2]) - 1]
            issue.update(body)
            return dict(issue)
        if method == "POST" and path == "/graphql":
            if self.graphql_error:
                return {"data": None, "errors": [{"message": self.graphql_error}]}
            node = body["variables"]["id"]
            if "pinIssue" in body["query"]:
                self.pinned.add(node)
                return {"data": {"pinIssue": {"issue": {"isPinned": True}}}}
            return {"data": {"node": {"isPinned": node in self.pinned}}}
        raise AssertionError(f"GitHub has no {method} {path}")
