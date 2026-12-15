"""Behaviour of scripts/get_execution.py with a fake HTTP layer."""

import sys

import pytest

from .fakes import FakeResponse

import get_execution as ge


def execution(status, nodes=None):
    return {"data": {
        "pipelineExecutionSummary": {"status": status, "runSequence": 7},
        "executionGraph": {"nodeMap": nodes or {}},
    }}


NODES = {
    "n1": {"identifier": "say", "status": "Failed",
           "failureInfo": {"message": "exit 1"},
           "stepParameters": {"spec": {"source": {"spec": {"script": "echo hi, bob!"}}}}},
    "n2": {"identifier": "other", "status": "Success"},
}


@pytest.fixture
def wired(http, monkeypatch):
    monkeypatch.setattr(ge.requests, "get", http.get)
    monkeypatch.setattr(ge.requests, "post", http.post)
    return http


def test_latest_execution_lookup(wired, cfg):
    wired.add("POST", "/execution/summary", FakeResponse({"data": {"content": [{"planExecutionId": "plan9"}]}}))
    assert ge.latest_execution_id("p1", cfg=cfg) == "plan9"
    call = wired.calls[0]
    assert "pipelineIdentifier=p1&size=1" in call["url"]
    assert call["json"] == {"filterType": "PipelineExecution"}


def test_latest_execution_none_found(wired, cfg):
    wired.add("POST", "/execution/summary", FakeResponse({"data": {"content": []}}))
    with pytest.raises(RuntimeError, match="No executions"):
        ge.latest_execution_id("p1", cfg=cfg)


def test_fetch_execution_url(wired, cfg):
    wired.add("GET", "/execution/v2/plan1", FakeResponse(execution("Success")))
    ge.fetch_execution("plan1", cfg=cfg)
    assert wired.calls[0]["url"] == (
        "https://h.test/pipeline/api/pipelines/execution/v2/plan1"
        "?accountIdentifier=acc&orgIdentifier=org1&projectIdentifier=proj1"
        "&renderFullBottomGraph=true"
    )


def test_fetch_error(wired, cfg):
    wired.add("GET", "execution/v2", FakeResponse(status=500, text="boom"))
    with pytest.raises(RuntimeError, match=r"500.*boom"):
        ge.fetch_execution("plan1", cfg=cfg)


class Seq:
    """Returns successive statuses for the execution endpoint."""
    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.calls = 0

    def get(self, url, **kw):
        self.calls += 1
        return FakeResponse(execution(self.statuses.pop(0)))


def test_wait_polls_until_terminal(monkeypatch, cfg):
    seq = Seq(["Queued", "Running", "ApprovalWaiting", "Success"])
    monkeypatch.setattr(ge.requests, "get", seq.get)
    sleeps = []
    out = ge.wait_for_execution("p", cfg=cfg, timeout=100, interval=3, sleep=sleeps.append)
    assert ge.execution_status(out) == "Success"
    assert seq.calls == 4 and sleeps == [3, 3, 3]


def test_wait_times_out(monkeypatch, cfg):
    seq = Seq(["Running"] * 10)
    monkeypatch.setattr(ge.requests, "get", seq.get)
    now = [0.0]

    def sleep(s):
        now[0] += s

    with pytest.raises(TimeoutError, match="Running"):
        ge.wait_for_execution("p", cfg=cfg, timeout=10, interval=4,
                              sleep=sleep, clock=lambda: now[0])
    assert seq.calls < 10


def test_step_results_and_parameters():
    ex = execution("Failed", NODES)
    assert ge.step_results(ex) == [
        {"identifier": "say", "status": "Failed", "message": "exit 1"},
        {"identifier": "other", "status": "Success", "message": None},
    ]
    assert ge.step_parameters(ex, "say")["spec"]["source"]["spec"]["script"] == "echo hi, bob!"
    assert ge.step_parameters(ex, "missing") == {}


def run_main(monkeypatch, cfg, argv):
    monkeypatch.setattr(ge, "load_harness_config", lambda **kw: cfg)
    monkeypatch.setattr(sys, "argv", ["x", *argv])
    with pytest.raises(SystemExit) as e:
        ge.main()
    return e.value.code


def test_main_success_exit_0_and_output(wired, cfg, monkeypatch, capsys):
    wired.add("GET", "execution/v2/plan1", FakeResponse(execution("Success", NODES)))
    assert run_main(monkeypatch, cfg, ["--execution", "plan1"]) == 0
    out = capsys.readouterr().out
    assert "status: Success" in out and "runSequence: 7" in out
    assert "say: Failed - exit 1" in out


def test_main_failed_exit_1(wired, cfg, monkeypatch):
    wired.add("GET", "execution/v2/plan1", FakeResponse(execution("Failed")))
    assert run_main(monkeypatch, cfg, ["--execution", "plan1"]) == 1


def test_main_pipeline_uses_latest(wired, cfg, monkeypatch):
    wired.add("POST", "/execution/summary", FakeResponse({"data": {"content": [{"planExecutionId": "planX"}]}}))
    wired.add("GET", "execution/v2/planX", FakeResponse(execution("Success")))
    assert run_main(monkeypatch, cfg, ["--pipeline", "p1"]) == 0


def test_main_wait_timeout_exit_2(wired, cfg, monkeypatch):
    wired.add("GET", "execution/v2/plan1", FakeResponse(execution("Running")))
    code = run_main(monkeypatch, cfg, ["--execution", "plan1", "--wait", "--timeout", "0", "--interval", "0"])
    assert code == 2


def test_main_requires_execution_or_pipeline(cfg, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x"])
    with pytest.raises(SystemExit) as e:
        ge.main()
    assert e.value.code == 2


def delegates(wired, payload):
    wired.add("GET", "/ng/api/delegate-setup/listDelegates", FakeResponse(payload))


def test_connected_delegates_filters_disconnected(wired, cfg):
    delegates(wired, {"resource": {"delegates": [
        {"name": "a", "connected": True}, {"name": "b", "connected": False}]}})
    assert [d["name"] for d in ge.connected_delegates(cfg=cfg)] == ["a"]
    assert "accountIdentifier=acc&orgIdentifier=org1&projectIdentifier=proj1" in wired.calls[0]["url"]


def test_connected_delegates_list_under_data(wired, cfg):
    delegates(wired, {"data": [{"name": "a", "status": "CONNECTED"}]})
    assert len(ge.connected_delegates(cfg=cfg)) == 1


def test_connected_delegates_unknown_shape_is_empty(wired, cfg):
    delegates(wired, {"weird": 1})
    assert ge.connected_delegates(cfg=cfg) == []


def test_connected_delegates_falls_back_to_post(wired, cfg):
    wired.add("GET", "listDelegates", FakeResponse(status=405))
    wired.add("POST", "listDelegates", FakeResponse({"resource": [{"connected": True}]}))
    assert len(ge.connected_delegates(cfg=cfg)) == 1
    assert wired.calls[1]["json"] == {"filterType": "Delegate"}


def test_connected_delegates_error_raises(wired, cfg):
    wired.add("GET", "listDelegates", FakeResponse(status=403, text="no"))
    with pytest.raises(RuntimeError, match="403"):
        ge.connected_delegates(cfg=cfg)


def test_plan_execution_id_reads_trigger_response():
    assert ge.plan_execution_id({"data": {"planExecution": {"uuid": "abc"}}}) == "abc"


def test_plan_execution_id_missing_raises():
    with pytest.raises(RuntimeError, match="planExecution"):
        ge.plan_execution_id({"data": {}})
