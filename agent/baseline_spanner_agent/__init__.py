"""Baseline ADK Agent — connects ONLY to Google Cloud Spanner Managed MCP."""

from .agent import create_baseline_agent, root_agent

__all__ = ["create_baseline_agent", "root_agent"]
