"""Exercise orchestration/provider configuration without provider requests."""
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from app.config import ROOT
from app.agents.platform_agent import generate, model_provider
from app.reporting import deterministic_draft
from tests.test_reporting import fixture_packet


class AdapterTests(unittest.TestCase):
    def test_specialist_mode_accounts_for_all_agent_invocations(self):
        row=json.loads((ROOT/"data/scenarios.json").read_text())[0]
        packet=fixture_packet(row)
        result=SimpleNamespace(structured_output=deterministic_draft(packet),
                               metrics=SimpleNamespace(get_summary=lambda: {"input_tokens":10}))
        agent=MagicMock(return_value=result)
        with patch.dict(os.environ,{"MODEL_PROVIDER":"gemini","AGENT_MODE":"specialists"}), \
             patch('app.agents.platform_agent.collect_packet',return_value=packet), \
             patch('app.agents.platform_agent.model_provider',return_value=object()), \
             patch('strands.Agent',return_value=agent) as factory:
            envelope=json.loads(generate(row["case_id"]))
        self.assertEqual(factory.call_count,3)
        self.assertEqual(len(envelope["generation"]["usage"]["specialist_agents"]),2)

    def test_bedrock_ignores_localstack_endpoint(self):
        with patch.dict(os.environ,{"MODEL_PROVIDER":"bedrock","AWS_ENDPOINT_URL":"http://localhost:4566"}), \
             patch('strands.models.BedrockModel') as model:
            model_provider()
        self.assertTrue(model.call_args.kwargs['boto_client_config'].ignore_configured_endpoint_urls)
