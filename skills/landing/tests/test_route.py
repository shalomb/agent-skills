"""choose_route: direct push only for a private repo you own with an unprotected, PR-free main."""


def facts(**kw):
    base = dict(host="github", private=True, owner="me", me="me", protected=False, pr_template=False, open_pr=None)
    base.update(kw)
    return base


def test_private_own_unprotected_goes_direct(land):
    assert land.choose_route(facts())["route"] == "direct"


def test_each_signal_forces_a_pr_and_says_why(land):
    for kw, why in (
        (dict(private=False), "public"),
        (dict(owner="acme"), "acme"),
        (dict(protected=True), "protected"),
        (dict(pr_template=True), "template"),
        (dict(open_pr=7), "#7"),
    ):
        r = land.choose_route(facts(**kw))
        assert r["route"] == "pr", kw
        assert why in r["why"], (kw, r["why"])


def test_a_non_github_remote_goes_direct(land):
    assert land.choose_route(facts(host="other", private=None, owner=None, me=None))["route"] == "direct"


def test_unknown_github_facts_never_guess(land):
    r = land.choose_route(facts(private=None))
    assert r["route"] == "unknown"
