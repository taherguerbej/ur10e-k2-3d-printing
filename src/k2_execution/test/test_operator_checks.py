"""The operator's prepare service makes the same checks as the benchmark, before any motion or heat (reports/CC_NEXT_STEPS.md, section 3)."""
import time
from types import SimpleNamespace as NS

import numpy as np
from fakes import ActionClient, feed, wait
from test_end_and_evidence import FOOTER, operator


def prepare(n, s, until=3.0):
    """Calls the service and runs the node's own cycle."""
    r = n.served['~/prepare'](None, NS(success=None, message='')); assert r.success, r.message; end = time.monotonic() + until
    while time.monotonic() < end and s.sup.state.value in ('PREPARING', 'ABORTING') and not [x for x in ActionClient.sent if x[0] == '/move_action']: s._tick(); feed(s.sup.robot, s.sup.robot.js[2]); time.sleep(.005)
    return s.sup


def refused(sup, k, word):
    assert not ActionClient.sent, 'the robot was asked to move although the checks had failed (or were never made)'
    assert 210.0 not in [float(x[6:]) for x in k.scripts if x.startswith('M104 S')], 'the nozzle was heated although the checks had failed (or were never made)'
    assert sup.state.value == 'FAULT' and word in sup.fault['text'], (sup.state, sup.fault)


def test_valid_plan_is_checked_then_heated_and_approached(tmp_path, monkeypatch):
    n, s, k = operator(tmp_path, monkeypatch); seen = []; n.services['/check_state_validity'] = (lambda f: lambda rq: (seen.append((k.target, len(ActionClient.sent), list(rq.robot_state.joint_state.position))), f(rq))[1])(n.services['/check_state_validity'])
    sup = prepare(n, s); wait(lambda: (s._tick(), k.target == 210)[1], what='heating'); assert ActionClient.sent and sup.state.value == 'PREPARING'
    assert len(seen) == len(range(0, len(FOOTER.q) - 1, 20)) + 1 and all(T == 0 and not m for T, m, _ in seen), 'checked after heating or motion had begun'
    assert np.allclose(seen[-1][2], FOOTER.q[-1]), 'the last point of the print was not checked'
    v = [e for e in sup.events if e.kind == 'path checked'][0].data; assert v['states'] == len(seen) and v['interval_s'] < .2001 and v['largest_tool_step_mm'] > 0


def test_path_that_hits_the_bed_is_refused(tmp_path, monkeypatch):
    bad = FOOTER.q[len(FOOTER.q) // 2 // 20 * 20]; n, s, k = operator(tmp_path, monkeypatch, valid=lambda q: not np.allclose(q, bad)); refused(prepare(n, s), k, 'print_bed')


def test_only_the_last_point_is_bad(tmp_path, monkeypatch):
    n, s, k = operator(tmp_path, monkeypatch, valid=lambda q: not np.allclose(q, FOOTER.q[-1])); refused(prepare(n, s), k, 'print_bed')


def test_refused_scene(tmp_path, monkeypatch):
    n, s, k = operator(tmp_path, monkeypatch, scene=False); refused(prepare(n, s), k, 'bed')


def test_moveit_with_another_head(tmp_path, monkeypatch):
    n, s, k = operator(tmp_path, monkeypatch, head_error_mm=12.0); refused(prepare(n, s), k, 'head')


def test_moveit_does_not_answer(tmp_path, monkeypatch):
    from fakes import Future
    n, s, k = operator(tmp_path, monkeypatch); n.services['/apply_planning_scene'] = lambda rq: Future(); refused(prepare(n, s, 8.0), k, 'planning scene')


def test_mode_without_moveit_says_so(tmp_path, monkeypatch):
    n, s, k = operator(tmp_path, monkeypatch, q=FOOTER.q[0]); s.sup.robot.moveit = False; prepare(n, s, .5); wait(lambda: (s._tick(), k.target == 210)[1])
    e = [e for e in s.sup.events if e.kind == 'path not checked']; assert e and 'MoveIt' in e[0].data['reason']


def test_one_lost_answer_of_moveit_does_not_refuse_the_print(tmp_path, monkeypatch):
    """Seen on 2026-12-11: move_group answered before it knew the new client ("client will not receive response"), and the preparation ended after 5 s."""
    from fakes import Future
    n, s, k = operator(tmp_path, monkeypatch); real = n.services['/apply_planning_scene']; asked = []
    n.services['/apply_planning_scene'] = lambda rq: (asked.append(1), Future() if len(asked) == 1 else real(rq))[1]
    sup = prepare(n, s, 10.0); assert len(asked) == 2 and sup.state.value == 'PREPARING' and ActionClient.sent, sup.fault
