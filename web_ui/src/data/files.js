export const WORKSPACE_FILES = [
        {
          path: 'kinetic_sdk/agent/loop_steps.py',
          content: '"""Loop steps written once for sync and async runtimes (ADR-0010)."""\n\nACCEPT = "accept"\nRETRY = "retry"\nFAIL = "fail"\n\ndef accept_final_answer(agent, answer, *, iteration, verification_retries_left, escalated):\n    if agent.completion_policy is not None and agent.task_plan is not None:\n        problems = agent.completion_policy.problems(...)\n        ...\n    if agent.answer_verifier is not None:\n        accepted, feedback = yield ("verify", answer)\n        ...',
        },
        {
          path: 'kinetic_sdk/agent/test_gate.py',
          content: '"""Verification gate: accept final answer only if commands exit 0."""\n\nclass TestGateVerifier:\n    def verify(self, task: str, answer: str, plan=None) -> VerificationResult:\n        for gate in self.commands:\n            result = self._runner(gate)\n            if not outcome.passed:\n                return VerificationResult(False, self._feedback(outcome))\n        return VerificationResult(True, summary)',
        },
        {
          path: 'kinetic_sdk/agent/retry_policy.py',
          content: '"""Cancellation-aware retry backoff policy."""\n\nasync def sleep_backoff_async(delay: float, cancel_event) -> bool:\n    try:\n        await asyncio.wait_for(cancel_event.wait(), timeout=delay)\n        return False  # cancelled\n    except asyncio.TimeoutError:\n        return True',
        },
        {
          path: 'kinetic_sdk/agent/config.py',
          content: '@dataclass(frozen=True)\nclass AgentConfig:\n    max_iterations: int = 20\n    verification_required: bool = False\n    max_verification_retries: int = 2',
        },
        {
          path: 'docs/architecture/0010-shared-agent-loop.md',
          content: '# ADR-0010 — One loop for Agent and AsyncAgent\nStatus: in progress — slice 1 shipped (loop_steps.py + common.py).\nTarget: generator of effects with sync/async drivers.',
        },
      ];
