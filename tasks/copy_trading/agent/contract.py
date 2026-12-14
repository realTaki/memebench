"""Provider-independent role registry for the modern reference benchmark."""
from copy import deepcopy
import json
from pathlib import Path
from types import MappingProxyType

# Topic labels describe evidence, not tool permissions. Each specialist
# still has a separate binding and observation.
TOOLS_BY_TOPIC = MappingProxyType({k: tuple(v) for k, v in json.loads(
    Path(__file__).with_name("topics.json").read_text()).items()})
SHARED_TOOLS = tuple(n for tools in TOOLS_BY_TOPIC.values() for n in tools)
ROLE_TOOLS = MappingProxyType(dict.fromkeys(TOOLS_BY_TOPIC, SHARED_TOOLS))


def role_registry(role, tools):
    specs = {tool["name"]: tool for tool in tools.tool_schemas}
    names = ROLE_TOOLS[role]
    if not set(names).issubset(specs):
        raise ValueError("Modern reference requires the canonical context tools")
    return {name: specs[name] for name in names}


class EvidenceWithheld(Exception):
    """An evaluator intentionally withheld the whole page, including its size."""


class EvidenceTimeout(Exception):
    """An explicitly timed-out MCP request returned no tool evidence."""


class EvidenceBoundaryError(ValueError):
    """A tool output violated the shared model-facing contract."""


_TARGET_ONLY = {"label", "labels", "profitable", "outcome", "net_swap_cashflow_usd", "is_paper_sample"}


def _reject_target_only(value):
    if isinstance(value, dict):
        if _TARGET_ONLY.intersection(value):
            raise EvidenceBoundaryError("Evaluator-only field in tool response")
        for v in value.values():
            _reject_target_only(v)
    elif isinstance(value, list):
        for v in value:
            _reject_target_only(v)


def project_page(name, raw, *, allow_reply_text=False):
    """Same evidence/privacy projection for the reference and external agents."""
    _reject_target_only(raw)
    if not isinstance(raw, dict) or set(raw) != {"rows", "count", "next_offset"}:
        raise EvidenceBoundaryError("Unexpected canonical tool page")
    if name != "token_replies" or allow_reply_text:
        return raw
    return dict(raw, rows=[dict(row, text=None, text_withheld=True) if "text" in row else row
                           for row in raw["rows"]])


def project_specs(specs, *, allow_reply_text=False):
    """Describe the bound reply policy without changing any input schema."""
    schemas = deepcopy(specs)
    for spec in schemas:
        if spec["name"] == "token_replies" and not allow_reply_text:
            spec["description"] += " Reply bodies are withheld (text=null, text_withheld=true), even when replies exist."
    return schemas


class _RoleTools:
    """The public agent-tool handle restricted to one set of canonical names."""
    def __init__(self, role, tools, allow_reply_text):
        self.names = ROLE_TOOLS[role]
        self._schemas = tuple(role_registry(role, tools).values())
        self.__bound = tools
        self.__allow_reply_text = allow_reply_text

    @property
    def tool_schemas(self):
        return project_specs(self._schemas, allow_reply_text=self.__allow_reply_text)

    def __call__(self, name, **kwargs):
        if name not in self.names:
            raise ValueError("Tool not in the bound catalog")
        result = self.__bound(name, **kwargs)
        return project_page(name, result, allow_reply_text=self.__allow_reply_text)

    get = __call__


def bind_role_tools(role, sample_tools, *, allow_reply_text=False):
    """Wrap `task.for_sample(sample)` (or callback tools) for a reference-equivalent role."""
    return _RoleTools(role, sample_tools, allow_reply_text)
