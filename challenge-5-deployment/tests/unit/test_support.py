from app.agent import app, root_agent


def test_deployment_serves_the_support_agent():
    assert app.root_agent is root_agent
    assert root_agent.name == "harbor_support"
    assert not root_agent.tools


def test_packaged_policy_supplies_decision_boundaries():
    assert "including day 30" in root_agent.instruction
    assert "including day 14" in root_agent.instruction
    assert "original payment method" in root_agent.instruction
