"""Turn OpenShift API output into a list of readable problems."""


def _conditions(item):
    conditions = item.get("status", {}).get("conditions") or []
    return {c["type"]: c["status"] for c in conditions}


def openshift_problems(resources):
    """Return the problems found in operators, nodes, pools and CSRs."""
    problems = []

    for item in resources["clusteroperators"]["items"]:
        name, state = item["metadata"]["name"], _conditions(item)
        if state.get("Available") != "True":
            problems.append(f"operator {name} is not available")
        if state.get("Degraded") == "True":
            problems.append(f"operator {name} is degraded")
        if state.get("Progressing") == "True":
            problems.append(f"operator {name} is still progressing")

    for item in resources["nodes"]["items"]:
        name = item["metadata"]["name"]
        if _conditions(item).get("Ready") != "True":
            problems.append(f"node {name} is not ready")
        if item.get("spec", {}).get("unschedulable"):
            problems.append(f"node {name} is cordoned")

    for item in resources["machineconfigpools"]["items"]:
        name, state = item["metadata"]["name"], _conditions(item)
        if item.get("spec", {}).get("paused"):
            problems.append(f"machine config pool {name} is paused")
        if state.get("Degraded") == "True":
            problems.append(f"machine config pool {name} is degraded")
        if state.get("Updated") != "True":
            problems.append(f"machine config pool {name} is not updated")

    for item in resources["certificatesigningrequests"]["items"]:
        if not _conditions(item):
            problems.append(f"certificate request {item['metadata']['name']} is pending")

    return problems


class FilterModule:
    """Register the filter with Ansible."""

    def filters(self):
        return {"openshift_problems": openshift_problems}
