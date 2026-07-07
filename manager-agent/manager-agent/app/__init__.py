"""
JARVIS Health AI - Manager Agent
=================================
Pure orchestration layer. Contains NO business logic of its own.
Delegates all domain work to independently running downstream agents:
  - Vision Agent
  - Operations Agent
  - Communication Agent
  - Analytics Agent
"""

__version__ = "1.0.0"
