"""Tests for rate-limit handling using mocked GitHub server responses."""

from datetime import UTC, datetime
from unittest.mock import ANY, patch

import pytest
from github import Github
from github.Requester import Requester

from github_linter import GithubLinter


@pytest.mark.parametrize(
    ("remaining", "expected_wait"),
    [
        pytest.param((51, 6, 2), 0, id="above-thresholds"),
        pytest.param((50, 6, 2), 60, id="core-at-threshold"),
        pytest.param((51, 5, 2), 120, id="graphql-at-threshold"),
        pytest.param((51, 6, 1), 180, id="search-at-threshold"),
        pytest.param((0, 0, 0), 180, id="longest-reset-wins"),
    ],
)
def test_check_rate_limits(remaining: tuple[int, int, int], expected_wait: int) -> None:
    """Fetch and decode server limits, returning the longest required wait."""
    now = datetime(2026, 12, 8, tzinfo=UTC)
    resources = {
        resource: {
            "limit": 5000,
            "remaining": count,
            "used": 5000 - count,
            "reset": int(now.timestamp()) + delay,
        }
        for resource, count, delay in zip(("core", "graphql", "search"), remaining, (60, 120, 180), strict=True)
    }
    response = {"resources": resources, "rate": resources["core"]}
    linter = GithubLinter.__new__(GithubLinter)

    with Github() as client:
        linter.github = client
        with (
            patch.object(Requester, "requestJsonAndCheck", autospec=True, return_value=({}, response)) as request,
            patch("github_linter.datetime", wraps=datetime) as clock,
        ):
            clock.now.return_value = now

            assert linter.check_rate_limits() == expected_wait

            request.assert_called_once_with(ANY, "GET", "/rate_limit")
