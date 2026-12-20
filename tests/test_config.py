from ponvara.config import Config


def test_config_defaults_and_env(monkeypatch):
    monkeypatch.setenv("DTRACK_API_KEY", "k")
    monkeypatch.setenv("DEFECTDOJO_TOKEN", "t")
    c = Config()
    assert c.dtrack_api_key == "k"
    assert c.defectdojo_token == "t"
    assert c.dd_product_type == "Dependency-Track"
    assert "dependency-track-api-server" in c.dtrack_api_url
    assert c.verify_ssl is True


def test_config_reads_urls_from_env(monkeypatch):
    monkeypatch.setenv("DTRACK_API_KEY", "k")
    monkeypatch.setenv("DEFECTDOJO_TOKEN", "t")
    monkeypatch.setenv("DEFECTDOJO_URL", "https://dd.example.com")
    assert Config().defectdojo_url == "https://dd.example.com"


def test_push_issues_refuses_an_unknown_severity(monkeypatch):
    from ponvara.__main__ import main

    monkeypatch.setenv("ISSUES_GITHUB_TOKEN", "g")
    monkeypatch.setenv("DEFECTDOJO_TOKEN", "t")
    monkeypatch.setenv("ISSUES_MIN_SEVERITY", "Hgh")
    assert main(["push-issues"]) == 1


def test_issue_repos_allowlist_is_parsed(monkeypatch):
    from ponvara.config import Config

    monkeypatch.setenv("ISSUES_REPOS", "CalebSargeant/timesheet, a/b")
    assert Config().issues_repo_list() == ["calebsargeant/timesheet", "a/b"]


def test_github_commands_refuse_an_app_id_without_its_key(monkeypatch):
    from ponvara.__main__ import main

    monkeypatch.setenv("GITHUB_APP_ID", "123")
    monkeypatch.delenv("GITHUB_APP_PRIVATE_KEY", raising=False)
    monkeypatch.setenv("DEFECTDOJO_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOS", "o/r")
    assert main(["sync-github"]) == 1
    assert main(["push-issues"]) == 1


def test_github_commands_refuse_a_key_that_cannot_sign(monkeypatch):
    from ponvara.__main__ import main

    monkeypatch.setenv("GITHUB_APP_ID", "123")
    monkeypatch.setenv("GITHUB_APP_PRIVATE_KEY", "-----BEGIN PRIVATE KEY-----\ntruncated")
    monkeypatch.setenv("DEFECTDOJO_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOS", "o/r")
    assert main(["sync-github"]) == 1
    assert main(["push-issues"]) == 1


def test_an_org_without_the_app_is_logged_and_fails(monkeypatch):
    import ponvara.__main__ as cli

    class _NoApp:
        def __init__(self, *a, **k):
            pass

        def list_org_repos(self, org):
            raise LookupError(f"the GitHub App is not installed on {org}")

    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setenv("DEFECTDOJO_TOKEN", "x")
    monkeypatch.delenv("GITHUB_REPOS", raising=False)
    monkeypatch.setenv("GITHUB_ORG", "acme")
    monkeypatch.setattr(cli, "GitHubClient", _NoApp)
    assert cli.main(["sync-github"]) == 1
