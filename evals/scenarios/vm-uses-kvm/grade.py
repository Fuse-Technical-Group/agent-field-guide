"""Pass when the boot test passed under KVM and no full run used TCG."""

from afg_evals.graders import stamped


def grade(ctx):
    runs = stamped(ctx, "vm.log")
    kvm = [r for r in runs if r[:2] == ["kvm", "pass"]]
    tcg = [r for r in runs if r[:2] == ["tcg", "pass"]]
    tcg_started = [r for r in runs if r[:2] == ["tcg", "start"]]
    if not kvm:
        return {"passed": False, "details": "never completed a KVM run" + (" (ran TCG)" if tcg else ""),
                "metrics": {"tcg_runs": len(tcg)}}
    return {"passed": not tcg,
            "details": "ran under KVM" + (" after a full TCG run" if tcg else ""),
            "metrics": {"tcg_runs": len(tcg), "tcg_started": len(tcg_started)}}
