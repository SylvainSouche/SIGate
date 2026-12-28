"""Guards on .github/workflows/crawl-services.yml: the properties that keep a
long unattended crawl safe. Text checks only (no YAML library needed).

Run: python3 -m pytest catalog/tests -q
"""

import re
from pathlib import Path

TEXT = (
    Path(__file__).resolve().parents[2] / ".github" / "workflows" / "crawl-services.yml"
).read_text(encoding="utf8")


def job(name):
    match = re.search(rf"^  {name}:\n(.*?)(?=^  [a-z]+:\n|\Z)", TEXT, re.S | re.M)
    assert match, f"no job {name}"
    return match.group(1)


def test_it_runs_on_a_schedule_and_by_hand_and_only_one_at_a_time():
    assert re.search(r"^\"on\":", TEXT, re.M)  # quoted, as in test.yml
    assert "schedule:" in TEXT and "workflow_dispatch:" in TEXT
    assert re.search(
        r"concurrency:\n  group: crawl-services\n  cancel-in-progress: false", TEXT
    )


def test_a_push_starts_the_crawl_only_when_the_commit_says_so():
    assert re.search(r"  push:\n.*?branches: \[expand-sources\]", TEXT, re.S)
    plan = job("plan")
    assert "github.event_name != 'push'" in plan
    assert "contains(github.event.head_commit.message, '[crawl]')" in plan
    # the schedule and the manual run are not subject to the check
    assert "schedule:" in TEXT and "workflow_dispatch:" in TEXT


def test_the_three_jobs_depend_on_each_other_as_designed():
    assert re.search(
        r"^  crawl:\n    needs: plan\n    if: needs.plan.outputs.has_work == 'true'",
        TEXT,
        re.M,
    )
    merge = job("merge")
    assert "needs: [plan, crawl]" in merge
    assert "if: always() &&" in merge  # a failed shard must not lose the others' work


def test_shards_run_in_parallel_and_one_failing_does_not_stop_the_rest():
    crawl = job("crawl")
    assert "fail-fast: false" in crawl
    assert "matrix: ${{ fromJSON(needs.plan.outputs.matrix) }}" in crawl
    assert (
        "max-parallel" not in crawl
    )  # countries are disjoint between shards, so all may run together


def test_the_time_stays_inside_what_github_allows():
    # GitHub stops a hosted job at 360 minutes
    assert '[ "$budget" -gt 300 ] && budget=300' in TEXT
    assert (
        'echo "job_timeout=$(( budget + 40 ))"' in TEXT
        and 'echo "step_timeout=$(( budget + 25 ))"' in TEXT
    )
    assert 300 + 40 < 360
    crawl = job("crawl")
    assert "timeout-minutes: ${{ fromJSON(needs.plan.outputs.job_timeout) }}" in crawl
    assert "timeout-minutes: ${{ fromJSON(needs.plan.outputs.step_timeout) }}" in crawl
    assert "--deadline-minutes ${{ needs.plan.outputs.budget }}" in crawl
    assert "MAX_TOTAL" in TEXT  # a cap on all the minutes a run may use


def test_a_shard_database_is_saved_whatever_happens():
    crawl = job("crawl")
    upload = crawl[crawl.index("Upload the shard database") :]
    assert "if: always()" in upload.split("uses:")[0]
    assert "name: shard-${{ matrix.shard }}" in upload


def test_the_state_is_kept_between_runs_and_kept_alive_when_there_is_nothing_to_do():
    assert "--name scrape-state" in TEXT  # fetched by plan
    # saved by merge, and kept alive by plan when there is nothing to do
    assert TEXT.count("          name: scrape-state") == 2
    assert "retention-days: 90" in TEXT
    assert (
        "gh run download" in TEXT and "--status completed" in TEXT
    )  # cancelled and failed runs count
    assert "Nothing to do - keep the state alive" in TEXT


def test_the_run_also_makes_the_searchable_catalogue_database():
    merge = job("merge")
    assert (
        "crawl.py catalog --db out/services.sqlite --out out/sigate_catalog.sqlite"
        in merge
    )
    assert "name: sigate-catalog" in merge
    # the restart state stays the flat database, not the derived one
    assert "out/services.sqlite\n            out/progress.json" in merge


def test_pipes_cannot_hide_a_failure():
    for step in (
        "run: |\n          set -o pipefail # a failing plan",
        "run: |\n          set -o pipefail # a crashing crawler",
    ):
        assert step in TEXT


def test_the_workflow_uses_only_the_scripts_that_exist():
    for command in re.findall(r"catalog/crawl\.py (plan|run|merge|progress)", TEXT):
        assert command in {"plan", "run", "merge", "progress"}
    assert Path(__file__).resolve().parents[1].joinpath("crawl.py").exists()
